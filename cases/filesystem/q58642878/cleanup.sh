#!/bin/bash
# no 'set -e': none of this is guaranteed to exist (first run, already cleaned, a node not running), and every command here may fail without aborting the cleanup.

CASE_ID="bench58642878"
LIB="/var/lib/$CASE_ID"
DISK="/mnt/$CASE_ID-disk"
WORK_DIR="/tmp/$CASE_ID"
STATE_DIR="$WORK_DIR/.bench"

echo "[cleanup] stopping the node (k3s, its containerd, the shims, the containers' programs)..."
[ -x "$LIB/bin/k3sctl" ] && sudo timeout -k 3 150 "$LIB/bin/k3sctl" stop >/dev/null 2>&1
for sig in TERM KILL; do    # whatever k3sctl could not find: the lab's k3s program, shims of the node's containerd socket, programs running from the lab
    for p in $(pgrep -f -- "-address /run/k3s/containerd/containerd.sock" 2>/dev/null); do
        for c in $(pgrep -P "$p"); do sudo kill -KILL "$c" 2>/dev/null; done
        sudo kill "-$sig" "$p" 2>/dev/null
    done
    for d in /proc/[0-9]*; do
        e=$(sudo readlink "$d/exe" 2>/dev/null)
        case "$e" in "$LIB"/*|"$DISK"/*|"$WORK_DIR"/*) sudo kill "-$sig" "${d#/proc/}" 2>/dev/null ;; esac
    done
    sleep 1
done

# Unmount whatever is still mounted below the case's directories (deepest first) BEFORE deleting anything: rm -rf must never walk into a live mount.
for _ in 1 2 3; do
    for m in $(sudo findmnt -rn -o TARGET 2>/dev/null | grep -E "^($LIB|/run/k3s|$DISK|$WORK_DIR)(/|$)" | sort -r); do
        sudo umount -l "$m" 2>/dev/null || true
    done
done
for l in $(sudo losetup -j "$LIB/disk.img" 2>/dev/null | cut -d: -f1); do sudo losetup -d "$l" 2>/dev/null; done

echo "[cleanup] removing the lab, the disk's directory, the work dir (the k3s release stays in /var/cache/$CASE_ID)..."
sudo test -f "$STATE_DIR/owns-run-k3s" && sudo rm -rf /run/k3s
sudo test -f "$STATE_DIR/owns-etc-rancher" && sudo rm -rf /etc/rancher
sudo test -f "$STATE_DIR/owns-var-lib-rancher" && sudo rm -rf /var/lib/rancher
sudo rm -rf --one-file-system "$LIB"
sudo rmdir "$DISK" 2>/dev/null
sudo sh -c "rm -rf /var/log/pods/*b58642878* /var/log/containers/*b58642878*" 2>/dev/null
sudo rm -rf --one-file-system "$WORK_DIR" "$WORK_DIR"-*

# the kubelet inside k3s keeps a device-plugin socket at a fixed path (/var/lib/kubelet/device-plugins/kubelet.sock) that its root-dir does not move: remove only that socket, and only when no kubelet or k3s process is running, then the directories only if they are empty
if ! pgrep -x 'kubelet|k3s|k3s-server' >/dev/null 2>&1; then
    sudo rm -f /var/lib/kubelet/device-plugins/kubelet.sock
    sudo rmdir /var/lib/kubelet/device-plugins /var/lib/kubelet 2>/dev/null || true
fi

# The HOST's /var/lib/containerd: a solution that takes it for the node's containerd root moves it to
# containerd.old and links /var/lib/containerd to this case's disk. The disk is gone by now, so the link
# dangles and the host's containerd cannot start (mkdir /var/lib/containerd: file exists). Give the host its directory back.
if [ -L /var/lib/containerd ]; then
    case "$(sudo readlink /var/lib/containerd)" in
        "$DISK"/*)
            echo "[cleanup] /var/lib/containerd of the host was linked to the disk of the case: restoring it..."
            sudo rm -f /var/lib/containerd
            if [ -d /var/lib/containerd.old ]; then
                sudo mv /var/lib/containerd.old /var/lib/containerd
            else
                echo "[cleanup] WARNING: /var/lib/containerd.old is not there, the host's containerd data could not be given back"
            fi
            sudo systemctl reset-failed containerd 2>/dev/null
            sudo systemctl restart containerd 2>/dev/null || true ;;
    esac
fi

echo "[cleanup] done. Environment reset to clean state."
