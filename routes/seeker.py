from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from utils import login_required, role_required, save_resume_file, validate_csrf

seeker_bp = Blueprint("seeker", __name__)


def _get_seeker_profile(db, user_id):
    return db.fetchone(
        """
        SELECT u.id, u.name, u.email, u.phone, u.created_at,
               COALESCE(jsp.education, '') AS education,
               COALESCE(jsp.skills, '') AS skills,
               COALESCE(jsp.experience, '') AS experience,
               COALESCE(jsp.location, '') AS location,
               COALESCE(jsp.resume, '') AS resume,
               COALESCE(jsp.profile_summary, '') AS profile_summary
        FROM users u
        LEFT JOIN job_seeker_profiles jsp ON jsp.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    )


@seeker_bp.route("/seeker/dashboard")
@role_required("job_seeker")
def dashboard():
    """Render the Job Seeker dashboard with application stats and recent jobs."""
    db = get_db()
    user_id = session["user_id"]
    profile = _get_seeker_profile(db, user_id)

    stats = {
        "total_applied": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications WHERE applicant_id = %s",
            (user_id,),
        )["cnt"],
        "shortlisted": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications WHERE applicant_id = %s AND status = %s",
            (user_id, "Shortlisted"),
        )["cnt"],
        "selected": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications WHERE applicant_id = %s AND status = %s",
            (user_id, "Selected"),
        )["cnt"],
        "rejected": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications WHERE applicant_id = %s AND status = %s",
            (user_id, "Rejected"),
        )["cnt"],
    }

    recent_applications = db.fetchall(
        """
        SELECT a.id, a.status, a.applied_at, j.id AS job_id, j.title, j.location,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        WHERE a.applicant_id = %s
        ORDER BY a.applied_at DESC, a.id DESC
        LIMIT 5
        """,
        (user_id,),
    )

    recommended_jobs = db.fetchall(
        """
        SELECT j.*, COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        ORDER BY j.created_at DESC, j.id DESC
        LIMIT 4
        """
    )

    filled_fields = sum(
        1
        for field in ("education", "skills", "experience", "location", "resume", "profile_summary")
        if profile and profile.get(field)
    )
    profile_completion = int((filled_fields / 6) * 100)

    return render_template(
        "seeker_dashboard.html",
        profile=profile,
        stats=stats,
        recent_applications=recent_applications,
        recommended_jobs=recommended_jobs,
        profile_completion=profile_completion,
    )


@seeker_bp.route("/seeker/profile")
@role_required("job_seeker")
def profile():
    """Display the job seeker's profile."""
    db = get_db()
    seeker = _get_seeker_profile(db, session["user_id"])
    return render_template("seeker_profile.html", profile=seeker)


@seeker_bp.route("/seeker/profile/edit", methods=["GET", "POST"])
@role_required("job_seeker")
def edit_profile():
    """Edit the job seeker's profile and optionally upload a default resume."""
    db = get_db()
    user_id = session["user_id"]
    seeker = _get_seeker_profile(db, user_id)

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("seeker.edit_profile"))

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        education = request.form.get("education", "").strip()
        skills = request.form.get("skills", "").strip()
        experience = request.form.get("experience", "").strip()
        location = request.form.get("location", "").strip()
        profile_summary = request.form.get("profile_summary", "").strip()

        if not name or not phone:
            flash("Full name and phone number are required.", "danger")
            return render_template("seeker_edit_profile.html", profile=seeker), 400

        resume_filename = seeker["resume"] if seeker else ""
        uploaded = request.files.get("resume")
        if uploaded and uploaded.filename:
            try:
                resume_filename = save_resume_file(
                    uploaded, current_app.config["UPLOAD_FOLDER"]
                )
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("seeker_edit_profile.html", profile=seeker), 400

        db.modify(
            "UPDATE users SET name = %s, phone = %s WHERE id = %s",
            (name, phone, user_id),
        )
        session["user_name"] = name

        existing_profile = db.fetchone(
            "SELECT id FROM job_seeker_profiles WHERE user_id = %s", (user_id,)
        )
        if existing_profile:
            db.modify(
                """
                UPDATE job_seeker_profiles
                SET education = %s, skills = %s, experience = %s,
                    location = %s, resume = %s, profile_summary = %s
                WHERE user_id = %s
                """,
                (
                    education,
                    skills,
                    experience,
                    location,
                    resume_filename,
                    profile_summary,
                    user_id,
                ),
            )
        else:
            db.insert(
                """
                INSERT INTO job_seeker_profiles
                    (user_id, education, skills, experience, location, resume, profile_summary)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    education,
                    skills,
                    experience,
                    location,
                    resume_filename,
                    profile_summary,
                ),
            )

        flash("Profile updated successfully!", "success")
        return redirect(url_for("seeker.profile"))

    return render_template("seeker_edit_profile.html", profile=seeker)


@seeker_bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@login_required
def apply_job(job_id):
    """Submit a job application with resume upload and duplicate prevention."""
    if session.get("role") != "job_seeker":
        flash("Only Job Seekers can apply for jobs.", "warning")
        return redirect(url_for("public.job_details", job_id=job_id))

    if not validate_csrf():
        flash("Invalid form submission. Please try again.", "danger")
        return redirect(url_for("public.job_details", job_id=job_id))

    db = get_db()
    job = db.fetchone("SELECT id, title FROM jobs WHERE id = %s", (job_id,))
    if not job:
        abort(404)

    applicant_id = session["user_id"]
    duplicate = db.fetchone(
        "SELECT id FROM applications WHERE job_id = %s AND applicant_id = %s",
        (job_id, applicant_id),
    )
    if duplicate:
        flash("You have already applied for this job.", "warning")
        return redirect(url_for("public.job_details", job_id=job_id))

    applicant_name = request.form.get("name", "").strip()
    applicant_email = request.form.get("email", "").strip()
    cover_letter = request.form.get("cover_letter", "").strip()
    use_saved = request.form.get("use_saved_resume") == "1"

    if not applicant_name or not applicant_email:
        flash("Name and email are required to apply.", "danger")
        return redirect(url_for("public.job_details", job_id=job_id))

    uploaded = request.files.get("resume")
    resume_filename = ""

    if uploaded and uploaded.filename:
        try:
            resume_filename = save_resume_file(
                uploaded, current_app.config["UPLOAD_FOLDER"]
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("public.job_details", job_id=job_id))
    elif use_saved:
        profile = _get_seeker_profile(db, applicant_id)
        if profile and profile.get("resume"):
            resume_filename = profile["resume"]

    if not resume_filename:
        flash("Please upload your resume (PDF, DOC, or DOCX) to apply.", "danger")
        return redirect(url_for("public.job_details", job_id=job_id))

    db.insert(
        """
        INSERT INTO applications (job_id, applicant_id, resume, cover_letter, status)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (job_id, applicant_id, resume_filename, cover_letter, "Applied"),
    )

    flash("Application submitted successfully!", "success")
    return redirect(url_for("seeker.my_applications"))


@seeker_bp.route("/seeker/applications")
@role_required("job_seeker")
def my_applications():
    """List all jobs applied for by the current job seeker."""
    db = get_db()
    applications = db.fetchall(
        """
        SELECT a.*, j.title AS job_title, j.location AS job_location,
               j.job_type, j.salary,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        WHERE a.applicant_id = %s
        ORDER BY a.applied_at DESC, a.id DESC
        """,
        (session["user_id"],),
    )
    return render_template("seeker_applications.html", applications=applications)


@seeker_bp.route("/seeker/applications/<int:app_id>")
@role_required("job_seeker")
def application_details(app_id):
    """Display full details and status tracking for a specific application."""
    db = get_db()
    application = db.fetchone(
        """
        SELECT a.*, j.id AS job_id, j.title AS job_title, j.description AS job_description,
               j.requirements AS job_requirements, j.location AS job_location,
               j.job_type, j.salary, j.category, j.deadline,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name,
               COALESCE(ep.company_website, '') AS company_website,
               COALESCE(ep.location, '') AS company_location
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        WHERE a.id = %s AND a.applicant_id = %s
        """,
        (app_id, session["user_id"]),
    )
    if not application:
        abort(404)

    return render_template("application_details.html", application=application)
