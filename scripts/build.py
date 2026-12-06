"""Collect assets, with explicitly enabled production-only database migrations."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANAGE = ROOT / 'student_system' / 'manage.py'


def main():
    production = os.environ.get('VERCEL_ENV') == 'production'
    migrate = os.environ.get('RUN_MIGRATIONS_ON_BUILD', '').lower() in {'true', '1', 'yes'}
    if production and migrate:
        migration_env = os.environ.copy()
        if migration_env.get('DATABASE_URL_UNPOOLED'):
            migration_env['DATABASE_URL'] = migration_env['DATABASE_URL_UNPOOLED']
        subprocess.run([sys.executable, str(MANAGE), 'migrate', '--noinput'], env=migration_env, check=True)
    else:
        print('Database migrations skipped; production opt-in is required.', flush=True)
    subprocess.run([sys.executable, str(MANAGE), 'collectstatic', '--noinput'], check=True)
    print('Static assets collected. No login or administrator creation is needed.', flush=True)


if __name__ == '__main__':
    main()
