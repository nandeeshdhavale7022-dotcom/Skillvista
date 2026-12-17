"""Resume information extraction, quality assessment, and persistence service."""

import json
import re
from typing import Any, Dict, List

from models import AnalysisResult, Resume, Student, db
from services.nlp_skill_service import NLPSkillService
from services.resume_parser_service import ResumeParserService

EMAIL_FINDER = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_FINDER = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4}")

SECTION_ALIASES: Dict[str, tuple[str, ...]] = {
    "summary": ("summary", "objective", "career objective", "profile", "about me"),
    "education": ("education", "academic background", "academics", "qualifications"),
    "skills": ("skills", "technical skills", "core competencies", "technologies", "skill set"),
    "projects": ("projects", "academic projects", "personal projects", "key projects"),
    "certifications": ("certifications", "certificates", "courses", "licenses & certifications"),
    "experience": (
        "experience",
        "work experience",
        "internship",
        "internships",
        "employment",
        "professional experience",
    ),
    "achievements": ("achievements", "awards", "honors", "extracurricular"),
}

DEGREE_KEYWORDS = (
    "b.tech",
    "btech",
    "b.e",
    "m.tech",
    "m.e",
    "bca",
    "mca",
    "b.sc",
    "m.sc",
    "bachelor",
    "master",
    "university",
    "college",
    "institute of technology",
    "cgpa",
    "gpa",
)


def _match_section_heading(line: str) -> str | None:
    """Identify whether a line is a known resume section heading."""
    cleaned = re.sub(r"[:|\-–—•]+$", "", line.strip()).strip().lower()
    if len(cleaned) > 45:
        return None
    for section_key, aliases in SECTION_ALIASES.items():
        if cleaned in aliases:
            return section_key
    return None


def _extract_candidate_name(lines: List[str]) -> str | None:
    """Heuristically extract the candidate's full name from top resume lines."""
    skip_words = {
        "resume",
        "curriculum vitae",
        "cv",
        "profile",
        "summary",
        "objective",
        "contact",
    }
    for line in lines[:6]:
        candidate = line.strip()
        lowered = candidate.lower()
        if not candidate or lowered in skip_words:
            continue
        if EMAIL_FINDER.search(candidate) or "http" in lowered or "linkedin" in lowered or "github" in lowered:
            continue
        if any(ch.isdigit() for ch in candidate):
            continue
        if _match_section_heading(candidate):
            continue
        words = [w for w in re.split(r"\s+", candidate) if w]
        if 2 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.'-]+$", w) for w in words):
            return candidate
    return None


class ResumeAnalyzerService:
    """Coordinates PDF/DOCX extraction, entity parsing, quality scoring, and DB persistence."""

    @staticmethod
    def extract_resume_information(raw_text: str) -> Dict[str, Any]:
        """Extract personal info, academic sections, skills, projects, certifications, and experience."""
        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

        # Contact info
        email_match = EMAIL_FINDER.search(raw_text)
        extracted_email = email_match.group(0) if email_match else None

        extracted_phone = None
        for phone_match in PHONE_FINDER.finditer(raw_text):
            digits = re.sub(r"\D", "", phone_match.group(0))
            if 10 <= len(digits) <= 15:
                extracted_phone = phone_match.group(0).strip()
                break

        full_name = _extract_candidate_name(lines)

        # Group lines into detected sections
        sections: Dict[str, List[str]] = {
            "education": [],
            "projects": [],
            "certifications": [],
            "experience": [],
            "skills": [],
        }
        current_section: str | None = None

        for line in lines:
            detected = _match_section_heading(line)
            if detected:
                current_section = detected if detected in sections else None
                continue
            if current_section and current_section in sections:
                sections[current_section].append(line)

        # Fallback education scan if no explicit Education heading was matched
        education_entries = list(sections["education"])
        if not education_entries:
            for line in lines:
                lower_ln = line.lower()
                if any(kw in lower_ln for kw in DEGREE_KEYWORDS):
                    education_entries.append(line)

        skills_dict = NLPSkillService.extract_skills(raw_text)
        word_count = len(re.findall(r"\b\w+\b", raw_text))

        return {
            "full_name": full_name,
            "email": extracted_email,
            "phone": extracted_phone,
            "education": education_entries[:8],
            "technical_skills": skills_dict["technical"],
            "soft_skills": skills_dict["soft"],
            "projects": sections["projects"][:10],
            "certifications": sections["certifications"][:8],
            "experience": sections["experience"][:10],
            "has_skills_section": bool(sections["skills"] or skills_dict["all"]),
            "word_count": word_count,
        }

    @staticmethod
    def assess_resume_quality(extracted_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Compute a deterministic, indicative quality score (0-100) and actionable feedback.

        Does not fabricate random scores or pretend to perform grammar checking.
        """
        score = 0.0
        missing_sections: List[str] = []
        issues: List[str] = []
        suggestions: List[str] = []

        # 1. Contact info (15 pts)
        has_email = bool(extracted_info.get("email"))
        has_phone = bool(extracted_info.get("phone"))
        if has_email:
            score += 8
        if has_phone:
            score += 7
        if not has_email or not has_phone:
            missing_parts = []
            if not has_email:
                missing_parts.append("email address")
            if not has_phone:
                missing_parts.append("phone number")
            missing_sections.append("Complete Contact Information")
            issues.append(f"Missing contact details: {', '.join(missing_parts)}.")
            suggestions.append("Place your professional email and phone number clearly at the top of your resume.")

        # 2. Education (15 pts)
        if extracted_info.get("education"):
            score += 15
        else:
            missing_sections.append("Education")
            issues.append("Education details (degree, college, or graduation year) were not detected.")
            suggestions.append("Add an Education section listing your degree, institution, graduation year, and CGPA.")

        # 3. Skills (20 pts)
        tech_count = len(extracted_info.get("technical_skills", []))
        soft_count = len(extracted_info.get("soft_skills", []))
        if tech_count >= 4:
            score += 15
        elif tech_count >= 1:
            score += 8
            issues.append("Limited number of technical skills detected.")
            suggestions.append("List core programming languages, frameworks, tools, and databases under a clear Technical Skills heading.")
        else:
            missing_sections.append("Skills")
            issues.append("No recognized technical skills were detected.")
            suggestions.append("Include a dedicated Technical Skills section with relevant tools and technologies.")

        if soft_count >= 1:
            score += 5
        else:
            suggestions.append("Highlight relevant soft skills (such as Communication, Teamwork, or Problem Solving) in context.")

        # 4. Projects (20 pts)
        if extracted_info.get("projects"):
            score += 20
        else:
            missing_sections.append("Projects")
            issues.append("Projects section was not found.")
            suggestions.append("Add 2–3 academic or personal projects with tech stack used and measurable outcomes.")

        # 5. Experience / Internships (15 pts)
        if extracted_info.get("experience"):
            score += 15
        else:
            missing_sections.append("Work Experience / Internships")
            issues.append("No work experience or internship section was detected.")
            suggestions.append("Include internships, industrial training, open-source contributions, or relevant leadership roles.")

        # 6. Certifications (5 pts)
        if extracted_info.get("certifications"):
            score += 5
        else:
            missing_sections.append("Certifications")
            issues.append("Certifications section was not found.")
            suggestions.append("Add verified technical certifications or completed specialization courses if applicable.")

        # 7. Content depth (10 pts)
        word_count = int(extracted_info.get("word_count") or 0)
        if word_count >= 180:
            score += 10
        elif word_count >= 100:
            score += 6
            issues.append("Resume content is slightly brief.")
            suggestions.append("Expand project bullet points to describe what you built, tools used, and results achieved.")
        elif word_count >= 40:
            score += 3
            issues.append("Very short resume content detected.")
            suggestions.append("Provide more detailed descriptions across education, skills, and project sections.")
        else:
            issues.append("Insufficient resume content for comprehensive evaluation.")
            suggestions.append("Ensure your resume contains full structured sections rather than minimal header text.")

        return {
            "quality_score": round(min(100.0, score), 1),
            "missing_sections": missing_sections,
            "issues": issues,
            "suggestions": suggestions,
            "word_count": word_count,
            "disclaimer": (
                "This quality score is an indicative structural and content assessment, "
                "not a guaranteed placement result."
            ),
            "grammar_note": (
                "Automated spelling/grammar checking is not active in this stage; "
                "please proofread wording manually before submitting to recruiters."
            ),
        }

    @staticmethod
    def analyze_and_save_resume(student: Student, file_meta: Dict[str, Any]) -> Resume:
        """
        Extract text, analyze resume structure and quality, and save Resume + AnalysisResult to SQLite.
        """
        resume = Resume(
            student_id=student.id,
            original_filename=file_meta["original_filename"],
            stored_filename=file_meta["stored_filename"],
            file_path=file_meta["file_path"],
            file_type=file_meta["file_type"],
            file_size_bytes=file_meta["file_size_bytes"],
            parse_status="pending",
        )
        db.session.add(resume)
        db.session.flush()

        try:
            extracted_text = ResumeParserService.extract_text(
                file_meta["file_path"], file_meta["file_type"]
            )
        except ValueError as err:
            resume.parse_status = "unreadable"
            resume.parse_error = str(err)
            db.session.commit()
            return resume

        extracted_info = ResumeAnalyzerService.extract_resume_information(extracted_text)
        quality_report = ResumeAnalyzerService.assess_resume_quality(extracted_info)
        storage_skills = NLPSkillService.extract_skills_for_storage(extracted_text)

        resume.extracted_text = extracted_text
        resume.parsed_skills_json = json.dumps(storage_skills)
        resume.extracted_info_json = json.dumps(extracted_info)
        resume.quality_score = quality_report["quality_score"]
        resume.missing_sections_json = json.dumps(quality_report["missing_sections"])
        resume.analysis_results_json = json.dumps(quality_report)
        resume.parse_status = "parsed"
        resume.parse_error = None

        analysis_record = AnalysisResult(
            student_id=student.id,
            resume_id=resume.id,
            quality_score=quality_report["quality_score"],
            extracted_skills_json=json.dumps(storage_skills),
            missing_sections_json=json.dumps(quality_report["missing_sections"]),
            analysis_details_json=json.dumps(
                {"extracted_info": extracted_info, "quality_report": quality_report}
            ),
            summary_notes=(
                f"Resume '{resume.original_filename}' analyzed: "
                f"indicative quality score {quality_report['quality_score']}/100, "
                f"{len(extracted_info['technical_skills'])} technical skills and "
                f"{len(extracted_info['soft_skills'])} soft skills detected."
            ),
            status="resume_analyzed",
        )
        db.session.add(analysis_record)
        db.session.commit()
        return resume
