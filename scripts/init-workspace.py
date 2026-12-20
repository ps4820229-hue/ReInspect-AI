#!/usr/bin/env python3
"""Explicit first-run empty property provisioning; never merges existing identities."""
from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--username', default='manager')
    parser.add_argument('--name', default='Property manager')
    parser.add_argument('--property-name', default='Property workspace')
    parser.add_argument('--property-id', default='property-workspace')
    args = parser.parse_args(argv)
    try:
        from dotenv import dotenv_values
        from sqlalchemy.engine import make_url
        from sqlalchemy.exc import SQLAlchemyError
        env = {key: value for key, value in dotenv_values(ROOT / '.env', interpolate=False).items() if value is not None}
        env.update(os.environ)
        if env.get('REINSPECT_WORKSPACE', 'production') != 'production':
            raise ValueError('Select REINSPECT_WORKSPACE=production; development workspaces use the separate optional fixture setup.')
        runtime = Path(env.get('REINSPECT_RUNTIME', ROOT / '.runtime-production')).expanduser()
        if not runtime.is_absolute():
            runtime = ROOT / runtime
        runtime = runtime.resolve()
        url = make_url(env.get('DATABASE_URL', 'sqlite:///' + str(runtime / 'reinspect.db')))
        if url.get_backend_name() != 'sqlite' or not url.database or url.database == ':memory:' or url.query:
            raise ValueError('First-run provisioning supports a new file-backed SQLite workspace only.')
        database = Path(url.database)
        if not database.is_absolute():
            database = ROOT / database
        database = database.resolve()
        if database.exists():
            raise ValueError('Selected database already exists. No account or record was changed. Use start-local.sh for the existing workspace.')
        username = args.username.strip().lower()
        if not re.fullmatch(r'[a-z][a-z0-9_.-]{2,79}', username):
            raise ValueError('Use a 3–80 character manager username beginning with a letter.')
        if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}', args.property_id):
            raise ValueError('Use a property ID containing 1–80 letters, digits, periods, underscores or hyphens.')
        if not args.name.strip() or len(args.name) > 100 or not args.property_name.strip() or len(args.property_name) > 200:
            raise ValueError('Provide a manager name of 1–100 characters and property name of 1–200 characters.')
        password = getpass.getpass('New manager password (12–200 characters): ')
        if not 12 <= len(password) <= 200:
            raise ValueError('Use a private manager password of 12–200 characters. No account was created.')
        if password != getpass.getpass('Confirm new manager password: '):
            raise ValueError('Passwords do not match. No account was created.')
        database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Exclusive reservation prevents concurrent initializers overwriting data.
        descriptor = os.open(database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        env.update(REINSPECT_WORKSPACE='production', REINSPECT_RUNTIME=str(runtime),
                   DATABASE_URL='sqlite:///' + str(database), REINSPECT_SIMULATOR='false',
                   ROBOT_MODE='replay', PHYSICAL_DISPATCH_ENABLED='false', ALLOW_LIVE_CONNECTION='false')
        os.chdir(ROOT)
        subprocess.run([sys.executable, '-m', 'alembic', '-c', 'backend/alembic.ini', 'upgrade', 'head'], cwd=ROOT, env=env, check=True)
        os.environ.update(env)
        sys.path.insert(0, str(ROOT / 'backend'))
        from app.db import SessionLocal, uid, now
        from app.models import User, Role, Property, Membership, WorkspaceState
        from app.security import hash_password
        from app.services import audit
        with SessionLocal() as db:
            for role in ('admin', 'manager', 'resident', 'worker', 'integration'):
                if not db.get(Role, role):
                    db.add(Role(id=role, name=role.capitalize()))
            db.flush()
            db.add(Property(id=args.property_id, name=args.property_name.strip(), settings={
                'configured': False, 'workspace': 'production', 'time_zone': 'Asia/Kolkata'}))
            db.flush()
            user = User(id=uid('MANAGER-'), username=username, name=args.name.strip(),
                        role='manager', password_hash=hash_password(password), active=True)
            db.add(user)
            db.flush()
            db.add(Membership(user_id=user.id, property_id=args.property_id, state='active',
                              membership_type='manager', access_policy='approval_required',
                              approved_by=user.id, approved_at=now()))
            db.add(WorkspaceState(id='environment', value='production'))
            audit(db, args.property_id, user.id, 'workspace.initialized', args.property_id,
                  {'source': 'explicit_local_cli', 'existing_identities_copied': False})
            db.commit()
        password = None
        print('Empty production property created: ' + args.property_id + '. Manager username: ' + username + '.')
        print('No buildings, floors, robots or operational records were fabricated. Password was not printed or saved in a credentials file.')
        print('Start: ./scripts/start-local.sh. Provision the administrator separately with scripts/provision-admin.py.')
        return 0
    except ImportError:
        print('Workspace initialization failed: install runtime dependencies with ./scripts/setup.sh.', file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print('Workspace initialization failed: database transaction could not be completed. The database was retained for operator review; no credentials were printed.', file=sys.stderr)
        return 1
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        # Retain any partial file for review; never erase a database automatically.
        print('Workspace initialization refused/failed: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
