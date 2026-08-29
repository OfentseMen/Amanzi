# Architecture

## Layers

```mermaid
flowchart LR
    subgraph Field
        D1[Real sensor gateway\n(future)]
        D2[simulator/device_publisher.py\nWNTR hydraulic model]
    end

    D1 -->|MQTT| B[Broker\nMosquitto]
    D2 -->|MQTT| B

    B --> I[ingest_service\npaho-mqtt subscriber]
    I --> DB[(Postgres +\nTimescaleDB)]

    DB --> API[FastAPI\nREST + WebSocket]
    DB --> AN[analytics worker\nrolling stats + Isolation Forest]
    AN -->|writes| DB

    API --> DASH[Dashboard\n(future: revamp/ live-demo)]
```

Every arrow into the broker uses the same topic and payload shape (see `data-model.md`), which is
what makes the field layer swappable without touching anything to its right.

## Per-layer: Phase 1 (single EC2 box) vs. later AWS-managed vs. portable equivalent

| Layer | Phase 1 (one EC2 instance) | Later: managed AWS (Phase 3) | Portable to GCP/Azure because |
|---|---|---|---|
| Broker | Mosquitto container | Same container on ECS Fargate/EKS | It's just MQTT — not AWS IoT Core, which has no GCP equivalent (Google retired Cloud IoT Core in 2023) |
| Ingest | Python container, paho-mqtt | Same container | Plain Python/Docker |
| Database | Postgres + TimescaleDB container, same box | RDS/Aurora Postgres with Timescale | Postgres wire protocol — swaps to Cloud SQL Postgres. Deliberately not AWS Timestream, which has no equivalent elsewhere |
| API | FastAPI container, same box | ECS Fargate/EKS | Plain container, swaps to Cloud Run/GKE |
| Analytics | Python container, scikit-learn, same box | Same container, or SageMaker Processing job later | Model logic is framework-level (scikit-learn), not tied to a managed training service |
| Alerting (deferred) | Log line | SNS/EventBridge → Twilio | Twilio is already cloud-agnostic; keep AWS glue thin |
| IaC (deferred, Phase 3) | None — console-launched EC2 instance | Terraform, not CloudFormation | Terraform has first-class GCP/Azure providers |

See `design/decisions/0005-single-ec2-hosting.md` for why Phase 1 is one box rather than jumping
straight to ECS/RDS, and `infra/README.md` for the exact deployment steps.

## Why this shape

The single biggest portability lever is avoiding managed services that only exist on one cloud
(IoT Core, Timestream) in favor of open protocols/formats (MQTT, Postgres) that run identically
everywhere. See `design/decisions/` for the specific calls and their reasoning.
