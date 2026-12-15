# SPDX-License-Identifier: Apache-2.0
"""Concurrent runs installing the same tool version must not collide
(regression: "Text file busy" when one run executed a binary another was writing)."""

import multiprocessing
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.worker.providers.hashicorp import download

PAYLOAD = b"#!/bin/sh\necho ok\n" * 64


def _slow_fake_installer(calls: Path):
    def install(ver: str, target: Path) -> None:
        with calls.open("a") as log:
            log.write("x")
        with (target / "terraform").open("wb") as out:
            for i in range(0, len(PAYLOAD), 128):  # written slowly, in pieces
                out.write(PAYLOAD[i : i + 128])
                out.flush()
                time.sleep(0.005)
        (target / "LICENSE.txt").write_text("license")

    return install


def _install_and_read(_: int = 0) -> bytes:
    return (download.install("terraform", "1.5.7") / "terraform").read_bytes()


def _setup(tmp_path, monkeypatch) -> Path:
    calls = tmp_path / "calls"
    monkeypatch.setattr(download, "BIN_ROOT", tmp_path)
    monkeypatch.setitem(download.INSTALLERS, "terraform", _slow_fake_installer(calls))
    return calls


def _assert_installed_once(tmp_path: Path, calls: Path) -> None:
    assert calls.read_text() == "x"
    target = tmp_path / "1.5.7"
    assert (target / "terraform").stat().st_mode & 0o100
    assert (target / "LICENSE.txt").is_file()
    assert not [p for p in target.iterdir() if p.name.startswith(".terraform-")]


def test_concurrent_threads_download_once_and_never_see_partial_file(tmp_path, monkeypatch):
    calls = _setup(tmp_path, monkeypatch)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_install_and_read, range(8)))
    assert results == [PAYLOAD] * 8
    _assert_installed_once(tmp_path, calls)


def test_concurrent_processes_download_once_and_never_see_partial_file(tmp_path, monkeypatch):
    calls = _setup(tmp_path, monkeypatch)
    with multiprocessing.get_context("fork").Pool(4) as pool:
        results = pool.map(_install_and_read, range(4))
    assert results == [PAYLOAD] * 4
    _assert_installed_once(tmp_path, calls)


def test_failed_download_leaves_no_binary_and_retries(tmp_path, monkeypatch):
    calls = _setup(tmp_path, monkeypatch)

    def broken(ver: str, target: Path) -> None:
        (target / "terraform").write_bytes(b"partial")
        raise OSError("connection reset")

    monkeypatch.setitem(download.INSTALLERS, "terraform", broken)
    try:
        download.install("terraform", "1.5.7")
    except OSError:
        pass
    assert not (tmp_path / "1.5.7" / "terraform").exists()
    monkeypatch.setitem(download.INSTALLERS, "terraform", _slow_fake_installer(calls))
    assert _install_and_read() == PAYLOAD
