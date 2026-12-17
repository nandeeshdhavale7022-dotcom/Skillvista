# AI-Powered Placement Skill Gap Analyzer and Career Readiness Recommendation System

A full-stack Python Flask web application designed to analyze student resumes, evaluate placement readiness against target job roles, identify skill gaps, generate personalized learning roadmaps, and build downloadable PDF resumes.

> **Current Milestone:** Stage 8 — SkillVista Intelligent Data Analytics (admin-protected CSV upload, schema-agnostic column mapping, Pandas/NumPy skill & role analytics, data quality diagnostics, separate cleaned CSV copy, and anonymized student skill-gap analytics).

---

## Technology Stack

- **Frontend:** Flask templates for existing pages; React, TypeScript, Vite for the standalone analytics dashboard
- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask Blueprints, Werkzeug Security
- **Database:** SQLite (initial stage)
- **Production Database:** PostgreSQL via `DATABASE_URL` or `POSTGRES_URL`
- **ML & Data Analytics (Active in Stage 6):** Scikit-learn, Pandas, NumPy
- **Resume Processing (Active in Stage 5):** PyPDF2, python-docx
- **Resume PDF Generation:** ReportLab
- **Validation & Security:** Flask-WTF (CSRF protection), Werkzeug password hashing

---

## Project Structure

```text
AI IDA/
├── app.py                     # Application factory and entry point
├── config.py                  # Environment-aware Flask configuration
├── .env.example               # Backend environment variable template
├── requirements.txt           # Python dependencies
├── README.md                  # Project documentation
├── .gitignore                 # Git ignore rules
├── models/                    # SQLAlchemy database models
│   ├── __init__.py
│   ├── student.py             # Student account & academic profile
│   ├── resume.py              # Uploaded resume metadata & extracted text
│   ├── job_role.py            # Target career/job roles
│   ├── skill.py               # Skills taxonomy (dataset-agnostic)
│   ├── analysis_result.py     # Readiness & skill gap analysis records
│   ├── recommendation.py      # Career role recommendations
│   └── learning_roadmap.py    # Personalized learning roadmap items
├── routes/                    # Modular Flask Blueprints
│   ├── __init__.py
│   ├── main.py                # Home & landing routes
│   ├── auth.py                # Login, registration & logout
│   ├── dashboard.py           # Student dashboard
│   ├── analyzer.py            # Resume analyzer & skill gap analysis
│   ├── recommendations.py     # Career recommendations & learning roadmap
│   ├── profile.py             # Profile & account settings
│   └── resume_builder.py      # Manual resume creation and PDF downloads
├── services/                  # Business logic & AI/ML architecture stubs
│   ├── __init__.py
│   ├── auth_service.py
│   ├── resume_parser_service.py
│   ├── nlp_skill_service.py
│   ├── ml_analyzer_service.py
│   ├── essential_skills_pca_service.py
│   └── recommendation_service.py
├── utils/                     # Reusable helpers, validators & decorators
│   ├── __init__.py
│   ├── decorators.py
│   ├── file_helpers.py
│   └── validators.py
├── templates/                 # Jinja2 HTML5 templates
│   ├── base.html
│   ├── home.html
│   ├── partials/
│   ├── auth/
│   ├── dashboard/
│   ├── analyzer/
│   ├── resume_builder/
│   ├── recommendations/
│   ├── profile/
│   └── errors/
├── static/                    # Frontend assets
│   ├── css/style.css
│   ├── js/main.js
│   ├── js/charts.js
│   └── images/logo.svg
├── frontend/                  # Separate React + TypeScript analytics frontend
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
├── uploads/                   # Uploaded student resumes
├── dataset/                   # Job qualifications and skill configuration data
│   ├── engineering_fresher_job_qualifications.csv
│   └── essential_skills_standardized.csv
└── tests/                     # Automated pytest test suite
    ├── __init__.py
    └── test_stage1.py
```

---

## Deploying the Flask app to Vercel

The Flask app needs a persistent PostgreSQL database on Vercel; its local SQLite file is not writable or durable in serverless functions.

1. Select the repository root containing `app.py` as the Vercel project root.
2. Create or connect a managed PostgreSQL database, such as Vercel Postgres or Neon.
3. Add its connection string to the Vercel project as `POSTGRES_URL` or `DATABASE_URL` for the environments you deploy.
4. Redeploy the project.

The app accepts standard `postgres://` and `postgresql://` connection strings and uses the Psycopg 3 driver. Resume file uploads currently use local storage, so configure persistent object storage before relying on uploaded files in production.

## Setup & Run (Windows PowerShell)

1. **Create a virtual environment:**
   ```powershell
   python -m venv .venv
   ```

2. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Install and build the analytics frontend:**
   ```powershell
   npm --prefix frontend install
   npm --prefix frontend run build
   ```

5. **Create your local backend environment file:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Keep `.env` private and replace `SECRET_KEY` before deploying. The frontend also has `frontend/.env.example` for browser-safe public settings; never put secrets in it.

6. **Run the Flask application:**
   ```powershell
   python app.py
   ```

7. **Run tests:**
   ```powershell
   pytest -v
   ```

8. **Promote an administrator account (optional for CSV dataset management):**
   ```powershell
   flask --app app make-admin
   ```
   Or set `ADMIN_EMAILS=admin@college.edu` before starting Flask.

Open `http://127.0.0.1:5000` in your browser.

After logging in, open **Intelligent Data Analytics** and choose **Open React Analytics**. The production frontend is served by Flask at `/analytics-app`; its requests use the same session and CSRF-protected analytics endpoints. For frontend development, run `npm --prefix frontend run dev` in a second terminal and open the Vite URL printed in the terminal. Vite proxies backend routes to Flask at `127.0.0.1:5000`.

The React analytics page also shows a separate PCA analysis of `dataset/essential_skills_standardized.csv`. It uses occupation-level `IM` (Importance) ratings, excludes suppressed or not-relevant rows, imputes missing occupation/skill ratings with the skill median, standardizes each skill, and reports the first two principal components. This supplementary analysis does not replace the active placement dataset.

## Job Qualifications Dataset

`dataset/engineering_fresher_job_qualifications.csv` is imported into the job-role catalog on application startup. Its required and preferred skills power the existing skill-gap analysis and role recommendations. Records with the same job title are grouped into a single target role; existing administrator-created roles are left unchanged. The source data is synthetic and does not represent live vacancies.

Set `JOB_QUALIFICATIONS_CSV` in `.env` to use a different CSV with the required columns, set `IMPORT_JOB_QUALIFICATIONS=false` to disable role import, or set `LOAD_BUNDLED_ANALYTICS_DATASET=false` to disable loading it as the initial analytics dataset. The bundled CSV is loaded only when no other dataset is active; administrator uploads remain active and are not replaced. Administrators can also upload a different CSV from Intelligent Data Analytics.
