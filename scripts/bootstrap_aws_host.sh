#!/usr/bin/env bash
# DEP-005 — AWS host bootstrap for CareerOS production.
# Target: Ubuntu 22.04 LTS, single EC2 host running Docker Compose.
# Idempotent: safe to re-run. Never handles secrets.
#
# Usage:
#   sudo ./scripts/bootstrap_aws_host.sh [--deploy-user careeros] [--app-dir /opt/careeros]
set -euo pipefail

DEPLOY_USER="careeros"
APP_DIR="/opt/careeros"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --deploy-user) DEPLOY_USER="$2"; shift 2 ;;
    --app-dir) APP_DIR="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

if [[ "$(id -u)" -ne 0 ]]; then
  echo "run as root (sudo)" >&2; exit 1
fi

export DEBIAN_FRONTEND=noninteractive

echo "[1/8] apt base + auto-updates + ntp..."
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg lsb-release \
  unattended-upgrades ufw logrotate chrony gettext-base
systemctl enable --now chrony || systemctl enable --now systemd-timesyncd || true

echo "[2/8] docker + compose plugin (idempotent)..."
if ! command -v docker >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
systemctl enable --now docker
docker compose version

echo "[3/8] deploy user..."
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  useradd -m -s /bin/bash "$DEPLOY_USER"
fi
usermod -aG docker "$DEPLOY_USER"

echo "[4/8] app directories..."
mkdir -p "$APP_DIR" /etc/careeros /var/log/careeros
chown "$DEPLOY_USER:$DEPLOY_USER" "$APP_DIR" /var/log/careeros
chmod 0750 /etc/careeros
# env file placeholder (0600, never committed)
if [[ ! -f /etc/careeros/.env.prod ]]; then
  touch /etc/careeros/.env.prod
  chmod 0600 /etc/careeros/.env.prod
  chown "$DEPLOY_USER:$DEPLOY_USER" /etc/careeros/.env.prod
  echo "# prod env — fill via SSM or secure copy, never commit" > /etc/careeros/.env.prod
fi

echo "[5/8] ufw firewall..."
ufw --force reset >/dev/null 2>&1 || true
ufw default deny incoming
ufw default allow outgoing
ufw allow 80/tcp
ufw allow 443/tcp
# SSH left closed by default; operator opens explicitly if not using SSM:
#   ufw allow from <operator-ip> to any port 22
ufw --force enable

echo "[6/8] unattended upgrades..."
cat > /etc/apt/apt.conf.d/51-careeros-unattended <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
Unattended-Upgrade::Automatic-Reboot "false";
EOF

echo "[7/8] logrotate for docker json logs..."
cat > /etc/logrotate.d/docker-containers <<'EOF'
/var/lib/docker/containers/*/*.log {
  rotate 7
  daily
  compress
  missingok
  delaycompress
  copytruncate
}
EOF

echo "[8/8] systemd unit (careeros-compose)..."
cat > /etc/systemd/system/careeros-compose.service <<EOF
[Unit]
Description=CareerOS production compose stack
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=$APP_DIR
RemainAfterExit=yes
ExecStart=/usr/bin/docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
ExecStop=/usr/bin/docker compose -f docker-compose.yml -f docker-compose.prod.yml down
User=$DEPLOY_USER
Group=docker

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable careeros-compose.service

echo "disk check:"
df -h /
echo "bootstrap complete. Next: deploy checkout to $APP_DIR, place env in /etc/careeros/.env.prod (0600), run pre-deploy backup."
