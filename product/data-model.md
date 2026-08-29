# Data Model

## MQTT wire format (the sensor-swap contract)

Topic: `amanzix/<site_id>/<device_id>/reading`

Payload:
```json
{
  "device_id": "J3",
  "ts": "2026-08-02T14:31:05Z",
  "metric": "pressure",
  "value": 44.2,
  "unit": "m"
}
```

`ingest_service` validates this shape and inserts a row — nothing else. A real gateway publishing
the same topic/payload is indistinguishable from the simulator.

## Postgres schema (`ingestion/db/schema.sql`)

- **networks** — one row per water network/site (`id`, `name`, `site_id`).
- **nodes** — junctions in a network, ported 1:1 from `Website/revamp/demo/network-data.js`
  (`id` e.g. `J3`, `network_id`, `label`, `lat`, `lon`, `elevation`, `install_type`, `address`).
- **pipes** — edges between nodes (`id` e.g. `P4`, `network_id`, `from_node`, `to_node`, `road`).
- **devices** — a sensor installed at a node (`device_id`, `node_id`, `metric` — pressure or flow,
  `unit`, `installed_at`). Synthetic devices and real devices are rows in the same table,
  distinguished only by a `source` column (`simulated` / `real`) used for display, never for logic.
- **readings** — TimescaleDB hypertable on `time` (`time`, `device_id`, `value`). One row per MQTT
  message received.
- **alerts** — written by the analytics worker (`id`, `time`, `node_id`, `severity`, `confidence`,
  `description`, `resolved_at`).

## Why node IDs are reused from the public demo

`network-data.js` already defines an 11-node network (`J1`..`J11` + reservoir) with real Bellville
street addresses and coordinates for the marketing demo. The simulator's `network_model.py` uses
the same node IDs and topology, so "pilot site 1" in the real system and the network shown to
prospects on the website describe the same place — no duplicate topology to keep in sync by hand.
