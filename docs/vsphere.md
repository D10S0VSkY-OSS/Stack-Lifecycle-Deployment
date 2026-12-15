# VMware vSphere

A **vSphere account** (Providers → VMware vSphere) lets Terraform and Pulumi stacks
manage a vCenter.

| Field | What it is |
|-------|------------|
| vCenter host | Host name or IP, no scheme or path. Public, or listed by the operator in `SLD_VSPHERE_HOST_ALLOWLIST` (vCenters are usually private: list them). |
| Datacenter | Optional; reaches stacks as `var.sld_vsphere_datacenter` if they declare it. |
| Accept a self-signed certificate | `VSPHERE_ALLOW_UNVERIFIED_SSL=true`. Off by default. |
| User, password | Stored sealed; the password is never returned. |

Changing the vCenter or the certificate switch needs the password again, so a
stored password never follows the account to another server.

## Stacks

Name the stack `vsphere_…` or `vmware_…`. The job gets `VSPHERE_SERVER`,
`VSPHERE_USER`, `VSPHERE_PASSWORD` and `VSPHERE_ALLOW_UNVERIFIED_SSL`, which the
`hashicorp/vsphere` Terraform provider and Pulumi's `vsphere` provider read, so the
provider block needs no credentials:

```hcl
provider "vsphere" {}

variable "sld_vsphere_datacenter" {
  type = string
}

data "vsphere_datacenter" "dc" {
  name = var.sld_vsphere_datacenter
}
```

With the container runner, add the vCenter to the egress proxy's allowlist.
