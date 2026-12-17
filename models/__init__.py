from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.student import Student  # noqa: E402
from models.resume import Resume  # noqa: E402
from models.job_role import JobRole  # noqa: E402
from models.skill import Skill  # noqa: E402
from models.skill_requirement import SkillRequirement  # noqa: E402
from models.skill_gap_analysis import SkillGapAnalysis  # noqa: E402
from models.skill_match_result import SkillMatchResult  # noqa: E402
from models.analysis_result import AnalysisResult  # noqa: E402
from models.contact_message import ContactMessage  # noqa: E402
from models.recommendation import Recommendation  # noqa: E402
from models.learning_roadmap import LearningRoadmap  # noqa: E402
from models.dataset_file import DatasetFile  # noqa: E402
from models.dataset_column_mapping import DatasetColumnMapping  # noqa: E402
from models.dataset_analysis import DatasetAnalysis  # noqa: E402

__all__ = [
    "db",
    "Student",
    "Resume",
    "JobRole",
    "Skill",
    "SkillRequirement",
    "SkillGapAnalysis",
    "SkillMatchResult",
    "AnalysisResult",
    "ContactMessage",
    "Recommendation",
    "LearningRoadmap",
    "DatasetFile",
    "DatasetColumnMapping",
    "DatasetAnalysis",
]
