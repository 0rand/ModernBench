import json
import sqlite3
import os


DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "benchmarks.db")


def get_connection(db_path=None):
    path = db_path or DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=None):
    conn = get_connection(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            url TEXT NOT NULL,
            model TEXT NOT NULL,
            temperature REAL,
            max_tokens INTEGER,
            status TEXT DEFAULT 'running'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            question_id TEXT NOT NULL,
            question_text TEXT NOT NULL,
            reference_answer TEXT NOT NULL,
            category TEXT,
            tags TEXT,
            FOREIGN KEY (run_id) REFERENCES runs(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id INTEGER NOT NULL,
            generated_answer TEXT,
            jaccard_score REAL,
            premise_score REAL,
            reasoning_score REAL,
            calibration_score REAL,
            usefulness_score REAL,
            overall_score REAL,
            ttft_ms REAL,
            decode_tps REAL,
            prompt_tps REAL,
            inter_token_delays TEXT,
            prompt_tokens INTEGER,
            completion_tokens INTEGER,
            total_tokens INTEGER,
            duration_ms REAL,
            FOREIGN KEY (question_id) REFERENCES questions(id)
        )
    """)
    conn.commit()
    return conn


def create_run(conn, timestamp, url, model, temperature, max_tokens):
    cursor = conn.execute(
        "INSERT INTO runs (timestamp, url, model, temperature, max_tokens, status) VALUES (?, ?, ?, ?, ?, ?)",
        (timestamp, url, model, temperature, max_tokens, "running")
    )
    conn.commit()
    return cursor.lastrowid


def update_run_status(conn, run_id, status):
    conn.execute("UPDATE runs SET status = ? WHERE id = ?", (status, run_id))
    conn.commit()


def insert_question(conn, run_id, question_id, question_text, reference_answer, category, tags):
    tags_json = json.dumps(tags) if tags else "[]"
    cursor = conn.execute(
        "INSERT INTO questions (run_id, question_id, question_text, reference_answer, category, tags) VALUES (?, ?, ?, ?, ?, ?)",
        (run_id, question_id, question_text, reference_answer, category, tags_json)
    )
    conn.commit()
    return cursor.lastrowid


def insert_result(conn, question_id, generated_answer, scores, api_resp):
    delays_json = json.dumps(api_resp.inter_token_delays) if api_resp.inter_token_delays else "[]"
    conn.execute("""
        INSERT INTO results (
            question_id, generated_answer,
            jaccard_score, premise_score, reasoning_score, calibration_score, usefulness_score, overall_score,
            ttft_ms, decode_tps, prompt_tps, inter_token_delays,
            prompt_tokens, completion_tokens, total_tokens, duration_ms
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        question_id, generated_answer,
        scores["jaccard_score"], scores["premise_score"], scores["reasoning_score"],
        scores["calibration_score"], scores["usefulness_score"], scores["overall_score"],
        api_resp.ttft_ms, api_resp.decode_tps, api_resp.prompt_tps,
        delays_json,
        api_resp.prompt_tokens, api_resp.completion_tokens, api_resp.total_tokens,
        api_resp.duration_ms
    ))
    conn.commit()


def list_runs(conn):
    return conn.execute("SELECT * FROM runs ORDER BY timestamp DESC").fetchall()


def get_run(conn, run_id):
    return conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()


def get_results(conn, run_id):
    return conn.execute("""
        SELECT r.*, q.question_id, q.question_text, q.reference_answer, q.category
        FROM results r
        JOIN questions q ON r.question_id = q.id
        WHERE q.run_id = ?
        ORDER BY r.id
    """, (run_id,)).fetchall()


def get_scores_for_dashboard(conn, run_id):
    rows = get_results(conn, run_id)
    return [dict(row) for row in rows]
