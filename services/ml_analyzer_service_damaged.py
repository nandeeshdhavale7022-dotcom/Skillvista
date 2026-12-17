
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
from services.semantic_matching_service import semantic_service


# Semantic matching thresholds
SEMANTIC_PARTIAL_THRESHOLD = 0.42
SENTENCE_TRANSFORMER_THRESHOLD = 0.68

# Short domain context descriptors used by TF-IDF semantic similarity
SKILL_CONTEXT_DESCRIPTORS: Dict[str, str] 