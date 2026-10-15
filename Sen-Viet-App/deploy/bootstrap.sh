#!/usr/bin/env bash
set -euo pipefail

# Bootstrap EC2 Ubuntu 24.04 cho VietCuE Voicebot (idempotent).
# Chạy từ máy local qua: ssh -i <key> ubuntu@<host> 'bash -s' < deploy/bootstrap.sh

echo "==> Kiểm tra và cấu hình swap (2 GB)"
if ! swapon --show --noheadings | grep -q .; then
  if [ ! -f /swapfile ]; then
    sudo -n fallocate -l 2G /swapfile
  fi
  sudo -n chmod 600 /swapfile
  sudo -n mkswap /swapfile
  sudo -n swapon /swapfile
fi

if [ -f /swapfile ] && ! grep -qE '^/swapfile[[:space:]]' /etc/fstab; then
  echo '/swapfile none swap sw 0 0' | sudo -n tee -a /etc/fstab >/dev/null
fi

echo 'vm.swappiness=10' | sudo -n tee /etc/sysctl.d/99-voicebot.conf >/dev/null
sudo -n sysctl --system >/dev/null

echo "==> Kiểm tra và cài đặt Docker + Docker Compose v2"
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  sudo -n apt-get update
  sudo -n DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io docker-compose-v2
fi

sudo -n systemctl enable --now docker
sudo -n usermod -aG docker ubuntu

echo "==> Tạo thư mục ứng dụng /home/ubuntu/voicebot"
sudo -n mkdir -p /home/ubuntu/voicebot
sudo -n chown ubuntu:ubuntu /home/ubuntu/voicebot

echo "==> Thông tin hệ thống sau bootstrap"
docker --version
docker compose version
free -m
swapon --show
