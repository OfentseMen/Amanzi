# Roadmap

## Phase 1 — this build: real pipeline, synthetic data, running on AWS from day one
- WNTR hydraulic simulator publishing over MQTT.
- Mosquitto + TimescaleDB + ingest service + API + analytics, all five containers via the same
  `docker-compose.yml`, deployed on a single free-tier EC2 instance (see `infra/README.md` and
  `design/decisions/0005-single-ec2-hosting.md`) — $0 for 12 months, nothing installed locally.
- Rolling-stats + Isolation Forest leak detection writing to an `alerts` table.
- Alerts are logged, not delivered.

## Phase 2 — real alerting
- Wire the `alerts` table to Twilio for actual SMS/WhatsApp delivery (the marketing site already
  shows this UX; make it real).
- Throttling/batching rules (max N alerts/day per site, severity-based delay tiers) — see
  `MVPs/mvp-3/cloud/whatsapp-architecture.md` for the tiering logic already sketched.

## Phase 3 — managed AWS services
- Once there's an uptime expectation (a real customer), move off the single EC2 box: RDS for
  Postgres+Timescale, containers onto ECS Fargate or EKS, Terraform for all of it.
- Deliberately still no AWS IoT Core or Timestream (see `design/decisions/0002-timeseries-db.md`).

## Phase 4 — first real customer
- Stand up their gateway (cellular/LoRaWAN), point it at the broker with the same topic/payload
  contract the simulator uses. Turn off the simulator for their site.
- No changes to ingestion, API, or analytics.

## Phase 5 — multi-tenant
- Per-tenant MQTT ACLs (upgrade Mosquitto → EMQX/HiveMQ, see `0001-mqtt-broker.md`).
- Auth on the API.
- Wire `Website/revamp/`'s live-demo tab to a real (rate-limited, read-only) endpoint instead of
  static `network-data.js` — deferred until there's something real worth showing publicly.

## Explicitly not doing yet
- Real message delivery (Phase 1 logs only).
- Managed AWS services / Terraform (Phase 1 is one EC2 box; Phase 3 moves to RDS/ECS).
- Public site wired to real data (Phase 5).
- Auth/multi-tenancy (Phase 5).
