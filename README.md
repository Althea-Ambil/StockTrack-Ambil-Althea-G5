# StockTrack – Livestock Monitoring and Record Management System

## Project Information

- **Project Name:** StockTrack
- **Developer:** Althea Ambil
- **Section:** G5
- **Course:** CSIT327 – Information Management 2
- **Project Phase:** Project Development 4 (PD4) – Deployment and Final SRS
- **Live Deployment Link:** https://stocktrack-32fl.onrender.com
- **GitHub Repository:** https://github.com/Althea-Ambil/StockTrack-Ambil-Althea-G5
- **Final SRS:** [docs/StockTrack-Ambil-Althea-G5-SRS.pdf](docs/StockTrack-Ambil-Althea-G5-SRS.pdf)

> **Note on Free Hosting:** The live deployment runs on Render's Free tier and may sleep after periods of inactivity. The first request after sleep may take ~30–50 seconds while the service wakes up.

## Overview

StockTrack is a web-based Livestock Monitoring and Record Management System built with Python and Django to help pig farmers and farm administrators maintain centralized, validated livestock records.

The deployed PD4 release runs publicly over HTTPS on **Render** using **Gunicorn** and **WhiteNoise**, connected to a hosted **Supabase PostgreSQL** database with `DEBUG = False`, environment-managed secrets, full PD3 security/validation hardening, and custom 404/500 error pages.

## Test Accounts (Test Passwords Only)

Use these working test accounts on the deployed site (https://stocktrack-32fl.onrender.com):

| Role | Username | Password | Access & Sample Data |
|---|---|---|---|
| **Administrator** | `admin` | `StockTrack` | Admin Dashboard, all 6 livestock records (`PIG-001`–`PIG-006`) across farmers, Django Admin (`/admin/`) |
| **Farmer** | `user1` | `StockTrack` | Farmer Dashboard, 4 owned livestock records (`PIG-001`–`PIG-004`), isolated from other farmers' records |

## Technology Stack

- **Backend:** Python 3, Django 6.1.3
- **Production WSGI Server:** Gunicorn 27.0.1
- **Static Files:** WhiteNoise 6.12.0 (`CompressedManifestStaticFilesStorage`)
- **Frontend:** Django Templates, HTML, CSS, Bootstrap 5.3.3
- **Database:** Supabase Managed PostgreSQL (SSL required)
- **Database Driver:** Psycopg 3.3.9
- **Hosting Platform:** Render (Free Web Service over HTTPS)
- **Environment Management:** python-dotenv 1.2.4
- **Version Control:** Git and GitHub

## Implemented Features

### 1. Account Management
- Public farmer self-registration (`/accounts/register/`) with unique username/email validation, password confirmation, and forced `FARMER` role assignment
- Secure login (`/accounts/login/`) and CSRF-protected POST logout (`/accounts/logout/`)
- User profile view and update (`/accounts/profile/`) with server-side validation and read-only username/role
- Custom user model (`accounts.CustomUser`)

### 2. Role-Based Access Control & Dashboards
- **Administrator (`/dashboard/admin/`):** Accesses the Administrator Dashboard, views and manages all livestock records across farmers, and accesses Django Admin (`/admin/`).
- **Farmer (`/dashboard/farmer/`):** Accesses the Farmer Dashboard and manages only their own livestock records.
- Cross-role dashboard requests are blocked on the server with HTTP 403 (`PermissionDenied`).

### 3. Core Feature – Livestock Profiling
- Create new livestock records (`/livestock/add/`)
- View role-scoped livestock records (`/livestock/`) with `select_related("owner")`
- Search records by tag number, name, or breed
- Update existing livestock records (`/livestock/edit/<id>/`)
- Delete livestock records with confirmation and POST-only submission (`/livestock/delete/<id>/`)
- Strict server-side validation and database constraints (unique tag number, weight > 0, no future dates, acquisition date not before birth date, valid sex and status choices)

### 4. PD3 Security & Reliability Hardening
- `@login_required` and view-level role/ownership checks on every protected endpoint
- Farmers receive HTTP 404 when attempting to edit or delete another farmer's record by ID
- CSRF tokens on all POST forms; POST-only delete and logout; Post/Redirect/Get (PRG)
- Atomic database transactions (`transaction.atomic()`) on create, update, and delete
- Django ORM queries only (no raw SQL or `|safe` on user input)
- Custom `404.html` and `500.html` error pages with `DEBUG = False`

### Future Work (Not Implemented in PD4)
Dashboard cards labeled "Coming Soon" and features deferred from earlier roadmaps are documented as future work in the Final SRS:
- Breeding Management
- Livestock Selling
- Health & Vaccination Records
- Feeding Records
- In-App Admin User Management & System Monitoring UI / Reports
- Cloud media storage for profile photo uploads

## Deployment Steps Followed (Render + Supabase PostgreSQL)

1. **Prepared Production Settings (`deploy/production-settings` branch from `develop`):**
   - Configured `DEBUG` to default to `False` via environment variables in `config/settings.py`.
   - Configured `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` from environment variables and Render's `RENDER_EXTERNAL_HOSTNAME`.
   - Added `whitenoise.middleware.WhiteNoiseMiddleware`, `STATIC_ROOT = BASE_DIR / "staticfiles"`, `STATICFILES_DIRS = [BASE_DIR / "static"]`, and `CompressedManifestStaticFilesStorage` in `STORAGES`, plus a shared stylesheet `static/css/stocktrack.css`.
   - Added production HTTPS proxy/security settings (`SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, secure session/CSRF cookies, HSTS) when running on Render with `DEBUG = False`.
   - Added `gunicorn` and `whitenoise` to `requirements.txt`.
   - Created `build.sh` (executable LF script running `pip install -r requirements.txt`, `python manage.py collectstatic --no-input`, and `python manage.py migrate --no-input`), `Procfile`, and `render.yaml`.
2. **Verified Locally and Against Supabase:**
   - Verified `python manage.py collectstatic --no-input`, `python manage.py check --deploy` (0 issues), custom 404 rendering, and all 28 automated tests (`python manage.py test --keepdb`).
   - Verified all migrations were applied to Supabase PostgreSQL and seeded sample livestock records (`PIG-001`–`PIG-006`) alongside test accounts (`admin` and `user1`).
3. **Merged via Pull Requests to `main`:**
   - Opened PR `deploy/production-settings` → `develop`, merged, then opened PR `develop` → `main` and merged.
4. **Deployed Web Service on Render:**
   - Created a new **Web Service** on Render connected to the public GitHub repository (`Althea-Ambil/StockTrack-Ambil-Althea-G5`), branch `main`, runtime `Python 3`, plan `Free`.
   - Set **Build Command** to `./build.sh` and **Start Command** to `gunicorn config.wsgi:application`.
   - Added production **Environment Variables** in Render's dashboard (never committed to code): `DEBUG=False`, `SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT=5432`.
5. **Verified Live Production Site:**
   - Confirmed public HTTPS access at https://stocktrack-32fl.onrender.com.
   - Verified hashed WhiteNoise static CSS files (app and Django Admin), custom 404 page for invalid URLs, Farmer and Admin logins, role-based dashboard access control (HTTP 403 cross-role block), and Livestock Profiling CRUD + search.

## Local Installation and Setup

### Prerequisites
- Python 3.12+
- Git
- A Supabase PostgreSQL database

### Setup Commands

```bash
git clone https://github.com/Althea-Ambil/StockTrack-Ambil-Althea-G5.git
cd StockTrack-Ambil-Althea-G5
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in the project root (never commit `.env` to Git):

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
DB_NAME=your-database-name
DB_USER=your-database-user
DB_PASSWORD=your-database-password
DB_HOST=your-database-host
DB_PORT=5432
```

Run migrations, collect static files, and start the local server:

```bash
python manage.py migrate
python manage.py collectstatic --no-input
python manage.py runserver
```

## Testing

Run the full automated test suite and deployment check:

```bash
python manage.py test --keepdb
python manage.py check --deploy
```

| Application | Tests Passed |
|---|---:|
| Accounts | 9 |
| Dashboard | 9 |
| Livestock | 10 |
| **Total** | **28** |

## Project Structure

```text
stocktrack/
├── accounts/                  # Custom user model, registration, profile, tests
├── config/                    # Django settings (production-ready), URLs, WSGI/ASGI
├── dashboard/                 # Role-based Admin & Farmer dashboards, tests
├── livestock/                 # Core feature: Livestock Profiling CRUD, validation, tests
├── static/
│   └── css/stocktrack.css     # Shared stylesheet served via WhiteNoise
├── templates/
│   ├── accounts/              # register.html, profile.html
│   ├── registration/          # login.html
│   ├── 404.html               # Custom 404 Not Found page
│   └── 500.html               # Custom 500 Server Error page
├── docs/
│   ├── StockTrack-Ambil-Althea-G5-PD2.pdf
│   ├── StockTrack-Ambil-Althea-G5-PD3.pdf
│   └── StockTrack-Ambil-Althea-G5-SRS.pdf   # Final SRS
├── build.sh                   # Render build script (install, collectstatic, migrate)
├── Procfile                   # Gunicorn WSGI process definition
├── render.yaml                # Render Blueprint specification
├── manage.py
├── requirements.txt
├── README.md
└── .gitignore
```

## Version Control & Branching Workflow

All changes follow the repository branching workflow: work branches from `develop` → Pull Request into `develop` → Pull Request from `develop` into `main`.

- `main` – Production branch deployed to Render
- `develop` – Integration branch
- PD2 branches: `feature/user-profile`, `feature/livestock-profiling`
- PD3 branches: `fix/validation-errors`, `fix/profile-security`, `fix/dashboard-security`
- PD4 branches: `deploy/production-settings`, `deploy/final-srs-and-readme`

## License

This project was developed for academic purposes as part of CSIT327 – Information Management 2.
