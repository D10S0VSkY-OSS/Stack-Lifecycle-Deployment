# Ansible over SSH

An Ansible stack is named `vps_…` and runs with an **SSH account** (Providers → SSH):
host, port, user, pinned host key and a write-only private key. kiboUp Cloudstack AI writes the key
and a `known_hosts` with that one key, and names the host `server` in the inventory.
A host key that does not match stops the run; nothing is trusted on first use.

## Configuring what Terraform created

A Terraform (or Pulumi, OpenTofu…) deployment creates the machine; an Ansible
deployment configures it by reading the first one's outputs:

| Variable of the Ansible deployment | Read from |
|------------------------------------|-----------|
| `target_host` | `${deployments.<id>.outputs.host}` (IP or name) |
| `target_host_key` | `${deployments.<id>.outputs.host_key}` (required) |
| `target_port` | optional, 22 when absent |

The run keeps the SSH account's user and key and moves only the host. Three rules:

- **The account's admin decides where it may go.** The SSH account's `targets`
  setting lists the hosts or CIDR blocks (comma separated, at most 20) a run may
  move to, e.g. the subnet the instances get. Without it, or for a host outside
  it, the run is refused (`target_not_allowed`). Whoever can edit a deployment's
  variables cannot take the key anywhere else.
- **The new host's key is pinned.** `target_host_key` is required; the instance
  should get a host key Terraform knows (generate it and install it from
  `user_data`), so the first connection is already verified.
- The host is also checked like the account's own: public addresses only, unless
  the operator lists it in `SLD_SSH_HOST_ALLOWLIST`.

## Try it locally (LocalStack, zero cost)

LocalStack's EC2 is a mock: no machine boots. The `vps-sshd` container stands in
for the instance.

1. Stack `aws_ec2_ansible_target` from `examples/localstack/ec2-ansible-target`
   (Terraform), deployed with `ssh_host = vps-sshd` and `ssh_host_key` = the SSH
   account's host key. Its outputs: `instance_id`, `host`, `host_key`.
2. The SSH account `vps-local` with `targets = vps-sshd`.
3. Stack `vps_ansible_hello_ec2` from `examples/localstack/ansible-hello-ec2`,
   deployed with the three variables above plus
   `instance_id = ${deployments.<id>.outputs.instance_id}`.

Apply prints `Hello world from kiboUp Cloudstack AI on instance i-…` and leaves
`~/hello-from-sld.txt` on the server.
