import sqlite3
import json
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "bench_results.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_conn()
    # Add run_group column if missing (migration for old DBs)
    try:
        conn.execute("ALTER TABLE runs ADD COLUMN run_group TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question_id TEXT,
            category TEXT DEFAULT '',
            question TEXT,
            model TEXT,
            run_group TEXT DEFAULT '',
            agent TEXT,
            directory TEXT,
            start_time TEXT,
            end_time TEXT,
            duration_ms REAL,
            output_text TEXT,
            score REAL,
            premise_handling INTEGER DEFAULT 0,
            reasoning_quality INTEGER DEFAULT 0,
            calibration INTEGER DEFAULT 0,
            usefulness INTEGER DEFAULT 0,
            grader_note TEXT DEFAULT '',
            reasoning_tokens INTEGER DEFAULT 0,
            total_input_tokens INTEGER DEFAULT 0,
            total_output_tokens INTEGER DEFAULT 0,
            prefill_speed_tps REAL,
            decode_speed_tps REAL,
            ttft_ms REAL,
            inter_token_delay_ms REAL,
            status TEXT DEFAULT 'pending',
            error TEXT,
            session_id TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER,
            score REAL,
            feedback TEXT,
            strengths TEXT,
            weaknesses TEXT,
            grading_criteria TEXT,
            evaluated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (run_id) REFERENCES runs(id)
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            benchmark_name TEXT,
            model TEXT,
            total_questions INTEGER,
            completed INTEGER,
            failed INTEGER,
            avg_score REAL,
            total_duration_ms REAL,
            summary TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    return conn


def save_run(conn, data):
    conn.execute("""
        INSERT INTO runs (question_id, category, question, model, run_group, mode, agent, directory,
                          start_time, end_time, duration_ms, output_text,
                          score, premise_handling, reasoning_quality, calibration, usefulness,
                          grader_note,
                          reasoning_tokens, total_input_tokens, total_output_tokens,
                          prefill_speed_tps, decode_speed_tps, ttft_ms, inter_token_delay_ms,
                          status, error, session_id)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, (
        data.get("question_id"),
        data.get("category", ""),
        data.get("question"),
        data.get("model"),
        data.get("run_group", ""),
        data.get("mode", "openai"),
        data.get("agent"),
        data.get("directory"),
        data.get("start_time"),
        data.get("end_time"),
        data.get("duration_ms"),
        data.get("output_text", ""),
        data.get("score"),
        data.get("premise_handling", 0),
        data.get("reasoning_quality", 0),
        data.get("calibration", 0),
        data.get("usefulness", 0),
        data.get("grader_note", ""),
        data.get("reasoning_tokens", 0),
        data.get("total_input_tokens"),
        data.get("total_output_tokens"),
        data.get("prefill_speed_tps"),
        data.get("decode_speed_tps"),
        data.get("ttft_ms"),
        data.get("inter_token_delay_ms"),
        data.get("status", "completed"),
        data.get("error"),
        data.get("session_id"),
    ))
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def save_evaluation(conn, run_id, score, feedback, strengths, weaknesses, criteria):
    conn.execute("""
        INSERT INTO evaluations (run_id, score, feedback, strengths, weaknesses, grading_criteria)
        VALUES (?,?,?,?,?,?)
    """, (run_id, score, feedback, strengths, weaknesses, json.dumps(criteria)))
    conn.commit()


def save_report(conn, name, model, total, completed, failed, avg_score, duration, summary):
    conn.execute("""
        INSERT INTO reports (benchmark_name, model, total_questions, completed, failed,
                             avg_score, total_duration_ms, summary)
        VALUES (?,?,?,?,?,?,?,?)
    """, (name, model, total, completed, failed, avg_score, duration, summary))
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_all_runs(conn, run_group=None):
    if run_group:
        return conn.execute("""
            SELECT * FROM runs WHERE run_group = ? ORDER BY id
        """, (run_group,)).fetchall()
    return conn.execute("""
        SELECT * FROM runs ORDER BY id
    """).fetchall()


def get_run_groups(conn):
    return conn.execute("""
        SELECT run_group, model, MIN(created_at) as created_at,
               COUNT(*) as total,
               AVG(score) as avg_score
        FROM runs WHERE run_group != ''
        GROUP BY run_group ORDER BY created_at DESC
    """).fetchall()


def get_reports(conn):
    return conn.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()


def get_run_by_id(conn, run_id):
    return conn.execute("""
        SELECT * FROM runs WHERE id = ?
    """, (run_id,)).fetchone()


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
