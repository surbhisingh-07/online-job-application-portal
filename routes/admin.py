from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db
from utils import role_required, validate_csrf

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin/dashboard")
@role_required("admin")
def dashboard():
    """Render the Admin dashboard with platform-wide statistics."""
    db = get_db()
    stats = {
        "total_users": db.fetchone("SELECT COUNT(*) AS cnt FROM users")["cnt"],
        "total_employers": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = %s", ("employer",)
        )["cnt"],
        "total_seekers": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = %s", ("job_seeker",)
        )["cnt"],
        "total_jobs": db.fetchone("SELECT COUNT(*) AS cnt FROM jobs")["cnt"],
        "total_applications": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications"
        )["cnt"],
    }

    recent_users = db.fetchall(
        "SELECT id, name, email, role, created_at FROM users ORDER BY created_at DESC, id DESC LIMIT 5"
    )
    recent_jobs = db.fetchall(
        """
        SELECT j.id, j.title, j.location, j.job_type, j.created_at,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        ORDER BY j.created_at DESC, j.id DESC
        LIMIT 5
        """
    )

    return render_template(
        "admin_dashboard.html",
        stats=stats,
        recent_users=recent_users,
        recent_jobs=recent_jobs,
    )


@admin_bp.route("/admin/users")
@role_required("admin")
def manage_users():
    """List all registered users, job seekers, and employers."""
    role_filter = request.args.get("role", "").strip()
    db = get_db()

    query = """
        SELECT u.id, u.name, u.email, u.phone, u.role, u.created_at,
               COALESCE(ep.company_name, '') AS company_name,
               COALESCE(jsp.location, ep.location, '') AS location
        FROM users u
        LEFT JOIN employer_profiles ep ON ep.user_id = u.id
        LEFT JOIN job_seeker_profiles jsp ON jsp.user_id = u.id
    """
    params = []
    if role_filter in ("job_seeker", "employer", "admin"):
        query += " WHERE u.role = %s"
        params.append(role_filter)
    query += " ORDER BY u.created_at DESC, u.id DESC"

    users = db.fetchall(query, tuple(params))
    return render_template(
        "admin_manage_users.html", users=users, role_filter=role_filter
    )


@admin_bp.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@role_required("admin")
def delete_user(user_id):
    """Delete an inappropriate user account (cannot delete current admin)."""
    if not validate_csrf():
        flash("Invalid form submission. Please try again.", "danger")
        return redirect(url_for("admin.manage_users"))

    if user_id == session["user_id"]:
        flash("You cannot delete your own active admin account.", "warning")
        return redirect(url_for("admin.manage_users"))

    db = get_db()
    affected = db.modify("DELETE FROM users WHERE id = %s", (user_id,))
    if affected:
        flash("User deleted successfully.", "info")
    else:
        flash("User not found.", "warning")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/admin/jobs")
@role_required("admin")
def manage_jobs():
    """List all posted jobs for administrative moderation."""
    db = get_db()
    jobs = db.fetchall(
        """
        SELECT j.*,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name,
               COUNT(a.id) AS applicant_count
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        LEFT JOIN applications a ON a.job_id = j.id
        GROUP BY j.id
        ORDER BY j.created_at DESC, j.id DESC
        """
    )
    return render_template("admin_manage_jobs.html", jobs=jobs)


@admin_bp.route("/admin/jobs/<int:job_id>/delete", methods=["POST"])
@role_required("admin")
def delete_job(job_id):
    """Delete an inappropriate job posting."""
    if not validate_csrf():
        flash("Invalid form submission. Please try again.", "danger")
        return redirect(url_for("admin.manage_jobs"))

    db = get_db()
    affected = db.modify("DELETE FROM jobs WHERE id = %s", (job_id,))
    if affected:
        flash("Job posting removed successfully.", "info")
    else:
        flash("Job posting not found.", "warning")
    return redirect(url_for("admin.manage_jobs"))


@admin_bp.route("/admin/applications")
@role_required("admin")
def manage_applications():
    """View all job applications across the platform."""
    db = get_db()
    applications = db.fetchall(
        """
        SELECT a.*,
               u_app.name AS applicant_name, u_app.email AS applicant_email,
               j.title AS job_title,
               COALESCE(NULLIF(ep.company_name, ''), u_emp.name) AS company_name
        FROM applications a
        JOIN users u_app ON u_app.id = a.applicant_id
        JOIN jobs j ON j.id = a.job_id
        JOIN users u_emp ON u_emp.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        ORDER BY a.applied_at DESC, a.id DESC
        """
    )
    return render_template("admin_manage_applications.html", applications=applications)
