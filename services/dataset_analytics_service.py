"""Pandas and NumPy analytics engine for uploaded CSV datasets and student skill gaps."""

from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import uuid
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from pandas.errors import EmptyDataError, ParserError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from models import (
    DatasetAnalysis,
    DatasetColumnMapping,
    DatasetFile,
    Recommendation,
    SkillGapAnalysis,
    db,
)
from services.skill_normalization_service import SkillNormalizationService
from utils.file_helpers import ensure_directory


def _safe_json_loads(raw_json: str | None, default: Any) -> Any:
    """Safely deserialize JSON text without raising."""
    if not raw_json:
        return default
    try:
        return json.loads(raw_json)
    except (ValueError, TypeError):
        return default


def _read_csv_dataframe(file_path: str | Path) -> pd.DataFrame:
    """Read a CSV file safely with UTF-8/Latin-1 fallback as string columns."""
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return pd.read_csv(
                str(file_path),
                dtype=str,
                keep_default_na=False,
                encoding=encoding,
            )
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
    if last_error is not None:
        raise last_error
    return pd.read_csv(str(file_path), dtype=str, keep_default_na=False)


def _tokenize_skills(raw_cell: str) -> List[str]:
    """Split a cell containing comma, semicolon, pipe, or JSON list skills."""
    text = (raw_cell or "").strip()
    if not text or text.lower() in {"nan", "none", "null", "n/a", "na", "-"}:
        return []

    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        except (ValueError, TypeError):
            pass

    parts = re.split(r"[,;|]+", text)
    return [part.strip() for part in parts if part.strip()]


class DatasetAnalyticsService:
    """Manages CSV uploads, configurable column mapping, Pandas analytics, and data quality."""

    @staticmethod
    def load_bundled_dataset_if_needed(file_path: str | Path) -> bool:
        """Register the bundled job CSV for analytics only when no dataset is active."""
        source_path = Path(file_path).resolve()
        stored_filename = (
            f"bundled_{secure_filename(source_path.name) or 'dataset.csv'}"
        )
        active_dataset = DatasetAnalyticsService.get_active_dataset()
        if (
            active_dataset is not None
            and active_dataset.stored_filename != stored_filename
        ):
            return False

        if not source_path.is_file():
            raise FileNotFoundError(f"Bundled analytics dataset was not found: {source_path}")

        try:
            dataframe = _read_csv_dataframe(source_path)
        except (EmptyDataError, ParserError, UnicodeDecodeError, ValueError) as exc:
            raise ValueError(f"Unable to read bundled analytics dataset: {exc}") from exc
        if dataframe.empty or len(dataframe.columns) == 0:
            raise ValueError("Bundled analytics dataset has no data rows or columns.")

        dataset_file = DatasetFile.query.filter_by(
            stored_filename=stored_filename
        ).first()
        columns = [str(column).strip() for column in dataframe.columns]

        if dataset_file is None:
            dataset_file = DatasetFile(
                uploaded_by_id=None,
                original_filename=source_path.name,
                stored_filename=stored_filename,
                file_path=str(source_path),
            )
            db.session.add(dataset_file)
            db.session.flush()

        dataset_file.original_filename = source_path.name
        dataset_file.file_path = str(source_path)
        dataset_file.file_size_bytes = source_path.stat().st_size
        dataset_file.row_count = int(len(dataframe))
        dataset_file.column_count = len(columns)
        dataset_file.columns_json = json.dumps(columns)
        dataset_file.is_active = True
        dataset_file.upload_status = "mapped"

        mapping = dataset_file.column_mapping
        if mapping is None:
            mapping = DatasetColumnMapping(dataset_file_id=dataset_file.id)
            db.session.add(mapping)
        mapping.job_role_col = "job_title" if "job_title" in columns else None
        mapping.required_technical_skills_col = (
            "required_skills" if "required_skills" in columns else None
        )
        mapping.preferred_skills_col = (
            "preferred_skills" if "preferred_skills" in columns else None
        )
        mapping.soft_skills_col = None
        mapping.experience_level_col = (
            "experience_required" if "experience_required" in columns else None
        )
        mapping.job_description_col = (
            "additional_qualifications"
            if "additional_qualifications" in columns
            else None
        )

        DatasetAnalyticsService.compute_and_store_analysis(
            dataset_file,
            df=dataframe,
            mapping=mapping,
        )
        db.session.commit()
        return active_dataset is None

    @staticmethod
    def get_active_dataset() -> DatasetFile | None:
        """Return the currently active uploaded CSV DatasetFile, if any."""
        return (
            DatasetFile.query.filter_by(is_active=True)
            .order_by(DatasetFile.uploaded_at.desc())
            .first()
        )

    @staticmethod
    def validate_and_save_csv(
        file_storage: FileStorage,
        dataset_folder: str,
        admin_student_id: int,
        max_bytes: int,
    ) -> Tuple[bool, DatasetFile | None, str]:
        """Validate CSV format, size, and readability; store safely and compute initial overview."""
        filename = file_storage.filename or ""
        if not filename or "." not in filename:
            return False, None, "Please select a valid CSV dataset file."

        ext = filename.rsplit(".", 1)[1].lower()
        if ext != "csv":
            return False, None, "Unsupported file format. Only CSV files (.csv) are allowed."

        stream = file_storage.stream
        stream.seek(0, os.SEEK_END)
        file_size = stream.tell()
        stream.seek(0)

        if file_size <= 0:
            return False, None, "The uploaded CSV file is empty (0 bytes)."
        if file_size > max_bytes:
            max_mb = round(max_bytes / (1024 * 1024), 1)
            return False, None, f"Dataset file exceeds the maximum limit of {max_mb} MB."

        target_dir = ensure_directory(dataset_folder).resolve()
        safe_original = secure_filename(filename) or "dataset.csv"
        stored_filename = f"dataset_{uuid.uuid4().hex[:12]}.csv"
        destination = (target_dir / stored_filename).resolve()

        # Prevent path traversal outside dataset directory
        if target_dir not in destination.parents:
            return False, None, "Invalid file path."

        file_storage.save(str(destination))

        try:
            df = _read_csv_dataframe(destination)
        except (EmptyDataError, ParserError, UnicodeDecodeError, ValueError) as exc:
            destination.unlink(missing_ok=True)
            return False, None, f"Unable to parse CSV file: {exc}"

        if df.empty or len(df.columns) == 0:
            destination.unlink(missing_ok=True)
            return False, None, "The uploaded CSV contains no data rows or columns."

        # Deactivate previous active datasets while keeping audit history
        DatasetFile.query.filter_by(is_active=True).update({"is_active": False})

        columns_list = [str(col).strip() for col in df.columns.tolist()]
        dataset_file = DatasetFile(
            uploaded_by_id=admin_student_id,
            original_filename=safe_original,
            stored_filename=stored_filename,
            file_path=str(destination),
            file_size_bytes=file_size,
            row_count=int(len(df)),
            column_count=int(len(columns_list)),
            columns_json=json.dumps(columns_list),
            is_active=True,
            upload_status="uploaded",
        )
        db.session.add(dataset_file)
        db.session.flush()

        mapping = DatasetColumnMapping(dataset_file_id=dataset_file.id)
        db.session.add(mapping)
        db.session.flush()

        DatasetAnalyticsService.compute_and_store_analysis(dataset_file, df=df, mapping=mapping)
        db.session.commit()
        return True, dataset_file, f"Dataset '{safe_original}' uploaded ({len(df)} rows, {len(columns_list)} columns)."

    @staticmethod
    def save_column_mapping(
        dataset_file: DatasetFile,
        mapping_payload: Dict[str, str],
    ) -> Tuple[bool, str]:
        """Validate mapped columns against actual CSV headers and recompute analytics."""
        actual_columns = set(_safe_json_loads(dataset_file.columns_json, []))
        fields = (
            "job_role_col",
            "required_technical_skills_col",
            "preferred_skills_col",
            "soft_skills_col",
            "experience_level_col",
            "job_description_col",
        )

        cleaned_mapping: Dict[str, str | None] = {}
        for field in fields:
            val = (mapping_payload.get(field) or "").strip()
            if val:
                if val not in actual_columns:
                    return False, f"Selected column '{val}' does not exist in this CSV."
                cleaned_mapping[field] = val
            else:
                cleaned_mapping[field] = None

        mapping = dataset_file.column_mapping
        if mapping is None:
            mapping = DatasetColumnMapping(dataset_file_id=dataset_file.id)
            db.session.add(mapping)

        for field, val in cleaned_mapping.items():
            setattr(mapping, field, val)

        has_any_mapping = any(cleaned_mapping.values())
        dataset_file.upload_status = "mapped" if has_any_mapping else "uploaded"

        DatasetAnalyticsService.compute_and_store_analysis(dataset_file, mapping=mapping)
        db.session.commit()
        return True, "Column mappings saved and dataset analytics recomputed."

    @staticmethod
    def compute_and_store_analysis(
        dataset_file: DatasetFile,
        df: pd.DataFrame | None = None,
        mapping: DatasetColumnMapping | None = None,
    ) -> DatasetAnalysis:
        """Analyze the active CSV using Pandas & NumPy and persist aggregate metadata."""
        if df is None:
            df = _read_csv_dataframe(dataset_file.file_path)
        if mapping is None:
            mapping = dataset_file.column_mapping

        alias_map = SkillNormalizationService.load_alias_map()
        columns_list = [str(col) for col in df.columns.tolist()]

        # 1. Data Quality Analysis (always computed across all CSV columns)
        missing_by_column: Dict[str, int] = {}
        for col in columns_list:
            series = df[col].astype(str).str.strip()
            missing_count = int(
                ((series == "") | (series.str.lower().isin(["nan", "none", "null", "na"]))).sum()
            )
            missing_by_column[col] = missing_count

        total_missing_values = int(np.sum(list(missing_by_column.values()))) if missing_by_column else 0
        duplicate_rows_count = int(df.duplicated().sum())
        columns_with_missing = [
            {"column": col, "missing_count": cnt}
            for col, cnt in missing_by_column.items()
            if cnt > 0
        ]

        job_role_col = mapping.job_role_col if mapping else None
        req_tech_col = mapping.required_technical_skills_col if mapping else None
        pref_col = mapping.preferred_skills_col if mapping else None
        soft_col = mapping.soft_skills_col if mapping else None
        exp_col = mapping.experience_level_col if mapping else None

        skipped_reasons: List[str] = []
        if not job_role_col:
            skipped_reasons.append("Job role column is not mapped — job-role analytics skipped.")
        if not req_tech_col:
            skipped_reasons.append("Required technical skills column is not mapped — technical skill analytics skipped.")
        if not soft_col:
            skipped_reasons.append("Soft skills column is not mapped — soft skill analytics skipped.")
        if not exp_col:
            skipped_reasons.append("Experience level column is not mapped — experience distribution skipped.")

        # 2. Skill Analytics & Inconsistent Naming Detection
        tech_counter: Counter[str] = Counter()
        soft_counter: Counter[str] = Counter()
        tech_display: Dict[str, str] = {}
        soft_display: Dict[str, str] = {}
        role_counter: Counter[str] = Counter()
        role_tech_map: Dict[str, Counter[str]] = defaultdict(Counter)
        role_pref_map: Dict[str, set[str]] = defaultdict(set)
        role_soft_map: Dict[str, set[str]] = defaultdict(set)
        skill_to_roles: Dict[str, set[str]] = defaultdict(set)
        exp_counter: Counter[str] = Counter()

        role_variants: Dict[str, set[str]] = defaultdict(set)
        skill_variants: Dict[str, set[str]] = defaultdict(set)
        unexpected_values: List[str] = []

        def _pick_display(current: str | None, candidate: str) -> str:
            if not current:
                return candidate
            # Prefer capitalized/mixed-case canonical form over all-lowercase
            if current.islower() and not candidate.islower():
                return candidate
            return current

        for _, row in df.iterrows():
            role_display = None
            if job_role_col and job_role_col in df.columns:
                raw_role = str(row[job_role_col]).strip()
                if raw_role and raw_role.lower() not in {"nan", "none", "null", "na"}:
                    role_key = re.sub(r"\s+", " ", raw_role).lower()
                    role_variants[role_key].add(raw_role)
                    role_display = re.sub(r"\s+", " ", raw_role).strip()
                    role_counter[role_display] += 1
                    if raw_role.isdigit() and len(unexpected_values) < 10:
                        unexpected_values.append(f"Numeric value '{raw_role}' in job role column '{job_role_col}'.")

            if exp_col and exp_col in df.columns:
                raw_exp = str(row[exp_col]).strip()
                if raw_exp and raw_exp.lower() not in {"nan", "none", "null", "na"}:
                    exp_counter[raw_exp] += 1

            if req_tech_col and req_tech_col in df.columns:
                tokens = _tokenize_skills(str(row[req_tech_col]))
                row_seen_tech = set()
                for tok in tokens:
                    if tok.isdigit() and len(unexpected_values) < 10:
                        unexpected_values.append(f"Numeric skill token '{tok}' in '{req_tech_col}'.")
                    canonical, norm_key, _ = SkillNormalizationService.normalize_skill(tok, alias_map)
                    if not norm_key:
                        continue
                    skill_variants[norm_key].add(tok)
                    tech_display[norm_key] = _pick_display(tech_display.get(norm_key), canonical)
                    if norm_key not in row_seen_tech:
                        row_seen_tech.add(norm_key)
                        tech_counter[norm_key] += 1
                        if role_display:
                            role_tech_map[role_display][norm_key] += 1
                            skill_to_roles[norm_key].add(role_display)

            if pref_col and pref_col in df.columns and role_display:
                for tok in _tokenize_skills(str(row[pref_col])):
                    canonical, norm_key, _ = SkillNormalizationService.normalize_skill(tok, alias_map)
                    if norm_key:
                        skill_variants[norm_key].add(tok)
                        tech_display[norm_key] = _pick_display(tech_display.get(norm_key), canonical)
                        role_pref_map[role_display].add(norm_key)

            if soft_col and soft_col in df.columns:
                tokens = _tokenize_skills(str(row[soft_col]))
                row_seen_soft = set()
                for tok in tokens:
                    canonical, norm_key, _ = SkillNormalizationService.normalize_skill(tok, alias_map)
                    if not norm_key:
                        continue
                    skill_variants[norm_key].add(tok)
                    soft_display[norm_key] = _pick_display(soft_display.get(norm_key), canonical)
                    if norm_key not in row_seen_soft:
                        row_seen_soft.add(norm_key)
                        soft_counter[norm_key] += 1
                        if role_display:
                            role_soft_map[role_display].add(norm_key)

        inconsistent_roles = [
            sorted(list(variants))
            for variants in role_variants.values()
            if len(variants) > 1
        ]
        inconsistent_skills = [
            {"canonical": key, "variants": sorted(list(variants))}
            for key, variants in skill_variants.items()
            if len(variants) > 1
        ][:15]

        cleaning_suggestions: List[str] = []
        if total_missing_values > 0:
            cleaning_suggestions.append(
                f"Review or impute {total_missing_values} missing/empty cells across {len(columns_with_missing)} column(s)."
            )
        if duplicate_rows_count > 0:
            cleaning_suggestions.append(
                f"Remove {duplicate_rows_count} exact duplicate row(s) in a separate cleaned copy."
            )
        if inconsistent_roles:
            cleaning_suggestions.append(
                f"Standardize {len(inconsistent_roles)} inconsistent job role naming variant(s)."
            )
        if inconsistent_skills:
            cleaning_suggestions.append(
                f"Normalize {len(inconsistent_skills)} skill naming variant(s) using SkillVista aliases."
            )
        if unexpected_values:
            cleaning_suggestions.append(
                "Inspect flagged numeric/unexpected entries in role or skill columns."
            )
        if not cleaning_suggestions:
            cleaning_suggestions.append("No structural quality issues detected in the current dataset.")

        top_tech = [
            {"name": tech_display.get(k, k), "count": int(v)}
            for k, v in tech_counter.most_common(10)
        ]
        top_soft = [
            {"name": soft_display.get(k, k), "count": int(v)}
            for k, v in soft_counter.most_common(10)
        ]
        shared_skills = sorted(
            [
                {"name": tech_display.get(sk, sk), "role_count": len(roles)}
                for sk, roles in skill_to_roles.items()
                if len(roles) >= 2
            ],
            key=lambda x: (-x["role_count"], x["name"]),
        )[:20]

        role_specific_skills: Dict[str, List[str]] = {}
        for sk, roles in skill_to_roles.items():
            if len(roles) == 1:
                only_role = next(iter(roles))
                role_specific_skills.setdefault(only_role, []).append(
                    tech_display.get(sk, sk)
                )

        role_counts = [{"role": r, "count": int(c)} for r, c in role_counter.most_common()]
        role_comparison = [
            {
                "role": r,
                "required_tech_count": len(role_tech_map[r]),
                "preferred_count": len(role_pref_map[r]),
                "soft_count": len(role_soft_map[r]),
            }
            for r, _ in role_counter.most_common()
        ]
        skills_by_role = {
            r: [
                {"name": tech_display.get(sk, sk), "count": int(cnt)}
                for sk, cnt in counter.most_common(15)
            ]
            for r, counter in role_tech_map.items()
        }
        experience_dist = [
            {"level": lvl, "count": int(cnt)} for lvl, cnt in exp_counter.most_common()
        ]

        overview = {
            "total_records": int(len(df)),
            "total_columns": int(len(columns_list)),
            "unique_job_roles": len(role_counter),
            "unique_technical_skills": len(tech_counter),
            "unique_soft_skills": len(soft_counter),
            "total_missing_values": total_missing_values,
            "duplicate_rows_count": duplicate_rows_count,
            "skipped_reasons": skipped_reasons,
        }

        skill_analytics = {
            "top_technical_skills": top_tech,
            "top_soft_skills": top_soft,
            "shared_skills": shared_skills,
            "role_specific_skills": role_specific_skills,
            "skills_by_role": skills_by_role,
        }

        role_analytics = {
            "available": bool(job_role_col),
            "role_counts": role_counts,
            "role_comparison": role_comparison,
            "experience_distribution": experience_dist,
        }

        data_quality = {
            "total_missing_values": total_missing_values,
            "duplicate_rows_count": duplicate_rows_count,
            "missing_by_column": missing_by_column,
            "columns_with_missing": columns_with_missing,
            "inconsistent_roles": inconsistent_roles,
            "inconsistent_skills": inconsistent_skills,
            "unexpected_values": unexpected_values,
            "suggestions": cleaning_suggestions,
        }

        analysis = dataset_file.analysis_record
        if analysis is None:
            analysis = DatasetAnalysis(dataset_file_id=dataset_file.id)
            db.session.add(analysis)

        analysis.unique_job_roles_count = len(role_counter)
        analysis.unique_technical_skills_count = len(tech_counter)
        analysis.unique_soft_skills_count = len(soft_counter)
        analysis.total_missing_values = total_missing_values
        analysis.duplicate_rows_count = duplicate_rows_count
        analysis.overview_json = json.dumps(overview)
        analysis.skill_analytics_json = json.dumps(skill_analytics)
        analysis.role_analytics_json = json.dumps(role_analytics)
        analysis.data_quality_json = json.dumps(data_quality)
        return analysis

    @staticmethod
    def get_dataset_preview(
        dataset_file: DatasetFile, page: int = 1, per_page: int = 10
    ) -> Dict[str, Any]:
        """Return paginated rows directly from the uploaded CSV without altering it."""
        df = _read_csv_dataframe(dataset_file.file_path)
        total_rows = int(len(df))
        per_page = max(1, min(25, int(per_page)))
        total_pages = max(1, (total_rows + per_page - 1) // per_page)
        page = max(1, min(total_pages, int(page)))

        start = (page - 1) * per_page
        end = start + per_page
        slice_df = df.iloc[start:end]

        return {
            "columns": [str(c) for c in df.columns.tolist()],
            "rows": slice_df.to_dict(orient="records"),
            "page": page,
            "per_page": per_page,
            "total_rows": total_rows,
            "total_pages": total_pages,
        }

    @staticmethod
    def create_cleaned_copy(dataset_file: DatasetFile) -> Dict[str, Any]:
        """
        Create a separate cleaned CSV copy without modifying the original uploaded file.
        """
        df = _read_csv_dataframe(dataset_file.file_path)
        original_rows = int(len(df))

        cleaned_df = df.copy()
        for col in cleaned_df.columns:
            cleaned_df[col] = cleaned_df[col].astype(str).str.strip()

        cleaned_df = cleaned_df.drop_duplicates().reset_index(drop=True)
        cleaned_rows = int(len(cleaned_df))

        mapping = dataset_file.column_mapping
        if mapping and mapping.job_role_col and mapping.job_role_col in cleaned_df.columns:
            role_col = mapping.job_role_col
            cleaned_df[role_col] = cleaned_df[role_col].apply(
                lambda v: re.sub(r"\s+", " ", v).strip() if v else v
            )

        orig_path = Path(dataset_file.file_path)
        cleaned_name = f"cleaned_{orig_path.name}"
        cleaned_path = orig_path.parent / cleaned_name
        cleaned_df.to_csv(str(cleaned_path), index=False, encoding="utf-8")

        dataset_file.cleaned_file_path = str(cleaned_path)
        db.session.commit()

        return {
            "cleaned_filename": cleaned_name,
            "original_rows": original_rows,
            "cleaned_rows": cleaned_rows,
            "duplicates_removed": original_rows - cleaned_rows,
        }

    @staticmethod
    def get_student_skill_gap_analytics() -> Dict[str, Any]:
        """
        Compute anonymized aggregate analytics from real SkillGapAnalysis & Recommendation records.

        Never exposes individual student names, emails, or resume text.
        """
        analyses = SkillGapAnalysis.query.filter_by(status="completed").all()
        if not analyses:
            return {
                "has_data": False,
                "total_analyses": 0,
                "average_readiness_score": None,
                "top_missing_skills": [],
                "top_matched_skills": [],
                "top_partial_skills": [],
                "overall_breakdown": {"matched": 0, "partially_matched": 0, "missing": 0},
                "roles_selected": [],
                "top_recommendations": [],
            }

        missing_counter: Counter[str] = Counter()
        matched_counter: Counter[str] = Counter()
        partial_counter: Counter[str] = Counter()
        role_scores: Dict[str, List[float]] = defaultdict(list)
        role_gaps: Dict[str, List[float]] = defaultdict(list)

        total_matched = 0
        total_partial = 0
        total_missing = 0
        readiness_values: List[float] = []

        for item in analyses:
            total_matched += int(item.matched_count or 0)
            total_partial += int(item.partial_count or 0)
            total_missing += int(item.missing_count or 0)

            if item.readiness_score is not None:
                readiness_values.append(float(item.readiness_score))
                role_scores[item.job_role_title].append(float(item.readiness_score))
            if item.skill_gap_percentage is not None:
                role_gaps[item.job_role_title].append(float(item.skill_gap_percentage))

            for entry in _safe_json_loads(item.missing_skills_json, []):
                name = entry.get("required_skill") if isinstance(entry, dict) else str(entry)
                if name:
                    missing_counter[name] += 1

            for entry in _safe_json_loads(item.matched_skills_json, []):
                name = entry.get("required_skill") if isinstance(entry, dict) else str(entry)
                if name:
                    matched_counter[name] += 1

            for entry in _safe_json_loads(item.partially_matched_skills_json, []):
                name = entry.get("required_skill") if isinstance(entry, dict) else str(entry)
                if name:
                    partial_counter[name] += 1

        avg_readiness = (
            round(float(np.mean(readiness_values)), 1) if readiness_values else None
        )

        roles_selected = []
        for role_title in sorted(role_scores.keys(), key=lambda r: -len(role_scores[r])):
            scores = role_scores[role_title]
            gaps = role_gaps.get(role_title, [])
            roles_selected.append(
                {
                    "role": role_title,
                    "analyses_count": len(scores),
                    "avg_readiness": round(float(np.mean(scores)), 1) if scores else None,
                    "avg_gap": round(float(np.mean(gaps)), 1) if gaps else None,
                }
            )

        rec_counter: Counter[str] = Counter()
        for rec in Recommendation.query.all():
            if rec.recommended_role_title:
                rec_counter[rec.recommended_role_title] += 1

        return {
            "has_data": True,
            "total_analyses": len(analyses),
            "average_readiness_score": avg_readiness,
            "top_missing_skills": [
                {"name": k, "count": int(v)} for k, v in missing_counter.most_common(10)
            ],
            "top_matched_skills": [
                {"name": k, "count": int(v)} for k, v in matched_counter.most_common(10)
            ],
            "top_partial_skills": [
                {"name": k, "count": int(v)} for k, v in partial_counter.most_common(10)
            ],
            "overall_breakdown": {
                "matched": total_matched,
                "partially_matched": total_partial,
                "missing": total_missing,
            },
            "roles_selected": roles_selected,
            "top_recommendations": [
                {"role": k, "count": int(v)} for k, v in rec_counter.most_common(5)
            ],
        }
