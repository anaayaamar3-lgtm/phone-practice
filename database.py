"""Saving and loading data. Every query is parameterised (uses ? placeholders)."""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.db")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_tasks():
    with connect() as conn:
        return conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def get_task(task_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()


def get_step(task_id, step_number):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM steps WHERE task_id = ? AND step_number = ?",
            (task_id, step_number)).fetchone()


def count_steps(task_id):
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM steps WHERE task_id = ?", (task_id,)).fetchone()[0]


def save_attempt(task_id, started_at, clues_used, show_me_used, mistakes, time_taken, finished):
    """Saves one play of a task as a new row and returns its id."""
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO attempts (task_id, started_at, clues_used, show_me_used, "
            "mistakes, time_taken, finished) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task_id, started_at, clues_used, show_me_used, mistakes, time_taken,
             1 if finished else 0))
        return cur.lastrowid


def get_attempt(attempt_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM attempts WHERE id = ?", (attempt_id,)).fetchone()


def get_previous_attempt(task_id, before_attempt_id):
    """The last finished attempt at the same task, made before this one."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM attempts WHERE task_id = ? AND finished = 1 AND id < ? "
            "ORDER BY id DESC LIMIT 1",
            (task_id, before_attempt_id)).fetchone()


def get_last_attempt(task_id):
    """The most recent attempt (finished or not), for the home screen."""
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM attempts WHERE task_id = ? ORDER BY id DESC LIMIT 1",
            (task_id,)).fetchone()


def has_finished_before(task_id):
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM attempts WHERE task_id = ? AND finished = 1 LIMIT 1",
            (task_id,)).fetchone()
        return row is not None
