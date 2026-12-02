import os
import re
import secrets
import uuid
from datetime import date, datetime
from functools import wraps
from flask import current_app, flash, redirect, request, session, url_for
from werkzeug.utils import secure_filename


JOB_CATEGORIES = [
    "Software Development",
    "Data & Analytics",
    "DevOps & Cloud",
    "Design & UI/UX",
    "Marketing",
    "Finance",
    "Human Resources",
    "Operations",
]

JOB_TYPES = [
    "Full-Time",
    "Part-Time",
    "Remote",
    "Internship",
    "Contract",
]

APPLICATION_STATUSES = [
    "Applied",
    "Shortlisted",
    "Rejected",
    "Selected",
]

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(email: str) -> bool:
    """Validate basic email format."""
    return bool(email and EMAIL_REGEX.match(email.strip()))


def allowed_resume_file(filename: str) -> bool:
    """Check whether the uploaded file has an allowed resume extension."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_RESUME_EXTENSIONS"]


def save_resume_file(file_storage, upload_folder: str) -> str:
    """Validate and save an uploaded resume file, returning the stored filename."""
    if not file_storage or not file_storage.filename:
        raise ValueError("Please select a resume file to upload.")

    original_name = secure_filename(file_storage.filename)
    if not original_name or not allowed_resume_file(original_name):
        raise ValueError("Invalid resume format. Allowed types: PDF, DOC, DOCX.")

    os.makedirs(upload_folder, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:12]}_{original_name}"
    dest_path = os.path.join(upload_folder, unique_name)
    file_storage.save(dest_path)

    if os.path.getsize(dest_path) == 0:
        os.remove(dest_path)
        raise ValueError("Uploaded resume file is empty.")

    return unique_name


def format_date(value) -> str:
    """Format date/datetime/string consistently as YYYY-MM-DD."""
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.strftime("%b %d, %Y")
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[:19], fmt).strftime("%b %d, %Y")
        except ValueError:
            continue
    return text


def get_csrf_token() -> str:
    """Return or generate a per-session CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(24)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> bool:
    """Verify CSRF token on POST requests when not in test mode."""
    if current_app.config.get("TESTING"):
        return True
    session_token = session.get("_csrf_token")
    form_token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    return bool(session_token and form_token and secrets.compare_digest(session_token, form_token))


def dashboard_url_for_role(role: str) -> str:
    """Return the home dashboard endpoint for a given user role."""
    if role == "employer":
        return url_for("employer.dashboard")
    if role == "admin":
        return url_for("admin.dashboard")
    return url_for("seeker.dashboard")


def login_required(view):
    """Require an authenticated user session."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    """Require an authenticated user whose role is in `roles`."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user_id = session.get("user_id")
            user_role = session.get("role")
            if not user_id:
                flash("Please log in to access this page.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if user_role not in roles:
                flash("You do not have permission to access that page.", "danger")
                return redirect(dashboard_url_for_role(user_role))
            return view(*args, **kwargs)

        return wrapped

    return decorator
