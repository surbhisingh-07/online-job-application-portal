import io
import os
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from config import TestingConfig
from db import get_db, init_db


@pytest.fixture()
def app(tmp_path):
    """Create a fresh Flask test app backed by a temporary SQLite test database."""
    db_file = tmp_path / "test_jobconnect.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()

    class LocalTestConfig(TestingConfig):
        TEST_SQLITE_PATH = str(db_file)
        UPLOAD_FOLDER = str(upload_dir)

    test_app = create_app(LocalTestConfig)
    with test_app.app_context():
        init_db(test_app)

    yield test_app


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_user(client, name, email, password, phone, role, company_name=""):
    return client.post(
        "/register",
        data={
            "name": name,
            "email": email,
            "password": password,
            "phone": phone,
            "role": role,
            "company_name": company_name,
        },
        follow_redirects=True,
    )


def _login_user(client, email, password):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def test_home_and_public_pages_load(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"JobConnect" in res.data
    assert b"Find the Right Job. Build Your Future." in res.data

    assert client.get("/about").status_code == 200
    assert client.get("/jobs").status_code == 200
    assert client.get("/health").status_code == 200


def test_registration_and_login_flow(client):
    res = _register_user(
        client,
        name="Asha Nair",
        email="asha@example.com",
        password="secret123",
        phone="9876543210",
        role="job_seeker",
    )
    assert res.status_code == 200
    assert b"Registration successful" in res.data

    # Duplicate email should fail cleanly
    dup = _register_user(
        client,
        name="Asha Duplicate",
        email="asha@example.com",
        password="secret123",
        phone="9876543210",
        role="job_seeker",
    )
    assert b"already exists" in dup.data

    # Invalid password login should be rejected
    bad_login = _login_user(client, "asha@example.com", "wrongpass")
    assert b"Invalid email or password" in bad_login.data

    # Valid login redirects to Job Seeker Dashboard
    good_login = _login_user(client, "asha@example.com", "secret123")
    assert good_login.status_code == 200
    assert b"Welcome, Asha Nair" in good_login.data

    # Job Seeker cannot access Employer Dashboard
    forbidden = client.get("/employer/dashboard", follow_redirects=True)
    assert b"You do not have permission" in forbidden.data


def test_employer_job_creation_listing_and_filtering(client):
    _register_user(
        client,
        name="Vikram Rao",
        email="vikram@techcorp.com",
        password="emp_pass_123",
        phone="9111222333",
        role="employer",
        company_name="TechCorp India",
    )
    _login_user(client, "vikram@techcorp.com", "emp_pass_123")

    post_res = client.post(
        "/employer/jobs/new",
        data={
            "title": "DevOps Platform Engineer",
            "category": "DevOps & Cloud",
            "job_type": "Full-Time",
            "location": "Bengaluru",
            "salary": "12 LPA",
            "deadline": "2026-12-31",
            "description": "Manage Docker and GitHub Actions pipelines.",
            "requirements": "Docker, Linux, CI/CD, Python.",
        },
        follow_redirects=True,
    )
    assert post_res.status_code == 200
    assert b"Job posted successfully!" in post_res.data
    assert b"DevOps Platform Engineer" in post_res.data

    # Public job search & filter
    search_res = client.get("/jobs?q=DevOps&location=Bengaluru&category=DevOps+%26+Cloud")
    assert search_res.status_code == 200
    assert b"DevOps Platform Engineer" in search_res.data
    assert b"TechCorp India" in search_res.data


def test_job_application_resume_upload_and_status_tracking(client):
    # 1. Employer posts a job
    _register_user(
        client,
        name="Riya Sen",
        email="riya@cloudlabs.io",
        password="emp_pass_123",
        phone="9000011111",
        role="employer",
        company_name="CloudLabs",
    )
    _login_user(client, "riya@cloudlabs.io", "emp_pass_123")
    client.post(
        "/employer/jobs/new",
        data={
            "title": "Python Flask Developer",
            "category": "Software Development",
            "job_type": "Remote",
            "location": "Remote",
            "salary": "9 LPA",
            "description": "Build Flask web apps.",
            "requirements": "Python, Flask, MySQL.",
        },
        follow_redirects=True,
    )
    client.get("/logout", follow_redirects=True)

    # 2. Job Seeker registers, logs in, and applies
    _register_user(
        client,
        name="Karan Verma",
        email="karan@candidate.com",
        password="seeker_pass_123",
        phone="9888777666",
        role="job_seeker",
    )
    _login_user(client, "karan@candidate.com", "seeker_pass_123")

    fake_pdf = (io.BytesIO(b"%PDF-1.4 sample resume content"), "karan_resume.pdf")
    apply_res = client.post(
        "/jobs/1/apply",
        data={
            "name": "Karan Verma",
            "email": "karan@candidate.com",
            "cover_letter": "Excited to build Flask APIs at CloudLabs.",
            "resume": fake_pdf,
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert apply_res.status_code == 200
    assert b"Application submitted successfully!" in apply_res.data
    assert b"Python Flask Developer" in apply_res.data
    assert b"Applied" in apply_res.data

    # Duplicate application must be prevented
    dup_pdf = (io.BytesIO(b"%PDF-1.4 second attempt"), "karan_resume.pdf")
    dup_res = client.post(
        "/jobs/1/apply",
        data={
            "name": "Karan Verma",
            "email": "karan@candidate.com",
            "cover_letter": "Trying again.",
            "resume": dup_pdf,
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"You have already applied for this job." in dup_res.data
    client.get("/logout", follow_redirects=True)

    # 3. Employer shortlists the candidate
    _login_user(client, "riya@cloudlabs.io", "emp_pass_123")
    status_res = client.post(
        "/employer/applications/1/status",
        data={"status": "Shortlisted", "next": "/employer/jobs/1/applicants"},
        follow_redirects=True,
    )
    assert status_res.status_code == 200
    assert b"Shortlisted" in status_res.data


def test_admin_dashboard_and_moderation(app, client):
    with app.app_context():
        db = get_db()
        db.insert(
            """
            INSERT INTO users (name, email, password, phone, role)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                "Portal Admin",
                "admin@jobconnect.local",
                generate_password_hash("admin_pass_123"),
                "9999999999",
                "admin",
            ),
        )

    _register_user(
        client,
        name="Spam User",
        email="spam@example.com",
        password="user_pass_123",
        phone="9123456780",
        role="job_seeker",
    )

    login_res = _login_user(client, "admin@jobconnect.local", "admin_pass_123")
    assert login_res.status_code == 200
    assert b"Admin Control Panel" in login_res.data

    users_page = client.get("/admin/users")
    assert b"spam@example.com" in users_page.data

    del_res = client.post("/admin/users/2/delete", follow_redirects=True)
    assert b"User deleted successfully." in del_res.data
    assert b"spam@example.com" not in del_res.data
