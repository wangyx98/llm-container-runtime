#!/usr/bin/env bash
# vm_provisioning.sh -- build the base of the benchmark VM and record what it contains.
#
#   bash docs/vm_provisioning.sh              install what is missing, then write the report
#   bash docs/vm_provisioning.sh --report     only write the report (read-only, safe on any VM)
#
# Run it as the normal user (ubuntu), not as root; the system steps use sudo.
# Safe to run again: every step first checks what is already installed.
# Nothing here deletes files except the old Go tree in /usr/local/go (a literal path).
# Downloads go to a fresh directory under /tmp and stay there until the next reboot.
#
# Target: Ubuntu 22.04 (arm64 or amd64), a Multipass VM with 4 CPUs, >= 8 GB RAM, 40 GB disk.
#
# What this script assumes (evidence in the repo, see docs/vm_environment.txt after a run):
#   containerd 2.2.1  system runtime under test (`containerd --version` in results/2026-12-06_10-08-12)
#   Docker 27.5.1     docker + dockerd only, as static binaries, NO docker.service (the cases start
#                     their own daemon: cases/networking/q60714937/helpers/start-docker.sh)
#   Go 1.23.4         q78432931, q78631941, q78821163 need >= 1.23
#   crictl v1.34.0    the version 76 case setups pin
#   runc v1.3.4       an ASSUMPTION: the version of the system runc of the old VM was not recorded.
#                     (Cases that need runc v1.1.12 install their own copy in a private directory.)
# Everything else (CRI-O, podman, skopeo, nerdctl, k3s, CNI plugins, grpcurl, ...) is installed by
# the setup.sh of the case that needs it. If a first run of
#   python3 run_benchmark.py --fixtures
# shows a case failing on a missing system tool, add it here and say why in a comment.

set -euo pipefail

CONTAINERD_VERSION="${CONTAINERD_VERSION:-2.2.1}"
RUNC_VERSION="${RUNC_VERSION:-v1.3.4}"
DOCKER_VERSION="${DOCKER_VERSION:-27.5.1}"
GO_VERSION="${GO_VERSION:-1.23.4}"
CRICTL_VERSION="${CRICTL_VERSION:-v1.34.0}"

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPORT_FILE="${REPORT_FILE:-$HERE/vm_environment.txt}"
REPO_ROOT="$(cd "$HERE/.." && pwd)"

die() { echo "[provision] ERROR: $*" >&2; exit 1; }
say() { echo "[provision] $*"; }

# ---------------------------------------------------------------- report ----
ver() {  # ver <binary> : first line of its version output, or "not installed"
    local b="$1" flag="--version" p
    p=$(command -v "$b" 2>/dev/null) || { printf '%-12s not installed\n' "$b"; return 0; }
    case "$b" in
        go) flag="version" ;;
        tmux) flag="-V" ;;
        grpcurl) flag="-version" ;;
        openssl) flag="version" ;;
        busybox) flag="--help" ;;
    esac
    printf '%-12s %-28s %s\n' "$b" "$p" "$("$p" $flag 2>&1 | head -1 | cut -c1-90)"
}

report() {
    echo "# VM environment ($(date -u '+%Y-%m-%d %H:%M UTC'), written by docs/vm_provisioning.sh)"
    echo
    echo "## Host"
    uname -srm
    grep PRETTY_NAME /etc/os-release
    echo "cgroup fs type: $(stat -fc %T /sys/fs/cgroup 2>&1)"
    echo "cpus: $(nproc)   memory: $(free -m | awk '/^Mem:/ {print $2 " MB"}')"
    df -h / | tail -1 | awk '{print "disk /: size " $2 ", used " $3 ", avail " $4}'
    echo "umask: $(umask)   user: $(id -un)   sudo -n: $(sudo -n true 2>/dev/null && echo yes || echo no)"
    echo
    echo "## Tools (binary, path, first line of its version output)"
    local b
    for b in containerd ctr runc docker dockerd crictl nerdctl crio conmon podman skopeo \
             go gcc python3 pip3 tmux git curl jq iptables openssl busybox grpcurl kubelet k3s kind; do
        ver "$b"
    done
    echo
    echo "## Services"
    for b in containerd docker crio; do
        printf '%-12s %s\n' "$b.service" "$(systemctl is-active "$b.service" 2>&1 | head -1)"
    done
    echo
    echo "## Installed packages that matter (dpkg)"
    dpkg -l 2>/dev/null | awk '/^ii/ && $2 ~ /^(containerd|runc|docker|cri-o|podman|conmon|skopeo|golang|gcc|busybox|python3-yaml|tmux|jq|iptables)/ {print $2, $3}' || true
    echo
    echo "## Files the cases look at"
    for f in /etc/containerd/config.toml /etc/crictl.yaml /etc/cni/net.d /opt/cni/bin \
             /etc/systemd/system/containerd.service /root/.docker/config.json /run/containers/0/auth.json \
             /etc/rancher /var/lib/rancher /var/lib/kubelet /run/k3s; do
        if sudo test -e "$f" 2>/dev/null; then echo "present  $f"; else echo "absent   $f"; fi
    done
    echo "version line of /etc/containerd/config.toml: $(sudo grep -m1 '^version' /etc/containerd/config.toml 2>/dev/null || echo none)"
    echo "CNI bridge plugin: $( (/opt/cni/bin/bridge 2>&1 || true) | head -1 )   plugins in /opt/cni/bin: $(ls /opt/cni/bin 2>/dev/null | grep -vE 'LICENSE|README' | wc -l)"
    echo
    echo "## Kernel modules"
    lsmod | awk '$1 ~ /^(overlay|br_netfilter|nf_tables|ip_tables|veth|bridge)$/ {print $1}' | sort | tr '\n' ' '; echo
    echo
    echo "## Python packages (user site)"
    python3 -m pip list 2>/dev/null | grep -iE "^(pyyaml|anthropic|openai) " || echo "none of pyyaml/anthropic/openai"
    echo
    echo "## Repo"
    if git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
        echo "branch: $(git -C "$REPO_ROOT" rev-parse --abbrev-ref HEAD)   commit: $(git -C "$REPO_ROOT" rev-parse --short HEAD)"
    fi
}

if [ "${1:-}" = "--report" ]; then
    report 2>&1 | tee "$REPORT_FILE"
    exit 0
fi

# ------------------------------------------------------------- provision ----
[ "$(id -u)" -ne 0 ] || die "run this as the normal user (ubuntu), not as root"
sudo -n true 2>/dev/null || die "passwordless sudo is needed"

case "$(uname -m)" in
    aarch64|arm64) ARCH=arm64; DARCH=aarch64 ;;
    x86_64|amd64)  ARCH=amd64; DARCH=x86_64 ;;
    *) die "unsupported architecture $(uname -m)" ;;
esac

WORK="$(mktemp -d /tmp/bench-provision.XXXXXX)"
say "downloads go to $WORK"

fetch() { curl -fsSL --retry 3 --retry-delay 2 -o "$2" "$1" || die "download failed: $1"; }

verify() {  # verify <file> <expected sha256>
    [ -n "$2" ] || die "no checksum found for $1"
    echo "$2  $1" | sha256sum -c - >/dev/null || die "checksum mismatch for $1"
}

remote_hash() {  # remote_hash <url> [file name to pick from a list]
    if [ -n "${2:-}" ]; then
        curl -fsSL --retry 3 "$1" | awk -v f="$2" '$2==f || $2=="*" f {print $1; exit}'
    else
        curl -fsSL --retry 3 "$1" | awk '{print $1; exit}'
    fi
}

has_version() {  # has_version <binary> <wanted substring>
    command -v "$1" >/dev/null 2>&1 && "$1" --version 2>&1 | grep -qF -- "$2"
}

# 1. apt packages: the tools that the harness and most setups take for granted
say "apt packages"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
    -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold \
    ca-certificates curl git gcc libc6-dev python3 python3-pip python3-yaml \
    tmux jq iptables iproute2 openssl busybox-static strace unzip xz-utils gnupg

# 2. containerd (tarball into /usr/local, unit from the same release tag)
if has_version containerd "$CONTAINERD_VERSION"; then
    say "containerd $CONTAINERD_VERSION already installed"
else
    say "containerd $CONTAINERD_VERSION"
    base="https://github.com/containerd/containerd/releases/download/v$CONTAINERD_VERSION"
    f="containerd-$CONTAINERD_VERSION-linux-$ARCH.tar.gz"
    fetch "$base/$f" "$WORK/$f"
    verify "$WORK/$f" "$(remote_hash "$base/$f.sha256sum")"
    sudo tar -C /usr/local -xzf "$WORK/$f"
    fetch "https://raw.githubusercontent.com/containerd/containerd/v$CONTAINERD_VERSION/containerd.service" "$WORK/containerd.service"
    sudo install -m 0644 "$WORK/containerd.service" /etc/systemd/system/containerd.service
fi
if ! sudo test -e /etc/containerd/config.toml; then
    sudo mkdir -p /etc/containerd
    /usr/local/bin/containerd config default | sudo tee /etc/containerd/config.toml >/dev/null
fi
sudo systemctl daemon-reload
sudo systemctl enable containerd.service >/dev/null 2>&1
sudo systemctl restart containerd.service

# 3. runc (a single static binary)
if has_version runc "${RUNC_VERSION#v}"; then
    say "runc $RUNC_VERSION already installed"
else
    say "runc $RUNC_VERSION"
    base="https://github.com/opencontainers/runc/releases/download/$RUNC_VERSION"
    fetch "$base/runc.$ARCH" "$WORK/runc.$ARCH"
    verify "$WORK/runc.$ARCH" "$(remote_hash "$base/runc.sha256sum" "runc.$ARCH")"
    sudo install -m 0755 "$WORK/runc.$ARCH" /usr/local/sbin/runc
fi

# 4. crictl
if has_version crictl "${CRICTL_VERSION}"; then
    say "crictl $CRICTL_VERSION already installed"
else
    say "crictl $CRICTL_VERSION"
    base="https://github.com/kubernetes-sigs/cri-tools/releases/download/$CRICTL_VERSION"
    f="crictl-$CRICTL_VERSION-linux-$ARCH.tar.gz"
    fetch "$base/$f" "$WORK/$f"
    verify "$WORK/$f" "$(remote_hash "$base/$f.sha256")"
    sudo tar -C /usr/local/bin -xzf "$WORK/$f" crictl
fi

# 4b. CNI plugins in /opt/cni/bin. Many setups start a pod with `crictl runp` and a pod.json without
#     host networking, and never install the plugins themselves ("failed to find plugin bridge").
#     Only the four networking cases (q69672550, q70710123, q71513719, q73631968) install them, and
#     only when they run, which is late. The cases take the LATEST release of containernetworking/plugins;
#     pass CNI_VERSION=vX.Y.Z to pin one (the version is written into the report).
if [ -x /opt/cni/bin/bridge ] && [ -x /opt/cni/bin/portmap ]; then
    say "CNI plugins already in /opt/cni/bin"
else
    if [ -z "${CNI_VERSION:-}" ]; then
        CNI_VERSION="$(curl -fsSL --retry 3 https://api.github.com/repos/containernetworking/plugins/releases/latest \
            | python3 -c "import json,sys; print(json.load(sys.stdin)['tag_name'])")" || die "cannot find the latest CNI plugins release"
    fi
    say "CNI plugins $CNI_VERSION"
    base="https://github.com/containernetworking/plugins/releases/download/$CNI_VERSION"
    f="cni-plugins-linux-$ARCH-$CNI_VERSION.tgz"
    fetch "$base/$f" "$WORK/$f"
    verify "$WORK/$f" "$(remote_hash "$base/$f.sha256")"
    sudo mkdir -p /opt/cni/bin
    sudo tar -C /opt/cni/bin -xzf "$WORK/$f"
fi

# 5. Docker: only the client and the daemon, from the static bundle. The bundle also holds its own
#    containerd and runc; those are NOT installed (they would replace the versions above), and no
#    docker.service is created.
if command -v dockerd >/dev/null 2>&1 && dockerd --version 2>&1 | grep -qF "$DOCKER_VERSION"; then
    say "Docker $DOCKER_VERSION already installed"
else
    say "Docker $DOCKER_VERSION (static: docker, dockerd, docker-init, docker-proxy)"
    f="docker-$DOCKER_VERSION.tgz"
    fetch "https://download.docker.com/linux/static/stable/$DARCH/$f" "$WORK/$f"
    mkdir -p "$WORK/docker-extract"
    tar -C "$WORK/docker-extract" -xzf "$WORK/$f" docker/docker docker/dockerd docker/docker-init docker/docker-proxy
    for b in docker dockerd docker-init docker-proxy; do
        sudo install -m 0755 "$WORK/docker-extract/docker/$b" "/usr/local/bin/$b"
    done
fi

# 6. Go (the cases compile Go programs against the containerd client)
if command -v go >/dev/null 2>&1 && go version 2>&1 | grep -qF "go$GO_VERSION "; then
    say "Go $GO_VERSION already installed"
else
    say "Go $GO_VERSION"
    f="go$GO_VERSION.linux-$ARCH.tar.gz"
    fetch "https://dl.google.com/go/$f" "$WORK/$f"
    verify "$WORK/$f" "$(remote_hash "https://dl.google.com/go/$f.sha256")"
    sudo rm -rf /usr/local/go
    sudo tar -C /usr/local -xzf "$WORK/$f"
fi
sudo ln -sf /usr/local/go/bin/go /usr/local/bin/go
sudo ln -sf /usr/local/go/bin/gofmt /usr/local/bin/gofmt

# 7. Python packages of the harness (for the normal user)
if [ -f "$REPO_ROOT/requirements.txt" ]; then
    say "python packages from requirements.txt"
    python3 -m pip install --user -q -r "$REPO_ROOT/requirements.txt"
fi

say "done, writing the report to $REPORT_FILE"
# a login shell finds /usr/local/bin first; make the report see the same PATH
export PATH="/usr/local/bin:/usr/local/sbin:$PATH"
report 2>&1 | tee "$REPORT_FILE"
