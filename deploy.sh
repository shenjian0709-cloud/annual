#!/usr/bin/env bash
set -euo pipefail

PORT="${1:-8080}"

# 自动检测宿主机局域网 IP（避免容器内桥接 IP 172.17.x.x 导致手机扫码不可达）
if [ -z "${HOST_IP:-}" ]; then
  HOST_IP="$(ip route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src") {print $(i+1); exit}}' || true)"
fi
if [ -z "${HOST_IP:-}" ]; then
  HOST_IP="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
fi
HOST_IP="${HOST_IP:-127.0.0.1}"

export PORT
export HOST_IP

mkdir -p ./data

if docker compose version >/dev/null 2>&1; then
  COMPOSE_CMD="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE_CMD="docker-compose"
else
  echo "错误：未检测到 docker compose，请先安装 Docker。" >&2
  exit 1
fi

echo "正在构建并启动年会抽奖与签到容器（PORT=${PORT}, HOST_IP=${HOST_IP}）..."
$COMPOSE_CMD up -d --build

echo "============================================================"
echo "  年会签到与幸运抽奖系统已发布！"
echo "  大屏抽奖地址：http://${HOST_IP}:${PORT}/"
echo "  手机扫码签到：http://${HOST_IP}:${PORT}/checkin"
echo "  数据持久化目录：$(pwd)/data/data.json"
echo "  停止服务：$COMPOSE_CMD down"
echo "============================================================"
