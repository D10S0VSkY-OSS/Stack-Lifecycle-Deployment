# azure-vnet

A virtual network with one subnet in an existing resource group. Real Azure at no
cost: VNets and subnets are free (peering, gateways and public IPs are not, and
this creates none).

## What it creates

- `azurerm_virtual_network` (`10.90.0.0/16` by default) and its `default` subnet
  (the first `/24`), in the resource group you give.

```mermaid
flowchart LR
  worker[kiboUp Cloudstack AI worker] -->|service principal| RG[Resource group]
  RG --> VNET[VNet 10.90.0.0/16]
  VNET --> SNET[Subnet default 10.90.0.0/24]
```

## Inputs

| Name | Default |
|---|---|
| `resource_group` | `sld-poc-rg` (must exist) |
| `name` | `sld-poc-vnet` |
| `address_space` | `10.90.0.0/16` |

## Outputs

`vnet_id`, `subnet_id`.

## Permissions

A service principal with **Contributor** (or Network Contributor) on the resource
group only. The provider skips resource-provider registration, so no
subscription-wide role is needed (`Microsoft.Network` is registered by default).

## Deploy

Stack name must start with `azure` (for example `azure-vnet`), engine Terraform,
project path `azure-vnet`.
