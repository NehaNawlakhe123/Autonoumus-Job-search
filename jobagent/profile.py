"""Load and validate the structured candidate profile."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml


def load_profile(path: str = "profile.yaml") -> Dict[str, Any]:
    """Load profile YAML; return an empty profile if the file is not present."""
    profile_path = Path(path)
    if not profile_path.exists():
        return {}
    with profile_path.open("r", encoding="utf-8") as file:
        profile = yaml.safe_load(file) or {}
    if not isinstance(profile, dict):
        raise ValueError("profile.yaml must contain a YAML mapping")
    return profile


def validate_profile(profile: Dict[str, Any]) -> list[str]:
    """Return human-readable validation errors for profile sections."""
    errors = []
    if not isinstance(profile.get("experience", {}), dict):
        errors.append("experience must be a mapping")
    if not isinstance(profile.get("search", {}), dict):
        errors.append("search must be a mapping")
    for section in ("required_skills", "preferred_skills", "excluded_skills", "excluded_titles"):
        value = profile.get(section, [])
        if not isinstance(value, list):
            errors.append(f"{section} must be a list")
        elif any(not isinstance(item, str) or not item.strip() for item in value):
            errors.append(f"{section} must contain only non-empty strings")
    return errors
