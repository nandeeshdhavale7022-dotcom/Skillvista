"""Job role and configurable sample requirement management service."""

from collections import defaultdict
import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from models import JobRole, SkillRequirement, db
from services.skill_normalization_service import SkillNormalizationService

JOB_DATASET_SOURCE = "Engineering Fresher Job Qualifications CSV"


class JobRoleService:
    """Manages JobRole records and configurable sample role skill requirements."""

    @staticmethod
    def import_job_qualifications_csv(csv_path: str | Path) -> int:
        """Create or refresh role requirements from the bundled fresher qualifications CSV."""
        source_path = Path(csv_path)
        if not source_path.is_file():
            raise FileNotFoundError(f"Job qualifications dataset was not found: {source_path}")

        try:
            dataframe = pd.read_csv(
                source_path,
                dtype=str,
                keep_default_na=False,
                encoding="utf-8-sig",
            )
        except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            raise ValueError(f"Unable to read job qualifications CSV: {exc}") from exc

        required_columns = {
            "job_title",
            "domain",
            "experience_required",
            "minimum_qualification",
            "graduation_year_eligible",
            "required_skills",
            "preferred_skills",
        }
        missing_columns = required_columns.difference(dataframe.columns)
        if missing_columns:
            raise ValueError(
                "Job qualifications CSV is missing required columns: "
                + ", ".join(sorted(missing_columns))
            )
        if dataframe.empty:
            raise ValueError("Job qualifications CSV contains no job records.")

        grouped_roles: dict[str, dict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        for row in dataframe.to_dict(orient="records"):
            title = str(row.get("job_title", "")).strip()
            if not title:
                continue

            role_data = grouped_roles[title]
            for column in (
                "domain",
                "experience_required",
                "minimum_qualification",
                "graduation_year_eligible",
            ):
                value = str(row.get(column, "")).strip()
                if value:
                    role_data[column].add(value)
            for column in ("required_skills", "preferred_skills"):
                role_data[column].update(
                    skill.strip()
                    for skill in str(row.get(column, "")).split("|")
                    if skill.strip()
                )

        if not grouped_roles:
            raise ValueError("Job qualifications CSV contains no usable job titles.")

        alias_map = SkillNormalizationService.load_alias_map()
        imported_roles = 0

        for title, role_data in grouped_roles.items():
            role = JobRole.query.filter_by(title=title).first()
            if role is not None and not role.is_sample and role.source != JOB_DATASET_SOURCE:
                continue

            required_skills = JobRoleService._normalize_dataset_skills(
                role_data["required_skills"], alias_map
            )
            required_keys = {key for _, key in required_skills}
            preferred_skills = [
                (name, key)
                for name, key in JobRoleService._normalize_dataset_skills(
                    role_data["preferred_skills"], alias_map
                )
                if key not in required_keys
            ]

            qualifications = sorted(role_data["minimum_qualification"])
            graduation_years = sorted(role_data["graduation_year_eligible"])
            domains = sorted(role_data["domain"])
            experiences = sorted(role_data["experience_required"])
            description_parts = ["Dataset-derived fresher role"]
            if qualifications:
                description_parts.append(
                    "Minimum qualification: " + ", ".join(qualifications)
                )
            if graduation_years:
                description_parts.append(
                    "Eligible graduation years: " + ", ".join(graduation_years)
                )
            description_parts.append(
                "The source contains synthetic sample data, not live vacancies."
            )

            if role is None:
                role = JobRole(title=title)
                db.session.add(role)
                db.session.flush()
            else:
                SkillRequirement.query.filter_by(job_role_id=role.id).delete(
                    synchronize_session=False
                )

            role.category = ", ".join(domains) or "General"
            role.description = " ".join(description_parts)
            role.experience_level = ", ".join(experiences) or "Entry-Level / Fresher"
            role.required_skills_json = json.dumps([name for name, _ in required_skills])
            role.preferred_skills_json = json.dumps([name for name, _ in preferred_skills])
            role.soft_skills_json = json.dumps([])
            role.source = JOB_DATASET_SOURCE
            role.is_sample = False

            for skill_name, normalized_name in required_skills:
                db.session.add(
                    SkillRequirement(
                        job_role_id=role.id,
                        skill_name=skill_name,
                        normalized_name=normalized_name,
                        skill_category="technical",
                        requirement_level="required",
                        weight=1.0,
                    )
                )
            for skill_name, normalized_name in preferred_skills:
                db.session.add(
                    SkillRequirement(
                        job_role_id=role.id,
                        skill_name=skill_name,
                        normalized_name=normalized_name,
                        skill_category="technical",
                        requirement_level="preferred",
                        weight=0.5,
                    )
                )
            imported_roles += 1

        if imported_roles:
            db.session.commit()
        return imported_roles

    @staticmethod
    def _normalize_dataset_skills(
        skills: set[str], alias_map: Dict[str, str]
    ) -> List[tuple[str, str]]:
        """Normalize and deduplicate dataset skills while preserving their display names."""
        normalized: List[tuple[str, str]] = []
        seen: set[str] = set()
        for skill in sorted(skills, key=str.casefold):
            canonical, normalized_name, _ = SkillNormalizationService.normalize_skill(
                skill, alias_map
            )
            if normalized_name and normalized_name not in seen:
                normalized.append((canonical, normalized_name))
                seen.add(normalized_name)
        return normalized

    @staticmethod
    def seed_sample_roles_if_needed(dataset_folder: str | Path | None = None) -> int:
        """
        Seed initial sample job roles from dataset/sample_job_roles.json if missing.

        Existing roles are never overwritten so custom/dataset updates stay intact.
        Returns the count of newly inserted roles.
        """
        base_dataset = (
            Path(dataset_folder)
            if dataset_folder
            else Path(__file__).resolve().parent.parent / "dataset"
        )
        sample_file = base_dataset / "sample_job_roles.json"
        if not sample_file.is_file():
            return 0

        try:
            payload = json.loads(sample_file.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return 0

        roles_data = payload.get("roles", [])
        if not isinstance(roles_data, list):
            return 0

        alias_map = SkillNormalizationService.load_alias_map()
        inserted = 0

        for role_entry in roles_data:
            title = str(role_entry.get("title", "")).strip()
            if not title:
                continue

            existing_role = JobRole.query.filter_by(title=title).first()
            if existing_role is not None:
                continue

            req_tech = role_entry.get("required_technical_skills", [])
            pref_tech = role_entry.get("preferred_technical_skills", [])
            req_soft = role_entry.get("required_soft_skills", [])

            role = JobRole(
                title=title,
                category=str(role_entry.get("category", "General")).strip(),
                description=str(role_entry.get("description", "")).strip(),
                experience_level=str(
                    role_entry.get("experience_level", "Entry-Level / Fresher")
                ).strip(),
                required_skills_json=json.dumps(req_tech),
                preferred_skills_json=json.dumps(pref_tech),
                soft_skills_json=json.dumps(req_soft),
                source="Configurable Sample Role Data",
                is_sample=True,
            )
            db.session.add(role)
            db.session.flush()

            for skill in req_tech:
                canonical, norm_key, _ = SkillNormalizationService.normalize_skill(skill, alias_map)
                if norm_key:
                    db.session.add(
                        SkillRequirement(
                            job_role_id=role.id,
                            skill_name=canonical,
                            normalized_name=norm_key,
                            skill_category="technical",
                            requirement_level="required",
                            weight=1.0,
                        )
                    )

            for skill in pref_tech:
                canonical, norm_key, _ = SkillNormalizationService.normalize_skill(skill, alias_map)
                if norm_key:
                    db.session.add(
                        SkillRequirement(
                            job_role_id=role.id,
                            skill_name=canonical,
                            normalized_name=norm_key,
                            skill_category="technical",
                            requirement_level="preferred",
                            weight=0.5,
                        )
                    )

            for skill in req_soft:
                canonical, norm_key, _ = SkillNormalizationService.normalize_skill(skill, alias_map)
                if norm_key:
                    db.session.add(
                        SkillRequirement(
                            job_role_id=role.id,
                            skill_name=canonical,
                            normalized_name=norm_key,
                            skill_category="soft",
                            requirement_level="required",
                            weight=1.0,
                        )
                    )

            inserted += 1

        if inserted > 0:
            db.session.commit()
        return inserted

    @staticmethod
    def get_role_requirements(job_role: JobRole) -> List[Dict[str, Any]]:
        """Retrieve normalized SkillRequirement rows (or JSON fallback) for a JobRole."""
        rows = SkillRequirement.query.filter_by(job_role_id=job_role.id).all()
        if rows:
            return [
                {
                    "skill_name": row.skill_name,
                    "normalized_name": row.normalized_name,
                    "skill_category": row.skill_category,
                    "requirement_level": row.requirement_level,
                    "weight": row.weight,
                }
                for row in rows
            ]

        # Fallback if a role was inserted with JSON fields only
        alias_map = SkillNormalizationService.load_alias_map()
        fallback: List[Dict[str, Any]] = []
        for raw_json, cat, lvl, w in (
            (job_role.required_skills_json, "technical", "required", 1.0),
            (job_role.preferred_skills_json, "technical", "preferred", 0.5),
            (job_role.soft_skills_json, "soft", "required", 1.0),
        ):
            if not raw_json:
                continue
            try:
                parsed = json.loads(raw_json)
            except (ValueError, TypeError):
                parsed = []
            if isinstance(parsed, list):
                for skill in parsed:
                    canonical, norm_key, _ = SkillNormalizationService.normalize_skill(
                        str(skill), alias_map
                    )
                    if norm_key:
                        fallback.append(
                            {
                                "skill_name": canonical,
                                "normalized_name": norm_key,
                                "skill_category": cat,
                                "requirement_level": lvl,
                                "weight": w,
                            }
                        )
        return fallback

    @staticmethod
    def get_all_roles_summary() -> List[Dict[str, Any]]:
        """Return all JobRole records enriched with grouped requirement previews."""
        roles = JobRole.query.order_by(JobRole.id.asc()).all()
        summaries: List[Dict[str, Any]] = []

        for role in roles:
            reqs = JobRoleService.get_role_requirements(role)
            req_tech = [
                r["skill_name"]
                for r in reqs
                if r["skill_category"] == "technical" and r["requirement_level"] == "required"
            ]
            pref_tech = [
                r["skill_name"]
                for r in reqs
                if r["skill_category"] == "technical" and r["requirement_level"] == "preferred"
            ]
            req_soft = [
                r["skill_name"]
                for r in reqs
                if r["skill_category"] == "soft" and r["requirement_level"] == "required"
            ]
            summaries.append(
                {
                    "role": role,
                    "required_technical": req_tech,
                    "preferred_technical": pref_tech,
                    "required_soft": req_soft,
                    "total_required": len(req_tech) + len(req_soft),
                }
            )
        return summaries
