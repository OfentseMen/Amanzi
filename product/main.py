"""Subscribes to every device's readings and writes them to Postgres.

This is deliberately the dumbest possible piece of the pipeline: validate the payload shape,
insert a row. No synthetic-vs-real branching, no business logic — that's what makes it identical
whether the message came from simulator/device_publisher.py or a real customer's gateway.
"""
import json
import os
import time

import paho.mqtt.client as mqtt
import psycopg2

MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
TOPIC = "amanzix/#"

DB_DSN = (
    f"host={os.environ.get('DB_HOST', 'timescaledb')} "
    f"port={os.environ.get('DB_PORT', '5432')} "
    f"dbname={os.environ.get('DB_NAME', 'amanzix')} "
    f"user={os.environ.get('DB_USER', 'amanzix')} "
    f"password={os.environ.get('DB_PASSWORD', 'amanzix')}"
)


def _connect_db(retries=20, delay=3):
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


def main():
    conn = _connect_db()

    def on_connect(client, userdata, flags, rc):
        print(f"connected to broker (rc={rc}), subscribing to {TOPIC}")
        client.subscribe(TOPIC)

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
        except (json.JSONDecodeError, UnicodeDecodeError):
            print(f"dropping malformed message on {msg.topic}")
            return

        device_id, value, ts = payload.get("device_id"), payload.get("value"), payload.get("ts")
        if device_id is None or value is None or ts is None:
            print(f"dropping incomplete message on {msg.topic}: {payload}")
            return

        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO readings (time, device_id, value) VALUES (%s, %s, %s)",
                    (ts, device_id, value),
                )
        except psycopg2.Error as e:
            print(f"insert failed for device '{device_id}': {e}")

    client = mqtt.Client()
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT)
    client.loop_forever()


if __name__ == "__main__":
    main()
