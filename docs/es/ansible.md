# Ansible por SSH

Un stack de Ansible se llama `vps_…` y se ejecuta con una **cuenta SSH** (Proveedores → SSH):
host, puerto, usuario, clave de host fijada y una clave privada de solo escritura. kiboUp Cloudstack AI escribe la clave
y un `known_hosts` con esa única clave, y llama `server` al host en el inventario.
Si la clave de host no coincide, la ejecución se detiene; no se confía en nada en la primera conexión.

## Configurar lo que creó Terraform

Un deployment de Terraform (o Pulumi, OpenTofu…) crea la máquina; un deployment de Ansible
la configura leyendo los outputs del primero:

| Variable del deployment de Ansible | Se lee de |
|------------------------------------|-----------|
| `target_host` | `${deployments.<id>.outputs.host}` (IP o nombre) |
| `target_host_key` | `${deployments.<id>.outputs.host_key}` (obligatoria) |
| `target_port` | opcional, 22 si falta |

La ejecución conserva el usuario y la clave de la cuenta SSH y cambia solo el host. Tres reglas:

- **El administrador de la cuenta decide a dónde puede ir.** El ajuste `targets`
  de la cuenta SSH lista los hosts o bloques CIDR (separados por comas, 20 como máximo) a los que una ejecución puede
  moverse, por ejemplo la subred que reciben las instancias. Sin él, o para un host fuera
  de la lista, la ejecución se rechaza (`target_not_allowed`). Quien pueda editar las
  variables de un deployment no puede llevarse la clave a otro sitio.
- **La clave del nuevo host queda fijada.** `target_host_key` es obligatoria; la instancia
  debería recibir una clave de host que Terraform conozca (genérala e instálala desde
  `user_data`), de modo que la primera conexión ya esté verificada.
- El host también se comprueba como el de la propia cuenta: solo direcciones públicas, salvo que
  el operador lo incluya en `SLD_SSH_HOST_ALLOWLIST`.

## Pruébalo en local (LocalStack, coste cero)

El EC2 de LocalStack es un mock: no arranca ninguna máquina. El contenedor `vps-sshd` hace
de instancia.

1. Stack `aws_ec2_ansible_target` de `examples/localstack/ec2-ansible-target`
   (Terraform), desplegado con `ssh_host = vps-sshd` y `ssh_host_key` = la clave de host
   de la cuenta SSH. Sus outputs: `instance_id`, `host`, `host_key`.
2. La cuenta SSH `vps-local` con `targets = vps-sshd`.
3. Stack `vps_ansible_hello_ec2` de `examples/localstack/ansible-hello-ec2`,
   desplegado con las tres variables anteriores más
   `instance_id = ${deployments.<id>.outputs.instance_id}`.

El apply imprime `Hello world from kiboUp Cloudstack AI on instance i-…` y deja
`~/hello-from-sld.txt` en el servidor.
