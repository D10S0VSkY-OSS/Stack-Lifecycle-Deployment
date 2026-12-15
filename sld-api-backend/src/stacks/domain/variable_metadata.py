# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""How a stack's variable descriptions order and group them in a form: either
"A1 | Group | text" or lines of `order: A1` and `vars_group: "Group"`."""

import re
from collections import defaultdict


class MetadataProcessor:
    def __init__(self, data):
        self.data = data
        self.grouped_metadata = defaultdict(lambda: {"vars_group": "", "descriptions": []})

    def add_metadata(self):
        for _key, value in self.data.items():
            original_description = value.get("description")
            metadata = self._parse_description(original_description)
            if metadata is not None and "_no_metadata" in metadata:
                continue
            self._group_metadata(metadata)

            if metadata is None or "error" in metadata:
                value["metadata"] = {
                    "error": "Description format is incorrect or missing required fields."
                }
            else:
                value["description"] = original_description
                if "description_cleaned" in metadata:
                    metadata["description"] = metadata.pop("description_cleaned")
                value["metadata"] = metadata

        self._update_group_descriptions()

        return self.data

    def _parse_description(self, description):
        description = str(description)

        key_values = dict(re.findall(r"(\w+): ([^\n]*)", description))

        if all(key in key_values for key in ["order", "vars_group"]):
            return self._process_newline_format(key_values)

        if "|" not in description:
            return {"_no_metadata": "Basic configuration"}

        if description.count("|") >= 2:
            return self._process_pipe_format(description)

        return {"error": "Invalid format"}

    def _process_pipe_format(self, description):
        parts = [part.strip() for part in description.split("|")]
        if parts[0]:
            group_key = re.match(r"([A-Za-z])\d*", parts[0]).group(1) if parts[0] else ""
            return {
                "order": parts[0],
                "vars_group": (
                    parts[1] if parts[1] else self.grouped_metadata[group_key]["vars_group"]
                ),
                "description_cleaned": parts[2] if len(parts) > 2 else "",
                "parameter_type": "pipe",
            }
        return {"error": "Invalid pipe format"}

    def _process_newline_format(self, key_values):
        metadata = {k: v.strip('"') for k, v in key_values.items()}
        if "query_type" in metadata and "query" in metadata and "query_key" in metadata:
            metadata["parameter_type"] = "QueryParams"
        else:
            metadata["parameter_type"] = "EOF"
        metadata["description"] = metadata.pop("description", "").strip("\"'")
        return metadata

    def _group_metadata(self, metadata):
        if "order" in metadata and not metadata.get("error"):
            group_key = re.match(r"([A-Za-z])\d*", metadata["order"]).group(1)
            if not self.grouped_metadata[group_key]["vars_group"]:
                self.grouped_metadata[group_key]["vars_group"] = metadata.get("vars_group", "")
            self.grouped_metadata[group_key]["descriptions"].append(metadata.get("description", ""))

    def _update_group_descriptions(self):
        for _key, group in self.grouped_metadata.items():
            group["description"] = "\n".join(group["descriptions"])
