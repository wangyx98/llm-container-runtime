#!/bin/bash
# 不加 set -e：teardown阶段允许部分命令因"本来就不存在"而失败

TESTUSER="testuser"
GROUP="crictl-users"
CONFIG="/etc/containerd/config.toml"

# Guard (run 1 of Qwen2.5-Coder-7B): a solution can write a containerd systemd drop-in whose
# ExecStart carries a flag containerd does not have (--cri-socket); containerd then fails to start
# for every later case. The clean VM has no such drop-in, so remove exactly this file when it carries the flag.
if sudo grep -qs -- '--cri-socket' /etc/systemd/system/containerd.service.d/override.conf; then
    echo "[cleanup] removing the invalid containerd drop-in written by the solution..."
    sudo rm -f /etc/systemd/system/containerd.service.d/override.conf
    sudo rmdir /etc/systemd/system/containerd.service.d 2>/dev/null || true
    sudo systemctl daemon-reload
fi

echo "[cleanup] resetting containerd config to defaults..."
containerd config default | sudo tee "$CONFIG" > /dev/null 2>&1 || true
sudo systemctl reset-failed containerd.service 2>/dev/null || true
sudo systemctl restart containerd 2>/dev/null || true
sleep 1

echo "[cleanup] removing test user..."
sudo userdel -r "$TESTUSER" 2>/dev/null || true

echo "[cleanup] removing dedicated group..."
sudo groupdel "$GROUP" 2>/dev/null || true

echo "[cleanup] removing crictl output artifacts..."
sudo rm -f /tmp/oracle_crictl_info.json /tmp/oracle_crictl_info.err

echo "[cleanup] done. Environment reset to clean state."
