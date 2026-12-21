"""Small additive migrations for existing installations.

These migrations only add nullable profile-reference columns. Existing user data is preserved.
"""
from sqlalchemy import inspect, text

from app.db import engine
from app.core.config import settings


def run_additive_migrations():
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    statements = {
        "users": [
            ("email_verified", "BOOLEAN NOT NULL DEFAULT TRUE"),
            ("role", "VARCHAR(20) NOT NULL DEFAULT 'user'"),
        ],
        "career_profiles": [
            ("contact_name", "VARCHAR(150)"),
            ("contact_email", "VARCHAR(255)"),
            ("contact_phone", "VARCHAR(50)"),
        ],
        "resume_documents": [
            ("career_profile_id", "INTEGER"),
        ],
        "job_applications": [
            ("career_profile_id", "INTEGER"),
            ("resume_document_id", "INTEGER"),
        ],
        "agent_settings": [
            ("daily_digest_email_enabled", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("last_daily_digest_at", "TIMESTAMP"),
            ("search_failure_count", "INTEGER NOT NULL DEFAULT 0"),
            ("search_retry_after", "TIMESTAMP"),
            ("search_lock_until", "TIMESTAMP"),
        ],
    }
    with engine.begin() as connection:
        for table, columns in statements.items():
            if table not in tables:
                continue
            existing = {column["name"] for column in inspect(connection).get_columns(table)}
            for name, sql_type in columns:
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))
            if table == "users":
                admin_emails = {value.strip().lower() for value in settings.admin_emails.split(",") if value.strip()}
                for email in admin_emails:
                    connection.execute(text("UPDATE users SET role = 'admin' WHERE lower(email) = :email"), {"email": email})
            if "career_profile_id" in {name for name, _ in columns}:
                connection.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_career_profile_id ON {table} (career_profile_id)"))
