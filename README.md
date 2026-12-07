# Automated Examination Hall Allotment and Seating Arrangement System

Web-based academic software prototype for automating examination hall allotment (First-Fit Decreasing) and constraint-based seating arrangement (Backtracking Search with Minimum Remaining Values and Forward Checking, compared against a Greedy First-Fit baseline), secured with Role-Based Access Control (`superadmin` and `admin`) and audit logging.

---

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript, Bootstrap 5
- **Backend:** Python 3.15, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF
- **Database:** PostgreSQL 17
- **File Processing:** Pandas, OpenPyXL
- **Reporting:** HTML Print View, ReportLab PDF (added in Phase 9)
- **Optional Verification:** Google OR-Tools CP-SAT (added in Phase 8)
- **Testing:** Pytest

---

## Project Folder Structure

```text
Exam-Hall-Allotment-System/
├── app/
│   ├── __init__.py                   # Flask application factory & error handlers
│   ├── cli.py                        # CLI commands (create-superadmin, create-admin, promote-superadmin)
│   ├── config.py                     # Environment-based configuration & upload limits
│   ├── extensions.py                 # SQLAlchemy, Migrate, LoginManager, CSRFProtect
│   ├── models/                       # PostgreSQL database models (including User & AuditLog)
│   ├── algorithms/                   # Pure Python hall & seating algorithms
│   ├── services/                     # Auth/RBAC, audit, hall, student, import & reporting services
│   ├── routes/                       # Modular Flask Blueprints (auth, dashboard, users, audit, halls, seats, students...)
│   ├── templates/                    # Bootstrap 5 Jinja2 HTML templates
│   └── static/                       # Custom CSS and JavaScript assets
├── docs/                             # Technical specification, DB diagram & RBAC docs
├── migrations/                       # Alembic / Flask-Migrate database migrations
├── tests/                            # Automated unit, integration & synthetic tests
├── .env.example                      # Safe environment variable template
├── .gitignore                        # Excludes .env, .venv, and caches from Git
├── requirements.txt                  # Python package dependencies
└── run.py                            # Application entry point
```

---

## Project Setup & Installation (Windows)

### 1. Prerequisites
- Python 3.11+ (verified with Python 3.15.2 via `py`)
- PostgreSQL 17 running locally with an empty database named `exam_seating_db`

### 2. Create and Activate the Virtual Environment
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure Environment Variables (`.env`)
Copy `.env.example` to `.env` and replace `YOUR_POSTGRES_PASSWORD` with your local `postgres` user password:
```env
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=your-random-secret-key
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/exam_seating_db
```
*(Never commit `.env` to GitHub—it is ignored automatically by `.gitignore`.)*

### 4. Apply Database Migrations
```powershell
.\.venv\Scripts\flask.exe --app run.py db upgrade
```

### 5. Initial Super Admin Setup & Admin Creation
1. **Create the initial Super Admin** (interactive hidden password prompt, or set `SUPERADMIN_USERNAME`, `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD`):
   ```powershell
   .\.venv\Scripts\flask.exe --app run.py create-superadmin
   ```
   *(If upgrading an existing database with an existing primary admin, the migration promotes the primary admin to `superadmin`, or you can promote an existing admin via `.\.venv\Scripts\flask.exe --app run.py promote-superadmin`.)*
2. **Create additional standard Admin accounts:**
   - **Recommended (Web UI):** Sign in as Super Admin → open **User Management** → click **Create Admin Account**.
   - **CLI option:** `.\.venv\Scripts\flask.exe --app run.py create-admin`

See [AUTHENTICATION_AND_RBAC.md](docs/AUTHENTICATION_AND_RBAC.md) and [DATABASE_ARCHITECTURE.md](docs/DATABASE_ARCHITECTURE.md) for full permission and schema details.

### 6. Run the Application
```powershell
.\.venv\Scripts\flask.exe --app run.py run
```
Then open `http://127.0.0.1:5000` in your browser and sign in. Super Admins land on the **Super Admin Dashboard**; Admins land on the **Admin Dashboard**.

---

## Running Automated Tests

All tests use isolated synthetic data and never modify your development database:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
