import json

import pytest

from app import create_app
from models import JobRole, SkillRequirement, db
from services import DashboardService, JOB_DATASET_SOURCE, JobRoleService


@pytest.fixture
def app():
    application = create_app("testing")
    with application.app_context():
        yield application
        db.session.remove()
        db.drop_all()


def test_import_groups_roles_refreshes_samples_and_preserves_custom_roles(app, tmp_path):
    csv_path = tmp_path / "job_qualifications.csv"
    csv_path.write_text(
        "job_title,domain,experience_required,minimum_qualification,"
        "graduation_year_eligible,required_skills,preferred_skills\n"
        "Data Analyst,Data,0-1 years,B.E.,2025-2027,SQL | Python | REST APIs,Excel | SQL\n"
        "Data Analyst,Data,0-1 years,B.E.,2025-2027,Power BI,Tableau\n"
        "Manual Role,Software,0-1 years,B.Tech,2025-2027,Java,Git\n"
        "Graduate Developer,Software,0-1 years,B.Tech,2025-2027,Git | Java,Spring\n"
        "Graduate Developer,Software,0-1 years,B.Tech,2025-2027,Python,REST API\n",
        encoding="utf-8",
    )

    with app.app_context():
        manual_role = JobRole(
            title="Manual Role",
            source="Administrator",
            is_sample=False,
            required_skills_json=json.dumps(["Custom Skill"]),
        )
        db.session.add(manual_role)
        db.session.commit()

        assert JobRoleService.import_job_qualifications_csv(csv_path) == 2
        assert JobRoleService.import_job_qualifications_csv(csv_path) == 2

        data_analyst = JobRole.query.filter_by(title="Data Analyst").one()
        assert data_analyst.source == JOB_DATASET_SOURCE
        assert data_analyst.is_sample is False
        assert set(json.loads(data_analyst.required_skills_json)) == {
            "Power BI",
            "Python",
            "REST API",
            "SQL",
        }
        assert set(json.loads(data_analyst.preferred_skills_json)) == {
            "Excel",
            "Tableau",
        }
        assert SkillRequirement.query.filter_by(
            job_role_id=data_analyst.id,
            skill_name="REST API",
            requirement_level="required",
        ).count() == 1

        assert JobRole.query.filter_by(title="Graduate Developer").count() == 1
        assert JobRole.query.filter_by(title="Graduate Developer").one().source == JOB_DATASET_SOURCE
        assert JobRole.query.filter_by(title="Manual Role").one().source == "Administrator"
        assert "Graduate Developer" in {
            role["title"] for role in DashboardService.get_supported_job_roles()
        }
        assert json.loads(
            JobRole.query.filter_by(title="Manual Role").one().required_skills_json
        ) == ["Custom Skill"]


def test_import_rejects_csv_missing_required_columns(app, tmp_path):
    csv_path = tmp_path / "invalid.csv"
    csv_path.write_text("job_title,required_skills\nDeveloper,Python\n", encoding="utf-8")

    with app.app_context(), pytest.raises(ValueError, match="missing required columns"):
        JobRoleService.import_job_qualifications_csv(csv_path)
