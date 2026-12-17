import io
import re
from xml.sax.saxutils import escape

from flask import Blueprint, flash, g, render_template, request, send_file
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer
from werkzeug.utils import secure_filename

from utils.decorators import login_required

resume_builder_bp = Blueprint("resume_builder", __name__)

MAX_ENTRIES = 8
SINGLE_FIELD_LIMITS = {
    "full_name": 120,
    "headline": 160,
    "email": 150,
    "phone": 25,
    "location": 160,
    "linkedin": 240,
    "portfolio": 240,
    "summary": 1200,
    "skills": 1800,
}
ENTRY_FIELDS = {
    "experience": {
        "title": ("Job title", 120),
        "company": ("Company", 160),
        "dates": ("Dates", 80),
        "details": ("Description", 700),
    },
    "education": {
        "degree": ("Degree or program", 160),
        "institution": ("School or institution", 180),
        "dates": ("Dates", 80),
        "details": ("Details", 500),
    },
    "projects": {
        "name": ("Project name", 160),
        "link": ("Project link", 240),
        "details": ("Description", 700),
    },
    "certifications": {
        "name": ("Certification", 160),
        "issuer": ("Issuing organization", 180),
        "date": ("Date", 80),
    },
}


def _blank_form_data() -> dict[str, str]:
    return {field: "" for field in SINGLE_FIELD_LIMITS}


def _blank_entries() -> dict[str, list[dict[str, str]]]:
    return {
        section: [{field: "" for field in fields}]
        for section, fields in ENTRY_FIELDS.items()
    }


def _collect_form_data():
    errors = []
    form_data = {}

    for field, max_length in SINGLE_FIELD_LIMITS.items():
        value = (request.form.get(field) or "").strip()
        if len(value) > max_length:
            errors.append(f"{field.replace('_', ' ').capitalize()} is too long.")
        form_data[field] = value[:max_length]

    if not form_data["full_name"]:
        errors.append("Enter your name to create a resume.")
    if form_data["email"] and not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+", form_data["email"]
    ):
        errors.append("Enter a valid email address.")

    entries = {}
    for section, fields in ENTRY_FIELDS.items():
        values_by_field = {
            field: request.form.getlist(f"{section}_{field}") for field in fields
        }
        row_count = max((len(values) for values in values_by_field.values()), default=0)
        if row_count > MAX_ENTRIES:
            errors.append(f"Add no more than {MAX_ENTRIES} {section} entries.")

        section_entries = []
        for index in range(min(row_count, MAX_ENTRIES)):
            entry = {}
            for field, (_, max_length) in fields.items():
                values = values_by_field[field]
                value = (values[index] if index < len(values) else "").strip()
                if len(value) > max_length:
                    errors.append(
                        f"{fields[field][0]} in {section} is too long."
                    )
                entry[field] = value[:max_length]
            if any(entry.values()):
                section_entries.append(entry)
        entries[section] = section_entries or _blank_entries()[section]

    return form_data, entries, errors


def _pdf_text(value: str) -> str:
    return escape(value).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")


def _make_resume_pdf(form_data, entries) -> io.BytesIO:
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.72 * inch,
        leftMargin=0.72 * inch,
        topMargin=0.62 * inch,
        bottomMargin=0.62 * inch,
        title=f"{form_data['full_name']} - Resume",
        author=form_data["full_name"],
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="ResumeName",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#172033"),
            alignment=TA_CENTER,
            spaceAfter=3,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ResumeHeadline",
            parent=styles["Normal"],
            fontSize=10.5,
            leading=14,
            textColor=colors.HexColor("#315a9b"),
            alignment=TA_CENTER,
            spaceAfter=7,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ResumeContact",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#475569"),
            alignment=TA_CENTER,
            spaceAfter=12,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ResumeSection",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=13,
            textColor=colors.HexColor("#23416b"),
            spaceBefore=11,
            spaceAfter=5,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ResumeEntry",
            parent=styles["BodyText"],
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#263448"),
            spaceAfter=3,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ResumeDetails",
            parent=styles["BodyText"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#526174"),
            spaceAfter=6,
        )
    )

    story = [
        Paragraph(_pdf_text(form_data["full_name"]), styles["ResumeName"]),
    ]
    if form_data["headline"]:
        story.append(Paragraph(_pdf_text(form_data["headline"]), styles["ResumeHeadline"]))

    contact_details = [
        form_data["email"],
        form_data["phone"],
        form_data["location"],
        form_data["linkedin"],
        form_data["portfolio"],
    ]
    contact_line = "  |  ".join(_pdf_text(value) for value in contact_details if value)
    if contact_line:
        story.append(Paragraph(contact_line, styles["ResumeContact"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 2))

    def add_section(title):
        story.append(Paragraph(title.upper(), styles["ResumeSection"]))

    if form_data["summary"]:
        add_section("Profile")
        story.append(Paragraph(_pdf_text(form_data["summary"]), styles["ResumeDetails"]))

    if form_data["skills"]:
        skills = [
            item.strip()
            for item in re.split(r"[,;\n]+", form_data["skills"])
            if item.strip()
        ]
        if skills:
            add_section("Skills")
            story.append(
                Paragraph(_pdf_text("  •  ".join(skills)), styles["ResumeDetails"])
            )

    section_settings = (
        ("experience", "Experience", ("title", "company", "dates", "details")),
        ("projects", "Projects", ("name", "link", "details")),
        ("education", "Education", ("degree", "institution", "dates", "details")),
        ("certifications", "Certifications", ("name", "issuer", "date")),
    )
    for section, title, fields in section_settings:
        populated_entries = [
            entry for entry in entries[section] if any(entry.values())
        ]
        if not populated_entries:
            continue
        add_section(title)
        for entry in populated_entries:
            title_parts = [
                entry[field]
                for field in fields[:2]
                if entry.get(field)
            ]
            metadata = [
                entry[field]
                for field in fields[2:]
                if entry.get(field) and field != "details"
            ]
            detail = entry.get("details", "")
            entry_story = []
            if title_parts:
                entry_story.append(
                    Paragraph(
                        "<b>" + " — ".join(_pdf_text(part) for part in title_parts) + "</b>",
                        styles["ResumeEntry"],
                    )
                )
            if metadata:
                entry_story.append(
                    Paragraph(" | ".join(_pdf_text(part) for part in metadata), styles["ResumeDetails"])
                )
            if detail:
                entry_story.append(Paragraph(_pdf_text(detail), styles["ResumeDetails"]))
            if entry_story:
                story.append(KeepTogether(entry_story))

    document.build(story)
    buffer.seek(0)
    return buffer


@resume_builder_bp.route("/resume-builder", methods=["GET", "POST"])
@login_required
def index():
    """Build a resume from manually entered details and download it as a PDF."""
    if request.method == "GET":
        return render_template(
            "resume_builder/index.html",
            form_data=_blank_form_data(),
            entries=_blank_entries(),
        )

    form_data, entries, errors = _collect_form_data()
    if errors:
        for error in errors:
            flash(error, "danger")
        return (
            render_template(
                "resume_builder/index.html",
                form_data=form_data,
                entries=entries,
            ),
            400,
        )

    pdf_buffer = _make_resume_pdf(form_data, entries)
    safe_name = secure_filename(form_data["full_name"]) or "student"
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{safe_name}_resume.pdf",
    )
