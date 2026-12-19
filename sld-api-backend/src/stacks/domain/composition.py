# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""A stack composed from existing Terraform modules, as data, and the HCL it becomes.

Nobody writes Terraform here: a composition names modules, their inputs and how they
connect ({"$ref": "var.region"}, {"$ref": "module.network.network_id"}), it is checked
against what each module declares, and the same composition always renders the same
files. Every value is written as a literal: text can never open an expression.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from src.stacks.domain.hcl import ACCOUNT_PROJECT, BadComposition, block, literal, text

_STRICT = ConfigDict(extra="forbid", str_strip_whitespace=True)
IDENT = r"^[a-z][a-z0-9_]{0,39}$"
REF = re.compile(
    r"^(?:var\.([a-z][a-z0-9_]*)|module\.([a-z][a-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_-]*))$"
)
# The cloud account of a stack is found by looking for these in its whole name
# (shared/helpers/get_data._provider_of), so the short name must not hold one.
CLOUD_WORDS = re.compile(r"aws|gcp|azure|custom|k8s|vps|vsphere")
MAX_INPUT_BYTES = 32_000
MAX_DEPTH = 8
TERRAFORM_VERSION = "1.12.2"

Ident = Annotated[str, StringConstraints(pattern=IDENT)]
Cloud = Literal["gcp", "aws", "azure", "custom"]
# A branch name also holds the stack's, in a 50 character column.
ShortName = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,30}[a-z0-9]$")]
Source = Annotated[
    str, StringConstraints(min_length=3, max_length=400, pattern=r"^[A-Za-z0-9:/._-]+$")
]
Version = Annotated[str, StringConstraints(max_length=100, pattern=r"^[A-Za-z0-9._/-]*$")]


class ModuleUse(BaseModel):
    model_config = _STRICT
    id: Ident = Field(description="its name inside the stack")
    source: Source = Field(description="registry address or https repository, //folder optional")
    version: Version = Field(default="", description="release, tag or branch; empty: the newest")
    purpose: str = Field(default="", max_length=160, description="what it is for, in plain words")
    inputs: dict[str, Any] = Field(default_factory=dict)


class Variable(BaseModel):
    model_config = _STRICT
    name: Ident
    type: Literal["string", "number", "bool", "list(string)", "map(string)"] = "string"
    description: str = Field(default="", max_length=200)
    value: Any = Field(description="used unless the deployment sets another")


class Output(BaseModel):
    model_config = _STRICT
    name: Ident
    ref: str = Field(max_length=120, description="module.<id>.<output>")
    description: str = Field(default="", max_length=200)


class Composition(BaseModel):
    model_config = _STRICT
    name: ShortName
    cloud: Cloud
    summary: str = Field(default="", max_length=400, description="what it creates, plain words")
    modules: list[ModuleUse] = Field(min_length=1, max_length=12)
    variables: list[Variable] = Field(default_factory=list, max_length=40)
    outputs: list[Output] = Field(default_factory=list, max_length=40)

    @property
    def stack_name(self) -> str:
        return f"{self.cloud}_{self.name}"

    @property
    def folder(self) -> str:
        return f"stacks/{self.stack_name}"

    @model_validator(mode="after")
    def _names(self) -> Composition:
        if CLOUD_WORDS.search(self.name):
            raise ValueError("the name must not mention a cloud: `cloud` already says it")
        for kind in (self.modules, self.variables, self.outputs):
            names = [getattr(item, "id", None) or item.name for item in kind]
            if len(set(names)) != len(names):
                raise ValueError("names must be unique")
        return self


@dataclass(frozen=True)
class ModuleInput:
    name: str
    type: str = ""
    description: str = ""
    required: bool = False


@dataclass(frozen=True)
class Module:
    """One module as it was resolved: pinned, with its interface. `files` (relative path
    -> text) is set for a git module: its code travels with the stack."""

    source: str
    version: str
    official: bool
    inputs: tuple[ModuleInput, ...]
    outputs: tuple[str, ...]
    description: str = ""
    files: dict[str, str] = field(default_factory=dict)


def _refs(value: Any, depth: int = 0):
    """Every {"$ref": ...} inside value, checked for shape on the way."""
    if depth > MAX_DEPTH:
        raise BadComposition("the inputs are nested too deep")
    if isinstance(value, dict):
        if "$ref" in value:
            if len(value) != 1 or not isinstance(value["$ref"], str):
                raise BadComposition(
                    'a reference is exactly {"$ref": "var.x"} or module.<id>.<output>'
                )
            yield value["$ref"]
            return
        for item in value.values():
            yield from _refs(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            yield from _refs(item, depth + 1)


def _check_ref(ref: str, spec: Composition, modules: dict[str, Module]) -> None:
    match = REF.match(ref)
    if not match:
        raise BadComposition(f"{ref[:80]!r} is not var.<name> or module.<id>.<output>")
    variable, module, output = match.groups()
    if variable and variable not in {v.name for v in spec.variables}:
        raise BadComposition(f"there is no variable {variable!r}")
    if module and module not in modules:
        raise BadComposition(f"there is no module {module!r}")
    if module and output not in modules[module].outputs:
        offered = ", ".join(modules[module].outputs[:40])
        raise BadComposition(f"module {module!r} has no output {output!r}; it has: {offered}")


def _check_variable(variable: Variable) -> None:
    kinds = {
        "string": lambda v: isinstance(v, str),
        "bool": lambda v: isinstance(v, bool),
        "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
        "list(string)": lambda v: isinstance(v, list) and all(isinstance(i, str) for i in v),
        "map(string)": lambda v: (
            isinstance(v, dict) and "$ref" not in v and all(isinstance(i, str) for i in v.values())
        ),
    }
    if not kinds[variable.type](variable.value):
        raise BadComposition(f"variable {variable.name!r} needs a {variable.type} value")


def check(spec: Composition, modules: dict[str, Module]) -> None:
    """Refuses, naming what to fix, a composition the modules would not accept."""
    for variable in spec.variables:
        _check_variable(variable)
    for use in spec.modules:
        declared = {i.name: i for i in modules[use.id].inputs}
        unknown = sorted(set(use.inputs) - set(declared))
        missing = sorted(n for n, i in declared.items() if i.required and n not in use.inputs)
        if unknown:
            raise BadComposition(f"module {use.id!r} has no input {', '.join(unknown)}")
        if missing:
            raise BadComposition(f"module {use.id!r} needs {', '.join(missing)}")
        if len(json.dumps(use.inputs)) > MAX_INPUT_BYTES:
            raise BadComposition(f"the inputs of {use.id!r} are too large")
        for ref in _refs(use.inputs):
            _check_ref(ref, spec, modules)
            if ref.startswith(f"module.{use.id}."):
                raise BadComposition(f"module {use.id!r} cannot use its own outputs")
    for output in spec.outputs:
        if not output.ref.startswith("module."):
            raise BadComposition(f"output {output.name!r} must come from a module")
        _check_ref(output.ref, spec, modules)


def _module_block(use: ModuleUse, module: Module) -> str:
    local = bool(module.files)
    rows = [("source", text(f"./modules/{use.id}" if local else module.source))]
    if not local:
        rows.append(("version", text(module.version)))
    rows += [(name, literal(value)) for name, value in sorted(use.inputs.items())]
    origin = f"# {module.source} @ {module.version}\n" if local else ""
    return origin + block(f'module "{use.id}"', rows)


# Provider settings a composition can feed, from its own variables of these names.
PROVIDERS = {
    "gcp": ("google", {"project": "project_id", "region": "region"}),
    "aws": ("aws", {"region": "region"}),
    "azure": ("azurerm", {"subscription_id": "subscription_id"}),
}


def _uses_account_project(spec: Composition) -> bool:
    return spec.cloud == "gcp" and "project_id" in _blank_names(spec)


def _blank_names(spec: Composition) -> list[str]:
    return [v.name for v in spec.variables if v.type == "string" and not v.value.strip()]


def unfilled(spec: Composition) -> list[str]:
    """The variables a person still has to fill in before this can be planned."""
    blank = _blank_names(spec)
    return [n for n in blank if n != "project_id" or not _uses_account_project(spec)]


def _own_project(value: Any) -> Any:
    """The same inputs, with the project taken from the local that knows the account's."""
    if value == {"$ref": "var.project_id"}:
        return {"$ref": "local.project_id"}
    if isinstance(value, dict):
        return {k: _own_project(v) for k, v in value.items()}
    return [_own_project(v) for v in value] if isinstance(value, list) else value


def _provider(spec: Composition) -> str:
    if spec.cloud not in PROVIDERS:
        return ""
    name, settings = PROVIDERS[spec.cloud]
    have = {v.name for v in spec.variables}
    if _uses_account_project(spec):
        have.discard("project_id")  # the account's environment names it
    rows = [(key, f"var.{var}") for key, var in settings.items() if var in have]
    features = "  features {}\n" if name == "azurerm" else ""
    if not rows and not features:
        return ""  # the cloud account's environment is enough
    return f'provider "{name}" {{\n' + features + "".join(f"  {k} = {v}\n" for k, v in rows) + "}\n"


def render(spec: Composition, modules: dict[str, Module]) -> dict[str, str]:
    """path inside the stack's folder -> text. Checked first; same input, same files."""
    check(spec, modules)
    uses, own = spec.modules, ""
    if _uses_account_project(spec):
        uses = [u.model_copy(update={"inputs": _own_project(u.inputs)}) for u in uses]
        own = ACCOUNT_PROJECT
    parts = [_provider(spec), own, *(_module_block(u, modules[u.id]) for u in uses)]
    variables = [
        block(
            f'variable "{v.name}"',
            [
                ("type", v.type),
                ("description", text(v.description or v.name)),
                ("default", literal(v.value)),
            ],
        )
        # The worker refuses a stack that declares no variable at all.
        for v in spec.variables or [Variable(name="stack_name", value=spec.stack_name)]
    ]
    outputs = [
        # Nobody reads a module's output before sharing it: shown only on request.
        block(
            f'output "{o.name}"',
            [
                ("description", text(o.description or o.name)),
                ("value", o.ref),
                ("sensitive", "true"),
            ],
        )
        for o in spec.outputs
    ]
    files = {
        "main.tf": "\n".join(p for p in parts if p),
        "variables.tf": "\n".join(variables),
        "README.md": _readme(spec, modules),
    }
    if outputs:
        files["outputs.tf"] = "\n".join(outputs)
    for use in spec.modules:
        for path, code in modules[use.id].files.items():
            files[f"modules/{use.id}/{path}"] = code
    return files


def _readme(spec: Composition, modules: dict[str, Module]) -> str:
    rows = [
        f"- `{u.id}`: {u.purpose or 'module'} (`{modules[u.id].source}` {modules[u.id].version})"
        for u in spec.modules
    ]
    return f"# {spec.stack_name}\n\n{spec.summary}\n\n## Modules\n\n" + "\n".join(rows) + "\n"
