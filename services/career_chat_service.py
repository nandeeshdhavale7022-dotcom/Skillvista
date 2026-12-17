"""Grounded SkillVista career readiness and placement assistant service."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Mapping
import urllib.error
import urllib.parse
import urllib.request

from flask import url_for

from models import JobRole, Resume, SkillGapAnalysis, Student
from services.dashboard_service import DashboardService
from services.ml_analyzer_service import SEMANTIC_PARTIAL_THRESHOLD

MAX_MESSAGE_LENGTH = 1000
MAX_HISTORY_TURNS = 8


def _safe_json_loads(raw_value: str | None, default: Any) -> Any:
    """Safely deserialize JSON strings without raising."""
    if not raw_value:
        return default
    try:
        return json.loads(raw_value)
    except (ValueError, TypeError):
        return default


def _extract_skill_names(items: Any) -> List[str]:
    """Extract clean skill display names from mixed dict/string lists."""
    names: List[str] = []
    if not isinstance(items, list):
        return names
    for item in items:
        if isinstance(item, dict):
            name = str(item.get("name") or item.get("required_skill") or "").strip()
        else:
            name = str(item).strip()
        if name and name not in names:
            names.append(name)
    return names


class CareerChatService:
    """Provides grounded placement guidance from real SkillVista records and optional LLMs."""

    @staticmethod
    def build_context(student: Student | None) -> Dict[str, Any]:
        """Assemble non-sensitive catalog info and, if logged in, student-scoped records."""
        supported_roles = DashboardService.get_supported_job_roles()
        catalog_roles = JobRole.query.order_by(JobRole.title.asc()).all()

        context: Dict[str, Any] = {
            "authenticated": student is not None,
            "supported_role_count": len(supported_roles),
            "supported_role_titles": [role["title"] for role in supported_roles],
            "catalog_roles": [
                {
                    "title": role.title,
                    "category": role.category or "General",
                    "required_skills": _safe_json_loads(role.required_skills_json, []),
                    "preferred_skills": _safe_json_loads(role.preferred_skills_json, []),
                }
                for role in catalog_roles
            ],
            "semantic_threshold": SEMANTIC_PARTIAL_THRESHOLD,
        }

        if student is None:
            return context

        dashboard = DashboardService.get_student_dashboard_data(student)
        latest_resume: Resume | None = dashboard.get("latest_resume")
        latest_gap: SkillGapAnalysis | None = dashboard.get("latest_skill_gap")

        parsed_tech: List[str] = []
        parsed_soft: List[str] = []
        missing_sections: List[str] = []
        if latest_resume is not None:
            parsed_skills = _safe_json_loads(latest_resume.parsed_skills_json, {})
            if isinstance(parsed_skills, dict):
                parsed_tech = _extract_skill_names(parsed_skills.get("technical", []))
                parsed_soft = _extract_skill_names(parsed_skills.get("soft", []))
            raw_missing_sec = _safe_json_loads(latest_resume.missing_sections_json, [])
            if isinstance(raw_missing_sec, list):
                missing_sections = [str(sec).strip() for sec in raw_missing_sec if str(sec).strip()]

        matched_names = (
            _extract_skill_names(_safe_json_loads(latest_gap.matched_skills_json, []))
            if latest_gap is not None
            else []
        )
        partial_names = (
            _extract_skill_names(_safe_json_loads(latest_gap.partially_matched_skills_json, []))
            if latest_gap is not None
            else []
        )
        missing_names = (
            _extract_skill_names(_safe_json_loads(latest_gap.missing_skills_json, []))
            if latest_gap is not None
            else []
        )

        recommendations = [
            {
                "role": rec.recommended_role_title,
                "match_score": round(rec.match_score, 1) if rec.match_score is not None else None,
                "rationale": rec.rationale or "",
            }
            for rec in dashboard.get("recommendations", [])[:5]
        ]

        roadmap_items = [
            {
                "skill": item.skill_name,
                "title": item.milestone_title,
                "status": item.completion_status,
                "hours": item.estimated_hours,
                "url": item.resource_url,
                "phase": item.phase_order,
            }
            for item in dashboard.get("roadmap_items", [])
        ]

        context["student"] = {
            "full_name": student.full_name,
            "degree": student.degree,
            "department": student.department,
            "graduation_year": student.graduation_year,
            "cgpa": student.cgpa,
            "target_role": student.target_role,
        }
        context["resume"] = (
            {
                "id": latest_resume.id,
                "filename": latest_resume.original_filename,
                "parse_status": latest_resume.parse_status,
                "quality_score": dashboard.get("latest_quality_score"),
                "technical_skills": parsed_tech,
                "soft_skills": parsed_soft,
                "missing_sections": missing_sections,
            }
            if latest_resume is not None
            else None
        )
        context["skill_gap"] = (
            {
                "id": latest_gap.id,
                "role": latest_gap.job_role_title,
                "readiness_score": round(latest_gap.readiness_score, 1)
                if latest_gap.readiness_score is not None
                else None,
                "gap_percentage": round(latest_gap.skill_gap_percentage, 1)
                if latest_gap.skill_gap_percentage is not None
                else None,
                "matched_skills": matched_names,
                "partial_skills": partial_names,
                "missing_skills": missing_names,
            }
            if latest_gap is not None
            else None
        )
        context["recommendations"] = recommendations
        context["roadmap"] = roadmap_items
        return context

    @staticmethod
    def _default_suggestions(context: Dict[str, Any]) -> List[str]:
        """Return contextual starter prompt chips tailored to login and workspace state."""
        if not context.get("authenticated"):
            return [
                "How does readiness scoring work?",
                "What job roles are supported?",
                "What resume formats work best?",
            ]
        if context.get("skill_gap"):
            return [
                "What skills am I missing?",
                "What should I study next?",
                "Review my resume quality",
                "Which roles fit me best?",
            ]
        if context.get("resume"):
            return [
                "Review my resume quality",
                "Which roles fit me best?",
                "How does readiness scoring work?",
            ]
        return [
            "How do I start?",
            "What job roles are supported?",
            "What resume formats work best?",
        ]

    @staticmethod
    def _find_mentioned_role(lower_msg: str, context: Dict[str, Any]) -> Dict[str, Any] | None:
        """Match a job role name mentioned in the user's message against the catalog."""
        for role in sorted(
            context.get("catalog_roles", []),
            key=lambda item: len(item["title"]),
            reverse=True,
        ):
            title_lower = role["title"].lower()
            if re.search(rf"\b{re.escape(title_lower)}\b", lower_msg):
                return role
        return None

    @staticmethod
    def _safe_route_links(context: Dict[str, Any], candidates: List[tuple[str, str, dict]]) -> List[Dict[str, str]]:
        """Build internal URL links only when Flask request/app context allows url_for."""
        links: List[Dict[str, str]] = []
        for label, endpoint, params in candidates:
            try:
                href = url_for(endpoint, **params)
                links.append({"label": label, "href": href})
            except RuntimeError:
                continue
        return links

    @staticmethod
    def _rubric_reply(message: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a deterministic, data-grounded response using real SkillVista records."""
        lower_msg = message.lower()
        mentioned_role = CareerChatService._find_mentioned_role(lower_msg, context)

        # 1. Specific role inquiry (works for both guests & authenticated students)
        if mentioned_role is not None:
            req = mentioned_role.get("required_skills", [])
            pref = mentioned_role.get("preferred_skills", [])
            req_preview = ", ".join(req[:10]) if req else "No required skills listed yet"
            pref_preview = ", ".join(pref[:6]) if pref else "None specified"

            lines = [
                f"{mentioned_role['title']} ({mentioned_role['category']}) focuses on:",
                f"- Required skills: {req_preview}",
                f"- Preferred skills: {pref_preview}",
            ]

            links_spec: List[tuple[str, str, dict]] = []
            if context.get("authenticated"):
                resume = context.get("resume")
                if resume and resume.get("parse_status") == "parsed":
                    student_skills = {
                        s.lower()
                        for s in (resume.get("technical_skills", []) + resume.get("soft_skills", []))
                    }
                    already_have = [s for s in req if s.lower() in student_skills]
                    to_build = [s for s in req if s.lower() not in student_skills]
                    if already_have:
                        lines.append(
                            f"From your latest resume ({resume['filename']}), you already show: {', '.join(already_have[:8])}."
                        )
                    if to_build:
                        lines.append(
                            f"Exact-name skills not yet matched on your resume: {', '.join(to_build[:8])} (run Skill Gap Analysis for alias and TF-IDF partial matching)."
                        )
                links_spec.append(("Open Skill Gap Analysis", "analyzer.skill_gap", {"role": mentioned_role["title"]}))
            else:
                links_spec.append(("Create an account", "auth.register", {}))

            return {
                "reply": "\n".join(lines),
                "suggestions": CareerChatService._default_suggestions(context)[:3],
                "links": CareerChatService._safe_route_links(context, links_spec),
            }

        # 2. Scoring / methodology / analytics questions
        if any(kw in lower_msg for kw in ("formula", "score", "scoring", "tfidf", "tf-idf", "cosine", "how does", "calculate", "pca", "analytics")):
            threshold = context.get("semantic_threshold", 0.42)
            reply = (
                "SkillVista evaluates your resume against a target role in three steps:\n"
                "- Exact & alias matching normalizes skill names (such as py -> Python and sklearn -> Scikit-learn).\n"
                f"- Partial matching uses Scikit-learn TF-IDF cosine similarity (threshold >= {threshold}).\n"
                "- Readiness Score = ((Matched x 1.0) + (Partially Matched x 0.5)) / Total Required Skills x 100.\n"
                "All scores are practice guidance against configured role requirements, not hiring decisions."
            )
            links_spec = (
                [("Open Skill Gap Analysis", "analyzer.skill_gap", {}), ("Open Analytics", "analytics.intelligent_analytics", {})]
                if context.get("authenticated")
                else [("Create an account", "auth.register", {})]
            )
            return {
                "reply": reply,
                "suggestions": CareerChatService._default_suggestions(context)[:3],
                "links": CareerChatService._safe_route_links(context, links_spec),
            }

        # 3. Supported roles catalog question
        if any(kw in lower_msg for kw in ("supported role", "what role", "which role", "job role", "catalog", "available role")) and not context.get("recommendations"):
            titles = context.get("supported_role_titles", [])
            preview = ", ".join(titles[:10])
            extra = f" (plus {len(titles) - 10} more)" if len(titles) > 10 else ""
            reply = (
                f"SkillVista currently includes {context['supported_role_count']} supported target roles, including: "
                f"{preview}{extra}.\nAsk me about any role by name (for example, 'Python Developer' or 'Data Analyst') to inspect its required skills."
            )
            links_spec = (
                [("Open Skill Gap Analysis", "analyzer.skill_gap", {})]
                if context.get("authenticated")
                else [("Explore example roles", "main.home", {"_anchor": "job-roles"})]
            )
            return {
                "reply": reply,
                "suggestions": ["Tell me about Python Developer", "Tell me about Data Analyst", "How does readiness scoring work?"],
                "links": CareerChatService._safe_route_links(context, links_spec),
            }

        # 4. Resume upload formats / getting started (guest or un-uploaded student)
        if any(kw in lower_msg for kw in ("format", "pdf", "docx", "upload", "how do i start", "get started")) and not (
            context.get("authenticated") and context.get("resume") and "quality" in lower_msg
        ):
            if not context.get("authenticated") or not context.get("resume"):
                reply = (
                    "Start by uploading a text-selectable PDF or DOCX resume (up to 5 MB). "
                    "Scanned image-only PDFs have no readable text layer, so SkillVista flags them honestly instead of guessing.\n"
                    "If you do not have a resume ready yet, you can create and download a clean PDF in the Resume Builder."
                )
                links_spec = (
                    [("Open Resume Analyzer", "analyzer.resume_analyzer", {}), ("Open Resume Builder", "resume_builder.index", {})]
                    if context.get("authenticated")
                    else [("Create an account", "auth.register", {}), ("Student Login", "auth.login", {})]
                )
                return {
                    "reply": reply,
                    "suggestions": CareerChatService._default_suggestions(context)[:3],
                    "links": CareerChatService._safe_route_links(context, links_spec),
                }

        # 5. Guest fallback
        if not context.get("authenticated"):
            reply = (
                f"I can help explain SkillVista's resume parsing, skill-gap formulas, and {context['supported_role_count']} target job roles. "
                "Sign in to your student account so I can inspect your uploaded resume, missing skills, career recommendations, and learning roadmap."
            )
            return {
                "reply": reply,
                "suggestions": CareerChatService._default_suggestions(context),
                "links": CareerChatService._safe_route_links(
                    context,
                    [("Student Login", "auth.login", {}), ("Create an account", "auth.register", {})],
                ),
            }

        # Authenticated student responses grounded in real DB data
        student_info = context["student"]
        resume = context.get("resume")
        skill_gap = context.get("skill_gap")
        recommendations = context.get("recommendations", [])
        roadmap = context.get("roadmap", [])

        # 6. Missing skills / Skill gap intent
        if any(kw in lower_msg for kw in ("missing", "gap", "weak", "lack", "readiness", "matched", "partial")):
            if skill_gap is None:
                if resume is None:
                    return {
                        "reply": (
                            f"{student_info['full_name']}, you have not uploaded a resume yet, so no skill-gap analysis exists yet. "
                            "Upload a PDF or DOCX resume first, then choose a target role to calculate your readiness and gaps."
                        ),
                        "suggestions": ["What resume formats work best?", "What job roles are supported?"],
                        "links": CareerChatService._safe_route_links(context, [("Open Resume Analyzer", "analyzer.resume_analyzer", {})]),
                    }
                return {
                    "reply": (
                        f"Your latest resume ({resume['filename']}) is parsed with {len(resume['technical_skills'])} technical and "
                        f"{len(resume['soft_skills'])} soft skills, but you haven't run a Skill Gap Analysis against a target role yet."
                    ),
                    "suggestions": ["Review my resume quality", "Tell me about Software Developer"],
                    "links": CareerChatService._safe_route_links(context, [("Run Skill Gap Analysis", "analyzer.skill_gap", {})]),
                }

            missing = skill_gap["missing_skills"]
            partial = skill_gap["partial_skills"]
            matched = skill_gap["matched_skills"]
            lines = [
                f"Latest Skill Gap Report for {skill_gap['role']}:",
                f"- Readiness score: {skill_gap['readiness_score']}% (Skill gap: {skill_gap['gap_percentage']}%)",
                f"- Matched ({len(matched)}): {', '.join(matched[:8]) if matched else 'None yet'}",
            ]
            if partial:
                lines.append(f"- Partially matched ({len(partial)}): {', '.join(partial[:6])}")
            if missing:
                lines.append(f"- Missing required skills ({len(missing)}): {', '.join(missing[:8])}")
                lines.append("Focus on closing the missing required skills first through your Learning Roadmap.")
            else:
                lines.append("You have no missing required skills for this role.")

            return {
                "reply": "\n".join(lines),
                "suggestions": ["What should I study next?", "Which roles fit me best?", "Review my resume quality"],
                "links": CareerChatService._safe_route_links(
                    context,
                    [
                        ("View Gap Report", "analyzer.skill_gap_results", {"analysis_id": skill_gap["id"]}),
                        ("Open Learning Roadmap", "recommendations.learning_roadmap", {}),
                    ],
                ),
            }

        # 7. Learning roadmap / what to study next intent
        if any(kw in lower_msg for kw in ("study", "learn", "roadmap", "course", "milestone", "next", "project", "prepare")):
            pending = [item for item in roadmap if item["status"] != "completed"]
            if pending:
                lines = ["Here are your next pending Learning Roadmap milestones:"]
                for item in pending[:4]:
                    hrs = f" ({int(item['hours'])}h est.)" if item.get("hours") else ""
                    status_label = str(item["status"]).replace("_", " ").title()
                    lines.append(f"- Phase {item['phase']} · {item['skill']}: {item['title']} [{status_label}]{hrs}")
                return {
                    "reply": "\n".join(lines),
                    "suggestions": ["What skills am I missing?", "Review my resume quality"],
                    "links": CareerChatService._safe_route_links(context, [("Open Learning Roadmap", "recommendations.learning_roadmap", {})]),
                }
            if roadmap:
                return {
                    "reply": "All milestones currently on your Learning Roadmap are marked completed. Run a fresh Skill Gap Analysis or refresh your roadmap if you target a new role.",
                    "suggestions": ["Which roles fit me best?", "What job roles are supported?"],
                    "links": CareerChatService._safe_route_links(
                        context,
                        [("Open Learning Roadmap", "recommendations.learning_roadmap", {}), ("Run Skill Gap Analysis", "analyzer.skill_gap", {})],
                    ),
                }
            return {
                "reply": "You do not have Learning Roadmap milestones generated yet. Complete a Skill Gap Analysis for your target role and click Refresh Roadmap to generate study steps for your missing skills.",
                "suggestions": ["What skills am I missing?", "What job roles are supported?"],
                "links": CareerChatService._safe_route_links(
                    context,
                    [("Run Skill Gap Analysis", "analyzer.skill_gap", {}), ("Open Learning Roadmap", "recommendations.learning_roadmap", {})],
                ),
            }

        # 8. Resume quality / review intent
        if any(kw in lower_msg for kw in ("resume", "cv", "quality", "section", "parse", "review")):
            if resume is None:
                return {
                    "reply": "No resume has been uploaded to your account yet. Upload a text-selectable PDF or DOCX resume (max 5 MB) in Resume Analyzer, or create one in Resume Builder.",
                    "suggestions": ["What resume formats work best?", "What job roles are supported?"],
                    "links": CareerChatService._safe_route_links(
                        context,
                        [("Open Resume Analyzer", "analyzer.resume_analyzer", {}), ("Open Resume Builder", "resume_builder.index", {})],
                    ),
                }
            if resume["parse_status"] == "unreadable":
                return {
                    "reply": f"Your latest upload ({resume['filename']}) could not be parsed cleanly because no readable text layer was found. Upload a text-based PDF or DOCX file, or generate a clean PDF in Resume Builder.",
                    "suggestions": ["What resume formats work best?"],
                    "links": CareerChatService._safe_route_links(
                        context,
                        [("Open Resume Analyzer", "analyzer.resume_analyzer", {}), ("Open Resume Builder", "resume_builder.index", {})],
                    ),
                }
            lines = [
                f"Latest resume: {resume['filename']} (Quality score: {resume['quality_score']}/100)",
                f"- Extracted technical skills ({len(resume['technical_skills'])}): {', '.join(resume['technical_skills'][:10]) or 'None detected'}",
                f"- Extracted soft skills ({len(resume['soft_skills'])}): {', '.join(resume['soft_skills'][:6]) or 'None detected'}",
            ]
            if resume["missing_sections"]:
                lines.append(f"- Missing or weak sections: {', '.join(resume['missing_sections'])}")
            else:
                lines.append("- All core resume sections were detected.")

            return {
                "reply": "\n".join(lines),
                "suggestions": ["What skills am I missing?", "Which roles fit me best?"],
                "links": CareerChatService._safe_route_links(
                    context,
                    [
                        ("View Resume Report", "analyzer.resume_results", {"resume_id": resume["id"]}),
                        ("Open Resume Builder", "resume_builder.index", {}),
                    ],
                ),
            }

        # 9. Role recommendations / career fit intent
        if any(kw in lower_msg for kw in ("recommend", "fit", "career", "which role", "best role", "suitable")):
            if recommendations:
                lines = ["Your top ranked Career Recommendations based on your resume skills:"]
                for idx, rec in enumerate(recommendations[:3], start=1):
                    score_txt = f"{rec['match_score']}% match" if rec["match_score"] is not None else "Ranked"
                    lines.append(f"- #{idx} {rec['role']} ({score_txt})")
                return {
                    "reply": "\n".join(lines),
                    "suggestions": ["What skills am I missing?", "What should I study next?"],
                    "links": CareerChatService._safe_route_links(context, [("View Career Recommendations", "recommendations.career_recommendations", {})]),
                }
            return {
                "reply": "No personalized career recommendations have been generated yet. Upload a resume and open Career Recommendations to rank all supported roles against your extracted skills.",
                "suggestions": ["Review my resume quality", "What job roles are supported?"],
                "links": CareerChatService._safe_route_links(
                    context,
                    [("View Career Recommendations", "recommendations.career_recommendations", {}), ("Open Resume Analyzer", "analyzer.resume_analyzer", {})],
                ),
            }

        # 10. General authenticated workspace overview
        target_text = student_info.get("target_role") or "not selected yet"
        if skill_gap is not None:
            summary = (
                f"Here is your current SkillVista status ({student_info['full_name']}):\n"
                f"- Target role preference: {target_text}\n"
                f"- Latest analyzed role: {skill_gap['role']} ({skill_gap['readiness_score']}% readiness, {len(skill_gap['missing_skills'])} missing required skills)\n"
                f"- Pending roadmap milestones: {sum(1 for item in roadmap if item['status'] != 'completed')}\n"
                "Ask me about your missing skills, resume quality, study milestones, or any role in the catalog."
            )
        elif resume is not None:
            summary = (
                f"Here is your current SkillVista status ({student_info['full_name']}):\n"
                f"- Latest resume: {resume['filename']} (Quality: {resume['quality_score']}/100)\n"
                f"- Target role preference: {target_text}\n"
                "You can ask me to review your resume details, compare role requirements, or explain how readiness scoring works."
            )
        else:
            summary = (
                f"Hello {student_info['full_name']}. Your target role preference is {target_text}, and no resume is uploaded yet.\n"
                "Upload a PDF or DOCX resume in Resume Analyzer, or ask me about any of the supported job roles."
            )

        return {
            "reply": summary,
            "suggestions": CareerChatService._default_suggestions(context),
            "links": CareerChatService._safe_route_links(
                context,
                [("Open Resume Analyzer", "analyzer.resume_analyzer", {}), ("Open Skill Gap Analysis", "analyzer.skill_gap", {})],
            ),
        }

    @staticmethod
    def _build_system_prompt(context: Dict[str, Any]) -> str:
        """Build a concise, strictly grounded system prompt for optional external LLMs."""
        compact_context = dict(context)
        # Trim large catalog list to titles + matching role to keep tokens lean
        compact_context["catalog_roles"] = [
            {"title": r["title"], "required_skills": r["required_skills"][:12]}
            for r in context.get("catalog_roles", [])[:20]
        ]
        return (
            "You are the SkillVista Placement Assistant for engineering students. "
            "Answer concisely in plain text or simple bullet lines starting with '- '. "
            "Use ONLY facts present in the verified SkillVista context below; never invent resume skills, scores, or placements. "
            "If the student has not uploaded a resume or run a skill gap analysis, tell them plainly what step to run next. "
            "Readiness scores are practice guidance, not hiring guarantees.\n\n"
            f"Verified SkillVista Context (JSON):\n{json.dumps(compact_context, ensure_ascii=False)}"
        )

    @staticmethod
    def _call_gemini(
        api_key: str,
        model: str,
        system_prompt: str,
        history: List[Dict[str, str]],
        user_message: str,
    ) -> str:
        """Call Google Gemini REST API using stdlib urllib without extra dependencies."""
        endpoint = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        contents = []
        for turn in history[-MAX_HISTORY_TURNS:]:
            role = "model" if turn.get("role") == "assistant" else "user"
            text = str(turn.get("content", "")).strip()
            if text:
                contents.append({"role": role, "parts": [{"text": text[:MAX_MESSAGE_LENGTH]}]})
        contents.append({"role": "user", "parts": [{"text": user_message}]})

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 450},
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        candidates = body.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "\n".join(str(p.get("text", "")).strip() for p in parts if p.get("text")).strip()
        if not text:
            raise ValueError("Empty response from Gemini API.")
        return text

    @staticmethod
    def _call_openai(
        api_key: str,
        model: str,
        system_prompt: str,
        history: List[Dict[str, str]],
        user_message: str,
    ) -> str:
        """Call OpenAI Chat Completions REST API using stdlib urllib."""
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for turn in history[-MAX_HISTORY_TURNS:]:
            role = "assistant" if turn.get("role") == "assistant" else "user"
            text = str(turn.get("content", "")).strip()
            if text:
                messages.append({"role": role, "content": text[:MAX_MESSAGE_LENGTH]})
        messages.append({"role": "user", "content": user_message})

        payload = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 450,
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        choices = body.get("choices") or []
        text = str(choices[0].get("message", {}).get("content", "")).strip() if choices else ""
        if not text:
            raise ValueError("Empty response from OpenAI API.")
        return text

    @staticmethod
    def reply(
        message: str,
        history: List[Dict[str, str]] | None = None,
        student: Student | None = None,
        config: Mapping[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """Generate a grounded chat response using an optional LLM or the built-in rubric engine."""
        cleaned_message = (message or "").strip()
        if not cleaned_message:
            raise ValueError("Please enter a message before sending.")
        if len(cleaned_message) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"Message must be {MAX_MESSAGE_LENGTH} characters or fewer.")

        safe_history = history if isinstance(history, list) else []
        context = CareerChatService.build_context(student)
        rubric_result = CareerChatService._rubric_reply(cleaned_message, context)

        cfg = config or {}
        gemini_key = str(cfg.get("GEMINI_API_KEY", "") or "").strip()
        openai_key = str(cfg.get("OPENAI_API_KEY", "") or "").strip()
        gemini_model = str(cfg.get("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash").strip()
        openai_model = str(cfg.get("OPENAI_MODEL", "gpt-4o-mini") or "gpt-4o-mini").strip()

        if gemini_key or openai_key:
            system_prompt = CareerChatService._build_system_prompt(context)
            try:
                if gemini_key:
                    llm_text = CareerChatService._call_gemini(
                        gemini_key, gemini_model, system_prompt, safe_history, cleaned_message
                    )
                    return {
                        "reply": llm_text,
                        "mode": "llm",
                        "engine_label": gemini_model,
                        "suggestions": rubric_result["suggestions"],
                        "links": rubric_result["links"],
                    }
                llm_text = CareerChatService._call_openai(
                    openai_key, openai_model, system_prompt, safe_history, cleaned_message
                )
                return {
                    "reply": llm_text,
                    "mode": "llm",
                    "engine_label": openai_model,
                    "suggestions": rubric_result["suggestions"],
                    "links": rubric_result["links"],
                }
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, KeyError, IndexError):
                return {
                    "reply": rubric_result["reply"],
                    "mode": "rubric_fallback",
                    "engine_label": "Rubric engine",
                    "suggestions": rubric_result["suggestions"],
                    "links": rubric_result["links"],
                }

        return {
            "reply": rubric_result["reply"],
            "mode": "rubric",
            "engine_label": "Rubric engine",
            "suggestions": rubric_result["suggestions"],
            "links": rubric_result["links"],
        }
