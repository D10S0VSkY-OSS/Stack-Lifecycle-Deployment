# VMware vSphere

Un **compte vSphere** (Fournisseurs → VMware vSphere) permet aux stacks Terraform et Pulumi
de gérer un vCenter.

| Champ | Ce que c'est |
|-------|------------|
| Hôte vCenter | Nom d'hôte ou IP, sans schéma ni chemin. Public, ou listé par l'opérateur dans `SLD_VSPHERE_HOST_ALLOWLIST` (les vCenters sont généralement privés : listez-les). |
| Datacenter | Facultatif ; il parvient aux stacks sous la forme `var.sld_vsphere_datacenter` si elles le déclarent. |
| Accepter un certificat auto-signé | `VSPHERE_ALLOW_UNVERIFIED_SSL=true`. Désactivé par défaut. |
| Utilisateur, mot de passe | Stockés scellés ; le mot de passe n'est jamais renvoyé. |

Changer le vCenter ou l'option du certificat demande de saisir à nouveau le mot de passe, afin
qu'un mot de passe stocké ne suive jamais le compte vers un autre serveur.

## Stacks

Nommez la stack `vsphere_…` ou `vmware_…`. Le job reçoit `VSPHERE_SERVER`,
`VSPHERE_USER`, `VSPHERE_PASSWORD` et `VSPHERE_ALLOW_UNVERIFIED_SSL`, que le
provider Terraform `hashicorp/vsphere` et le provider `vsphere` de Pulumi lisent ; le
bloc provider n'a donc besoin d'aucun identifiant :

```hcl
provider "vsphere" {}

variable "sld_vsphere_datacenter" {
  type = string
}

data "vsphere_datacenter" "dc" {
  name = var.sld_vsphere_datacenter
}
```

Avec le container runner, ajoutez le vCenter à l'allowlist du proxy de sortie.
