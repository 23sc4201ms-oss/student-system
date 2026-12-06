"""Vercel entrypoint for the Django project stored in student_system/."""
from pathlib import Path
import sys

PROJECT_DIRECTORY = str(Path(__file__).resolve().parent / 'student_system')
if PROJECT_DIRECTORY not in sys.path:
    sys.path.insert(0, PROJECT_DIRECTORY)

from student_system.wsgi import application  # noqa: E402, F401
