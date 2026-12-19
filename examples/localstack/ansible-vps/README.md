# ansible-vps

Ansible playbook that writes one file on a plain server over SSH. Local only: the
target is the compose service `vps-sshd`, the same server the `vps-ssh` example uses.

## How kiboUp Cloudstack AI runs it

- The stack name starts with `vps_` (or `vps-`): the deployment's ssh cloud account is
  the server. kiboUp Cloudstack AI writes an inventory with one host, `server`, connected with the
  account's key and its pinned host key.
- `plan` runs `ansible-playbook --check --diff`; `apply` runs the playbook. There is
  no destroy: Ansible has no inverse.
- Deploy variables reach the playbook as extra vars, as plain text: a `{{ }}` in a
  value is never templated.

## Inputs

| Name | Default | Description |
|------|---------|-------------|
| `message` | `hello from kiboUp Cloudstack AI` | Text written to `/home/<user>/sld-ansible.txt` |

## Outputs

| Name | Description |
|------|-------------|
| `file` | Path of the file on the server |

The playbook writes outputs as one JSON object to `$SLD_OUTPUTS_FILE`, on the
worker (`delegate_to: localhost`).
