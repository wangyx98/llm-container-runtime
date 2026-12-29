#!/bin/bash
# Read-only record of persistent host changes after a benchmark run.
# usage: bash scripts/persist_check.sh "2026-12-28 21:30"   (run start time)
S="${1:?usage: persist_check.sh 'YYYY-MM-DD HH:MM'}"
date -d "$S" >/dev/null 2>&1 || { echo "bad start time: $S"; exit 2; }
echo "=== files and links changed since $S"
sudo find /etc /usr/local /opt /usr/lib/systemd -xdev \( -type f -o -type l \) -newermt "$S" 2>/dev/null | sort | head -n 300
echo "=== broken symlinks under /etc and /usr/local"
sudo find /etc /usr/local -xdev -xtype l 2>/dev/null | sort | head -n 40
echo "=== sha256 of tracked config files (compare with logs/ready-8_baseline_config_hashes.txt)"
sudo sha256sum /etc/containerd/config.toml /etc/crictl.yaml /etc/systemd/resolved.conf 2>&1
echo "=== passwd/group sizes and mtimes"
ls -l --time-style=full-iso /etc/passwd /etc/group /etc/subuid
echo "=== hosts bench lines, resolved.conf active lines"
grep -n bench /etc/hosts; grep -v '^#' /etc/systemd/resolved.conf | grep .
echo "=== dir listings"
ls -la --time-style=full-iso /etc/containers/containers.conf.d/ /etc/crio/crio.conf.d/ /etc/containerd/ 2>&1
echo "=== services"
systemctl is-enabled crio.service; systemctl is-active crio.service
echo "=== dpkg changes on the run day"
grep -E ' (install|upgrade|remove) ' /var/log/dpkg.log 2>/dev/null | grep "^${S%% *}" | cut -c1-110 | head -n 60
