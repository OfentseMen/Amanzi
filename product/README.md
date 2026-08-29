# Deploying to a free-tier AWS EC2 instance

Everything in `product/` (Mosquitto, TimescaleDB, ingest_service, analytics, api, simulator) runs
as five containers on **one** EC2 instance. `t2.micro`/`t3.micro` is covered by AWS's 12-month
Free Tier (750 instance-hours/month — enough to run one instance continuously, all month, for
$0), so this costs nothing for the first year. See
[`design/decisions/0005-single-ec2-hosting.md`](../design/decisions/0005-single-ec2-hosting.md)
for why a single box over managed services like ECS/RDS at this stage.

Nothing needs to be installed on your own machine — Docker, Postgres, and everything else runs
on the instance, not your laptop.

## 1. Create the AWS account

If you don't already have one: https://aws.amazon.com/free — this is the account you'll create
yourself (billing details are required by AWS even for Free Tier).

Once signed in, go to **Billing → Budgets** and create a small budget alert (e.g. $5) so you get
emailed if anything ever runs outside Free Tier. Takes two minutes, costs nothing.

## 2. Launch the instance

In the EC2 console → **Launch Instance**:

- **Name**: `amanzix-pilot`
- **AMI**: Amazon Linux 2023 (marked "Free tier eligible")
- **Instance type**: `t2.micro` or `t3.micro` (whichever is marked "Free tier eligible" in your
  region) — this is an x86_64 instance, which matters below.
- **Key pair**: create a new one, download the `.pem` file, then on your Mac:
  `chmod 400 amanzix-key.pem`
- **Network settings** → Edit security group rules:
  - SSH (22) — source: **My IP** only
  - Custom TCP (8000) — source: **My IP** (or Anywhere if you want to browse the API from
    elsewhere; nothing else needs to be open)
  - Do **not** open 1883 (MQTT) or 5432 (Postgres) to the internet — those only need to be
    reachable between containers on the same box.
- **Advanced details** → **User data**: paste the contents of
  [`infra/user-data.sh`](user-data.sh) (installs Docker + Compose automatically on first boot).
- Storage: default 8GB is fine (well within the 30GB EBS Free Tier allowance).
- **Launch instance**.

## 3. Copy the code onto the instance

Note the instance's **public IPv4 address** from the EC2 console, then from your Mac:

```bash
scp -i amanzix-key.pem -r /Users/ofentsemenwe/Documents/AmanziX/product ec2-user@<PUBLIC_IP>:~/product
```

## 4. Start everything

```bash
ssh -i amanzix-key.pem ec2-user@<PUBLIC_IP>
cd product/ingestion
docker compose up -d --build   # first build takes a minute or two
docker compose ps              # confirm all 5 services are running/healthy
```

## 5. Seed the network/device registry (one-time)

```bash
pip3 install --user psycopg2-binary pyyaml
cd ~/product/ingestion/db
python3 seed.py
```

## 6. Verify

From your Mac:

```bash
curl http://<PUBLIC_IP>:8000/devices
curl http://<PUBLIC_IP>:8000/devices/J3/readings
```

Or open `http://<PUBLIC_IP>:8000/docs` in a browser for interactive API docs.

Trigger a leak and watch an alert appear:

```bash
ssh -i amanzix-key.pem ec2-user@<PUBLIC_IP> \
  'cd product/ingestion && docker compose exec simulator python inject_leak.py J3 --severity large'
# wait ~30-60s for the analytics worker's next poll, then:
curl http://<PUBLIC_IP>:8000/alerts
```

## Cost/safety notes

- One `t2.micro`/`t3.micro` running 24/7 all month is $0 under Free Tier for 12 months.
- After 12 months, either stop the instance or accept the ~$7-8/month `t3.micro` on-demand cost.
- If you ever stop needing the pilot, **terminate** (not just stop) the instance to release the
  EBS volume too.
