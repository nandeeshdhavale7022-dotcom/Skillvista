import json
from typing import Any, Dict, List

from models import (
    AnalysisResult,
    JobRole,
    LearningRoadmap,
    Recommendation,
    Resume,
    SkillGapAnalysis,
    Student,
    db,
)

SUPPORTED_JOB_ROLES = [
    {
        "title": "Software Developer",
        "category": "Engineering",
        "summary": "Data structures, algorithms, OOP design, Git, and backend systems.",
    },
    {
        "title": "Data Analyst",
        "category": "Analytics",
        "summary": "SQL querying, Excel/Pandas modeling, statistics, and BI dashboards.",
    },
    {
        "title": "Web Developer",
        "category": "Frontend & Full-Stack",
        "summary": "HTML5, CSS3, JavaScript, responsive UI, REST APIs, and databases.",
    },
    {
        "title": "QA Tester",
        "category": "Quality Engineering",
        "summary": "Test planning, automated UI/API testing, bug triage, and CI checks.",
    },
    {
        "title": "Python Developer",
        "category": "Backend & Scripting",
        "summary": "Python architecture, Flask APIs, SQLAlchemy ORM, and pytest suites.",
    },
    {
        "title": "Machine Learning Engineer",
        "category": "AI & Data Science",
        "summary": "Scikit-learn modeling, feature pipelines, NumPy/Pandas, and evaluation.",
    },
]


def _safe_json_loads(raw_json: str | None, default: Any) -> Any:
    """Safely parse a JSON column without raising on empty or malformed data."""
    if not raw_json:
        return default
    try:
        return json.loads(raw_json)
    except (ValueError, TypeError):
        return default


def _normalize_skill_items(parsed: Any) -> List[Dict[str, str]]:
    """Normalize skill JSON payloads into a consistent list of {name, category} dicts."""
    items: List[Dict[str, str]] = []
    if isinstance(parsed, dict):
        for cat_key, skill_list in parsed.items():
            if isinstance(skill_list, list):
                for entry in skill_list:
                    name = entry.get("name", "") if isinstance(entry, dict) else str(entry)
                    if name.strip():
                        items.append({"name": name.strip(), "category": str(cat_key).lower()})
        return items

    if isinstance(parsed, list):
        for entry in parsed:
            if isinstance(entry, dict):
                name = str(
                    entry.get("name") or entry.get("required_skill") or ""
                ).strip()
                category = str(
                    entry.get("category") or entry.get("skill_category") or "technical"
                ).strip().lower()
                if name:
                    items.append({"name": name, "category": category})
            else:
                name = str(entry).strip()
                if name:
                    items.append({"name": name, "category": "technical"})
    return items


class DashboardService:
    """Queries student-scoped SQLite data for the SkillVista Student Dashboard."""

    @staticmethod
    def get_supported_job_roles() -> List[Dict[str, str]]:
        """Return built-in target roles plus roles imported into the job catalog."""
        roles_by_title = {
            role["title"]: dict(role) for role in SUPPORTED_JOB_ROLES
        }
        for role in JobRole.query.order_by(JobRole.title.asc()).all():
            roles_by_title.setdefault(
                role.title,
                {
                    "title": role.title,
                    "category": role.category or "Job Role",
                    "summary": role.description
                    or "Dataset-backed target role for skill gap evaluation.",
                },
            )
        return sorted(
            roles_by_title.values(), key=lambda role: role["title"].casefold()
        )

    @staticmethod
    def set_target_role(student: Student, role_title: str) -> bool:
        """Persist a supported target job role selection for the authenticated student."""
        allowed_titles = {
            role["title"] for role in DashboardService.get_supported_job_roles()
        }
        cleaned = (role_title or "").strip()
        if cleaned not in allowed_titles:
            return False
        student.target_role = cleaned
        db.session.commit()
        return True

    @staticmethod
    def get_student_dashboard_data(student: Student) -> Dict[str, Any]:
        """Assemble real student metrics, skills, recommendations, and recent activity."""
        resumes = (
            Resume.query.filter_by(student_id=student.id)
            .order_by(Resume.uploaded_at.desc())
            .all()
        )
        resume_ids = [resume.id for resume in resumes]
        if resume_ids:
            skill_gap_analyses = (
                SkillGapAnalysis.query.filter(
                    SkillGapAnalysis.student_id == student.id,
                    SkillGapAnalysis.resume_id.in_(resume_ids),
                )
                .order_by(SkillGapAnalysis.created_at.desc())
                .all()
            )
            analyses = (
                AnalysisResult.query.filter(
                    AnalysisResult.student_id == student.id,
                    AnalysisResult.resume_id.in_(resume_ids),
                )
                .order_by(AnalysisResult.created_at.desc())
                .all()
            )
            recommendations = (
                Recommendation.query.filter_by(student_id=student.id)
                .order_by(
                    Recommendation.priority_rank.asc(),
                    Recommendation.created_at.desc(),
                )
                .all()
            )
            roadmap_items = (
                LearningRoadmap.query.filter_by(student_id=student.id)
                .order_by(
                    LearningRoadmap.phase_order.asc(),
                    LearningRoadmap.updated_at.desc(),
                )
                .all()
            )
        else:
            skill_gap_analyses = []
            analyses = []
            recommendations = []
            roadmap_items = []

        latest_resume = resumes[0] if resumes else None
        latest_skill_gap = skill_gap_analyses[0] if skill_gap_analyses else None
        latest_analysis = analyses[0] if analyses else None

        latest_readiness_analysis = next(
            (a for a in analyses if a.readiness_score is not None), None
        )
        latest_quality_score = (
            round(latest_resume.quality_score, 1)
            if latest_resume and latest_resume.quality_score is not None
            else None
        )

        matched_skills: List[Dict[str, str]] = []
        partial_skills: List[Dict[str, str]] = []
        missing_skills: List[Dict[str, str]] = []
        readiness_score = None
        latest_analyzed_role = None

        if latest_skill_gap is not None:
            latest_analyzed_role = latest_skill_gap.job_role_title
            if latest_skill_gap.readiness_score is not None:
                readiness_score = round(latest_skill_gap.readiness_score, 1)
            matched_skills = _normalize_skill_items(
                _safe_json_loads(latest_skill_gap.matched_skills_json, [])
            )
            partial_skills = _normalize_skill_items(
                _safe_json_loads(latest_skill_gap.partially_matched_skills_json, [])
            )
            missing_skills = _normalize_skill_items(
                _safe_json_loads(latest_skill_gap.missing_skills_json, [])
            )
        elif latest_readiness_analysis is not None:
            readiness_score = round(latest_readiness_analysis.readiness_score, 1)
            if latest_readiness_analysis.job_role is not None:
                latest_analyzed_role = latest_readiness_analysis.job_role.title
            matched_skills = _normalize_skill_items(
                _safe_json_loads(latest_readiness_analysis.matched_skills_json, [])
            )
            missing_skills = _normalize_skill_items(
                _safe_json_loads(latest_readiness_analysis.missing_skills_json, [])
            )

        parsed_resume_skills: List[Dict[str, str]] = []
        if latest_resume is not None:
            parsed_resume_skills = _normalize_skill_items(
                _safe_json_loads(latest_resume.parsed_skills_json, [])
            )

        all_known_skills = parsed_resume_skills or matched_skills
        technical_skills = [
            s for s in all_known_skills if s.get("category", "technical") != "soft"
        ]
        soft_skills = [
            s for s in all_known_skills if s.get("category", "") == "soft"
        ]

        total_evaluated = len(matched_skills) + len(partial_skills) + len(missing_skills)
        total_classified = len(technical_skills) + len(soft_skills)

        skills_overview = {
            "has_data": bool(all_known_skills or missing_skills or partial_skills),
            "technical_count": len(technical_skills),
            "soft_count": len(soft_skills),
            "matched_count": len(matched_skills),
            "partial_count": len(partial_skills),
            "missing_count": len(missing_skills),
            "technical_pct": round((len(technical_skills) / total_classified) * 100, 1)
            if total_classified
            else 0,
            "soft_pct": round((len(soft_skills) / total_classified) * 100, 1)
            if total_classified
            else 0,
            "matched_pct": round((len(matched_skills) / total_evaluated) * 100, 1)
            if total_evaluated
            else 0,
            "partial_pct": round((len(partial_skills) / total_evaluated) * 100, 1)
            if total_evaluated
            else 0,
            "missing_pct": round((len(missing_skills) / total_evaluated) * 100, 1)
            if total_evaluated
            else 0,
            "technical_skills": technical_skills,
            "soft_skills": soft_skills,
            "matched_skills": matched_skills,
            "partial_skills": partial_skills,
            "missing_skills": missing_skills,
        }

        recent_activities = DashboardService._build_recent_activities(
            resumes=resumes,
            skill_gap_analyses=skill_gap_analyses,
            analyses=analyses,
            recommendations=recommendations,
            roadmap_items=roadmap_items,
        )

        recommended_courses_count = len(roadmap_items) + len(recommendations)

        return {
            "resume_count": len(resumes),
            "analysis_count": len(skill_gap_analyses) or len(analyses),
            "recommendation_count": len(recommendations),
            "roadmap_count": len(roadmap_items),
            "recommended_courses_count": recommended_courses_count,
            "latest_resume": latest_resume,
            "latest_skill_gap": latest_skill_gap,
            "latest_analysis": latest_analysis,
            "latest_analyzed_role": latest_analyzed_role,
            "latest_quality_score": latest_quality_score,
            "readiness_score": readiness_score,
            "matched_skills": matched_skills,
            "partial_skills": partial_skills,
            "missing_skills": missing_skills,
            "skills_overview": skills_overview,
            "recommendations": recommendations[:6],
            "roadmap_items": roadmap_items[:6],
            "recent_activities": recent_activities[:8],
            "supported_roles": DashboardService.get_supported_job_roles(),
        }

    @staticmethod
    def _build_recent_activities(
        resumes: List[Resume],
        skill_gap_analyses: List[SkillGapAnalysis],
        analyses: List[AnalysisResult],
        recommendations: List[Recommendation],
        roadmap_items: List[LearningRoadmap],
    ) -> List[Dict[str, Any]]:
        """Construct a chronological activity stream strictly from real DB records."""
        events: List[Dict[str, Any]] = []

        for resume in resumes:
            events.append(
                {
                    "type": "resume_uploaded",
                    "badge": "Upload",
                    "title": "Resume uploaded",
                    "detail": f"{resume.original_filename} ({resume.file_type.upper()})",
                    "timestamp": resume.uploaded_at,
                }
            )
            if resume.parse_status == "parsed":
                events.append(
                    {
                        "type": "resume_analyzed",
                        "badge": "Parsed",
                        "title": "Resume analyzed",
                        "detail": f"Extracted structured content from {resume.original_filename}",
                        "timestamp": resume.uploaded_at,
                    }
                )

        if skill_gap_analyses:
            for gap in skill_gap_analyses:
                events.append(
                    {
                        "type": "skill_gap_completed",
                        "badge": "Skill Gap",
                        "title": "Skill gap analysis completed",
                        "detail": f"Evaluated readiness for {gap.job_role_title}",
                        "timestamp": gap.created_at,
                    }
                )
        else:
            for analysis in analyses:
                if analysis.status == "completed" or analysis.readiness_score is not None:
                    role_label = (
                        analysis.job_role.title
                        if analysis.job_role is not None
                        else "Target Role"
                    )
                    events.append(
                        {
                            "type": "skill_gap_completed",
                            "badge": "Analysis",
                            "title": "Skill gap analysis completed",
                            "detail": f"Evaluated readiness for {role_label}",
                            "timestamp": analysis.created_at,
                        }
                    )

        for rec in recommendations:
            events.append(
                {
                    "type": "recommendations_generated",
                    "badge": "Career",
                    "title": "Career recommendation generated",
                    "detail": rec.recommended_role_title,
                    "timestamp": rec.created_at,
                }
            )

        for item in roadmap_items:
            events.append(
                {
                    "type": "roadmap_updated",
                    "badge": "Roadmap",
                    "title": "Learning roadmap updated",
                    "detail": f"{item.skill_name}: {item.milestone_title}",
                    "timestamp": item.updated_at or item.created_at,
                }
            )

        events.sort(key=lambda item: item["timestamp"], reverse=True)
        return events

    @staticmethod
    def get_chart_payload(student: Student) -> Dict[str, Any]:
        """Build student-scoped Chart.js JSON data with zero invented statistics."""
        data = DashboardService.get_student_dashboard_data(student)
        overview = data["skills_overview"]
        readiness_score = data["readiness_score"]

        role_labels: List[str] = []
        role_scores: List[float] = []

        resume_ids = [
            resume.id
            for resume in Resume.query.filter_by(student_id=student.id).all()
        ]
        recommendations = (
            Recommendation.query.filter_by(student_id=student.id)
            .order_by(Recommendation.priority_rank.asc(), Recommendation.match_score.desc())
            .all()
            if resume_ids
            else []
        )
        for rec in recommendations:
            if rec.match_score is not None:
                role_labels.append(rec.recommended_role_title)
                role_scores.append(round(float(rec.match_score), 1))

        if not role_labels:
            gap_rows = (
                SkillGapAnalysis.query.filter(
                    SkillGapAnalysis.student_id == student.id,
                    SkillGapAnalysis.resume_id.in_(resume_ids),
                )
                .order_by(SkillGapAnalysis.created_at.desc())
                .all()
                if resume_ids
                else []
            )
            for gap in gap_rows:
                if gap.readiness_score is not None and gap.job_role_title not in role_labels:
                    role_labels.append(gap.job_role_title)
                    role_scores.append(round(float(gap.readiness_score), 1))

        if not role_labels:
            analyses = (
                AnalysisResult.query.filter(
                    AnalysisResult.student_id == student.id,
                    AnalysisResult.resume_id.in_(resume_ids),
                )
                .order_by(AnalysisResult.created_at.desc())
                .all()
                if resume_ids
                else []
            )
            for item in analyses:
                if item.readiness_score is not None and item.job_role is not None:
                    if item.job_role.title not in role_labels:
                        role_labels.append(item.job_role.title)
                        role_scores.append(round(float(item.readiness_score), 1))

        has_skill_distribution = (
            overview["technical_count"] > 0 or overview["soft_count"] > 0
        )
        has_matched_missing = (
            overview["matched_count"] > 0
            or overview["partial_count"] > 0
            or overview["missing_count"] > 0
        )

        if overview["partial_count"] > 0:
            mm_labels = ["Matched Skills", "Partially Matched", "Missing Skills"]
            mm_counts = [
                overview["matched_count"],
                overview["partial_count"],
                overview["missing_count"],
            ]
        else:
            mm_labels = ["Matched Skills", "Missing Skills"]
            mm_counts = [overview["matched_count"], overview["missing_count"]]

        return {
            "has_analysis": readiness_score is not None or overview["has_data"],
            "readiness": {
                "available": readiness_score is not None,
                "score": readiness_score,
                "gap": round(max(0.0, 100.0 - readiness_score), 1)
                if readiness_score is not None
                else None,
            },
            "skill_distribution": {
                "available": has_skill_distribution,
                "labels": ["Technical Skills", "Soft Skills"]
                if has_skill_distribution
                else [],
                "counts": [overview["technical_count"], overview["soft_count"]]
                if has_skill_distribution
                else [],
            },
            "matched_vs_missing": {
                "available": has_matched_missing,
                "labels": mm_labels if has_matched_missing else [],
                "counts": mm_counts if has_matched_missing else [],
            },
            "job_role_comparison": {
                "available": len(role_labels) > 0,
                "labels": role_labels,
                "scores": role_scores,
            },
        }
