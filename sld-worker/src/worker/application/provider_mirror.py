# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""The dispatcher's provider mirror (SLD_TF_PROVIDER_MIRROR): a packed
`filesystem_mirror`, filled from the allowlist and checked against it.

Packed layout only: `HOST/NAMESPACE/TYPE/terraform-provider-TYPE_VERSION_OS_ARCH.zip`,
whose sha256 is the `zh:` hash. Before a read-back, every zip of each locked provider
version must hash to an allowed `zh:`, and no unpacked copy may sit beside them.

Fill it (the worker image has terraform and tofu; each registry's own CLI fetches it):
    python -m src.worker.application.provider_mirror /srv/sld/provider-mirror
"""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

from src.worker.application.provider_allowlist import (
    Allowlist,
    LockedProvider,
    ProviderTrustSettings,
    configured,
    refused,
)
from src.worker.application.trusted_show import required_providers

PLATFORM = "linux_amd64"  # the runner image's
# The CLI that mirrors a registry's providers (it verifies that registry's signatures).
MIRROR_CLI = {"registry.terraform.io": "terraform", "registry.opentofu.org": "tofu"}


def zh(path: Path) -> str:
    with path.open("rb") as package:  # streamed: provider zips are hundreds of MB
        return "zh:" + hashlib.file_digest(package, "sha256").hexdigest()


def _packages(mirror: Path, provider: LockedProvider) -> tuple[Path, list[Path]]:
    folder = mirror / provider.source
    kind = provider.source.rsplit("/", 1)[1]
    return folder, sorted(folder.glob(f"terraform-provider-{kind}_{provider.version}_*.zip"))


def mirror_refusal(mirror: Path, allowlist: Allowlist, provider: LockedProvider) -> str | None:
    allowed = allowlist[provider.source][provider.version]
    folder, packages = _packages(mirror, provider)
    if (folder / provider.version).exists():
        return f"the mirror holds an unpacked {provider.source} {provider.version}"
    if not packages:
        return f"the mirror lacks {provider.source} {provider.version}"
    tampered = [p.name for p in packages if zh(p) not in allowed]
    return f"mirror packages not on the allowlist: {tampered}" if tampered else None


def verify(mirror: Path, allowlist: Allowlist, providers: list[LockedProvider]) -> None:
    """PROVIDER_NOT_ALLOWED unless the mirror serves only allowed packages for the lock."""
    reasons = [r for r in (mirror_refusal(mirror, allowlist, p) for p in providers) if r]
    if reasons:
        raise refused("; ".join(reasons))


def _mirror_one(mirror: Path, provider: LockedProvider) -> None:
    cli = MIRROR_CLI.get(provider.source.split("/", 1)[0])
    if cli is None:
        raise refused(f"no mirror CLI for {provider.source[:80]!r}")
    with tempfile.TemporaryDirectory() as config:  # one version of a source per run
        wanted = required_providers([(provider.source, provider.version)])
        Path(config, "main.tf").write_text(wanted)
        argv = [cli, "providers", "mirror", f"-platform={PLATFORM}", str(mirror)]
        subprocess.run(argv, cwd=config, check=True)


def populate(mirror: Path, allowlist: Allowlist) -> None:
    """`providers mirror` per allowed version, then the same check as dispatch."""
    every = [
        LockedProvider(source, version, frozenset())
        for source, versions in allowlist.items()
        for version in versions
    ]
    for provider in every:
        _mirror_one(mirror, provider)
    verify(mirror, allowlist, every)


def main(argv: list[str]) -> int:
    allowlist = configured(ProviderTrustSettings())
    if allowlist is None or len(argv) != 1:
        print("usage: provider_mirror MIRROR_DIR (with an allowlist, not off)", file=sys.stderr)
        return 2
    populate(Path(argv[0]), allowlist)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
