# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a repository directory holds, judged by the files directly inside it: the
IaC engine, the clouds it targets, its Pulumi stacks and a stack name to suggest."""

import re
from collections.abc import Callable
from dataclasses import dataclass

PULUMI_PROJECTS = frozenset({"Pulumi.yaml", "Pulumi.yml"})
PULUMI_STACK = re.compile(r"^Pulumi\.([A-Za-z0-9_.-]+)\.ya?ml$")
CFN_SUFFIXES = (".yaml", ".yml", ".json", ".template")
# A playbook: a play's `hosts: <pattern>` (first key or not) next to its tasks or roles,
# or an import_playbook. A Kubernetes Ingress's `- hosts:` holds a list, not a pattern.
PLAY_HOSTS = re.compile(r"^[ \t]*(-[ \t]+)?hosts:[ \t]*[^\s#\[]", re.MULTILINE)
PLAY_BODY = re.compile(r"^[ \t]*(-[ \t]+)?(tasks|roles|pre_tasks|post_tasks):", re.MULTILINE)
IMPORT = re.compile(r"^-[ \t]+(ansible\.builtin\.)?import_playbook:", re.MULTILINE)
CFN_SIGN = re.compile(r"AWSTemplateFormatVersion|\bAWS::[A-Za-z0-9]+::[A-Za-z0-9]+")


@dataclass(frozen=True)
class Folder:
    path: str  # "" = the repository root
    texts: dict[str, str | None]  # file name -> its text, None when not read

    @property
    def names(self) -> frozenset[str]:
        return frozenset(self.texts)

    def text_of(self, predicate: Callable[[str], bool]) -> str:
        return "\n".join(t or "" for n, t in self.texts.items() if predicate(n))


def _cfn_template(name: str) -> bool:
    return name.endswith(CFN_SUFFIXES) and not name.startswith("Pulumi.") and name != "cdk.json"


def _tofu(folder: Folder) -> bool:
    segments = {s.lower() for s in folder.path.split("/")}
    has_tofu_files = any(n.endswith(".tofu") for n in folder.names)
    return (
        bool(segments & {"opentofu", "tofu"})
        or has_tofu_files
        or ".opentofu-version" in folder.names
    )


def _ansible(folder: Folder) -> bool:
    playbooks = folder.text_of(lambda n: n.endswith((".yml", ".yaml")))
    play = PLAY_HOSTS.search(playbooks) and PLAY_BODY.search(playbooks)
    return "ansible.cfg" in folder.names or bool(play or IMPORT.search(playbooks))


def _has_tf(folder: Folder) -> bool:
    return any(n.endswith((".tf", ".tofu")) for n in folder.names)


# Ordered, first match wins: a terragrunt directory holds *.tf too, and a CDK app may
# ship JSON that looks like a template.
KUSTOMIZATIONS = frozenset({"kustomization.yaml", "kustomization.yml", "Kustomization"})
ENGINE_MARKERS: tuple[tuple[str, Callable[[Folder], bool]], ...] = (
    ("terragrunt", lambda f: "terragrunt.hcl" in f.names),
    ("pulumi", lambda f: bool(PULUMI_PROJECTS & f.names)),
    ("cdk", lambda f: "cdk.json" in f.names),
    ("helm", lambda f: "Chart.yaml" in f.names),
    ("kustomize", lambda f: bool(KUSTOMIZATIONS & f.names)),
    ("tofu", lambda f: _has_tf(f) and _tofu(f)),
    ("terraform", _has_tf),
    ("ansible", _ansible),
    ("cloudformation", lambda f: bool(CFN_SIGN.search(f.text_of(_cfn_template)))),
)


def engine_of(folder: Folder) -> str | None:
    return next((engine for engine, marks in ENGINE_MARKERS if marks(folder)), None)


# Provider references, in HCL (provider "aws", hashicorp/aws) and in Pulumi YAML or
# package manifests (aws:s3:Bucket, pulumi:providers:aws, @pulumi/aws, pulumi_gcp).
CLOUD_SIGNS = {
    "aws": re.compile(
        r'provider\s+"aws"|hashicorp/aws\b|\baws:|providers:aws\b|pulumi[_/-]aws\b|amazon\.aws\b'
    ),
    "gcp": re.compile(
        r'provider\s+"google(-beta)?"|hashicorp/google|\bgcp:|providers:gcp\b|pulumi[_/-]gcp\b'
        r"|google\.cloud\b"
    ),
    "azure": re.compile(
        r'provider\s+"azurerm"|hashicorp/azurerm|\bazure(-native)?:|pulumi[_/-]azure'
        r"|azure\.azcollection\b"
    ),
}
ENGINE_CLOUD = {
    "cdk": "aws",
    "cloudformation": "aws",
    "helm": "kubernetes",
    "kustomize": "kubernetes",
}


def clouds_of(folder: Folder, engine: str) -> list[str]:
    if engine in ENGINE_CLOUD:
        return [ENGINE_CLOUD[engine]]
    text = folder.text_of(lambda _: True)
    found = [cloud for cloud, sign in CLOUD_SIGNS.items() if sign.search(text)]
    return found or (["vps"] if engine == "ansible" else [])  # no cloud module: servers


def pulumi_stacks(folder: Folder) -> list[str]:
    found = (PULUMI_STACK.match(n) for n in folder.names)
    return sorted(m.group(1) for m in found if m)


RUNTIME = re.compile(r"^runtime:\s*(?:\n\s+name:\s*)?([A-Za-z0-9_-]+)", re.MULTILINE)


def pulumi_runtime(folder: Folder) -> str:
    match = RUNTIME.search(folder.text_of(lambda n: n in PULUMI_PROJECTS))
    return match.group(1) if match else ""


NAME_PREFIX = {"kubernetes": "k8s"}  # the prefix that picks the account


def suggested_name(path: str, clouds: list[str], repo_name: str) -> str:
    """cloud_leaf, e.g. aws_pulumi_sqs for pulumi-sqs with AWS providers; several or
    no clouds give custom_. Fits the stack Name rule: [A-Za-z0-9_-], 100 chars."""
    cloud = clouds[0] if len(clouds) == 1 else "custom"
    prefix = NAME_PREFIX.get(cloud, cloud)
    leaf = path.rstrip("/").rsplit("/", 1)[-1] or repo_name
    slug = re.sub(r"[^a-z0-9]+", "_", leaf.lower()).strip("_") or "stack"
    head, _, rest = slug.partition("_")
    return f"{prefix}_{rest if head == prefix and rest else slug}"[:100]
