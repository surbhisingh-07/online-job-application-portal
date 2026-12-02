"""Seed sample employer, job seeker, and featured jobs for demonstration."""

import os
import secrets
from werkzeug.security import generate_password_hash

from app import create_app
from db import get_db


SAMPLE_JOBS = [
    {
        "title": "Python Flask Backend Developer",
        "description": "Build scalable REST APIs, database integrations, and cloud-ready web applications using Python, Flask, and MySQL.",
        "requirements": "Python 3.10+, Flask, MySQL, REST APIs, Git, Docker basics.",
        "location": "Bengaluru, India",
        "job_type": "Full-Time",
        "salary": "8 - 12 LPA",
        "category": "Software Development",
        "deadline": "2026-12-31",
    },
    {
        "title": "DevOps & Cloud Engineer",
        "description": "Automate CI/CD pipelines with GitHub Actions, containerize microservices using Docker, and manage cloud deployments.",
        "requirements": "Docker, Docker Compose, GitHub Actions, Linux, AWS/Render deployment.",
        "location": "Hyderabad, India",
        "job_type": "Full-Time",
        "salary": "10 - 15 LPA",
        "category": "DevOps & Cloud",
        "deadline": "2026-12-31",
    },
    {
        "title": "Frontend UI/UX Developer",
        "description": "Design and implement responsive, accessible web interfaces with HTML5, CSS3, Bootstrap 5, and modern JavaScript.",
        "requirements": "HTML5, CSS3, JavaScript ES6, Bootstrap 5, responsive design.",
        "location": "Remote",
        "job_type": "Remote",
        "salary": "6 - 9 LPA",
        "category": "Design & UI/UX",
        "deadline": "2026-12-25",
    },
    {
        "title": "Data Analyst Intern",
        "description": "Analyze hiring and product metrics using SQL and Python, build dashboards, and present actionable insights.",
        "requirements": "SQL, Python, Excel, data visualization fundamentals.",
        "location": "Pune, India",
        "job_type": "Internship",
        "salary": "25,000 / month",
        "category": "Data & Analytics",
        "deadline": "2026-12-20",
    },
    {
        "title": "Full-Stack Web Developer",
        "description": "Collaborate with product teams to deliver end-to-end features across Flask backends and responsive frontends.",
        "requirements": "Python, Flask, JavaScript, SQL, Git.",
        "location": "Mumbai, India",
        "job_type": "Full-Time",
        "salary": "7 - 11 LPA",
        "category": "Software Development",
        "deadline": "2026-12-30",
    },
    {
        "title": "Technical Recruiter (Contract)",
        "description": "Partner with engineering leads to source, screen, and hire cloud and software talent.",
        "requirements": "Technical screening, ATS management, strong communication skills.",
        "location": "Remote",
        "job_type": "Contract",
        "salary": "5 - 7 LPA",
        "category": "Human Resources",
        "deadline": "2026-12-28",
    },
]


def seed_demo_data():
    """Ensure demo employer, seeker, and sample job listings exist."""
    app = create_app()
    demo_password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(12)

    with app.app_context():
        db = get_db()
        emp_email = "employer@jobconnect.demo"
        employer = db.fetchone("SELECT id FROM users WHERE email = %s", (emp_email,))
        if not employer:
            employer_id = db.insert(
                """
                INSERT INTO users (name, email, password, phone, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    "Aarav Mehta",
                    emp_email,
                    generate_password_hash(demo_password),
                    "9876543210",
                    "employer",
                ),
            )
            db.insert(
                """
                INSERT INTO employer_profiles
                    (user_id, company_name, company_description, company_website, location)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    employer_id,
                    "CloudScale Technologies",
                    "CloudScale Technologies builds modern cloud-native and DevOps products for growing engineering teams.",
                    "https://cloudscale.example.com",
                    "Bengaluru, India",
                ),
            )
        else:
            employer_id = employer["id"]

        inserted_jobs = 0
        for job in SAMPLE_JOBS:
            already_added = db.fetchone(
                "SELECT id FROM jobs WHERE employer_id = %s AND title = %s",
                (employer_id, job["title"]),
            )
            if already_added:
                continue

            db.insert(
                """
                INSERT INTO jobs
                    (employer_id, title, description, requirements, location, job_type, salary, category, deadline)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    employer_id,
                    job["title"],
                    "DEMO LISTING - This sample job is for website demonstration only. "
                    + job["description"],
                    job["requirements"],
                    job["location"],
                    job["job_type"],
                    job["salary"],
                    job["category"],
                    job["deadline"],
                ),
            )
            inserted_jobs += 1

        seeker_email = "seeker@jobconnect.demo"
        if not db.fetchone("SELECT id FROM users WHERE email = %s", (seeker_email,)):
            seeker_id = db.insert(
                """
                INSERT INTO users (name, email, password, phone, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    "Priya Sharma",
                    seeker_email,
                    generate_password_hash(demo_password),
                    "9123456789",
                    "job_seeker",
                ),
            )
            db.insert(
                """
                INSERT INTO job_seeker_profiles
                    (user_id, education, skills, experience, location, profile_summary)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    seeker_id,
                    "B.Tech in Computer Science",
                    "Python, Flask, MySQL, Docker, Git, HTML/CSS",
                    "1 Year",
                    "Bengaluru, India",
                    "Aspiring software & DevOps engineer passionate about building reliable web applications.",
                ),
            )

        total_jobs = db.fetchone("SELECT COUNT(*) AS cnt FROM jobs")["cnt"]
        print(f"Added {inserted_jobs} demo job(s); database now has {total_jobs} job(s).")
        print("Demo accounts:")
        print(f"  Employer: {emp_email}")
        print(f"  Job Seeker: {seeker_email}")
        if not os.environ.get("DEMO_PASSWORD"):
            print(f"  Generated demo password: {demo_password}")


if __name__ == "__main__":
    seed_demo_data()
