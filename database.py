import os


def connect():
    import psycopg
    return psycopg.connect(os.environ["DATABASE_URL"])


def initialize(db):
    db.execute("SELECT pg_advisory_xact_lock(44004)")
    db.execute("""CREATE TABLE IF NOT EXISTS papers(
        id text PRIMARY KEY, title text NOT NULL, pdf bytea NOT NULL,
        notes text DEFAULT '', added timestamptz DEFAULT now())""")
    db.execute("""CREATE TABLE IF NOT EXISTS passages(
        id serial PRIMARY KEY, paper text REFERENCES papers ON DELETE CASCADE,
        page int NOT NULL, body text NOT NULL)""")

    db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    db.execute("ALTER TABLE passages ADD COLUMN IF NOT EXISTS embedding vector(768)")

    db.execute("ALTER TABLE papers ADD COLUMN IF NOT EXISTS collection text NOT NULL DEFAULT ''")
    db.execute("ALTER TABLE papers ADD COLUMN IF NOT EXISTS tags text[] NOT NULL DEFAULT '{}'")
    db.execute("ALTER TABLE papers ADD COLUMN IF NOT EXISTS info jsonb")
    db.execute("""CREATE TABLE IF NOT EXISTS chat_turns(
        id bigserial PRIMARY KEY, scope text NOT NULL, question text NOT NULL,
        response text NOT NULL, evidence jsonb NOT NULL, created timestamptz DEFAULT now())""")
    db.execute("CREATE INDEX IF NOT EXISTS chat_scope ON chat_turns(scope,id)")
