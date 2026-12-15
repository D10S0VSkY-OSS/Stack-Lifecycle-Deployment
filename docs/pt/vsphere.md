# VMware vSphere

Uma **conta vSphere** (Fornecedores → VMware vSphere) permite que stacks de Terraform e Pulumi
gerenciem um vCenter.

| Campo | O que é |
|-------|------------|
| Host do vCenter | Nome do host ou IP, sem esquema nem caminho. Público, ou listado por quem opera a plataforma em `SLD_VSPHERE_HOST_ALLOWLIST` (os vCenters costumam ser privados: liste-os). |
| Datacenter | Opcional; chega às stacks como `var.sld_vsphere_datacenter` se elas o declararem. |
| Aceitar um certificado autoassinado do vCenter | `VSPHERE_ALLOW_UNVERIFIED_SSL=true`. Desligado por padrão. |
| Usuário, senha | Guardados selados; a senha nunca é devolvida. |

Alterar o vCenter ou a opção do certificado exige a senha de novo, para que uma
senha guardada nunca acompanhe a conta até outro servidor.

## Stacks

Dê à stack o nome `vsphere_…` ou `vmware_…`. O job recebe `VSPHERE_SERVER`,
`VSPHERE_USER`, `VSPHERE_PASSWORD` e `VSPHERE_ALLOW_UNVERIFIED_SSL`, que o
provider `hashicorp/vsphere` do Terraform e o provider `vsphere` do Pulumi leem, então o
bloco provider não precisa de credenciais:

```hcl
provider "vsphere" {}

variable "sld_vsphere_datacenter" {
  type = string
}

data "vsphere_datacenter" "dc" {
  name = var.sld_vsphere_datacenter
}
```

Com o container runner, adicione o vCenter à allowlist do proxy de saída (egress).
