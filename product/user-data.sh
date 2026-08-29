#!/bin/bash
# EC2 user-data: runs once as root on first boot. Target AMI: Amazon Linux 2023.
# Installs Docker + the Compose plugin so the box is ready to `docker compose up` as soon as
# the code is copied onto it — see infra/README.md for the full runbook.
set -euo pipefail

dnf update -y
dnf install -y docker git
systemctl enable --now docker
usermod -aG docker ec2-user

mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64 \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
