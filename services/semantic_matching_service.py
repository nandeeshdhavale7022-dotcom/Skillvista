
"""Semantic skill matching using Sentence Transformers."""

from typing import Dict, List, Optional, Tuple

import torch
from sentence_transformers import SentenceTransformer, util


class SemanticMatchingService:
    """Finds semantically related skills using pretrained embeddings."""

    MODEL_NAME = "all-MiniLM-L6-v2"

    def __init__(self):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = SentenceTransformer(
            self.MODEL_NAME,
            device=self.device
        )

    @staticmethod
    def _prepare_skill(skill: str) -> str:
        """Normalize skill text before embedding."""
        return " ".join(str(skill).strip().lower().split())

    def find_best_match(
        self,
        required_skill: str,
        resume_skills: List[str]
    ) -> Tuple[Optional[str], float]:

        required = self._prepare_skill(required_skill)

        candidates = [
            self._prepare_skill(skill)
            for skill in resume_skills
            if skill and self._prepare_skill(skill)
        ]

        if not required or not candidates:
            return None, 0.0

        # Generate embeddings
        embeddings = self.model.encode(
            [required] + candidates,
            convert_to_tensor=True,
            normalize_embeddings=True
        )

        required_embedding = embeddings[0]
        candidate_embeddings = embeddings[1:]

        # Calculate cosine similarity
        scores = util.cos_sim(
            required_embedding,
            candidate_embeddings
        )[0]

        best_index = int(torch.argmax(scores).item())
        best_score = float(scores[best_index].item())

        return resume_skills[best_index], round(best_score, 4)

    def get_status(self) -> Dict[str, str]:
        return {
            "model": self.MODEL_NAME,
            "device": self.device,
            "status": "loaded"
        }


# Load one reusable model instance
semantic_service = SemanticMatchingService()
