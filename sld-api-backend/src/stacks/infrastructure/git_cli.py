# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Read a repository's refs and small files with the git CLI, never checking it out.

The remote was admitted first (git_remotes). Each call runs git with no user or
system config, one allowed protocol, no prompts, no redirects, no proxy and no lazy
fetch, under a timeout and a file-size limit. Settings travel in GIT_CONFIG_* env:
the token is never in the URL, argv or logs, and git's stderr is never returned.
The clone is bare and shallow; files are read from the tree as blobs, so symlinks
(mode 120000) are skipped and nothing is written outside a temp dir removed after.
"""

import logging
import os
import resource
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field

from src.shared_kernel.domain.errors import ValidationFailedError

LS_REMOTE_TIMEOUT = 15
CLONE_TIMEOUT = 30
MAX_FILE_BYTES = 64 * 1024 * 1024  # any single file git writes (the pack)
MAX_MEMORY = 1024 * 1024 * 1024  # address space of each git process
MAX_REFS = 2000
MAX_ENTRIES = 50_000
MAX_BLOB = 256 * 1024
MAX_BLOBS = 600
MAX_BLOB_BYTES = 8 * 1024 * 1024  # all blobs read for one tree
MAX_OUTPUT = 16 * 1024 * 1024  # stdout kept from any git call
CHUNK = 64 * 1024
MAX_REFS_BYTES = 1024 * 1024
MAX_LISTING_BYTES = 8 * 1024 * 1024
REGULAR_FILES = {"100644", "100755"}


@dataclass(frozen=True)
class Remote:
    """An admitted URL and the git settings it must be reached with."""

    url: str
    protocol: str  # "https" or "git"
    config: dict[str, str] = field(default_factory=dict)  # e.g. pinned address, auth


def _limits() -> None:
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_BYTES, MAX_FILE_BYTES))
    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEMORY, MAX_MEMORY))


def _env(remote: Remote, home: str) -> dict[str, str]:
    config = {
        "protocol.allow": "never",
        f"protocol.{remote.protocol}.allow": "always",
        "http.followRedirects": "false",
        "http.proxy": "",
        "core.hooksPath": "/dev/null",
        **remote.config,
    }
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": home,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": remote.protocol,
        "GIT_CONFIG_COUNT": str(len(config)),
    }
    for index, (key, value) in enumerate(config.items()):
        env[f"GIT_CONFIG_KEY_{index}"], env[f"GIT_CONFIG_VALUE_{index}"] = key, value
    return env


def _stream(proc, max_bytes: int) -> tuple[bytes, bool]:
    """At most max_bytes of proc's stdout, read in fixed chunks; True when cut off."""
    chunks, total = [], 0
    while chunk := proc.stdout.read(min(CHUNK, max_bytes + 1 - total)):
        chunks.append(chunk)
        total += len(chunk)
        if total > max_bytes:
            return b"".join(chunks)[:max_bytes], True
    return b"".join(chunks), False


def _feed(proc, stdin: bytes) -> None:
    """Writes stdin from its own thread, so git's output never blocks on it."""
    try:
        proc.stdin.write(stdin)
        proc.stdin.close()
    except OSError:  # git already gone (killed or failed)
        pass


def _run(args: list[str], remote: Remote, home: str, timeout: int, **opts) -> tuple[bytes, bool]:
    """git's stdout, at most max_bytes (opts): (output, truncated). Past the cap git is
    killed, which is not a failure; the caller keeps what fits."""
    stdin, max_bytes = opts.get("stdin", b""), opts.get("max_bytes", MAX_OUTPUT)
    proc = subprocess.Popen(
        ["git", *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,  # it may echo auth: never kept or returned
        env=_env(remote, home),
        preexec_fn=_limits,
    )
    expired = threading.Event()
    timer = threading.Timer(timeout, lambda: (expired.set(), proc.kill()))
    timer.start()
    threading.Thread(target=_feed, args=(proc, stdin), daemon=True).start()
    try:
        out, truncated = _stream(proc, max_bytes)
        if truncated:
            proc.kill()
        code = proc.wait()
    finally:
        timer.cancel()
        proc.stdout.close()
    if expired.is_set():
        raise ValidationFailedError("the repository took too long to answer", "GIT_TIMEOUT")
    if code != 0 and not truncated:
        logging.info("git %s failed with %s", args[0], code)
        raise ValidationFailedError("the repository could not be read", "GIT_UNREADABLE")
    return out, truncated


def ls_remote(remote: Remote) -> list[tuple[str, str]]:
    """(name, target) pairs: ("HEAD", "refs/heads/main") for the symref, else
    (refname, sha). Peeled tags (^{}) are left out."""
    args = ["ls-remote", "--symref", "--", remote.url]
    with tempfile.TemporaryDirectory(prefix="sld-git-") as home:
        out, cut = _run(args, remote, home, LS_REMOTE_TIMEOUT, max_bytes=MAX_REFS_BYTES)
    out = out[: out.rfind(b"\n") + 1] if cut else out  # no half line
    rows = []
    for line in out.decode("utf-8", "replace").splitlines()[: MAX_REFS * 2]:
        target, _, name = line.partition("\t")
        if name and not name.endswith("^{}"):
            rows.append((name, target.removeprefix("ref: ")))
    return rows


def tree_texts(remote: Remote, ref: str, rank) -> dict[str, str | None]:
    """Every regular file of `ref` -> its text, else None. Small files are read in
    rank(path) order (None: never read), up to MAX_BLOBS.
    `ref` must be a branch or tag the remote advertised (checked by the caller)."""
    home = tempfile.mkdtemp(prefix="sld-git-")
    try:
        repo = os.path.join(home, "repo.git")
        clone = ["clone", "--bare", "--depth", "1", "--single-branch", "--no-tags"]
        filtered = [*clone, f"--filter=blob:limit={MAX_BLOB}", "--branch", ref]
        _run([*filtered, "--", remote.url, repo], remote, home, CLONE_TIMEOUT)
        tree = ["-C", repo, "ls-tree", "-r", "-l", "-z", "HEAD"]
        listing, cut = _run(tree, remote, home, 15, max_bytes=MAX_LISTING_BYTES)
        entries = _entries(listing[: listing.rfind(b"\0") + 1] if cut else listing)
        texts = _blobs(repo, _picked(entries, rank), remote, home)
        return {path: texts.get(path) for path in entries}
    finally:
        shutil.rmtree(home, ignore_errors=True)


def _entries(listing: bytes) -> dict[str, tuple[str, int]]:
    """path -> (sha, size) of regular files; symlinks and submodules skipped."""
    found = {}
    for record in listing.split(b"\0")[:MAX_ENTRIES]:
        meta, _, path = record.decode("utf-8", "replace").partition("\t")
        parts = meta.split()
        if len(parts) == 4 and parts[0] in REGULAR_FILES:
            # A blob over the clone's limit was not fetched: its size reads "BAD".
            found[path] = (parts[2], int(parts[3]) if parts[3].isdigit() else MAX_BLOB + 1)
    return found


def _picked(entries: dict[str, tuple[str, int]], rank) -> list[tuple[str, str]]:
    """Small files in rank order (None: never read), within MAX_BLOBS and MAX_BLOB_BYTES."""
    ranked = sorted(
        (rank(p), p, sha, size)
        for p, (sha, size) in entries.items()
        if size <= MAX_BLOB and rank(p) is not None
    )
    picked, total = [], 0
    for _rank, path, sha, size in ranked[:MAX_BLOBS]:
        total += size
        if total > MAX_BLOB_BYTES:
            break
        picked.append((path, sha))
    return picked


def _blobs(repo: str, picked: list[tuple[str, str]], remote: Remote, home: str) -> dict:
    if not picked:
        return {}
    stdin = "".join(f"{sha}\n" for _, sha in picked).encode()
    budget = MAX_BLOB_BYTES + 128 * len(picked)  # blobs plus their header lines
    out, _ = _run(
        ["-C", repo, "cat-file", "--batch"], remote, home, 15, stdin=stdin, max_bytes=budget
    )
    texts, cursor = {}, 0
    for path, _sha in picked:
        header_end = out.find(b"\n", cursor)
        if header_end < 0:
            break
        header = out[cursor:header_end].split()
        cursor = header_end + 1
        if len(header) != 3:  # "<sha> missing": over the clone's blob limit
            continue
        size = int(header[2])
        if header_end + 1 + size > len(out):  # cut off by the byte cap
            break
        texts[path] = out[cursor : cursor + size].decode("utf-8", "replace")
        cursor += size + 1
    return texts
