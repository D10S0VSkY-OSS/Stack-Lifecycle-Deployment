# ansible-hello-ec2

A hello world for the instance `../ec2-ansible-target` creates. Name the stack
`vps_...` (it uses an SSH account's user and key) and give the deployment these
variables, read from the Terraform deployment's outputs:

- `target_host`, `target_host_key`: where to connect, and the key to pin.
- `instance_id`: shown in the message.
