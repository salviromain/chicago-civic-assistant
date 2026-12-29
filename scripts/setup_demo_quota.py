"""Provision a dedicated quota role and store its URL for Cloud Run."""

import secrets
import subprocess
from urllib.parse import urlsplit, urlunsplit

import psycopg
from psycopg import sql

from scripts.setup_neon import neon_url

PROJECT = "gen-lang-client-0110972456"
SECRET = "demo-quota-database-url"


def main() -> None:
    owner_url = neon_url()
    gcloud = ["gcloud", "--project", PROJECT, "secrets"]
    names = subprocess.run([*gcloud, "list", "--format=value(name)"], check=True,
                           capture_output=True, text=True).stdout.splitlines()
    exists = any(name.rsplit("/", 1)[-1] == SECRET for name in names)
    password = None if exists else secrets.token_urlsafe(32)
    if exists:
        stored = subprocess.run([*gcloud, "versions", "access", "latest", f"--secret={SECRET}"],
                                check=True, capture_output=True, text=True).stdout.strip()
        # Check the existing credential before reapplying grants. Keep it valid
        # for the Cloud Run revisions that already use it.
        try:
            with psycopg.connect(stored, connect_timeout=5):
                pass
        except psycopg.Error:
            raise SystemExit("The stored demo quota credential could not connect.") from None
    with psycopg.connect(owner_url, connect_timeout=8) as conn:
        if password is not None:
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'civic_demo_quota'").fetchone()
            verb = sql.SQL("ALTER" if exists else "CREATE")
            conn.execute(verb + sql.SQL(" ROLE civic_demo_quota LOGIN PASSWORD {}").format(sql.Literal(password)))
        conn.execute("CREATE SCHEMA IF NOT EXISTS demo_quota")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS demo_quota.daily (
                day date NOT NULL,
                bucket text NOT NULL,
                requests integer NOT NULL CHECK (requests > 0),
                PRIMARY KEY (day, bucket)
            )
        """)
        conn.execute("REVOKE ALL ON SCHEMA demo_quota FROM PUBLIC, civic_reader")
        conn.execute("GRANT USAGE ON SCHEMA demo_quota TO civic_demo_quota")
        conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON demo_quota.daily TO civic_demo_quota")
    if password is not None:
        owner = urlsplit(owner_url)
        url = urlunsplit(owner._replace(netloc=f"civic_demo_quota:{password}@{owner.netloc.rsplit('@', 1)[-1]}"))
        subprocess.run([*gcloud, "create", SECRET, "--data-file=-"], input=url.encode(), check=True)
    subprocess.run([*gcloud, "add-iam-policy-binding", SECRET, "--quiet",
                    f"--member=serviceAccount:civic-api@{PROJECT}.iam.gserviceaccount.com",
                    "--role=roles/secretmanager.secretAccessor"], check=True, stdout=subprocess.DEVNULL)


if __name__ == "__main__":
    main()
