"""Seed data and helpers for Dino Done."""

from __future__ import annotations

import re

ACTORS = [
    "Shmool",
    "Rahul",
]

CHORES = [
    "Walking the dog",
    "Filling up the dishwasher",
    "Clearing the dishwasher",
    "Doing laundry",
    "Folding laundry",
    "Cooking and prepping",
    "Shopping",
]


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def actor_icon_path(name: str) -> str:
    return f"/assets/actors/{slugify(name)}.png"


def chore_variant_paths(name: str, variants: int = 3) -> list[str]:
    slug = slugify(name)
    return [f"/assets/chores/{slug}_{idx + 1}.png" for idx in range(variants)]
