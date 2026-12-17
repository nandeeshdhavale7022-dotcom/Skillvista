"""AI/ML Skill Gap Analysis service using Scikit-learn, Pandas, and NumPy."""

import json
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from models import (
    AnalysisResult,
    JobRole,
    Resume,
    SkillGapAnalysis,
    SkillMatchResult,
    Student,
    db,
)
from services.job_role_service import JobRoleService
from services.skill_normalization_service import SkillNormalizationService

# Documented semantic cosine similarity threshold for Partial Match classification
SEMANTIC_PARTIAL_THRESHOLD = 0.42

# Short domain context descriptors used by TF-IDF semantic similarity
SKILL_CONTEXT_DESCRIPTORS: Dict[str, str] = {
    "sql": "sql structured query language relational database queries joins",
    "mysql": "mysql relational database sql queries tables",
    "postgresql": "postgresql postgres relational database sql queries tables",
    "sqlite": "sqlite embedded relational database sql queries",
    "mongodb": "mongodb nosql document database collections",
    "python": "python programming backend scripting automation",
    "flask": "flask python web framework rest backend routes",
    "django": "django python web framework backend orm",
    "fastapi": "fastapi python async web framework rest api",
    "javascript": "javascript browser frontend scripting dom web",
    "typescript": "typescript typed javascript frontend web",
    "react": "react frontend ui components javascript web",
    "angular": "angular frontend typescript framework web",
    "node.js": "nodejs javascript server backend runtime",
    "express.js": "expressjs nodejs backend web framework api",
    "html5": "html5 markup semantic frontend web structure",
    "css3": "css3 stylesheets responsive layout frontend web",
    "bootstrap": "bootstrap css responsive frontend ui framework",
    "tailwind css": "tailwind css utility frontend styling",
    "machine learning": "machine learning supervised unsupervised predictive modeling",
    "deep learning": "deep learning neural networks representation learning",
    "scikit-learn": "scikit learn python machine learning classification regression",
    "tensorflow": "tensorflow deep learning neural networks python",
    "pytorch": "pytorch deep learning neural networks python",
    "natural language processing": "nlp text processing tokenization similarity",
    "pandas": "pandas python dataframe tabular data manipulation analysis",
    "numpy": "numpy python numerical arrays vector matrix computation",
    "data analysis": "data analysis exploratory statistics tabular insights",
    "statistics": "statistics probability distributions hypothesis testing data",
    "excel": "excel spreadsheet formulas pivot tables data analysis",
    "power bi": "power bi business intelligence dashboards visualization",
    "tableau": "tableau business intelligence charts data visualization",
    "matplotlib": "matplotlib python plotting charts data visualization",
    "manual testing": "manual testing test cases qa defect bug verification",
    "automated testing": "automated testing regression qa scripts test suite",
    "selenium": "selenium browser automation ui testing qa",
    "pytest": "pytest python unit testing automated test suite",
    "junit": "junit java unit testing automated assertions",
    "git": "git version control branching commits",
    "github": "github git repository collaboration pull requests",
    "docker": "docker containers containerization deployment",
    "kubernetes": "kubernetes container orchestration cluster deployment",
    "rest api": "rest api http json web services endpoints",
    "communication": "communication verbal written clarity collaboration",
    "teamwork": "teamwork collaboration group coordination",
    "collaboration": "collaboration teamwork cross functional communication",
    "problem solving": "problem solving analytical debugging troubleshooting",
    "analytical thinking": "analytical thinking reasoning data problem solving",
    "critical thinking": "critical thinking evaluation logic problem solving",
}

# Explicit guardrails against short-name or false substring confusion
INCOMPATIBLE_SKILL_PAIRS = {
    frozenset(("java", "javascript")),
    frozenset(("c", "c++")),
    frozenset(("c", "c#")),
    frozenset(("c", "css3")),
    frozenset(("c", "scikit-learn")),
    frozenset(("r", "react")),
}


def _build_skill_descriptor(normalized_key: str) -> str:
    """Return an enriched text descriptor for TF-IDF vectorization."""
    return SKILL_CONTEXT_DESCRIPTORS.get(normalized_key, normalized_key)


class MLAnalyzerService:
    """Computes skill gap classifications and indicative readiness scores."""

    SEMANTIC_THRESHOLD = SEMANTIC_PARTIAL_THRESHOLD

    @staticmethod
    def get_status() -> Dict[str, str | bool]:
        """Report readiness status of the Stage 6 ML Skill Gap Analyzer."""
        return {
            "implemented": True,
            "target_stage": "Stage 6",
            "semantic_threshold": SEMANTIC_PARTIAL_THRESHOLD,
            "message": (
                "Skill gap analysis active (exact/alias normalization + Scikit-learn TF-IDF "
                f"semantic matching at threshold {SEMANTIC_PARTIAL_THRESHOLD})."
            ),
        }

    @staticmethod
    def _find_best_semantic_match(
        required_key: str,
        required_name: str,
        resume_items: List[Dict[str, str]],
    ) -> Tuple[Dict[str, str] | None, float, str]:
        """
        Use Scikit-learn TF-IDF cosine similarity to detect related partial matches.

        Returns (matched_resume_item, similarity_score, reason).
        """
        if not resume_items or len(required_key) <= 1:
            return None, 0.0, ""

        req_descriptor = _build_skill_descriptor(required_key)
        candidate_items = [
            item
            for item in resume_items
            if frozenset((required_key, item["normalized_key"])) not in INCOMPATIBLE_SKILL_PAIRS
            and len(item["normalized_key"]) > 1
        ]
        if not candidate_items:
            return None, 0.0, ""

        candidate_descriptors = [
            _build_skill_descriptor(item["normalized_key"]) for item in candidate_items
        ]
        reference_corpus = list(SKILL_CONTEXT_DESCRIPTORS.values())
        try:
            vectorizer = TfidfVectorizer(ngram_range=(1, 1), lowercase=True)
            vectorizer.fit(reference_corpus + [req_descriptor] + candidate_descriptors)
            req_vec = vectorizer.transform([req_descriptor])
            cand_matrix = vectorizer.transform(candidate_descriptors)
            sims = cosine_similarity(req_vec, cand_matrix).flatten()
        except ValueError:
            return None, 0.0, ""

        if sims.size == 0:
            return None, 0.0, ""

        best_idx = int(np.argmax(sims))
        best_sim = float(np.round(sims[best_idx], 2))
        if best_sim >= SEMANTIC_PARTIAL_THRESHOLD:
            matched_item = candidate_items[best_idx]
            reason = (
                f"Related skill '{matched_item['name']}' found in resume "
                f"(TF-IDF cosine similarity {best_sim:.2f} >= threshold {SEMANTIC_PARTIAL_THRESHOLD:.2f} "
                f"for '{required_name}')."
            )
            return matched_item, best_sim, reason

        return None, best_sim, ""

    @staticmethod
    def evaluate_skills(
        resume_skills_raw: List[Any],
        role_requirements: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Compare normalized resume skills against role requirements using Pandas, NumPy,
        and Scikit-learn semantic similarity.
        """
        alias_map = SkillNormalizationService.load_alias_map()
        normalized_resume_skills = SkillNormalizationService.normalize_skill_list(
            resume_skills_raw, alias_map
        )
        resume_by_key = {item["normalized_key"]: item for item in normalized_resume_skills}

        matched_required: List[Dict[str, Any]] = []
        partial_required: List[Dict[str, Any]] = []
        missing_required: List[Dict[str, Any]] = []
        preferred_matches: List[Dict[str, Any]] = []
        soft_comparison: List[Dict[str, Any]] = []
        all_match_rows: List[Dict[str, Any]] = []

        for req in role_requirements:
            req_name = req["skill_name"]
            req_key = req["normalized_name"]
            req_cat = req["skill_category"]
            req_level = req["requirement_level"]

            match_status = "missing"
            match_method = "none"
            matched_resume_skill = None
            similarity_score = 0.0
            reason = "Not identified in the uploaded resume."

            if req_key in resume_by_key:
                matched_entry = resume_by_key[req_key]
                match_status = "matched"
                match_method = "alias" if matched_entry["used_alias"] == "true" else "exact"
                matched_resume_skill = matched_entry["name"]
                similarity_score = 1.0
                reason = (
                    f"Matched via alias normalization ('{matched_entry['raw_name']}' -> '{req_name}')."
                    if match_method == "alias"
                    else f"Exact normalized skill match ('{matched_entry['name']}')."
                )
            else:
                same_category_candidates = [
                    item
                    for item in normalized_resume_skills
                    if item["category"] == req_cat or req_cat == "technical"
                ]
                sem_item, sem_score, sem_reason = MLAnalyzerService._find_best_semantic_match(
                    req_key, req_name, same_category_candidates
                )
                if sem_item is not None:
                    match_status = "partially_matched"
                    match_method = "semantic"
                    matched_resume_skill = sem_item["name"]
                    similarity_score = sem_score
                    reason = sem_reason

            record = {
                "required_skill": req_name,
                "skill_category": req_cat,
                "requirement_level": req_level,
                "match_status": match_status,
                "matched_resume_skill": matched_resume_skill,
                "match_method": match_method,
                "similarity_score": similarity_score,
                "reason": reason,
            }
            all_match_rows.append(record)

            if req_cat == "soft" and req_level == "required":
                soft_comparison.append(record)

            if req_level == "preferred":
                preferred_matches.append(record)
            else:
                if match_status == "matched":
                    matched_required.append(record)
                elif match_status == "partially_matched":
                    partial_required.append(record)
                else:
                    missing_required.append(record)

        # Summarize required skills using Pandas & NumPy
        req_rows = [r for r in all_match_rows if r["requirement_level"] == "required"]
        total_required = len(req_rows)
        matched_count = len(matched_required)
        partial_count = len(partial_required)
        missing_count = len(missing_required)

        if total_required == 0:
            readiness_score = None
            skill_gap_percentage = 0.0
            status = "no_requirements"
            notes = (
                "This job role currently has no configured skill requirements. "
                "Add requirements to compute a readiness score."
            )
        else:
            # Verify counts cleanly via Pandas DataFrame aggregation
            df = pd.DataFrame(req_rows)
            counts = df["match_status"].value_counts().to_dict()
            matched_count = int(counts.get("matched", 0))
            partial_count = int(counts.get("partially_matched", 0))
            missing_count = int(counts.get("missing", 0))

            raw_gap = (missing_count / total_required) * 100.0
            raw_readiness = ((matched_count + 0.5 * partial_count) / total_required) * 100.0

            skill_gap_percentage = float(np.round(np.clip(raw_gap, 0.0, 100.0), 1))
            readiness_score = float(np.round(np.clip(raw_readiness, 0.0, 100.0), 1))
            status = "completed"
            notes = (
                f"Evaluated {total_required} required skills: "
                f"{matched_count} matched (1.0 credit), {partial_count} partially matched "
                f"(0.5 credit), {missing_count} missing (0.0 credit)."
            )

        suggested_skills = [r["required_skill"] for r in missing_required] + [
            r["required_skill"] for r in partial_required
        ]

        return {
            "normalized_resume_skills": normalized_resume_skills,
            "matched_skills": matched_required,
            "partially_matched_skills": partial_required,
            "missing_skills": missing_required,
            "preferred_matches": preferred_matches,
            "soft_skill_comparison": soft_comparison,
            "suggested_skills": suggested_skills,
            "all_match_rows": all_match_rows,
            "total_required_count": total_required,
            "matched_count": matched_count,
            "partial_count": partial_count,
            "missing_count": missing_count,
            "skill_gap_percentage": skill_gap_percentage,
            "readiness_score": readiness_score,
            "status": status,
            "notes": notes,
        }

    @staticmethod
    def analyze_skill_gap(student_id: int, resume_id: int, job_role_id: int) -> SkillGapAnalysis:
        """
        Execute skill gap analysis for a student, resume, and job role, and persist results.
        """
        student = db.session.get(Student, student_id)
        resume = db.session.get(Resume, resume_id)
        job_role = db.session.get(JobRole, job_role_id)

        if student is None or resume is None or job_role is None:
            raise ValueError("Student, Resume, or JobRole record was not found.")
        if resume.student_id != student.id:
            raise PermissionError("Unauthorized access to another student's resume.")

        try:
            resume_skills_raw = json.loads(resume.parsed_skills_json) if resume.parsed_skills_json else []
        except (ValueError, TypeError):
            resume_skills_raw = []

        role_requirements = JobRoleService.get_role_requirements(job_role)
        eval_result = MLAnalyzerService.evaluate_skills(resume_skills_raw, role_requirements)

        analysis = SkillGapAnalysis(
            student_id=student.id,
            resume_id=resume.id,
            job_role_id=job_role.id,
            job_role_title=job_role.title,
            matched_skills_json=json.dumps(eval_result["matched_skills"]),
            partially_matched_skills_json=json.dumps(eval_result["partially_matched_skills"]),
            missing_skills_json=json.dumps(eval_result["missing_skills"]),
            preferred_matches_json=json.dumps(eval_result["preferred_matches"]),
            soft_skill_comparison_json=json.dumps(eval_result["soft_skill_comparison"]),
            suggested_skills_json=json.dumps(eval_result["suggested_skills"]),
            total_required_count=eval_result["total_required_count"],
            matched_count=eval_result["matched_count"],
            partial_count=eval_result["partial_count"],
            missing_count=eval_result["missing_count"],
            skill_gap_percentage=eval_result["skill_gap_percentage"],
            readiness_score=eval_result["readiness_score"],
            status=eval_result["status"],
            notes=eval_result["notes"],
        )
        db.session.add(analysis)
        db.session.flush()

        for row in eval_result["all_match_rows"]:
            db.session.add(
                SkillMatchResult(
                    analysis_id=analysis.id,
                    student_id=student.id,
                    required_skill_name=row["required_skill"],
                    skill_category=row["skill_category"],
                    requirement_level=row["requirement_level"],
                    match_status=row["match_status"],
                    matched_resume_skill=row["matched_resume_skill"],
                    match_method=row["match_method"],
                    similarity_score=row["similarity_score"],
                    reason=row["reason"],
                )
            )

        # Also sync a summary AnalysisResult record and student target_role
        student.target_role = job_role.title
        summary_matched = [
            {"name": r["required_skill"], "category": r["skill_category"]}
            for r in eval_result["matched_skills"]
        ]
        summary_missing = [
            {"name": r["required_skill"], "category": r["skill_category"]}
            for r in eval_result["missing_skills"]
        ]
        db.session.add(
            AnalysisResult(
                student_id=student.id,
                resume_id=resume.id,
                job_role_id=job_role.id,
                readiness_score=eval_result["readiness_score"],
                quality_score=resume.quality_score,
                matched_skills_json=json.dumps(summary_matched),
                missing_skills_json=json.dumps(summary_missing),
                summary_notes=eval_result["notes"],
                status=eval_result["status"],
            )
        )

        db.session.commit()
        from services.recommendation_service import RecommendationService

        RecommendationService.generate_career_recommendations(student.id)
        RecommendationService.generate_learning_roadmap(student.id, analysis.id)
        return analysis
