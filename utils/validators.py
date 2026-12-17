import re
from typing import Iterable, Tuple

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_ALLOWED_REGEX = re.compile(r"^\+?[\d\s\-()]{10,20}$")


def validate_email(email: str) -> Tuple[bool, str]:
    """Validate email format."""
    cleaned = (email or "").strip()
    if not cleaned:
        return False, "Email address is required."
    if not EMAIL_REGEX.match(cleaned):
        return False, "Please enter a valid email address."
    return True, ""


def validate_phone(phone: str, required: bool = True) -> Tuple[bool, str, str]:
    """Validate phone number format and return normalized value."""
    cleaned = (phone or "").strip()
    if not cleaned:
        if required:
            return False, "", "Phone number is required."
        return True, "", ""
    if not PHONE_ALLOWED_REGEX.match(cleaned):
        return False, cleaned, "Please enter a valid phone number (10 to 15 digits)."
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 10 or len(digits) > 15:
        return False, cleaned, "Phone number must contain between 10 and 15 digits."
    return True, cleaned, ""


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Validate minimum password complexity rules."""
    if not password:
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return False, "Password must contain at least one letter and one number."
    return True, ""


def validate_cgpa(raw_value: str) -> Tuple[bool, float | None, str]:
    """Validate optional CGPA value on a 0.0 - 10.0 scale."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        return True, None, ""
    try:
        cgpa = float(cleaned)
    except ValueError:
        return False, None, "CGPA must be a valid decimal number."
    if cgpa < 0.0 or cgpa > 10.0:
        return False, None, "CGPA must be between 0.0 and 10.0."
    return True, round(cgpa, 2), ""


def validate_graduation_year(raw_value: str, required: bool = False) -> Tuple[bool, int | None, str]:
    """Validate graduation year."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        if required:
            return False, None, "Graduation year is required."
        return True, None, ""
    try:
        year = int(cleaned)
    except ValueError:
        return False, None, "Graduation year must be a valid 4-digit year."
    if year < 2000 or year > 2035:
        return False, None, "Graduation year must be between 2000 and 2035."
    return True, year, ""


def allowed_resume_file(filename: str, allowed_extensions: Iterable[str]) -> bool:
    """Check whether the uploaded filename has an allowed extension."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in {e.lower() for e in allowed_extensions}
