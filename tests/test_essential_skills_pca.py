import pandas as pd
import pytest

from services import EssentialSkillsPcaService


def _write_sample_csv(path):
    rows = [
        ("11-1001", "Role A", "Skill A", "IM", "0", "N", ""),
        ("11-1001", "Role A", "Skill B", "IM", "3", "N", ""),
        ("11-1001", "Role A", "Skill C", "IM", "1", "N", ""),
        ("11-1001", "Role A", "Skill A", "LV", "100", "N", ""),
        ("11-1002", "Role B", "Skill A", "IM", "1", "N", ""),
        ("11-1002", "Role B", "Skill B", "IM", "2", "N", "Y"),
        ("11-1002", "Role B", "Skill C", "IM", "2", "N", ""),
        ("11-1003", "Role C", "Skill A", "IM", "2", "N", ""),
        ("11-1003", "Role C", "Skill B", "IM", "1", "N", ""),
        ("11-1003", "Role C", "Skill C", "IM", "3", "N", ""),
        ("11-1004", "Role D", "Skill A", "IM", "3", "Y", ""),
        ("11-1004", "Role D", "Skill B", "IM", "0", "N", ""),
        ("11-1004", "Role D", "Skill C", "IM", "4", "N", ""),
    ]
    columns = [
        "O*NET-SOC Code",
        "Title",
        "Element Name",
        "Scale ID",
        "Data Value",
        "Recommend Suppress",
        "Not Relevant",
    ]
    pd.DataFrame(rows, columns=columns).to_csv(path, index=False)


def test_pca_uses_importance_rows_and_reports_components(tmp_path):
    csv_path = tmp_path / "essential_skills.csv"
    _write_sample_csv(csv_path)

    result = EssentialSkillsPcaService.analyze(csv_path)

    assert result["available"] is True
    assert result["occupation_count"] == 4
    assert result["skill_count"] == 3
    assert result["unique_skills"] == ["Skill A", "Skill B", "Skill C"]
    assert result["imputed_cells"] == 2
    assert len(result["components"]) == 2
    assert result["components"][0]["name"] == "PC1"
    assert result["components"][1]["name"] == "PC2"
    assert result["total_variance_explained_percent"] > 0
    assert all(
        len(component["top_skill_loadings"]) == 3
        for component in result["components"]
    )
    assert all(
        len(component["highest_scoring_occupations"]) == 4
        for component in result["components"]
    )


def test_pca_rejects_csv_missing_required_columns(tmp_path):
    csv_path = tmp_path / "incomplete.csv"
    csv_path.write_text("Title,Skill\nRole A,Skill A\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing required columns"):
        EssentialSkillsPcaService.analyze(csv_path)
