# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""Built-in example policies a workspace can start from (Rego v1).

The input: `phase` ("admission" on create/update, "plan" before apply),
`deployment` (name, stack, iac_type, project, environment, account, action),
`variables` (sensitive ones masked), `actor` and, at the plan gate, `plan`
(`terraform show -json`, or null when the engine gives none). A policy sets
`require_plan_json := true` to refuse an apply that comes without it.
"""

ALLOWED_REGIONS = """package sld.example

allowed_regions := {"eu-west-1", "eu-central-1", "us-east-1"}

region := object.get(input.variables, "region", object.get(input.variables, "aws_region", ""))

deny contains msg if {
	input.phase == "admission"
	region != ""
	not region in allowed_regions
	msg := sprintf("region %q is not allowed; use one of %v", [region, sort(allowed_regions)])
}
"""

REQUIRED_TAGS = """package sld.example

required_tags := {"owner"}

changing(rc) if {
	some action in rc.change.actions
	action in {"create", "update"}
}

deny contains msg if {
	input.phase == "plan"
	some rc in input.plan.resource_changes
	changing(rc)
	"tags" in object.keys(rc.change.after)
	some tag in required_tags
	not rc.change.after.tags[tag]
	msg := sprintf("%s lacks the tag %q", [rc.address, tag])
}
"""

DENY_PUBLIC_S3 = """package sld.example

require_plan_json := true

public_acls := {"public-read", "public-read-write"}

block_settings := ["block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"]

deny contains msg if {
	input.phase == "plan"
	some rc in input.plan.resource_changes
	rc.type in {"aws_s3_bucket", "aws_s3_bucket_acl"}
	rc.change.after.acl in public_acls
	msg := sprintf("%s makes a bucket public (acl %s)", [rc.address, rc.change.after.acl])
}

deny contains msg if {
	input.phase == "plan"
	some rc in input.plan.resource_changes
	rc.type == "aws_s3_bucket_public_access_block"
	some setting in block_settings
	rc.change.after[setting] == false
	msg := sprintf("%s turns off %s", [rc.address, setting])
}
"""

EXAMPLES = {
    "allowed-regions": ("Deployments only in the allowed regions", ALLOWED_REGIONS),
    "required-tags": ("Every new or changed taggable resource carries an owner tag", REQUIRED_TAGS),
    "deny-public-s3": ("No public S3 bucket, ACL or disabled public access block", DENY_PUBLIC_S3),
}
