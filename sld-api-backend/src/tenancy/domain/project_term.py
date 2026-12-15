# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

"""What a workspace calls its projects: a preset, or its owner's own words.

A label only: API paths, columns and permission keys keep saying `projects`.
The words are Spanish (the UI's language); `gender` lets it agree articles and
adjectives ("el proyecto / la aplicación").
"""

from dataclasses import dataclass

DEFAULT_TERM = "project"
CUSTOM_TERM = "custom"
LABEL_MAX = 24
GENDERS = frozenset({"m", "f"})


@dataclass(frozen=True)
class ProjectTerm:
    key: str
    singular: str
    plural: str
    gender: str


PRESETS: dict[str, ProjectTerm] = {
    key: ProjectTerm(key, singular, plural, gender)
    for key, singular, plural, gender in (
        ("project", "proyecto", "proyectos", "m"),
        ("application", "aplicación", "aplicaciones", "f"),
        ("squad", "squad", "squads", "m"),
        ("team", "equipo", "equipos", "m"),
        ("account", "cuenta", "cuentas", "f"),
        ("service", "servicio", "servicios", "m"),
        ("product", "producto", "productos", "m"),
    )
}
TERM_KEYS = frozenset({*PRESETS, CUSTOM_TERM})


def is_label(value: str) -> bool:
    """Letters (any alphabet, accents included) and single inner spaces, 1-24 long."""
    words = value.split(" ")
    return 0 < len(value) <= LABEL_MAX and all(w.isalpha() for w in words)


def term_of(key: str | None, singular=None, plural=None, gender=None) -> ProjectTerm:
    """The stored columns as a term; anything incomplete or unknown is the default."""
    if key == CUSTOM_TERM and singular and plural and gender in GENDERS:
        return ProjectTerm(CUSTOM_TERM, singular, plural, gender)
    return PRESETS.get(key or DEFAULT_TERM, PRESETS[DEFAULT_TERM])
