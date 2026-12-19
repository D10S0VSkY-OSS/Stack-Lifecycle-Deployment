# vps-ssh

Terraform / OpenTofu stack that configures a plain server over SSH, with no cloud
provider at all. It writes a one-line file on the host with a `remote-exec`
provisioner on a `terraform_data` resource. Local only: the target is the compose
service `vps-sshd`, not LocalStack.

## Resources

- `terraform_data.hello`: input `var.message`, replaced when the message changes
  (`triggers_replace`). Its SSH connection uses the `sld_ssh_*` variables
  (30 s timeout, pinned host key). Its `remote-exec` runs
  `printf '%s\n' '<message>' > /home/<sld_ssh_user>/sld-hello.txt`. Provisioners
  run on create only, hence the replacement trigger.

## Inputs

| Name | Type | Default | Description |
|------|------|---------|-------------|
| `message` | string | `hello from kiboUp Cloudstack AI` | Text written to the file; only letters, digits, spaces and `. , _ -`, 1 to 200 chars (it goes into a shell) |
| `sld_ssh_host` | string | `""` | SSH host; set by kiboUp Cloudstack AI |
| `sld_ssh_port` | number | `22` | SSH port; set by kiboUp Cloudstack AI |
| `sld_ssh_user` | string | `""` | SSH user; set by kiboUp Cloudstack AI |
| `sld_ssh_private_key_file` | string | `""` | Path to the 0600 private key file; set by kiboUp Cloudstack AI |
| `sld_ssh_host_key` | string | `""` | Pinned host key; set by kiboUp Cloudstack AI, must not be empty (validation fails otherwise) |

The `sld_ssh_*` variables come from the deployment's ssh cloud account as
`TF_VAR_sld_ssh_*`; never set them by hand. Only `message` is yours to choose.

## Outputs

| Name | Description |
|------|-------------|
| `file` | Path of the file written on the host (`/home/<user>/sld-hello.txt`) |

## Topology

```mermaid
flowchart LR
    worker["kiboUp Cloudstack AI ssh cloud account (TF_VAR_sld_ssh_*)"]
    TF["terraform_data.hello"]
    VPS["VPS host vps-sshd:22 (user deploy)"]
    F["File /home/user/sld-hello.txt"]
    kiboUp Cloudstack AI -->|"host, port, user, key, host key"| TF
    TF -->|"SSH remote-exec (pinned host key)"| VPS
    VPS --> F
```

## Deploy on the vps-sshd container with kiboUp Cloudstack AI

This stack does not use LocalStack. The local demo
(`play-with-sld/docker/docker-compose.localstack.yml`) provides `vps-sshd`: an
sshd on the compose network only (no published port), key login as `deploy` only,
password login and root login disabled. Its host key is generated on first start,
so read the pin with `docker compose exec vps-sshd cat
/etc/ssh/ssh_host_ed25519_key.pub`. The authorized key comes from
`SLD_VPS_AUTHORIZED_KEY` (the public half of a throwaway key, never committed).
Both the engine and the API backend allow `vps-sshd:22` through
`SLD_SSH_HOST_ALLOWLIST`.

The stack is served as `git://git-examples/sld-examples.git` (branch `main`) with
`project_path = vps-ssh`.

1. Create an ssh cloud account for `vps-sshd` (port 22, user `deploy`, the
   throwaway private key and the pinned host key).
2. Create a stack in kiboUp Cloudstack AI pointing at that repository, branch `main`, project path
   `vps-ssh`; the stack name must start with `vps_`.
3. Create a deployment with that account and, optionally, `message`.
4. Run plan, review it, then apply.
