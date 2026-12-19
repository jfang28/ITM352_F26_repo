"""Industry inference and skill-library selection."""

import re
from typing import Any


def _validate_skill_map(skill_map: Any, library_name: str) -> dict:
    if not isinstance(skill_map, dict):
        raise ValueError(f"Skills for {library_name!r} must be an object")
    return skill_map


def _aliases_as_list(aliases: Any, skill: str) -> list:
    if isinstance(aliases, str):
        alias_list = [aliases]
    elif isinstance(aliases, (list, tuple, set)):
        alias_list = list(aliases)
    else:
        raise ValueError(f"Aliases for {skill!r} must be a list")
    if any(not isinstance(alias, str) or not alias.strip() for alias in alias_list):
        raise ValueError(f"Aliases for {skill!r} must be non-empty strings")
    return alias_list


def select_skill_library(job_title: str, library_data: dict) -> tuple[str, dict]:
    """Infer an industry from a job title and merge its skills with common skills."""
    if not isinstance(job_title, str):
        raise TypeError("job_title must be a string")
    if not isinstance(library_data, dict):
        raise TypeError("library_data must be a dictionary")

    industries = library_data.get("industries")
    if not isinstance(industries, dict) or "general" not in industries:
        raise ValueError("Skill library must include a general industry")
    common_skills = _validate_skill_map(
        library_data.get("common", {}), "common"
    )

    normalized_title = " ".join(job_title.casefold().split())
    selected_name = "general"
    selected_library = industries["general"]
    # Select the first matching industry library; otherwise retain general skills.
    for industry_name, industry_data in industries.items():
        if industry_name == "general":
            continue
        if not isinstance(industry_data, dict):
            raise ValueError(f"Industry library {industry_name!r} must be an object")
        title_keywords = industry_data.get("title_keywords", [])
        if not isinstance(title_keywords, list):
            raise ValueError(
                f"Title keywords for {industry_name!r} must be a list"
            )
        for keyword in title_keywords:
            if not isinstance(keyword, str) or not keyword.strip():
                raise ValueError(
                    f"Title keywords for {industry_name!r} must be non-empty strings"
                )
            pattern = rf"(?<!\w){re.escape(keyword.casefold())}(?!\w)"
            if re.search(pattern, normalized_title):
                selected_name = industry_name
                selected_library = industry_data
                break
        if selected_name == industry_name:
            break

    if not isinstance(selected_library, dict):
        raise ValueError(f"Industry library {selected_name!r} must be an object")
    label = selected_library.get("label")
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"Industry library {selected_name!r} needs a label")

    selected_skills = _validate_skill_map(
        selected_library.get("skills", {}), selected_name
    )
    merged_skills = {}
    # Keep common skills available in every industry while adding only the
    # selected industry's aliases.
    for skill_map in (common_skills, selected_skills):
        for skill, aliases in skill_map.items():
            skill_aliases = _aliases_as_list(aliases, skill)
            existing_aliases = merged_skills.get(skill, [])
            merged_skills[skill] = list(
                dict.fromkeys(existing_aliases + skill_aliases)
            )

    return label, merged_skills
