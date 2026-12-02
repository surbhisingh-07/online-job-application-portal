from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from utils import dashboard_url_for_role, is_valid_email, validate_csrf

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new Job Seeker or Employer account."""
    if session.get("user_id"):
        return redirect(dashboard_url_for_role(session.get("role")))

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("auth.register"))

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "job_seeker").strip()
        company_name = request.form.get("company_name", "").strip()

        if not name or not email or not password or not phone:
            flash("All required fields must be filled in.", "danger")
            return render_template("register.html", form_data=request.form), 400

        if not is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", form_data=request.form), 400

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data=request.form), 400

        if role not in ("job_seeker", "employer"):
            flash("Please select a valid account role.", "danger")
            return render_template("register.html", form_data=request.form), 400

        db = get_db()
        existing = db.fetchone("SELECT id FROM users WHERE email = %s", (email,))
        if existing:
            flash("An account with this email already exists.", "warning")
            return render_template("register.html", form_data=request.form), 409

        hashed_pw = generate_password_hash(password)
        user_id = db.insert(
            """
            INSERT INTO users (name, email, password, phone, role)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, email, hashed_pw, phone, role),
        )

        if role == "job_seeker":
            db.insert(
                "INSERT INTO job_seeker_profiles (user_id) VALUES (%s)",
                (user_id,),
            )
        else:
            db.insert(
                "INSERT INTO employer_profiles (user_id, company_name) VALUES (%s, %s)",
                (user_id, company_name or f"{name} Hiring"),
            )

        flash("Registration successful! Please log in to your account.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate user and establish session."""
    if session.get("user_id"):
        return redirect(dashboard_url_for_role(session.get("role")))

    if request.method == "POST":
        if not validate_csrf():
            flash("Invalid form submission. Please try again.", "danger")
            return redirect(url_for("auth.login"))

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html"), 400

        db = get_db()
        user = db.fetchone(
            "SELECT id, name, email, password, role FROM users WHERE email = %s",
            (email,),
        )

        if not user or not check_password_hash(user["password"], password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html"), 401

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["role"] = user["role"]

        flash(f"Welcome back, {user['name']}!", "success")
        next_url = request.args.get("next") or request.form.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(dashboard_url_for_role(user["role"]))

    return render_template("login.html")


@auth_bp.route("/logout")
def logout():
    """Log out the current user and clear session."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("public.index"))
