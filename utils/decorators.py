from functools import wraps
from flask import abort, flash, g, redirect, request, session, url_for

from models import Student, db


def get_current_student() -> Student | None:
    """Load the currently authenticated student from the session, if valid."""
    student_id = session.get("student_id")
    if not student_id:
        return None
    student = db.session.get(Student, student_id)
    if not student or not student.is_active:
        session.clear()
        return None
    return student


def login_required(view_func):
    """Ensure a route is accessible only to authenticated students."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        student = get_current_student()
        if student is None:
            flash("Please log in to access this page.", "warning")
            next_path = request.path
            return redirect(url_for("auth.login", next=next_path))
        g.current_student = student
        return view_func(*args, **kwargs)

    return wrapped_view


def admin_required(view_func):
    """Ensure a route is accessible only to authenticated administrator accounts."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        student = get_current_student()
        if student is None:
            flash("Please log in with an administrator account to access this action.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        g.current_student = student
        if not student.is_admin:
            abort(403)
        return view_func(*args, **kwargs)

    return wrapped_view


def guest_only(view_func):
    """Redirect authenticated students away from guest-only pages like login/register."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if get_current_student() is not None:
            return redirect(url_for("dashboard.index"))
        return view_func(*args, **kwargs)

    return wrapped_view
