"""Periodic leak-detection loop: pulls recent readings per pressure device from Postgres,
scores them with LeakDetector, and writes a row to `alerts` for anything anomalous.

Deliberately simple for Phase 1: retrains on a rolling recent-history window every cycle (no
persisted model between cycles), and avoids re-alerting a node that already has an unresolved
alert within the cooldown window.
"""
import os
import time

import pandas as pd
import psycopg2
import psycopg2.extras

from leak_detector import LeakDetector

DB_DSN = (
    f"host={os.environ.get('DB_HOST', 'localhost')} "
    f"port={os.environ.get('DB_PORT', '5432')} "
    f"dbname={os.environ.get('DB_NAME', 'amanzix')} "
    f"user={os.environ.get('DB_USER', 'amanzix')} "
    f"password={os.environ.get('DB_PASSWORD', 'amanzix')}"
)

POLL_SECONDS = float(os.environ.get("POLL_SECONDS", "30"))
HISTORY_HOURS = float(os.environ.get("HISTORY_HOURS", "2"))
REALERT_COOLDOWN_MIN = float(os.environ.get("REALERT_COOLDOWN_MIN", "30"))


def _connect(retries=20, delay=3):
    for attempt in range(retries):
        try:
            conn = psycopg2.connect(DB_DSN)
            conn.autocommit = True
            return conn
        except psycopg2.OperationalError as e:
            if attempt == retries - 1:
                raise
            print(f"DB not ready ({e}), retrying in {delay}s...")
            time.sleep(delay)


def _pressure_node_ids(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT node_id FROM devices WHERE metric = 'pressure'")
        return [row[0] for row in cur.fetchall()]


def _readings_for(conn, device_id):
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(
            "SELECT time, value FROM readings WHERE device_id = %s "
            "AND time >= now() - (%s || ' hours')::interval ORDER BY time ASC",
            (device_id, HISTORY_HOURS),
        )
        rows = cur.fetchall()
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=["time", "value"])


def _has_open_alert(conn, node_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM alerts WHERE node_id = %s AND resolved_at IS NULL "
            "AND time >= now() - (%s || ' minutes')::interval",
            (node_id, REALERT_COOLDOWN_MIN),
        )
        return cur.fetchone() is not None


def _write_alert(conn, node_id, severity, confidence, description):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO alerts (node_id, severity, confidence, description) "
            "VALUES (%s, %s, %s, %s)",
            (node_id, severity, confidence, description),
        )
    print(f"ALERT [{severity}] {node_id}: {description} (confidence={confidence})")


def run_cycle(conn):
    node_ids = _pressure_node_ids(conn)
    readings_by_node = {n: _readings_for(conn, n) for n in node_ids}

    detector = LeakDetector()
    if not detector.train(readings_by_node):
        print("not enough history yet to train — waiting for more readings")
        return

    for node_id, df in readings_by_node.items():
        is_anomaly, confidence = detector.score_latest(df)
        if not is_anomaly or _has_open_alert(conn, node_id):
            continue
        severity = LeakDetector.severity_for(confidence)
        _write_alert(conn, node_id, severity, confidence,
                     f"Pressure anomaly detected at {node_id}")


def main():
    conn = _connect()
    print(f"analytics worker polling every {POLL_SECONDS}s over a {HISTORY_HOURS}h window")
    while True:
        try:
            run_cycle(conn)
        except Exception as e:
            print(f"cycle failed: {e}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
