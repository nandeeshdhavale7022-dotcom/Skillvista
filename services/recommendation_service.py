"""Career recommendation and learning roadmap generation service."""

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
from services.job_role_service import JobRoleService


def _safe_json(raw_value: str | None, default):
    if not raw_value:
        return default
    try:
        return json.loads(raw_value)
    except (ValueError, TypeError):
        return default


def _resource_url(skill_name: str, resource_type: str) -> str:
    """Return a safe, general learning resource URL for a roadmap skill."""
    urls = {
        "python": "https://docs.python.org/3/tutorial/",
        "flask": "https://flask.palletsprojects.com/",
        "django": "https://docs.djangoproject.com/",
        "fastapi": "https://fastapi.tiangolo.com/",
        "javascript": "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
        "typescript": "https://www.typescriptlang.org/docs/",
        "react": "https://react.dev/learn",
        "angular": "https://angular.dev/overview",
        "node.js": "https://nodejs.org/en/learn",
        "html5": "https://developer.mozilla.org/en-US/docs/Web/HTML",
        "css3": "https://developer.mozilla.org/en-US/docs/Web/CSS",
        "sql": "https://www.postgresql.org/docs/",
        "mysql": "https://dev.mysql.com/doc/",
        "postgresql": "https://www.postgresql.org/docs/",
        "mongodb": "https://www.mongodb.com/docs/",
        "git": "https://git-scm.com/doc",
        "github": "https://docs.github.com/",
        "docker": "https://docs.docker.com/get-started/",
        "kubernetes": "https://kubernetes.io/docs/home/",
        "pandas": "https://pandas.pydata.org/docs/",
        "numpy": "https://numpy.org/doc/",
        "scikit-learn": "https://scikit-learn.org/stable/",
        "tensorflow": "https://www.tensorflow.org/learn",
        "pytorch": "https://pytorch.org/tutorials/",
        "machine learning": "https://scikit-learn.org/stable/tutorial/index.html",
        "power bi": "https://learn.microsoft.com/en-us/power-bi/",
        "tableau": "https://help.tableau.com/current/pro/desktop/en-us/getting_started.htm",
        "selenium": "https://www.selenium.dev/documentation/",
        "pytest": "https://docs.pytest.org/",
    }
    normalized = skill_name.strip().lower()
    if normalized in urls:
        return urls[normalized]
    if resource_type == "Project":
        return "https://github.com/topics/project-based-learning"
    return "https://www.coursera.org/search?query=" + skill_name.strip().replace(" ", "%20")


class RecommendationService:
    """
    Interface for recommending target job roles and building personalized
    learning roadmaps from verified skill gap analyses.
    """

    @staticmethod
    def get_status() -> Dict[str, str | bool]:
        """Report readiness status of the recommendation engine."""
        return {
            "implemented": True,
            "target_stage": "Stage 7",
            "message": "Career recommendations and personalized learning roadmaps are active.",
        }

    @staticmethod
    def generate_career_recommendations(student_id: int) -> List[Dict[str, Any]]:
        """Generate ranked career role recommendations for a student."""
        from services.ml_analyzer_service import MLAnalyzerService

        student = db.session.get(Student, student_id)
        if student is None:
            raise ValueError("Student record was not found.")

        resume = (
            Resume.query.filter_by(student_id=student.id, parse_status="parsed")
            .order_by(Resume.uploaded_at.desc())
            .first()
        )
        if resume is None:
            Recommendation.query.filter_by(student_id=student.id).delete()
            db.session.commit()
            return []

        try:
            resume_skills = json.loads(resume.parsed_skills_json) if resume.parsed_skills_json else []
        except (ValueError, TypeError):
            resume_skills = []

        generated: List[Dict[str, Any]] = []
        for role in JobRole.query.order_by(JobRole.title.asc()).all():
            requirements = JobRoleService.get_role_requirements(role)
            if not requirements:
                continue

            evaluation = MLAnalyzerService.evaluate_skills(resume_skills, requirements)
            readiness = evaluation["readiness_score"]
            if readiness is None:
                continue

            matched_count = evaluation["matched_count"]
            partial_count = evaluation["partial_count"]
            total_required = evaluation["total_required_count"]
            missing_names = [
                item["required_skill"]
                for item in evaluation["missing_skills"]
                if isinstance(item, dict)
            ]

            score = round(float(readiness), 2)
            if student.target_role and student.target_role.lower() == role.title.lower():
                score = round(min(100.0, score + 2.0), 2)

            if matched_count == total_required and total_required > 0:
                strength = "Strong"
            elif score >= 60:
                strength = "Good"
            else:
                strength = "Developing"

            rationale_parts = [
                f"{strength} match: {matched_count} of {total_required} required skills matched"
            ]
            if partial_count:
                rationale_parts.append(f"{partial_count} skill(s) partially matched")
            if missing_names:
                rationale_parts.append("Recommended focus: " + ", ".join(missing_names[:4]))

            latest_analysis = (
                SkillGapAnalysis.query.filter_by(student_id=student.id, job_role_id=role.id)
                .order_by(SkillGapAnalysis.created_at.desc())
                .first()
            )
            analysis_result_id = None
            if latest_analysis is not None:
                summary = (
                    AnalysisResult.query.filter_by(
                        student_id=student.id,
                        resume_id=resume.id,
                        job_role_id=role.id,
                    )
                    .order_by(AnalysisResult.created_at.desc())
                    .first()
                )
                analysis_result_id = summary.id if summary is not None else None

            generated.append({
                "job_role": role,
                "recommended_role_title": role.title,
                "match_score": score,
                "rationale": ". ".join(rationale_parts) + ".",
                "priority_rank": 0,
                "analysis_result_id": analysis_result_id,
            })

        generated.sort(
            key=lambda item: (
                -item["match_score"],
                item["recommended_role_title"].lower(),
            )
        )

        Recommendation.query.filter_by(student_id=student.id).delete()
        for rank, item in enumerate(generated[:10], start=1):
            item["priority_rank"] = rank
            db.session.add(
                Recommendation(
                    student_id=student.id,
                    job_role_id=item["job_role"].id,
                    analysis_result_id=item["analysis_result_id"],
                    recommended_role_title=item["recommended_role_title"],
                    match_score=item["match_score"],
                    rationale=item["rationale"],
                    priority_rank=rank,
                )
            )

        db.session.commit()
        return generated[:10]

    @staticmethod
    def generate_learning_roadmap(student_id: int, analysis_result_id: int) -> List[Dict[str, Any]]:
        """Generate structured learning milestones for missing skills."""
        student = db.session.get(Student, student_id)
        if student is None:
            raise ValueError("Student record was not found.")

        skill_gap_record = db.session.get(SkillGapAnalysis, analysis_result_id)
        summary_record = db.session.get(AnalysisResult, analysis_result_id)

        if skill_gap_record is not None and skill_gap_record.student_id == student.id:
            analysis = skill_gap_record
        elif summary_record is not None and summary_record.student_id == student.id:
            analysis = summary_record
        elif skill_gap_record is not None or summary_record is not None:
            raise PermissionError("Unauthorized access to another student's analysis.")
        else:
            raise ValueError("Skill gap analysis record was not found.")

        if isinstance(analysis, SkillGapAnalysis):
            missing = _safe_json(analysis.missing_skills_json, [])
            partial = _safe_json(analysis.partially_matched_skills_json, [])
            linked_analysis_result_id = None
        else:
            missing = _safe_json(analysis.missing_skills_json, [])
            partial = []
            linked_analysis_result_id = analysis.id

        items: List[Dict[str, Any]] = []
        for index, record in enumerate(partial, start=1):
            skill_name = record.get("required_skill", "") if isinstance(record, dict) else str(record)
            if skill_name:
                items.append({
                    "skill_name": skill_name,
                    "milestone_title": f"Strengthen {skill_name} fundamentals",
                    "description": f"Practice {skill_name} through focused exercises and one applied project.",
                    "resource_type": "Project",
                    "phase_order": 1,
                    "estimated_hours": 6.0,
                })

        for record in missing:
            skill_name = record.get("required_skill", "") if isinstance(record, dict) else str(record)
            if skill_name and not any(item["skill_name"].lower() == skill_name.lower() for item in items):
                items.append({
                    "skill_name": skill_name,
                    "milestone_title": f"Learn and demonstrate {skill_name}",
                    "description": f"Complete a structured course and build a portfolio example using {skill_name}.",
                    "resource_type": "Course",
                    "phase_order": 2 if items else 1,
                    "estimated_hours": 8.0,
                })

        existing_items = {
            item.skill_name.lower(): item
            for item in LearningRoadmap.query.filter_by(student_id=student.id).all()
        }
        desired_names = {item["skill_name"].lower() for item in items}

        for item in LearningRoadmap.query.filter_by(student_id=student.id).all():
            if item.skill_name.lower() not in desired_names:
                db.session.delete(item)

        for item in items:
            existing = existing_items.get(item["skill_name"].lower())
            if existing is not None:
                existing.analysis_result_id = linked_analysis_result_id
                existing.milestone_title = item["milestone_title"]
                existing.description = item["description"]
                existing.resource_type = item["resource_type"]
                existing.resource_url = _resource_url(
                    item["skill_name"], item["resource_type"]
                )
                existing.phase_order = item["phase_order"]
                existing.estimated_hours = item["estimated_hours"]
            else:
                db.session.add(
                    LearningRoadmap(
                        student_id=student.id,
                        analysis_result_id=linked_analysis_result_id,
                        skill_name=item["skill_name"],
                        milestone_title=item["milestone_title"],
                        description=item["description"],
                        resource_type=item["resource_type"],
                        resource_url=_resource_url(
                            item["skill_name"], item["resource_type"]
                        ),
                        phase_order=item["phase_order"],
                        estimated_hours=item["estimated_hours"],
                    )
                )

        db.session.commit()
        return items
