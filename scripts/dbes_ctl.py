"""Cross-platform local runtime controller for DBES (PostgreSQL, env, migrations, backups).

Replaces restricted PowerShell script invocations cleanly via Python on Windows.
"""

import argparse
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
PG_BIN = RUNTIME / "pgsql" / "bin"
PG_DATA = RUNTIME / "pgdata"
PG_LOG = RUNTIME / "postgres.log"
ENV_FILE = ROOT / ".env"


def parse_env() -> dict[str, str]:
    vals: dict[str, str] = {}
    if not ENV_FILE.exists():
        return vals
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        vals[k.strip()] = v.strip().strip('"')
    return vals


def cmd_setup_env() -> None:
    if ENV_FILE.exists():
        print(f".env already exists at {ENV_FILE}")
        return
    db_pass = secrets.token_hex(16)
    jwt_secret = secrets.token_hex(32)
    demo_voter_pass = f"VoterDemo#{secrets.token_hex(4)}"
    demo_officer_pass = f"ScrutinyDemo#{secrets.token_hex(4)}"
    demo_admin_pass = f"AdminDemo#{secrets.token_hex(4)}"
    content = f"""DBES_APP_NAME="Digital Bar Election System (DBES)"
DBES_ENVIRONMENT="development_demo"
DBES_DEMO_BANNER_ENABLED=true
DBES_ALLOW_LIVE_VOTING=false

DBES_API_HOST=127.0.0.1
DBES_API_PORT=8000
DBES_CORS_ORIGINS=http://127.0.0.1:3001,http://localhost:3001,http://127.0.0.1:3002,http://localhost:3002,http://127.0.0.1:3003,http://localhost:3003,http://127.0.0.1:3004,http://localhost:3004

DBES_DATABASE_URL=postgresql+psycopg://dbes_app:{db_pass}@127.0.0.1:55432/dbes_demo
DBES_POSTGRES_HOST=127.0.0.1
DBES_POSTGRES_PORT=55432
DBES_POSTGRES_DB=dbes_demo
DBES_POSTGRES_USER=dbes_app
DBES_POSTGRES_PASSWORD={db_pass}

DBES_JWT_SECRET_KEY={jwt_secret}
DBES_JWT_ALGORITHM=HS256
DBES_ACCESS_TOKEN_EXPIRE_MINUTES=30
DBES_REFRESH_TOKEN_EXPIRE_HOURS=12
DBES_MFA_ISSUER="DBES-Local-Demo"
DBES_LOGIN_MAX_ATTEMPTS=5
DBES_LOGIN_LOCKOUT_MINUTES=15
DBES_RATE_LIMIT_PER_MINUTE=240

DBES_DEMO_STORAGE_DIR=D:\\DBES\\backend\\demo_storage
DBES_MAX_UPLOAD_SIZE_MB=5
DBES_DEMO_VOTER_PASSWORD={demo_voter_pass}
DBES_DEMO_OFFICER_PASSWORD={demo_officer_pass}
DBES_DEMO_ADMIN_PASSWORD={demo_admin_pass}

NEXT_PUBLIC_DBES_API_URL=http://127.0.0.1:8000/api/v1
NEXT_PUBLIC_DBES_DEMO_MODE=true
"""
    ENV_FILE.write_text(content, encoding="utf-8")
    print(f"Created {ENV_FILE} with generated local secrets.")


def cmd_start_db() -> None:
    cmd_setup_env()
    env_vals = parse_env()
    pg_port = env_vals.get("DBES_POSTGRES_PORT", "55432")
    pg_db = env_vals.get("DBES_POSTGRES_DB", "dbes_demo")
    pg_user = env_vals.get("DBES_POSTGRES_USER", "dbes_app")
    pg_pass = env_vals["DBES_POSTGRES_PASSWORD"]

    initdb = str(PG_BIN / "initdb.exe")
    pg_ctl = str(PG_BIN / "pg_ctl.exe")
    pg_isready = str(PG_BIN / "pg_isready.exe")
    createdb = str(PG_BIN / "createdb.exe")
    psql = str(PG_BIN / "psql.exe")

    if not (PG_DATA / "PG_VERSION").exists():
        PG_DATA.mkdir(parents=True, exist_ok=True)
        pw_tmp = RUNTIME / "tmp" / "pgpass.tmp"
        pw_tmp.parent.mkdir(parents=True, exist_ok=True)
        pw_tmp.write_text(pg_pass, encoding="ascii")
        try:
            subprocess.run(
                [initdb, "-D", str(PG_DATA), "-U", pg_user, "-E", "UTF8", "--locale=C", "--auth=scram-sha-256", f"--pwfile={pw_tmp}"],
                check=True,
            )
        finally:
            pw_tmp.unlink(missing_ok=True)
        conf = PG_DATA / "postgresql.conf"
        conf.write_text(
            conf.read_text(encoding="utf-8") + f"\nlisten_addresses = '127.0.0.1'\nport = {pg_port}\n",
            encoding="utf-8",
        )

    ready = subprocess.run([pg_isready, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user], capture_output=True)
    if ready.returncode != 0:
        subprocess.run([pg_ctl, "-D", str(PG_DATA), "-l", str(PG_LOG), "-o", f"-p {pg_port}", "start"], check=True)
        time.sleep(2)

    child_env = os.environ.copy()
    child_env["PGPASSWORD"] = pg_pass
    for db_name in (pg_db, f"{pg_db}_test"):
        chk = subprocess.run(
            [psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", "postgres", "-tAc", f"SELECT 1 FROM pg_database WHERE datname='{db_name}'"],
            env=child_env,
            capture_output=True,
            text=True,
        )
        if chk.stdout.strip() != "1":
            subprocess.run([createdb, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-E", "UTF8", db_name], env=child_env, check=True)

    subprocess.run([pg_isready, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user], check=True)
    print(f"PostgreSQL 17 ready on 127.0.0.1:{pg_port} (databases: {pg_db}, {pg_db}_test)")


def cmd_stop_db() -> None:
    pg_ctl = str(PG_BIN / "pg_ctl.exe")
    if (PG_DATA / "postmaster.pid").exists():
        subprocess.run([pg_ctl, "-D", str(PG_DATA), "stop", "-m", "fast"], check=True)
    else:
        print("PostgreSQL is not running.")


def cmd_backup_db(verify_restore: bool = False) -> None:
    env_vals = parse_env()
    pg_port = env_vals.get("DBES_POSTGRES_PORT", "55432")
    pg_db = env_vals.get("DBES_POSTGRES_DB", "dbes_demo")
    pg_user = env_vals.get("DBES_POSTGRES_USER", "dbes_app")
    child_env = os.environ.copy()
    child_env["PGPASSWORD"] = env_vals["DBES_POSTGRES_PASSWORD"]

    backup_dir = ROOT / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_file = backup_dir / f"dbes_demo_{stamp}.sql"

    subprocess.run(
        [str(PG_BIN / "pg_dump.exe"), "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", pg_db, "--clean", "--if-exists", "-f", str(out_file)],
        env=child_env,
        check=True,
    )
    digest = hashlib.sha256(out_file.read_bytes()).hexdigest()
    (backup_dir / f"{out_file.name}.sha256").write_text(f"{digest}  {out_file.name}\n", encoding="ascii")
    print(f"Backup created: {out_file} ({out_file.stat().st_size} bytes, sha256={digest})")

    if verify_restore:
        psql = str(PG_BIN / "psql.exe")
        restore_db = "dbes_restore_check"
        subprocess.run([psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {restore_db};"], env=child_env, check=True)
        subprocess.run([psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", "postgres", "-c", f"CREATE DATABASE {restore_db};"], env=child_env, check=True)
        subprocess.run([psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", restore_db, "-v", "ON_ERROR_STOP=1", "-f", str(out_file)], env=child_env, check=True, stdout=subprocess.DEVNULL)
        res = subprocess.run([psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", restore_db, "-tAc", "SELECT count(*) FROM audit_events;"], env=child_env, check=True, capture_output=True, text=True)
        subprocess.run([psql, "-h", "127.0.0.1", "-p", pg_port, "-U", pg_user, "-d", "postgres", "-c", f"DROP DATABASE IF EXISTS {restore_db};"], env=child_env, check=True)
        print(f"Restore verification PASSED (audit_events rows restored: {res.stdout.strip()})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["setup-env", "start-db", "stop-db", "backup-db"])
    parser.add_argument("--verify-restore", action="store_true")
    args = parser.parse_args()
    if args.action == "setup-env":
        cmd_setup_env()
    elif args.action == "start-db":
        cmd_start_db()
    elif args.action == "stop-db":
        cmd_stop_db()
    elif args.action == "backup-db":
        cmd_backup_db(verify_restore=args.verify_restore)
