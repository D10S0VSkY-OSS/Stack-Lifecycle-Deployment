# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import re

import hcl2


def convert_to_json(file_path):
    with open(file_path) as f:
        hcl_data = hcl2.load(f)
        clean_data = remove_interpolations(hcl_data)
        json_data = list_to_dict(clean_data["variable"])
    return json_data


# An embedded `${expr}` without nested braces, e.g. "prefix-${local.x}".
_EMBEDDED = re.compile(r"\$\{([^{}]*)\}")


def _unwrap(text: str) -> str:
    """python-hcl2 wraps expressions as "${...}": drop that wrapper only, so braces
    that belong to the value (`{2,8}` in a regex, `object({...})`) survive."""
    if text.startswith("${") and text.endswith("}"):
        text = text[2:-1]
    return _EMBEDDED.sub(r"\1", text)


def remove_interpolations(data):
    if isinstance(data, dict):
        return {k: remove_interpolations(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [remove_interpolations(elem) for elem in data]
    elif isinstance(data, str):
        return _unwrap(data)
    else:
        return data


def is_interpolation(value):
    return isinstance(value, str) and "${" in value


def list_to_dict(variables_list: list) -> dict:
    variables_dict = {k: v for d in variables_list for k, v in d.items()}
    return variables_dict
