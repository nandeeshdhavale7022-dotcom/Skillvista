"""NLP skill extraction and normalization service."""

import re
from typing import Dict, List, Tuple

# Canonical technical skill catalog mapped to search aliases
TECHNICAL_SKILL_PATTERNS: List[Tuple[str, str]] = [
    ("Python", r"\bpython\b"),
    ("Java", r"\bjava\b(?!script)"),
    ("C", r"(?<![a-z0-9_+#])c(?![a-z0-9_+#])"),
    ("C++", r"(?<![a-z0-9_])c\+\+(?![a-z0-9_])"),
    ("C#", r"(?<![a-z0-9_])c#(?![a-z0-9_])"),
    ("JavaScript", r"\b(?:javascript|js)\b"),
    ("TypeScript", r"\b(?:typescript|ts)\b"),
    ("HTML5", r"\bhtml5?\b"),
    ("CSS3", r"\bcss3?\b"),
    ("SQL", r"\bsql\b"),
    ("MySQL", r"\bmysql\b"),
    ("PostgreSQL", r"\bpostgres(?:ql)?\b"),
    ("SQLite", r"\bsqlite3?\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Flask", r"\bflask\b"),
    ("Django", r"\bdjango\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("React", r"\breact(?:\.js)?\b"),
    ("Angular", r"\bangular\b"),
    ("Node.js", r"\bnode(?:\.js)?\b"),
    ("Express.js", r"\bexpress(?:\.js)?\b"),
    ("Spring Boot", r"\bspring\s*boot\b"),
    ("Bootstrap", r"\bbootstrap\b"),
    ("Tailwind CSS", r"\btailwind(?:\s*css)?\b"),
    ("Git", r"\bgit\b(?!hub|lab)"),
    ("GitHub", r"\bgithub\b"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes\b"),
    ("Linux", r"\blinux\b"),
    ("AWS", r"\b(?:aws|amazon web services)\b"),
    ("Azure", r"\bazure\b"),
    ("Google Cloud", r"\b(?:gcp|google cloud)\b"),
    ("REST API", r"\brest(?:ful)?\s*apis?\b"),
    ("Machine Learning", r"\bmachine\s*learning\b"),
    ("Deep Learning", r"\bdeep\s*learning\b"),
    ("Natural Language Processing", r"\b(?:nlp|natural language processing)\b"),
    ("Scikit-learn", r"\bscikit-learn\b|\bsklearn\b"),
    ("Pandas", r"\bpandas\b"),
    ("NumPy", r"\bnumpy\b"),
    ("TensorFlow", r"\btensorflow\b"),
    ("PyTorch", r"\bpytorch\b"),
    ("Matplotlib", r"\bmatplotlib\b"),
    ("Chart.js", r"\bchart\.js\b"),
    ("Power BI", r"\bpower\s*bi\b"),
    ("Tableau", r"\btableau\b"),
    ("Excel", r"\b(?:ms\s*)?excel\b"),
    ("Selenium", r"\bselenium\b"),
    ("Pytest", r"\bpytest\b"),
    ("JUnit", r"\bjunit\b"),
    ("Manual Testing", r"\bmanual\s*testing\b"),
    ("Automated Testing", r"\bautomation\s*testing\b|\bautomated\s*testing\b"),
    ("Data Structures", r"\bdata\s*structures\b|\bdsa\b"),
    ("Algorithms", r"\balgorithms\b"),
    ("Object-Oriented Programming", r"\boops?\b|\bobject[\s-]oriented\s*programming\b"),
    ("DBMS", r"\bdbms\b|\bdatabase\s*management\b"),
    ("Operating Systems", r"\boperating\s*systems\b"),
    ("Computer Networks", r"\bcomputer\s*networks\b"),
    ("Data Analysis", r"\bdata\s*analys[ie]s\b|\bdata\s*analytics\b"),
    ("Statistics", r"\bstatistics\b|\bstatistical\b"),
]

SOFT_SKILL_PATTERNS: List[Tuple[str, str]] = [
    ("Communication", r"\bcommunication\b|\bverbal\b|\bwritten\b"),
    ("Teamwork", r"\bteamwork\b|\bteam\s*player\b"),
    ("Leadership", r"\bleadership\b|\bled\s+a\s+team\b"),
    ("Problem Solving", r"\bproblem[\s-]solving\b"),
    ("Critical Thinking", r"\bcritical\s*thinking\b"),
    ("Time Management", r"\btime\s*management\b"),
    ("Adaptability", r"\badaptability\b|\badaptable\b"),
    ("Collaboration", r"\bcollaboration\b|\bcollaborative\b"),
    ("Presentation", r"\bpresentation\b|\bpublic\s*speaking\b"),
    ("Analytical Thinking", r"\banalytical\s*(?:thinking|skills)\b"),
    ("Project Management", r"\bproject\s*management\b"),
    ("Creativity", r"\bcreativity\b|\bcreative\b"),
    ("Attention to Detail", r"\battention\s*to\s*detail\b"),
]


class NLPSkillService:
    """Extracts and categorizes technical and soft skills from resume text."""

    @staticmethod
    def get_status() -> Dict[str, str | bool]:
        """Report readiness status of the NLP skill extraction module."""
        return {
            "implemented": True,
            "target_stage": "Stage 5",
            "message": "Text-processing skill extraction (technical & soft skills) is active.",
        }

    @staticmethod
    def extract_skills(raw_text: str) -> Dict[str, List[str]]:
        """
        Extract normalized technical and soft skills from extracted resume text.

        Returns a dictionary with 'technical', 'soft', and 'all' skill lists.
        """
        if not raw_text:
            return {"technical": [], "soft": [], "all": []}

        lowered = raw_text.lower()
        technical_found: List[str] = []
        soft_found: List[str] = []

        for canonical, pattern in TECHNICAL_SKILL_PATTERNS:
            if re.search(pattern, lowered, flags=re.IGNORECASE):
                technical_found.append(canonical)

        for canonical, pattern in SOFT_SKILL_PATTERNS:
            if re.search(pattern, lowered, flags=re.IGNORECASE):
                soft_found.append(canonical)

        return {
            "technical": technical_found,
            "soft": soft_found,
            "all": technical_found + soft_found,
        }

    @staticmethod
    def extract_skills_for_storage(raw_text: str) -> List[Dict[str, str]]:
        """Return skills formatted as [{name, category}] for database & DashboardService."""
        skills = NLPSkillService.extract_skills(raw_text)
        formatted = [{"name": s, "category": "technical"} for s in skills["technical"]]
        formatted.extend({"name": s, "category": "soft"} for s in skills["soft"])
        return formatted
