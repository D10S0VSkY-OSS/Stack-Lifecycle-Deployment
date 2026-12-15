# VMware vSphere

Ein **vSphere-Konto** (Anbieter → VMware vSphere) lässt Terraform- und Pulumi-Stacks
ein vCenter verwalten.

| Feld | Was es ist |
|-------|------------|
| vCenter-Host | Hostname oder IP, ohne Schema oder Pfad. Öffentlich, oder vom Betreiber in `SLD_VSPHERE_HOST_ALLOWLIST` eingetragen (vCenter sind meist privat: trage sie ein). |
| Datacenter | Optional; erreicht Stacks als `var.sld_vsphere_datacenter`, wenn sie es deklarieren. |
| Selbstsigniertes Zertifikat akzeptieren | `VSPHERE_ALLOW_UNVERIFIED_SSL=true`. Standardmäßig aus. |
| Benutzer, Passwort | Versiegelt gespeichert; das Passwort wird nie zurückgegeben. |

Wer das vCenter oder den Zertifikatsschalter ändert, braucht das Passwort erneut, damit ein
gespeichertes Passwort dem Konto nie zu einem anderen Server folgt.

## Stacks

Nenne den Stack `vsphere_…` oder `vmware_…`. Der Job erhält `VSPHERE_SERVER`,
`VSPHERE_USER`, `VSPHERE_PASSWORD` und `VSPHERE_ALLOW_UNVERIFIED_SSL`, die der
Terraform-Provider `hashicorp/vsphere` und der Provider `vsphere` von Pulumi lesen, sodass der
Provider-Block keine Zugangsdaten braucht:

```hcl
provider "vsphere" {}

variable "sld_vsphere_datacenter" {
  type = string
}

data "vsphere_datacenter" "dc" {
  name = var.sld_vsphere_datacenter
}
```

Füge beim Container Runner das vCenter zur Allowlist des Egress-Proxys hinzu.
