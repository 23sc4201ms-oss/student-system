# JMM Campus

A Django workspace for student and teacher records, with a simple overview, top navigation, searchable directories, a course catalog, automatic record IDs, and responsive layouts. The workspace has no login or logout: visitors can view, create, edit, and delete records. POST requests still require CSRF protection and deletion requires confirmation.

**Live app:** [student-system-kohl.vercel.app](https://student-system-kohl.vercel.app) — deployed in the **JERSON (`jerson19`)** Vercel team and connected to Neon **JERSON / Student System / production / jmm_db**.

Production browser checks passed for student and teacher creation, editing, details, deletion, search, navigation, and mobile layouts. Temporary test records were removed. The footer is part of the document and appears after scrolling to the bottom. The Subjects page and teacher subject controls have been removed from the interface. The source is published in this repository. Automatic deployments from GitHub still require adding the GitHub Login Connection in the Vercel account; the current production deployment was published through the Vercel CLI.

Custom model attributes and PostgreSQL columns use the `jmm_` prefix, including `jmm_student_id`, `jmm_name`, `jmm_email`, and `jmm_teacher_id`. Migration `0011_jmm_field_names` renames existing columns, constraints, and indexes while preserving records, account relationships, and ID counters. Earlier migrations retain their historical names so existing databases can upgrade correctly.

## Run locally

Use Python 3.13 or 3.14 and PostgreSQL. Create a PostgreSQL database named `jmm_db`, copy `.env.example` to `.env`, set your PostgreSQL credentials, and generate a unique `DJANGO_SECRET_KEY`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe student_system/manage.py migrate
.\.venv\Scripts\python.exe student_system/manage.py runserver
```

Open `http://127.0.0.1:8000/`. Migrations populate the course catalog; they do not require creating a sign-in account. Student and teacher records are managed separately, and the overview shows student, teacher, and course totals.

## Neon and Vercel

1. In the **JERSON** Neon organization, use the existing **`Student System`** project (`young-dust-08391084`) and its **`production`** branch. The PostgreSQL database is **`jmm_db`** in the Ohio region. In the Neon Tables view, refresh and select **`jmm_db` → `public`** to see the Django tables. This app rejects database URLs pointing to another database.
2. Deploy **`student-system`** in the **JERSON (`jerson19`)** Vercel team: [open project settings](https://vercel.com/jerson19/student-system/settings). The source repository is **`23sc4201ms-oss/student-system`**. Use the repository root as the Root Directory. `vercel.json` provides the build command and `pyproject.toml` provides the WSGI entrypoint.
3. Set production environment variables in Vercel:

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Neon **pooled** PostgreSQL URL for `jmm_db`, including `sslmode=require` |
| `DATABASE_URL_UNPOOLED` | Neon **direct** URL for the same database, for migrations |
| `DJANGO_SECRET_KEY` | A unique random secret, at least 50 characters |
| `DJANGO_DEBUG` | `false` |
| `RUN_MIGRATIONS_ON_BUILD` | `true` to apply migrations during production builds |
| `DJANGO_ALLOWED_HOSTS` | Any additional custom domain; Vercel deployment domains are added automatically |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Any additional custom origin, including `https://` |

4. Deploy the `main` branch. Production builds apply migrations only when explicitly enabled, then collect static files. Preview builds never migrate a database. Configure a separate Neon development branch for preview deployments; its database should also be named `jmm_db`.
5. Verify `/healthz/`, the dashboard, both directories, and a complete create/edit/delete workflow. `/healthz/` checks application startup only; the dashboard also exercises the database.

Keep `.env`, database files, and credentials out of Git. No public deployment is complete until a Vercel URL and working Neon connection have been verified.

Deployment configuration follows the official [Vercel Django guide](https://vercel.com/docs/frameworks/full-stack/django) and [Neon Django guide](https://neon.com/docs/guides/django).

## Check changes

```powershell
.\.venv\Scripts\python.exe student_system/manage.py check
.\.venv\Scripts\python.exe student_system/manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe student_system/manage.py test students --noinput
```

Tests use a separate PostgreSQL database, `test_jmm_db`, created and removed by Django. They cover public CRUD, validation, filters, pagination, CSRF, automatic IDs, concurrency, migration preservation, and production settings. The PostgreSQL test role needs permission to create databases.
