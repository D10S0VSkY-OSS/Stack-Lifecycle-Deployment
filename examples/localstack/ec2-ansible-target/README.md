# ec2-ansible-target

Terraform creates an instance and publishes `instance_id`, `host` and `host_key`.
An Ansible deployment then configures it by reading those outputs:

```yaml
target_host: ${deployments.<id>.outputs.host}
target_host_key: ${deployments.<id>.outputs.host_key}
instance_id: ${deployments.<id>.outputs.instance_id}
```

In LocalStack the instance is a mock, so `ssh_host` and `ssh_host_key` point at the
local `vps-sshd` container. See `../ansible-hello-ec2`.
The SSH account must list the host in its `targets` setting. See `docs/ansible.md`.
