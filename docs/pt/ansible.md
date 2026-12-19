# Ansible via SSH

Uma stack Ansible tem o nome `vps_…` e roda com uma **conta SSH** (Fornecedores → VPS (SSH)):
host, porta, usuário, host key fixada e uma chave privada somente de escrita. O kiboUp Cloudstack AI grava a chave
e um `known_hosts` com essa única chave, e dá ao host o nome `server` no inventário.
Se a host key não corresponder, a execução para; nada é aceito na primeira conexão.

## Configurando o que o Terraform criou

Um deployment de Terraform (ou Pulumi, OpenTofu…) cria a máquina; um deployment
de Ansible a configura lendo os outputs do primeiro:

| Variável do deployment Ansible | Lida de |
|------------------------------------|-----------|
| `target_host` | `${deployments.<id>.outputs.host}` (IP ou nome) |
| `target_host_key` | `${deployments.<id>.outputs.host_key}` (obrigatória) |
| `target_port` | opcional, 22 quando ausente |

A execução mantém o usuário e a chave da conta SSH e troca apenas o host. Três regras:

- **Quem administra a conta decide para onde ela pode ir.** A configuração `targets`
  da conta SSH lista os hosts ou blocos CIDR (separados por vírgula, no máximo 20) para os quais uma execução pode
  se mover, por exemplo a sub-rede que as instâncias recebem. Sem ela, ou para um host fora
  dela, a execução é recusada (`target_not_allowed`). Quem pode editar as variáveis
  de um deployment não consegue levar a chave para outro lugar.
- **A chave do novo host é fixada.** `target_host_key` é obrigatória; a instância
  deve receber uma host key que o Terraform conheça (gere-a e instale-a a partir do
  `user_data`), para que a primeira conexão já seja verificada.
- O host também é verificado como o da própria conta: apenas endereços públicos, a menos que
  quem opera a plataforma o liste em `SLD_SSH_HOST_ALLOWLIST`.

## Teste localmente (LocalStack, custo zero)

O EC2 do LocalStack é um mock: nenhuma máquina sobe. O contêiner `vps-sshd` faz as vezes
da instância.

1. Stack `aws_ec2_ansible_target` de `examples/localstack/ec2-ansible-target`
   (Terraform), implantada com `ssh_host = vps-sshd` e `ssh_host_key` = a host key
   da conta SSH. Seus outputs: `instance_id`, `host`, `host_key`.
2. A conta SSH `vps-local` com `targets = vps-sshd`.
3. Stack `vps_ansible_hello_ec2` de `examples/localstack/ansible-hello-ec2`,
   implantada com as três variáveis acima, mais
   `instance_id = ${deployments.<id>.outputs.instance_id}`.

O apply imprime `Hello world from kiboUp Cloudstack AI on instance i-…` e deixa
`~/hello-from-sld.txt` no servidor.
