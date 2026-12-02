# JobConnect – Online Job Application Portal (Flask, MySQL & DevOps)

A full-stack, responsive **Online Job Application Portal** built with **Python Flask**, **MySQL**, **HTML5/CSS3/Bootstrap 5/JavaScript**, **Docker**, and **GitHub Actions CI/CD**, designed for real-world hiring workflows and college **DevOps project demonstrations**.



## Live Website

**Live Demo:** [Open JobConnect – Online Job Application Portal](https://online-job-application-portal.onrender.com)

---

## Project Description

**JobConnect** connects **Job Seekers**, **Employers/Recruiters**, and **Platform Administrators** in a single role-based web application:

- **Job Seekers** can register, build profiles, upload resumes, search and filter openings, apply with one click (with duplicate-application prevention), and track application statuses (`Applied`, `Shortlisted`, `Rejected`, `Selected`).
- **Employers** can set up company profiles, post/edit/delete jobs, review candidate profiles, download resumes, and update applicant statuses.
- **Admins** can monitor platform metrics and moderate registered users, jobs, and applications.

---

## Architecture Diagram

```mermaid
flowchart LR
    U[User Browser] -->|HTTP :5000| G[Gunicorn / Flask App]
    G -->|PyMySQL Parameterized Queries| M[(MySQL 8.0 Database)]
    G -->|Store & Serve| F[(uploads/ Resumes)]
    GH[GitHub Repository] -->|Push / PR| GA[GitHub Actions CI/CD]
    GA -->|pytest + Docker Build| R[Render Cloud Deployment]
```

---

## Features

### Job Seekers
- Secure registration and login with Werkzeug password hashing
- Create & edit profile (education, skills, experience, location, summary, default resume)
- Search jobs by title/keyword & location, and filter by category and job type
- Apply to jobs with PDF/DOC/DOCX resume upload and cover letter
- Duplicate application protection (database + application checks)
- **My Applications** tracker with color-coded status badges (`Applied`, `Shortlisted`, `Rejected`, `Selected`)

### Employers / Recruiters
- Employer dashboard with statistics (Total Jobs, Active Jobs, Total Applications, Shortlisted Candidates)
- Create & edit company profile
- Post, edit, and delete job openings
- View applicants per job, download resumes securely, and update application statuses

### Admin
- Admin dashboard with platform-wide counts (Total Users, Employers, Job Seekers, Jobs, Applications)
- Manage users (filter by role, delete inappropriate accounts)
- Moderate job postings and inspect all applications

---

## Technologies Used

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Flask 3.1, Gunicorn |
| Frontend | HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript |
| Database | MySQL 8.0 (`PyMySQL` with parameterized queries) |
| Testing | `pytest` |
| Containerization | Docker, Docker Compose |
| CI/CD | GitHub Actions (`.github/workflows/ci.yml`) |
| Deployment | Render (`render.yaml`, `Procfile`) |

---

## System Requirements

- **Option A (Docker - Recommended):** Docker Engine & Docker Compose
- **Option B (Local Python + MySQL):**
  - Python 3.10+
  - MySQL 8.0+
  - Git

---

## Project Structure

```text
online-job-application-portal/
│
├── app.py                     # Flask application factory and error handlers
├── config.py                  # Environment-based configuration
├── db.py                      # MySQL/SQLite DB wrapper and schema initializer
├── utils.py                   # Auth decorators, resume validation, CSRF helpers
├── seed.py                    # Optional demo data seeder
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Container image definition
├── docker-compose.yml         # Multi-container Flask + MySQL setup
├── Procfile                   # Production Gunicorn command
├── render.yaml                # Render deployment blueprint
├── .env.example               # Environment variables template
├── .gitignore                 # Ignored files and secrets
│
├── routes/
│   ├── __init__.py
│   ├── public.py              # Home, About, Jobs search, Job Details, Health
│   ├── auth.py                # Register, Login, Logout
│   ├── seeker.py              # Seeker dashboard, profile, apply, applications
│   ├── employer.py            # Employer dashboard, post/edit/delete jobs, applicants
│   └── admin.py               # Admin dashboard & moderation tables
│
├── templates/                 # 20+ responsive Jinja2 templates (Bootstrap 5)
├── static/
│   ├── css/style.css
│   └── js/script.js
├── database/
│   └── schema.sql             # MySQL relational schema
├── uploads/                   # Uploaded candidate resumes
├── tests/
│   └── test_app.py            # Automated pytest suite
└── .github/
    └── workflows/
        └── ci.yml             # GitHub Actions CI/CD workflow
```

---

## Database Information

The MySQL schema in [`database/schema.sql`](database/schema.sql) defines five normalized tables with foreign keys (`ON DELETE CASCADE`):

1. **`users`** — `id`, `name`, `email`, `password` (hashed), `phone`, `role` (`job_seeker`, `employer`, `admin`), `created_at`
2. **`job_seeker_profiles`** — `id`, `user_id`, `education`, `skills`, `experience`, `location`, `resume`, `profile_summary`
3. **`employer_profiles`** — `id`, `user_id`, `company_name`, `company_description`, `company_website`, `location`
4. **`jobs`** — `id`, `employer_id`, `title`, `description`, `requirements`, `location`, `job_type`, `salary`, `category`, `deadline`, `created_at`
5. **`applications`** — `id`, `job_id`, `applicant_id`, `resume`, `cover_letter`, `status`, `applied_at` (with unique constraint on `(job_id, applicant_id)`)

---

## Installation & Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/<your-username>/online-job-application-portal.git
   cd online-job-application-portal
   ```

2. **Create a virtual environment & install dependencies**
   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # Linux/macOS:
   source venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your MySQL credentials and a strong `SECRET_KEY`.

4. **Initialize MySQL database**
   ```sql
   CREATE DATABASE jobconnect_db;
   ```
   Run [`database/schema.sql`](database/schema.sql) or let `app.py` initialize tables on startup.

5. **Run the application locally**
   ```bash
   python app.py
   ```
   Open `http://localhost:5000` in your browser.

6. **(Optional) Seed sample jobs for demo**
   ```bash
   python seed.py
   ```

7. **Run automated tests**
   ```bash
   pytest -v
   ```

---

## Running with Docker

Run the full Flask + MySQL stack with one command:

```bash
docker compose up --build
```

- Web portal: `http://localhost:5000`
- Health endpoint: `http://localhost:5000/health`
- MySQL database: `localhost:3306` (tables auto-created from `database/schema.sql`)

To seed sample jobs inside the running container:
```bash
docker compose exec web python seed.py
```

To stop and remove containers:
```bash
docker compose down
```

---

## GitHub Actions CI/CD

The workflow in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs automatically on every `push` and `pull_request` to `main`/`master`:

1. Checks out the repository.
2. Sets up Python 3.12 and installs dependencies from `requirements.txt`.
3. Validates Python syntax and verifies the Flask application factory loads cleanly.
4. Executes the `pytest` test suite.
5. Builds the Docker image (`docker build -t jobconnect-portal:ci .`) to verify containerization.
6. On `main` push, triggers a Render deployment if `RENDER_DEPLOY_HOOK_URL` is configured in repository secrets.

---

## Deployment Instructions (Render)

1. Push this repository to GitHub as **`online-job-application-portal`**.
2. Provision a free-tier managed MySQL database (e.g., Aiven for MySQL, Clever Cloud, or Railway) and execute `database/schema.sql`.
3. In **Render**, create a **New Web Service** (or Blueprint using `render.yaml`) connected to your GitHub repo:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn --bind 0.0.0.0:$PORT --workers 2 app:app`
   - **Health Check Path:** `/health`
4. Add environment variables in Render Dashboard:
   - `SECRET_KEY`
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`
   - Optional: `ADMIN_EMAIL`, `ADMIN_PASSWORD`
5. *(Optional)* Copy your Render **Deploy Hook URL** into GitHub Secrets as `RENDER_DEPLOY_HOOK_URL` for automatic continuous deployment.

---

## Screenshots (Demo Checklist)

| Page | Description |
|---|---|
| Home Page | Hero search bar, live statistics, featured jobs, categories |
| Jobs Search Page | Keyword, location, category, and job type filters |
| Job Details & Apply | Job overview and resume upload application form |
| Job Seeker Dashboard | Application stats, profile completion, status tracking |
| Employer Dashboard | Job management, applicant list, status updates |
| Admin Dashboard | Platform metrics, user and job moderation |

---

## Future Enhancements

- Email notifications when application status changes
- Resume keyword parsing and AI job recommendations
- Pagination and saved-jobs bookmarking
- OAuth2 social login (Google / GitHub)
