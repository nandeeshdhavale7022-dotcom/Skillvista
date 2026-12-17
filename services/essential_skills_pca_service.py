"""Principal component analysis for the bundled occupation skill ratings."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler


class EssentialSkillsPcaService:
    """Analyze O*NET importance ratings as occupation-by-skill PCA features."""

    REQUIRED_COLUMNS = {
        "O*NET-SOC Code",
        "Title",
        "Element Name",
        "Scale ID",
        "Data Value",
        "Recommend Suppress",
        "Not Relevant",
    }

    @staticmethod
    def analyze(file_path: str | Path) -> dict[str, Any]:
        """Compute two principal components from usable importance (IM) ratings."""
        source_path = Path(file_path)
        if not source_path.is_file():
            raise FileNotFoundError(
                f"Bundled essential-skills dataset was not found: {source_path}"
            )

        try:
            dataframe = pd.read_csv(
                source_path,
                dtype=str,
                keep_default_na=False,
                encoding="utf-8-sig",
            )
        except (UnicodeDecodeError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            raise ValueError(f"Unable to read essential-skills CSV: {exc}") from exc

        missing_columns = EssentialSkillsPcaService.REQUIRED_COLUMNS.difference(
            dataframe.columns
        )
        if missing_columns:
            raise ValueError(
                "Essential-skills CSV is missing required columns: "
                + ", ".join(sorted(missing_columns))
            )

        scale_ids = dataframe["Scale ID"].str.strip().str.upper()
        suppress_flags = dataframe["Recommend Suppress"].str.strip().str.upper()
        relevant_flags = dataframe["Not Relevant"].str.strip().str.upper()
        importance = dataframe.loc[
            scale_ids.eq("IM")
            & ~suppress_flags.eq("Y")
            & ~relevant_flags.eq("Y")
        ].copy()
        importance["Data Value"] = pd.to_numeric(
            importance["Data Value"], errors="coerce"
        )
        importance = importance.dropna(
            subset=["O*NET-SOC Code", "Title", "Element Name", "Data Value"]
        )
        if importance.empty:
            raise ValueError("Essential-skills CSV has no usable importance ratings.")

        matrix = importance.pivot_table(
            index=["O*NET-SOC Code", "Title"],
            columns="Element Name",
            values="Data Value",
            aggfunc="mean",
        )
        matrix = matrix.dropna(axis=1, how="all")
        matrix = matrix.loc[:, matrix.nunique(dropna=True) > 1]
        if matrix.shape[0] < 2 or matrix.shape[1] < 2:
            raise ValueError(
                "PCA requires at least two occupations and two varying skill features."
            )

        imputed_cells = int(matrix.isna().sum().sum())
        values = SimpleImputer(strategy="median").fit_transform(matrix)
        standardized_values = StandardScaler().fit_transform(values)
        pca = PCA(n_components=2)
        scores = pca.fit_transform(standardized_values)

        skill_names = [str(column) for column in matrix.columns]
        occupation_titles = matrix.index.get_level_values("Title").tolist()
        components = []
        for component_index, component_values in enumerate(pca.components_):
            strongest_indices = np.argsort(np.abs(component_values))[::-1][:5]
            top_occupations = np.argsort(scores[:, component_index])[-5:][::-1]
            components.append(
                {
                    "name": f"PC{component_index + 1}",
                    "explained_variance_percent": round(
                        float(pca.explained_variance_ratio_[component_index] * 100), 2
                    ),
                    "top_skill_loadings": [
                        {
                            "name": skill_names[index],
                            "loading": round(float(component_values[index]), 4),
                        }
                        for index in strongest_indices
                    ],
                    "highest_scoring_occupations": [
                        {
                            "title": str(occupation_titles[index]),
                            "score": round(float(scores[index, component_index]), 3),
                        }
                        for index in top_occupations
                    ],
                }
            )

        return {
            "available": True,
            "source_filename": source_path.name,
            "rating_scale": "Importance (IM)",
            "occupation_count": int(matrix.shape[0]),
            "skill_count": int(matrix.shape[1]),
            "unique_skills": skill_names,
            "imputed_cells": imputed_cells,
            "total_variance_explained_percent": round(
                float(pca.explained_variance_ratio_.sum() * 100), 2
            ),
            "components": components,
        }
