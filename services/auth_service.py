from typing import Mapping, Tuple
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from models import Student, db
from utils.validators import (
    validate_cgpa,
    validate_email,
    validate_graduation_year,
    validate_password_strength,
    validate_phone,
)


class AuthService:
    """Handles student registration, authentication, password recovery, and profile updates."""

    @staticmethod
    def register_student(
        full_name: str,
        email: str,
        phone: str,
        college_name: str,
        degree: str,
        department: str,
        graduation_year_raw: str,
        password: str,
        confirm_password: str,
        admin_emails: set[str] | None = None,
    ) -> Tuple[bool, Student | None, str]:
        """Validate inputs and register a new student account."""
        cleaned_name = (full_name or "").strip()
        cleaned_email = (email or "").strip().lower()
        cleaned_college = (college_name or "").strip()
        cleaned_degree = (degree or "").strip()
        cleaned_department = (department or "").strip()

        if len(cleaned_name) < 2:
            return False, None, "Full name must be at least 2 characters."

        is_valid_email, email_err = validate_email(cleaned_email)
        if not is_valid_email:
            return False, None, email_err

        is_valid_phone, cleaned_phone, phone_err = validate_phone(phone, required=True)
        if not is_valid_phone:
            return False, None, phone_err

        if len(cleaned_college) < 2:
            return False, None, "College name is required (at least 2 characters)."

        if len(cleaned_degree) < 2:
            return False, None, "Degree is required."

        if len(cleaned_department) < 2:
            return False, None, "Department / Branch is required."

        is_valid_year, grad_year, year_err = validate_graduation_year(
            graduation_year_raw, required=True
        )
        if not is_valid_year:
            return False, None, year_err

        is_valid_pwd, pwd_err = validate_password_strength(password)
        if not is_valid_pwd:
            return False, None, pwd_err

        if password != confirm_password:
            return False, None, "Passwords do not match."

        existing = Student.query.filter_by(email=cleaned_email).first()
        if existing is not None:
            return False, None, "An account with this email address already exists."

        student = Student(
            full_name=cleaned_name,
            email=cleaned_email,
            phone=cleaned_phone,
            college_name=cleaned_college,
            degree=cleaned_degree,
            department=cleaned_department,
            graduation_year=grad_year,
            is_admin=bool(admin_emails and cleaned_email in admin_emails),
        )
        student.set_password(password)

        db.session.add(student)
        db.session.commit()
        return True, student, "Account created successfully! Please log in to continue."

    @staticmethod
    def authenticate_student(email: str, password: str) -> Tuple[bool, Student | None, str]:
        """Verify email and password credentials."""
        cleaned_email = (email or "").strip().lower()
        is_valid_email, email_err = validate_email(cleaned_email)
        if not is_valid_email:
            return False, None, email_err

        if not password:
            return False, None, "Password is required."

        student = Student.query.filter_by(email=cleaned_email).first()
        if student is None or not student.check_password(password):
            return False, None, "Invalid email address or password."

        if not student.is_active:
            return False, None, "This account is inactive."

        return True, student, "Login successful."

    @staticmethod
    def is_email_service_configured(config: Mapping) -> bool:
        """Check whether SMTP outbound email settings are configured."""
        return bool(
            (config.get("MAIL_SERVER") or "").strip()
            and (config.get("MAIL_USERNAME") or "").strip()
            and (config.get("MAIL_PASSWORD") or "").strip()
        )

    @staticmethod
    def generate_reset_token(email: str, secret_key: str) -> str:
        """Generate a signed time-limited password reset token."""
        serializer = URLSafeTimedSerializer(secret_key)
        return serializer.dumps(email, salt="skillvista-password-reset")

    @staticmethod
    def verify_reset_token(token: str, secret_key: str, max_age_seconds: int = 1800) -> str | None:
        """Verify a password reset token and return the embedded email if valid."""
        serializer = URLSafeTimedSerializer(secret_key)
        try:
            return serializer.loads(
                token, salt="skillvista-password-reset", max_age=max_age_seconds
            )
        except (SignatureExpired, BadSignature):
            return None

    @staticmethod
    def update_profile(
        student: Student,
        full_name: str,
        phone: str = "",
        college_name: str = "",
        degree: str = "",
        department: str = "",
        graduation_year_raw: str = "",
        cgpa_raw: str = "",
        target_role: str = "",
    ) -> Tuple[bool, str]:
        """Update academic and career profile fields for a student."""
        cleaned_name = (full_name or "").strip()
        if len(cleaned_name) < 2:
            return False, "Full name must be at least 2 characters."

        is_valid_phone, cleaned_phone, phone_err = validate_phone(phone, required=False)
        if not is_valid_phone:
            return False, phone_err

        is_valid_year, grad_year, year_err = validate_graduation_year(graduation_year_raw)
        if not is_valid_year:
            return False, year_err

        is_valid_cgpa, cgpa, cgpa_err = validate_cgpa(cgpa_raw)
        if not is_valid_cgpa:
            return False, cgpa_err

        student.full_name = cleaned_name
        student.phone = cleaned_phone or None
        student.college_name = (college_name or "").strip() or None
        student.degree = (degree or "").strip() or None
        student.department = (department or "").strip() or None
        student.graduation_year = grad_year
        student.cgpa = cgpa
        student.target_role = (target_role or "").strip() or None

        db.session.commit()
        return True, "Profile updated successfully."

    @staticmethod
    def update_settings(
        student: Student,
        email_notifications: bool,
        current_password: str = "",
        new_password: str = "",
        confirm_new_password: str = "",
    ) -> Tuple[bool, str]:
        """Update notification preferences and optionally change the password."""
        student.email_notifications = bool(email_notifications)

        if current_password or new_password or confirm_new_password:
            if not student.check_password(current_password):
                return False, "Current password is incorrect."
            is_valid_pwd, pwd_err = validate_password_strength(new_password)
            if not is_valid_pwd:
                return False, pwd_err
            if new_password != confirm_new_password:
                return False, "New passwords do not match."
            student.set_password(new_password)

        db.session.commit()
        return True, "Account settings saved successfully."
