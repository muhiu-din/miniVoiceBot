import sqlite3

from pathlib import Path

from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR.parent / "data"

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

DB_PATH = DATA_DIR / "voicebot.db"


# ============================
# DATABASE CONNECTION
# ============================

@contextmanager
def get_db():

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    try:

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        yield connection

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# ============================
# INITIALIZE DATABASE
# ============================

def init_db():

    with get_db() as db:

        db.execute(
            "PRAGMA journal_mode = WAL"
        )

        db.executescript("""

            CREATE TABLE IF NOT EXISTS tenants (

                id TEXT PRIMARY KEY,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP

            );


            CREATE TABLE IF NOT EXISTS documents (

                id TEXT PRIMARY KEY,

                tenant_id TEXT NOT NULL,

                title TEXT NOT NULL,

                raw_text TEXT NOT NULL,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                UNIQUE (tenant_id, id),

                FOREIGN KEY (tenant_id)
                    REFERENCES tenants(id)
                    ON DELETE CASCADE

            );


            CREATE TABLE IF NOT EXISTS facts (

                id TEXT PRIMARY KEY,

                tenant_id TEXT NOT NULL,

                document_id TEXT NOT NULL,

                fact_json TEXT NOT NULL,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (tenant_id, document_id)
                    REFERENCES documents(tenant_id, id)
                    ON DELETE CASCADE

            );


            CREATE TABLE IF NOT EXISTS chunks (

                id TEXT PRIMARY KEY,

                tenant_id TEXT NOT NULL,

                document_id TEXT NOT NULL,

                content TEXT NOT NULL,

                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (tenant_id, document_id)
                    REFERENCES documents(tenant_id, id)
                    ON DELETE CASCADE

            );


            CREATE INDEX IF NOT EXISTS idx_documents_tenant
                ON documents(tenant_id);


            CREATE INDEX IF NOT EXISTS idx_facts_document
                ON facts(tenant_id, document_id);


            CREATE INDEX IF NOT EXISTS idx_chunks_document
                ON chunks(tenant_id, document_id);

        """)


    print("Database initialized successfully")