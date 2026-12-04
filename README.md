# INFRA COMMAND

**Integrated Area & Sector Public Infrastructure Project-Monitoring Platform** built with **Django 6.1.3**, **Tailwind CSS**, **Chart.js**, and **HTMX**.

INFRA COMMAND unifies physical engineering milestone tracking, PFMS milestone-gated fund disbursement auditing, What-If delay & overrun simulation, contractor accountability, crowd-sourced citizen verification, and an isolated multi-tenant builder reporting workspace.

---

## Core Modules (4 Django Apps)

| App | Purpose | Key Features |
| :--- | :--- | :--- |
| **`monitor`** | Master Surveillance & Dossiers | Zone/sector project explorer, 5-stage milestone pipeline with interactive subtasks, active stoppage blocker resolution, scheduled field audits, and project launchpad. |
| **`analytics`** | Fiscal Control & Simulation | Portfolio Chart.js visualizations, What-If Delay & Cost Overrun Simulator (Work Stoppage Days, land hold-up, material inflation, double shifts), PFMS Fund Tranche Auditor ($\ge 20\%$ spend-vs-progress audit lock), and CSV ledger exports. |
| **`governance`** | Contractor Accountability & Public Beacon | Contractor reliability scorecards, blacklisting toggles, 15-day statutory Show-Cause Notices, and the Public Citizen Transparency Beacon. |
| **`builder`** | Isolated Contractor Workspace | Separate login portal (`/builder/login/`) scoped strictly per contractor via `BuilderAccessRestrictionMiddleware`. Builders file daily End-of-Day (EOD) progress logs and reply to notices; Chief Engineer approval dynamically updates project progress and dossier charts. |

---

## Tech Stack

- **Backend:** Python 3.12, Django 6.1.3, `django-htmx` 1.29.0, SQLite (`db.sqlite3`)
- **Frontend:** Tailwind CSS (vendored locally in `monitor/static/vendor/`), Chart.js, Lucide Icons
- **Media:** Pillow 13.0.0 (`media/inspection_photos/`, `media/builder_dpr/`)

---

## Local Setup & Running

### 1. Create & Activate Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Apply Migrations & Seed Demo Data

```bash
python manage.py migrate
python manage.py seed_projects
python manage.py seed_builders
```

### 4. Run Tests (Optional)

```bash
python manage.py test
```

### 5. Start Development Server

```bash
python manage.py runserver
```

---

## Key Portal URLs

- **Authority Project Explorer:** `http://127.0.0.1:8000/`
- **Quick Launchpad & Inspection Log:** `http://127.0.0.1:8000/manage/`
- **Visual Analytics & Charts:** `http://127.0.0.1:8000/analytics/`
- **What-If Delay & Overrun Simulator:** `http://127.0.0.1:8000/analytics/simulator/`
- **PFMS Fund Tranche Auditor:** `http://127.0.0.1:8000/analytics/funds/`
- **Audit & Inspection Logs:** `http://127.0.0.1:8000/analytics/logs/`
- **Contractors & 15-Day Notices:** `http://127.0.0.1:8000/governance/contractors/`
- **Public Citizen Beacon:** `http://127.0.0.1:8000/governance/beacon/`
- **Isolated Contractor / Builder Login:** `http://127.0.0.1:8000/builder/login/`

---

## Seeded Builder Portal Accounts

Created by `python manage.py seed_builders` (each contractor can only view their own assigned projects and cannot access authority routes):

| Username | Password | Contractor Company | Assigned Projects |
| :--- | :--- | :--- | :--- |
| `builder_apex` | `Builder@123` | Apex Infra Engineering Ltd | `PRJ-NUM-05`, `PRJ-ECE-01` |
| `builder_larsen` | `Builder@123` | Larsen & Buildwell Pvt Ltd | `PRJ-WIS-03`, `PRJ-CSD-06` |
| `builder_vanguard` | `Builder@123` | Vanguard Civic Projects | `PRJ-SWA-02` |
| `builder_navodaya` | `Builder@123` | Navodaya Urban Lifelines | `PRJ-CMS-04` |
