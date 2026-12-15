# sld-worker

## Gated deploys: provider allowlist

A gated deploy (`policy_gate` set, terraform family, container runner) reads its
saved plan back in a credential-less container before OPA judges it. The plan
step wrote the lock file, so before that read-back the dispatcher admits the
lock's providers itself:

- Every provider must be on the allowlist, at an allowed version, with at least
  one allowed `h1:`/`zh:` hash. Otherwise the deploy fails with
  `PROVIDER_NOT_ALLOWED`, and neither show nor apply runs.
- `SLD_TF_PROVIDER_ALLOWLIST` picks the allowlist:
  - unset: the shipped `config/provider-allowlist.yaml`;
  - a path: that file;
  - `off`: no check, and every deploy logs a warning. Use it only if you
    accept that providers chosen by the tenant's plan run in the read-back.
- A missing, unreadable or empty allowlist refuses gated deploys.

```yaml
providers:
  registry.terraform.io/hashicorp/aws:
    "6.75.0": ["zh:…", "h1:…"]
```

To add a version, run `terraform providers lock -platform=linux_amd64
-platform=linux_arm64` on a config that pins it, then copy the hashes.

### Provider mirror (optional, recommended)

`SLD_TF_PROVIDER_MIRROR=/srv/sld/provider-mirror` is a packed
`filesystem_mirror`. The dispatcher reads it and the docker daemon mounts it, so
the path must be the same for both.

- Fill it with `python -m src.worker.application.provider_mirror
  /srv/sld/provider-mirror`. It runs `terraform providers mirror` per allowed
  version, then checks every zip against the allowlist's `zh:` hashes.
- The dispatcher repeats that check before each read-back.
- Only the read-back container gets the mirror, read-only at `/mirror`, and it
  installs from nothing else.
- Without a mirror the registry is used. The allowlist check still applies, but
  it then pins the source and version, not the bytes.
