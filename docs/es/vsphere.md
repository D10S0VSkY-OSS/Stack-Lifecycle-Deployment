# VMware vSphere

Una **cuenta de vSphere** (Proveedores → VMware vSphere) permite que los stacks de Terraform y Pulumi
gestionen un vCenter.

| Campo | Qué es |
|-------|--------|
| vCenter host | Nombre de host o IP, sin esquema ni ruta. Público, o incluido por el operador en `SLD_VSPHERE_HOST_ALLOWLIST` (los vCenter suelen ser privados: inclúyelos). |
| Datacenter | Opcional; llega a los stacks como `var.sld_vsphere_datacenter` si lo declaran. |
| Accept a self-signed certificate | `VSPHERE_ALLOW_UNVERIFIED_SSL=true`. Desactivado por defecto. |
| User, password | Se guardan sellados; la contraseña nunca se devuelve. |

Cambiar el vCenter o el interruptor del certificado exige volver a dar la contraseña, para que una
contraseña guardada nunca acompañe a la cuenta a otro servidor.

## Stacks

Llama al stack `vsphere_…` o `vmware_…`. El job recibe `VSPHERE_SERVER`,
`VSPHERE_USER`, `VSPHERE_PASSWORD` y `VSPHERE_ALLOW_UNVERIFIED_SSL`, que leen el
provider de Terraform `hashicorp/vsphere` y el provider `vsphere` de Pulumi, así que el
bloque provider no necesita credenciales:

```hcl
provider "vsphere" {}

variable "sld_vsphere_datacenter" {
  type = string
}

data "vsphere_datacenter" "dc" {
  name = var.sld_vsphere_datacenter
}
```

Con el container runner, añade el vCenter a la allowlist del egress proxy.
