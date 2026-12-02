from datetime import date
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from utils import (
    APPLICATION_STATUSES,
    JOB_CATEGORIES,
    JOB_TYPES,
    role_required,
    validate_csrf,
)

employer_bp = Blueprint("employer", __name__)


def _get_employer_profile(db, user_id):
    return db.fetchone(
        """
        SELECT u.id, u.name, u.email, u.phone,
               COALESCE(ep.company_name, '') AS company_name,
               COALESCE(ep.company_description, '') AS company_description,
               COALESCE(ep.company_website, '') AS company_website,
               COALESCE(ep.location, '') AS location
        FROM users u
        LEFT JOIN employer_profiles ep ON ep.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    )


@employer_bp.route("/employer/dashboard")
@role_required("employer")
def dashboard():
    """Render the Employer dashboard with job & applicant statistics."""
    db = get_db()
    employer_id = session["user_id"]
    profile = _get_employer_profile(db, employer_id)
    today_iso = date.today().isoformat()

    stats = {
        "total_jobs": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM jobs WHERE employer_id = %s",
            (employer_id,),
        )["cnt"],
        "active_jobs": db.fetchone(
            """
            SELECT COUNT(*) AS cnt FROM jobs
            WHERE employer_id = %s AND (deadline IS NULL OR deadline >= %s)
            """,
            (employer_id, today_iso),
        )["cnt"],
        "total_applications": db.fetchone(
            """
            SELECT COUNT(*) AS cnt
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            WHERE j.employer_id = %s
            """,
            (employer_id,),
        )["cnt"],
        "shortlisted": db.fetchone(
            """
            SELECT COUNT(*) AS cnt
            FROM applications a
            JOIN jobs j ON j.id = a.job_id
            WHERE j.employer_id = %s AND a.status = %s
            """,
            (employer_id, "Shortlisted"),
        )["cnt"],
    }

    recent_jobs = db.fetchall(
        """
        SELECT j.*, COUNT(a.id) AS applicant_count
        FROM jobs j
        LEFT JOIN applications a ON a.job_id = j.id
        WHERE j.employer_id = %s
        GROUP BY j.id
        ORDER BY j.created_at DESC, j.id DESC
        LIMIT 5
        """,
        (employer_id,),
    )

    recent_applicants = db.fetchall(
        """
        SELECT a.id, a.status, a.applied_at, a.resume,
               u.name AS applicant_name, u.email AS applicant_email,
               j.id AS job_id, j.title AS job_title
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN users u ON u.id = a.applicant_id
        WHERE j.employer_id = %s
        ORDER BY a.applied_at DESC, a.id DESC
        LIMIT 5
        """,
        (employer_id,),
    )

    return render_template(
        "employer_dashboard.html",
        profile=profile,
        stats=stats,
        recent_jobs=recent_jobs,
        recent_applicants=recent_applicants,
    )


@employer_bp.route("/employer/profile", methods=["GET", "POST"])
@role_required("employer")
def edit_profile():
    """Create or update the employer's company profile."""
    db = get_db()
    employer_id = session["user_id"]
    profile = _get_employer_profile(db, employer_id)

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("employer.edit_profile"))

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        company_name = request.form.get("company_name", "").strip()
        company_description = request.form.get("company_description", "").strip()
        company_website = request.form.get("company_website", "").strip()
        location = request.form.get("location", "").strip()

        if not name or not phone or not company_name:
            flash("Contact name, phone, and company name are required.", "danger")
            return render_template("employer_profile.html", profile=profile), 400

        db.modify(
            "UPDATE users SET name = %s, phone = %s WHERE id = %s",
            (name, phone, employer_id),
        )
        session["user_name"] = name

        existing = db.fetchone(
            "SELECT id FROM employer_profiles WHERE user_id = %s", (employer_id,)
        )
        if existing:
            db.modify(
                """
                UPDATE employer_profiles
                SET company_name = %s, company_description = %s,
                    company_website = %s, location = %s
                WHERE user_id = %s
                """,
                (company_name, company_description, company_website, location, employer_id),
            )
        else:
            db.insert(
                """
                INSERT INTO employer_profiles
                    (user_id, company_name, company_description, company_website, location)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (employer_id, company_name, company_description, company_website, location),
            )

        flash("Company profile updated successfully!", "success")
        return redirect(url_for("employer.dashboard"))

    return render_template("employer_profile.html", profile=profile)


@employer_bp.route("/employer/jobs/new", methods=["GET", "POST"])
@role_required("employer")
def post_job():
    """Post a new job opening."""
    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("employer.post_job"))

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        requirements = request.form.get("requirements", "").strip()
        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()
        category = request.form.get("category", "").strip()
        deadline = request.form.get("deadline", "").strip() or None

        if not all([title, description, requirements, location, job_type, salary, category]):
            flash("Please complete all required job fields.", "danger")
            return (
                render_template(
                    "post_job.html",
                    categories=JOB_CATEGORIES,
                    job_types=JOB_TYPES,
                    form_data=request.form,
                ),
                400,
            )

        db = get_db()
        db.insert(
            """
            INSERT INTO jobs
                (employer_id, title, description, requirements, location, job_type, salary, category, deadline)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                title,
                description,
                requirements,
                location,
                job_type,
                salary,
                category,
                deadline,
            ),
        )
        flash("Job posted successfully!", "success")
        return redirect(url_for("employer.manage_jobs"))

    return render_template(
        "post_job.html",
        categories=JOB_CATEGORIES,
        job_types=JOB_TYPES,
        form_data={},
    )


@employer_bp.route("/employer/jobs")
@role_required("employer")
def manage_jobs():
    """List and manage all jobs posted by the logged-in employer."""
    db = get_db()
    jobs = db.fetchall(
        """
        SELECT j.*, COUNT(a.id) AS applicant_count
        FROM jobs j
        LEFT JOIN applications a ON a.job_id = j.id
        WHERE j.employer_id = %s
        GROUP BY j.id
        ORDER BY j.created_at DESC, j.id DESC
        """,
        (session["user_id"],),
    )
    return render_template("employer_manage_jobs.html", jobs=jobs)


@employer_bp.route("/employer/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@role_required("employer")
def edit_job(job_id):
    """Edit an existing job posting owned by the logged-in employer."""
    db = get_db()
    job = db.fetchone(
        "SELECT * FROM jobs WHERE id = %s AND employer_id = %s",
        (job_id, session["user_id"]),
    )
    if not job:
        abort(404)

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("employer.edit_job", job_id=job_id))

        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        requirements = request.form.get("requirements", "").strip()
        location = request.form.get("location", "").strip()
        job_type = request.form.get("job_type", "").strip()
        salary = request.form.get("salary", "").strip()
        category = request.form.get("category", "").strip()
        deadline = request.form.get("deadline", "").strip() or None

        if not all([title, description, requirements, location, job_type, salary, category]):
            flash("Please complete all required job fields.", "danger")
            return (
                render_template(
                    "edit_job.html",
                    job=job,
                    categories=JOB_CATEGORIES,
                    job_types=JOB_TYPES,
                ),
                400,
            )

        db.modify(
            """
            UPDATE jobs
            SET title = %s, description = %s, requirements = %s,
                location = %s, job_type = %s, salary = %s,
                category = %s, deadline = %s
            WHERE id = %s AND employer_id = %s
            """,
            (
                title,
                description,
                requirements,
                location,
                job_type,
                salary,
                category,
                deadline,
                job_id,
                session["user_id"],
            ),
        )
        flash("Job updated successfully!", "success")
        return redirect(url_for("employer.manage_jobs"))

    return render_template(
        "edit_job.html",
        job=job,
        categories=JOB_CATEGORIES,
        job_types=JOB_TYPES,
    )


@employer_bp.route("/employer/jobs/<int:job_id>/delete", methods=["POST"])
@role_required("employer")
def delete_job(job_id):
    """Delete a job posting owned by the logged-in employer."""
    if not validate_csrf():
        flash("Invalid form submission. Please try again.", "danger")
        return redirect(url_for("employer.manage_jobs"))

    db = get_db()
    affected = db.modify(
        "DELETE FROM jobs WHERE id = %s AND employer_id = %s",
        (job_id, session["user_id"]),
    )
    if not affected:
        abort(404)

    flash("Job posting deleted.", "info")
    return redirect(url_for("employer.manage_jobs"))


@employer_bp.route("/employer/applicants")
@employer_bp.route("/employer/jobs/<int:job_id>/applicants")
@role_required("employer")
def view_applicants(job_id=None):
    """View applicants for a specific job or across all employer jobs."""
    db = get_db()
    employer_id = session["user_id"]
    selected_job = None

    query = """
        SELECT a.*, j.title AS job_title, j.location AS job_location,
               u.name AS applicant_name, u.email AS applicant_email, u.phone AS applicant_phone,
               COALESCE(jsp.skills, '') AS skills,
               COALESCE(jsp.experience, '') AS experience,
               COALESCE(jsp.education, '') AS education
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        JOIN users u ON u.id = a.applicant_id
        LEFT JOIN job_seeker_profiles jsp ON jsp.user_id = u.id
        WHERE j.employer_id = %s
    """
    params = [employer_id]

    if job_id is not None:
        selected_job = db.fetchone(
            "SELECT * FROM jobs WHERE id = %s AND employer_id = %s",
            (job_id, employer_id),
        )
        if not selected_job:
            abort(404)
        query += " AND j.id = %s"
        params.append(job_id)

    query += " ORDER BY a.applied_at DESC, a.id DESC"
    applicants = db.fetchall(query, tuple(params))

    return render_template(
        "view_applicants.html",
        applicants=applicants,
        selected_job=selected_job,
        statuses=APPLICATION_STATUSES,
    )


@employer_bp.route("/employer/applications/<int:app_id>/status", methods=["POST"])
@role_required("employer")
def update_application_status(app_id):
    """Update an applicant's status (Applied, Shortlisted, Rejected, Selected)."""
    if not validate_csrf():
        flash("Invalid form submission. Please try again.", "danger")
        return redirect(url_for("employer.view_applicants"))

    new_status = request.form.get("status", "").strip()
    if new_status not in APPLICATION_STATUSES:
        flash("Invalid application status selected.", "danger")
        return redirect(url_for("employer.view_applicants"))

    db = get_db()
    app_row = db.fetchone(
        """
        SELECT a.id, a.job_id
        FROM applications a
        JOIN jobs j ON j.id = a.job_id
        WHERE a.id = %s AND j.employer_id = %s
        """,
        (app_id, session["user_id"]),
    )
    if not app_row:
        abort(404)

    db.modify(
        "UPDATE applications SET status = %s WHERE id = %s",
        (new_status, app_id),
    )
    flash(f"Application status updated to '{new_status}'.", "success")

    next_url = request.form.get("next") or url_for(
        "employer.view_applicants", job_id=app_row["job_id"]
    )
    return redirect(next_url)
