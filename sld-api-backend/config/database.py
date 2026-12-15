# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2021-2026 Diego Hernan La Falce (D10S0VSkY-OSS)

import os
from urllib.parse import quote

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker


def _database_url() -> str:
    """Prefer a full SQLALCHEMY_DATABASE_URL if given; otherwise assemble it from the
    DB_* parts (k8s Secret + values). Credentials are URL-encoded so passwords with
    reserved chars (@ : / ? # ...) don't break the URL. Fail closed if nothing is set."""
    url = os.getenv("SQLALCHEMY_DATABASE_URL", "").strip()
    if url:
        return url
    user = os.getenv("DB_USERNAME", "")
    host = os.getenv("DB_HOST", "")
    if not (user and host):
        raise RuntimeError(
            "Database config required: set SQLALCHEMY_DATABASE_URL, or DB_USERNAME + "
            "DB_PASS + DB_HOST (+ DB_PORT/DB_NAME/DB_ENGINE). See play-with-sld/.env.example."
        )
    engine = os.getenv("DB_ENGINE", "postgresql+psycopg")
    pwd = quote(os.getenv("DB_PASS", ""), safe="")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "restapi")
    return f"{engine}://{quote(user, safe='')}:{pwd}@{host}:{port}/{name}"


SQLALCHEMY_DATABASE_URL = _database_url()

# A bounded pool sized to the database, not the other way round: an unbounded one keeps
# every TCP connection it ever opened and ends up exhausting max_connections.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=int(os.getenv("DB_POOL_SIZE", "10")),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "20")),
    pool_timeout=int(os.getenv("DB_POOL_TIMEOUT", "30")),
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()
