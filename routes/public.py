from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    render_template,
    request,
    send_from_directory,
    session,
)

from db import get_db
from utils import JOB_CATEGORIES, JOB_TYPES

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    """Render the JobConnect home page with stats, categories, and featured jobs."""
    db = get_db()
    stats = {
        "total_jobs": db.fetchone("SELECT COUNT(*) AS cnt FROM jobs")["cnt"],
        "total_candidates": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = %s", ("job_seeker",)
        )["cnt"],
        "total_employers": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM users WHERE role = %s", ("employer",)
        )["cnt"],
        "total_applications": db.fetchone(
            "SELECT COUNT(*) AS cnt FROM applications"
        )["cnt"],
    }

    featured_jobs = db.fetchall(
        """
        SELECT j.*, COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        ORDER BY j.created_at DESC, j.id DESC
        LIMIT 6
        """
    )

    cat_rows = db.fetchall(
        "SELECT category, COUNT(*) AS cnt FROM jobs GROUP BY category"
    )
    cat_counts = {row["category"]: row["cnt"] for row in cat_rows}
    categories = [
        {"name": cat, "count": cat_counts.get(cat, 0)} for cat in JOB_CATEGORIES
    ]

    return render_template(
        "index.html",
        stats=stats,
        featured_jobs=featured_jobs,
        categories=categories,
    )


@public_bp.route("/about")
def about():
    """Render the About JobConnect page."""
    return render_template("about.html")


@public_bp.route("/jobs")
def jobs():
    """Search and filter available job postings."""
    keyword = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()
    category = request.args.get("category", "").strip()
    job_type = request.args.get("job_type", "").strip()

    query = """
        SELECT j.*, COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        WHERE 1=1
    """
    params = []

    if keyword:
        like_kw = f"%{keyword}%"
        query += " AND (j.title LIKE %s OR j.description LIKE %s OR COALESCE(ep.company_name, '') LIKE %s)"
        params.extend([like_kw, like_kw, like_kw])

    if location:
        query += " AND j.location LIKE %s"
        params.append(f"%{location}%")

    if category:
        query += " AND j.category = %s"
        params.append(category)

    if job_type:
        query += " AND j.job_type = %s"
        params.append(job_type)

    query += " ORDER BY j.created_at DESC, j.id DESC"

    db = get_db()
    job_list = db.fetchall(query, tuple(params))

    return render_template(
        "jobs.html",
        jobs=job_list,
        categories=JOB_CATEGORIES,
        job_types=JOB_TYPES,
        filters={
            "q": keyword,
            "location": location,
            "category": category,
            "job_type": job_type,
        },
    )


@public_bp.route("/jobs/<int:job_id>")
def job_details(job_id):
    """Display full job details and application status for the current user."""
    db = get_db()
    job = db.fetchone(
        """
        SELECT j.*,
               COALESCE(NULLIF(ep.company_name, ''), u.name) AS company_name,
               COALESCE(ep.company_description, '') AS company_description,
               COALESCE(ep.company_website, '') AS company_website,
               COALESCE(ep.location, '') AS company_location
        FROM jobs j
        JOIN users u ON u.id = j.employer_id
        LEFT JOIN employer_profiles ep ON ep.user_id = j.employer_id
        WHERE j.id = %s
        """,
        (job_id,),
    )
    if not job:
        abort(404)

    existing_application = None
    seeker_profile = None
    if session.get("user_id") and session.get("role") == "job_seeker":
        existing_application = db.fetchone(
            "SELECT * FROM applications WHERE job_id = %s AND applicant_id = %s",
            (job_id, session["user_id"]),
        )
        seeker_profile = db.fetchone(
            """
            SELECT u.name, u.email, COALESCE(jsp.resume, '') AS resume
            FROM users u
            LEFT JOIN job_seeker_profiles jsp ON jsp.user_id = u.id
            WHERE u.id = %s
            """,
            (session["user_id"],),
        )

    return render_template(
        "job_details.html",
        job=job,
        existing_application=existing_application,
        seeker_profile=seeker_profile,
    )


@public_bp.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """Serve uploaded resumes only to authorized users (applicant, job employer, or admin)."""
    user_id = session.get("user_id")
    role = session.get("role")
    if not user_id:
        abort(403)

    if role != "admin":
        db = get_db()
        if role == "job_seeker":
            owns_resume = db.fetchone(
                """
                SELECT 1 FROM job_seeker_profiles WHERE user_id = %s AND resume = %s
                UNION
                SELECT 1 FROM applications WHERE applicant_id = %s AND resume = %s
                """,
                (user_id, filename, user_id, filename),
            )
            if not owns_resume:
                abort(403)
        elif role == "employer":
            has_applicant = db.fetchone(
                """
                SELECT 1
                FROM applications a
                JOIN jobs j ON j.id = a.job_id
                WHERE j.employer_id = %s AND a.resume = %s
                """,
                (user_id, filename),
            )
            if not has_applicant:
                abort(403)
        else:
            abort(403)

    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


@public_bp.route("/health")
def health():
    """Health check endpoint for Docker, CI, and Render."""
    return jsonify({"status": "ok", "service": "JobConnect"}), 200
