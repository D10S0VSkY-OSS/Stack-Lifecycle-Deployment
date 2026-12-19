# Ansible über SSH

Ein Ansible-Stack heißt `vps_…` und läuft mit einem **SSH-Konto** (Anbieter → SSH):
Host, Port, Benutzer, fest hinterlegter Host-Key und ein Private Key, der nur geschrieben werden kann.
kiboUp Cloudstack AI schreibt den Key und eine `known_hosts` mit genau diesem Key und nennt den Host im Inventory `server`.
Stimmt der Host-Key nicht überein, bricht der Lauf ab; nichts wird beim ersten Kontakt als vertrauenswürdig angenommen.

## Konfigurieren, was Terraform erstellt hat

Ein Deployment mit Terraform (oder Pulumi, OpenTofu…) erstellt die Maschine; ein
Ansible-Deployment konfiguriert sie, indem es die Outputs des ersten liest:

| Variable des Ansible-Deployments | Gelesen aus |
|------------------------------------|-----------|
| `target_host` | `${deployments.<id>.outputs.host}` (IP oder Name) |
| `target_host_key` | `${deployments.<id>.outputs.host_key}` (erforderlich) |
| `target_port` | optional, 22 wenn nicht gesetzt |

Der Lauf behält Benutzer und Key des SSH-Kontos und wechselt nur den Host. Drei Regeln:

- **Der Admin des Kontos entscheidet, wohin der Lauf darf.** Die Einstellung `targets`
  des SSH-Kontos listet die Hosts oder CIDR-Blöcke auf (kommagetrennt, höchstens 20), zu denen ein Lauf
  wechseln darf, z. B. das Subnetz, in dem die Instanzen liegen. Ohne diese Einstellung oder für einen Host außerhalb
  der Liste wird der Lauf abgelehnt (`target_not_allowed`). Wer die Variablen eines Deployments bearbeiten darf,
  kann den Key nicht woandershin schicken.
- **Der Key des neuen Hosts ist fest hinterlegt.** `target_host_key` ist erforderlich; die Instanz
  sollte einen Host-Key erhalten, den Terraform kennt (erzeuge ihn und installiere ihn über
  `user_data`), damit schon die erste Verbindung geprüft ist.
- Der Host wird außerdem wie der des Kontos selbst geprüft: nur öffentliche Adressen, es sei denn,
  der Betreiber listet ihn in `SLD_SSH_HOST_ALLOWLIST` auf.

## Lokal ausprobieren (LocalStack, ohne Kosten)

Das EC2 von LocalStack ist ein Mock: Es startet keine Maschine. Der Container `vps-sshd` steht
stellvertretend für die Instanz.

1. Stack `aws_ec2_ansible_target` aus `examples/localstack/ec2-ansible-target`
   (Terraform), deployt mit `ssh_host = vps-sshd` und `ssh_host_key` = dem Host-Key des
   SSH-Kontos. Seine Outputs: `instance_id`, `host`, `host_key`.
2. Das SSH-Konto `vps-local` mit `targets = vps-sshd`.
3. Stack `vps_ansible_hello_ec2` aus `examples/localstack/ansible-hello-ec2`,
   deployt mit den drei oben genannten Variablen plus
   `instance_id = ${deployments.<id>.outputs.instance_id}`.

Apply gibt `Hello world from kiboUp Cloudstack AI on instance i-…` aus und hinterlässt
`~/hello-from-sld.txt` auf dem Server.
