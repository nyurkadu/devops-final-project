import logging
import os
import time

import psycopg2
from flask import Flask, jsonify, render_template, request

# Logs go to the container output (stdout/stderr). Alloy picks them up from there.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("guestbook")

app = Flask(__name__)


def get_conn():
    # All connection settings come from environment variables.
    # In Kubernetes the user and password come from a Secret.
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def query(sql, params=None, fetch=False) -> list[tuple]:
    # Returns the rows when fetch=True, otherwise an empty list.
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:  # "with conn" commits the transaction
            cur.execute(sql, params)
            return cur.fetchall() if fetch else []
    finally:
        conn.close()


def init_db():
    # The database may start later than the app, so we retry for about a minute.
    for attempt in range(1, 31):
        try:
            query(
                "CREATE TABLE IF NOT EXISTS messages ("
                "id SERIAL PRIMARY KEY, "
                "name TEXT NOT NULL, "
                "text TEXT NOT NULL, "
                "created_at TIMESTAMP NOT NULL DEFAULT now())"
            )
            log.info("database is ready")
            return
        except psycopg2.OperationalError as err:
            log.warning("database is not ready, attempt %d/30: %s", attempt, str(err).strip())
            time.sleep(2)
    raise RuntimeError("database is not reachable")


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    # Kubernetes calls this address to check that the process is alive.
    return jsonify(status="ok")


@app.get("/api/messages")
def list_messages():
    rows = query(
        "SELECT name, text, created_at FROM messages ORDER BY id DESC LIMIT 50",
        fetch=True,
    )
    return jsonify(
        [{"name": r[0], "text": r[1], "created_at": r[2].strftime("%Y-%m-%d %H:%M:%S")} for r in rows]
    )


@app.post("/api/messages")
def add_message():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:50]
    text = str(data.get("text", "")).strip()[:500]
    if not name or not text:
        return jsonify(error="name and text are required"), 400
    query("INSERT INTO messages (name, text) VALUES (%s, %s)", (name, text))
    log.info("new message saved: name=%s text=%s", name, text)
    return jsonify(status="saved"), 201


init_db()
