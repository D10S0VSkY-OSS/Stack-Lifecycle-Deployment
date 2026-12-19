# Ansible via SSH

Une stack Ansible s'appelle `vps_…` et s'exécute avec un **compte SSH** (Fournisseurs → SSH) :
hôte, port, utilisateur, clé d'hôte épinglée et clé privée en écriture seule. kiboUp Cloudstack AI écrit la clé
et un `known_hosts` contenant cette seule clé, et nomme l'hôte `server` dans l'inventaire.
Une clé d'hôte qui ne correspond pas arrête l'exécution ; rien n'est accepté à la première connexion.

## Configurer ce que Terraform a créé

Un déploiement Terraform (ou Pulumi, OpenTofu…) crée la machine ; un déploiement
Ansible la configure en lisant les outputs du premier :

| Variable du déploiement Ansible | Lue depuis |
|------------------------------------|-----------|
| `target_host` | `${deployments.<id>.outputs.host}` (IP ou nom) |
| `target_host_key` | `${deployments.<id>.outputs.host_key}` (obligatoire) |
| `target_port` | facultatif, 22 si absent |

L'exécution garde l'utilisateur et la clé du compte SSH et ne change que l'hôte. Trois règles :

- **L'administrateur du compte décide où il peut aller.** Le paramètre `targets` du
  compte SSH liste les hôtes ou blocs CIDR (séparés par des virgules, 20 au maximum)
  vers lesquels une exécution peut se déplacer, par exemple le sous-réseau où sont créées les instances.
  Sans ce paramètre, ou pour un hôte qui n'y figure pas, l'exécution est refusée
  (`target_not_allowed`). Une personne qui peut modifier les variables d'un déploiement
  ne peut pas emmener la clé ailleurs.
- **La clé du nouvel hôte est épinglée.** `target_host_key` est obligatoire ; l'instance
  doit recevoir une clé d'hôte connue de Terraform (générez-la et installez-la depuis
  `user_data`), de sorte que la première connexion soit déjà vérifiée.
- L'hôte est aussi vérifié comme celui du compte : adresses publiques uniquement, sauf
  si l'opérateur le liste dans `SLD_SSH_HOST_ALLOWLIST`.

## Essayer en local (LocalStack, sans coût)

L'EC2 de LocalStack est un mock : aucune machine ne démarre. Le conteneur `vps-sshd` remplace
l'instance.

1. Stack `aws_ec2_ansible_target` de `examples/localstack/ec2-ansible-target`
   (Terraform), déployée avec `ssh_host = vps-sshd` et `ssh_host_key` = la clé d'hôte
   du compte SSH. Ses outputs : `instance_id`, `host`, `host_key`.
2. Le compte SSH `vps-local` avec `targets = vps-sshd`.
3. Stack `vps_ansible_hello_ec2` de `examples/localstack/ansible-hello-ec2`,
   déployée avec les trois variables ci-dessus plus
   `instance_id = ${deployments.<id>.outputs.instance_id}`.

L'apply affiche `Hello world from kiboUp Cloudstack AI on instance i-…` et laisse
`~/hello-from-sld.txt` sur le serveur.
