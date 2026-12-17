"""Skill normalization and editable alias mapping service."""

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

DEFAULT_ALIAS_MAP: Dict[str, str] = {
    "py": "Python",
    "python3": "Python",
    "js": "JavaScript",
    "ecmascript": "JavaScript",
    "ts": "TypeScript",
    "html": "HTML5",
    "css": "CSS3",
    "ml": "Machine Learning",
    "dl": "Deep Learning",
    "nlp": "Natural Language Processing",
    "sklearn": "Scikit-learn",
    "scikit learn": "Scikit-learn",
    "dsa": "Data Structures",
    "algo": "Algorithms",
    "oop": "Object-Oriented Programming",
    "oops": "Object-Oriented Programming",
    "rest api": "REST API",
    "rest apis": "REST API",
    "restful api": "REST API",
    "postgres": "PostgreSQL",
    "sqlite3": "SQLite",
    "node": "Node.js",
    "nodejs": "Node.js",
    "react.js": "React",
    "reactjs": "React",
    "ms excel": "Excel",
    "automation testing": "Automated Testing",
    "qa testing": "Manual Testing",
    "software testing": "Manual Testing",
    "data analytics": "Data Analysis",
    "statistical analysis": "Statistics",
}


def _clean_key(raw_skill: str) -> str:
    """Normalize whitespace and lowercase a skill string for dictionary lookup."""
    return re.sub(r"\s+", " ", (raw_skill or "").strip()).lower()


class SkillNormalizationService:
    """Normalizes skill strings, applies editable aliases, and removes duplicates."""

    @staticmethod
    def load_alias_map(alias_file_path: str | Path | None = None) -> Dict[str, str]:
        """Load editable skill alias mappings from dataset/skill_aliases.json."""
        aliases = dict(DEFAULT_ALIAS_MAP)
        candidate = (
            Path(alias_file_path)
            if alias_file_path
            else Path(__file__).resolve().parent.parent / "dataset" / "skill_aliases.json"
        )
        if candidate.is_file():
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8"))
                file_aliases = payload.get("aliases", {})
                if isinstance(file_aliases, dict):
                    for key, canonical in file_aliases.items():
                        cleaned_key = _clean_key(str(key))
                        cleaned_val = str(canonical).strip()
                        if cleaned_key and cleaned_val:
                            aliases[cleaned_key] = cleaned_val
            except (OSError, ValueError, TypeError):
                pass
        return aliases

    @staticmethod
    def normalize_skill(
        raw_skill: str, alias_map: Dict[str, str] | None = None
    ) -> Tuple[str, str, bool]:
        """
        Normalize a single skill string.

        Returns (canonical_display_name, lowercase_normalized_key, used_alias).
        """
        cleaned_display = re.sub(r"\s+", " ", (raw_skill or "").strip())
        key = cleaned_display.lower()
        if not key:
            return "", "", False

        active_aliases = alias_map if alias_map is not None else SkillNormalizationService.load_alias_map()
        if key in active_aliases:
            canonical = active_aliases[key]
            return canonical, canonical.lower(), True

        return cleaned_display, key, False

    @staticmethod
    def normalize_skill_list(
        raw_skills: Iterable[str | Dict[str, str]],
        alias_map: Dict[str, str] | None = None,
    ) -> List[Dict[str, str]]:
        """Normalize and deduplicate a collection of skills preserving order."""
        active_aliases = alias_map if alias_map is not None else SkillNormalizationService.load_alias_map()
        seen_keys = set()
        normalized_items: List[Dict[str, str]] = []

        for entry in raw_skills:
            if isinstance(entry, dict):
                raw_name = str(entry.get("name", "")).strip()
                category = str(entry.get("category", "technical")).strip().lower() or "technical"
            else:
                raw_name = str(entry).strip()
                category = "technical"

            canonical, norm_key, used_alias = SkillNormalizationService.normalize_skill(
                raw_name, active_aliases
            )
            if not norm_key or norm_key in seen_keys:
                continue

            seen_keys.add(norm_key)
            normalized_items.append(
                {
                    "name": canonical,
                    "raw_name": raw_name,
                    "normalized_key": norm_key,
                    "category": category,
                    "used_alias": "true" if used_alias else "false",
                }
            )

        return normalized_items
