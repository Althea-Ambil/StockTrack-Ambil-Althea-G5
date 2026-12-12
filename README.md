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

### 2. Role-Based Access Control & Live Dashboards
- **Administrator (`/dashboard/admin/`):** Accesses the Administrator Dashboard with live system-wide KPIs, manages all livestock, breeding, sales, health, and feeding records across farmers, manages user accounts, monitors system activity, exports reports, and accesses Django Admin (`/admin/`).
- **Farmer (`/dashboard/farmer/`):** Accesses the Farmer Dashboard with owner-scoped KPIs and manages only their own livestock, breeding, selling, health, feeding, and report data.
- Cross-role dashboard and admin-only requests are blocked on the server with HTTP 403 (`PermissionDenied`).

### 3. Livestock Profiling & Animal Detail
- Create new livestock records (`/livestock/add/`)
- View role-scoped livestock records (`/livestock/`) with `select_related("owner")`, search by tag number/name/breed, and filter by status
- Unified animal profile detail page (`/livestock/<id>/`) summarizing linked breeding history, sale status, health & vaccination records, feeding logs, and feed-to-weight ratio with quick-add actions
- Update existing livestock records (`/livestock/edit/<id>/`)
- Delete livestock records with confirmation and POST-only submission (`/livestock/delete/<id>/`)
- Strict server-side validation and database constraints (unique tag number, weight > 0, no future dates, acquisition date not before birth date, valid sex and status choices)

### 4. Breeding Management
- Full CRUD (`/breeding/`, `/breeding/add/`, `/breeding/edit/<id>/`, `/breeding/delete/<id>/`) with role scoping, search, and status filtering (`PENDING`, `CONFIRMED`, `FARROWED`, `FAILED`)
- Tracks sow/boar pairings (supporting internal boars or external/AI), automatic 114-day gestation calculation for expected farrowing dates, actual farrowing dates, and litter outcomes (total born & piglets alive)
- Server-side validation and PostgreSQL/SQLite `CheckConstraint`s (female sow / male boar enforcement, chronological dates, required actual farrowing date when farrowed, `piglets_alive <= litter_size`)

### 5. Livestock Selling & Revenue Tracking
- Full CRUD (`/sales/`, `/sales/add/`, `/sales/edit/<id>/`, `/sales/delete/<id>/`) with role scoping, search, payment status filtering (`PAID`, `PENDING`, `PARTIAL`), and revenue KPIs (gross revenue, paid revenue, average sale price, price/kg)
- One-to-one sale linkage prevents double-selling the same animal; recording a sale atomically transitions the animal's status to `SOLD`, and deleting a sale restores it to `ACTIVE`

### 6. Health & Vaccination Records
- Full CRUD (`/health/`, `/health/add/`, `/health/edit/<id>/`, `/health/delete/<id>/`) covering vaccinations, treatments/medications, veterinary checkups, deworming, and illness/injury logs
- Tracks attending veterinarian, medication/dosage, treatment costs, follow-up status, and `next_due_date` booster reminders with overdue indicators

### 7. Feeding Records & Conversion Metrics
- Full CRUD (`/feeding/`, `/feeding/add/`, `/feeding/edit/<id>/`, `/feeding/delete/<id>/`) for daily feed types, ration quantities (kg), feeding times (`MORNING`, `AFTERNOON`, `EVENING`, `DAILY_TOTAL`), and feed costs
- Automatically computes per-animal cumulative feed consumption and feed-to-weight conversion ratios

### 8. In-App Admin User Management
- Admin-only user management portal (`/accounts/users/`, `/accounts/users/add/`, `/accounts/users/edit/<id>/`, `/accounts/users/toggle/<id>/`, `/accounts/users/delete/<id>/`) blocked with HTTP 403 for Farmers
- Search and filter users by role and active status, create/edit accounts, assign roles, toggle active status via POST-only actions, and enforce self-lockout and last-active-admin protections

### 9. System Monitoring, Audit Logs & Reports / Summaries
- **System Monitoring (`/dashboard/monitoring/` — Admin only):** System-wide metrics across all modules, per-farmer activity overview, and a searchable/filterable `ActivityLog` audit trail tracking record creation, updates, deletions, and user management actions
- **Reports & Summaries (`/dashboard/reports/` — Role-scoped):** Consolidated herd, breeding, financial (gross/paid revenue, feed & health costs, net operating margin), health, and feeding summaries with date-range filtering, optional admin farmer filtering, print-friendly layout, and formula-sanitized CSV exports (`/dashboard/reports/export/`)

### 10. PD3 Security & Reliability Hardening
- `@login_required` and view-level role/ownership checks on every protected endpoint
- Farmers receive HTTP 404 when attempting to view, edit, or delete another farmer's records by ID, and HTTP 403 on Admin-only endpoints
- CSRF tokens on all POST forms; POST-only delete, user active-toggle, and logout; Post/Redirect/Get (PRG)
- Atomic database transactions (`transaction.atomic()`) on all create, update, and delete operations
- Django ORM queries only (no raw SQL or `|safe` on user input)
- Custom `404.html` and `500.html` error pages with `DEBUG = False`

### Remaining Future Work
- Cloud media storage (such as Supabase Storage or S3) for persistent user profile photo uploads across ephemeral cloud deployments (the `profile_photo` column already exists on `CustomUser`)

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

Create a `.env` file in the project root (never commit `.env` to Git). When `DB_HOST` is omitted locally, StockTrack automatically falls back to SQLite (`db.sqlite3`) for convenient local development and testing; setting `DB_*` connects directly to Supabase PostgreSQL:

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
| Accounts | 17 |
| Dashboard | 13 |
| Livestock | 20 |
| **Total** | **50** |

## Project Structure

```text
stocktrack/
├── accounts/                  # Custom user model, registration, profile, admin user management, tests
├── config/                    # Django settings (production-ready + local SQLite fallback), URLs, WSGI/ASGI
├── dashboard/                 # Role-based Admin & Farmer dashboards, ActivityLog, monitoring, reports & CSV export, tests
├── livestock/                 # Livestock Profiling + Breeding, Selling, Health & Vaccination, Feeding modules, tests
├── static/
│   └── css/stocktrack.css     # Shared stylesheet served via WhiteNoise
├── templates/
│   ├── base.html              # Shared authenticated layout & responsive module navigation
│   ├── accounts/              # register.html, profile.html, user_list/form/confirm_delete.html
│   ├── registration/          # login.html
│   ├── 404.html               # Custom 404 Not Found page
│   └── 500.html               # Custom 500 Server Error page
├── docs/
│   ├── StockTrack-Ambil-Althea-G5-PD2.pdf
│   ├── StockTrack-Ambil-Althea-G5-PD3.pdf
│   └── StockTrack-Ambil-Althea-G5-SRS.pdf   # Final SRS (PD4)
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
- Post-PD4 feature completion: `feature/complete-remaining-modules`

## License

This project was developed for academic purposes as part of CSIT327 – Information Management 2.
