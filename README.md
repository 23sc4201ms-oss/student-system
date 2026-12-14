# JMM Campus

A Django workspace for student and teacher records, with a simple overview, top navigation, searchable directories, a course catalog, automatic record IDs, and responsive layouts. The workspace has no login or logout: visitors can view, create, edit, and delete records. POST requests still require CSRF protection and deletion requires confirmation.

**Live app:** [student-system-kohl.vercel.app](https://student-system-kohl.vercel.app) — deployed in the **JERSON (`jerson19`)** Vercel team and connected to Neon **JERSON / Student System / production / jmm_db**.

Production browser checks passed for student and teacher creation, editing, details, deletion, search, navigation, and mobile layouts. Temporary test records were removed. The footer is part of the document and appears after scrolling to the bottom. The Subjects page and teacher subject controls have been removed from the interface. The source is published in this repository. Automatic deployments from GitHub still require adding the GitHub Login Connection in the Vercel account; the current production deployment was published through the Vercel CLI.

Student and teacher records store first, middle, and last names separately. Full names are computed for display; neither table stores a `jmm_name`, account link, or subject. Students select a course from the course catalog. The student directory filters by course, year level, and search together, preserving selections across pages. The interface uses light blue accents and a minimal centered footer that appears after scrolling.

| Table | Columns |
| --- | --- |
| `students` | `id`, `jmm_student__id`, `jmm_first_name`, `jmm_middle_name`, `jmm_last_name`, `jmm_age`, `jmm_email`, `jmm_year_level`, `jmm_course`, `jmm_address` |
| `teachers` | `id`, `jmm_teacher_id`, `jmm_first_name`, `jmm_middle_name`, `jmm_last_name`, `jmm_age`, `jmm_email`, `jmm_department`, `jmm_address` |

The Python student field `jmm_student_id` maps to database column `jmm_student__id` using `db_column`; the teacher field and column are both `jmm_teacher_id`. The old eleven-file migration chain is consolidated in `0001_jmm_initial`, which recognizes databases that already completed that chain. `0002_simplify_record_columns` removes the unwanted columns and renames the ID columns while preserving primary keys, retained record values, and ID counters. It also preserves legacy full names in the separate name fields when both first and last names were empty. `0003_restore_student_course` restores the student course column. `0004_order_record_columns` renames `teacher_id` to `jmm_teacher_id` and arranges the actual PostgreSQL columns in the exact order above. It stages values inside the existing tables in a single transaction, retaining table identities, primary keys, ID sequences, constraints, indexes, defaults, and records. It creates no tables or views. Unhandled external column dependencies cause a rollback. Records whose original course is unavailable remain unassigned until edited; new and edited student forms require a course. Back up existing databases before applying schema changes. Databases with a partially applied old migration chain must finish that chain from the earlier release before upgrading.

## Run locally

Teacher models, forms, views, URL routes, admin registration, and the `seed_teachers` command live in `student_system/teachers`, registered as `teachers.apps.TeachersConfig`. Shared record validation and view helpers live in `student_system/common`. The student form lives in `student_system/students/templates/student_form.html`; the teacher form lives in `student_system/teachers/templates/teachers/teacher_form.html`. Both use crispy forms and share the base layout. The student form and list inherit their layouts from `students/catalog_form.html` and `students/catalog_list.html`. The student directory uses `students/templates/student_list.html`; the teacher directory uses `teachers/templates/teachers/teacher_list.html`, with shared record details under `templates/students`. The student list filters and record forms render with crispy forms. Page-specific CSS stays inline in each page template, keeping `base.html` shorter. Student deletion uses `students/templates/student_confirm_delete.html` with a crispy confirmation form; teacher deletion uses `teachers/templates/teachers/teacher_confirm_delete.html`. The layout, inline shared CSS, navigation, icons, pagination, and notifications live in `student_system/students/templates/students/base.html`; home styles live directly in `students/home.html`. Teacher URLs remain under `/students/teachers/`. The teacher app's initial migration and `students/0005_teacher_courses` transfer model ownership without recreating the existing `teachers` or `teacher_id_sequences` tables; existing content type IDs and permission assignments are preserved. Apply both with the normal `migrate` command.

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
```
