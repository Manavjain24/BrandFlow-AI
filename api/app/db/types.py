"""Backend-portable column types.

Models must work on PostgreSQL (Supabase, production) and SQLite (local
dev/tests) — see database_design.md §1.
"""

from sqlalchemy import JSON, BigInteger, Integer
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on PostgreSQL, plain JSON on SQLite.
JsonVariant = JSON().with_variant(JSONB(), "postgresql")

# BIGSERIAL-style autoincrement PK on PostgreSQL; SQLite requires plain
# INTEGER PRIMARY KEY for rowid autoincrement.
BigIntPk = BigInteger().with_variant(Integer(), "sqlite")
