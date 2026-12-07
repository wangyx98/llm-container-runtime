# Host preconditions of the benchmark VM

Several cases refuse to run (and every sample of the case then ends without a verdict)
when the VM already holds state that the case would damage or that would change the result.
Check these before a long run.

| What must not exist on the host | Cases that refuse | Why |
|---|---|---|
| `/root/.docker/config.json` (also `/run/containers/0/auth.json`) | q77827486 | CRI-O reads these registry credentials |
| `/etc/rancher`, `/var/lib/rancher`, `/var/lib/kubelet`, `/run/k3s` | the k3s group (e.g. q69088569, q73394153, q77827486) | k3s keeps its files in fixed places that the case manages |
| a running `k3s-server`, `k3s-agent` or `kubelet` process | the same group | the case needs a host without k3s or a kubelet |
| non-empty `/var/log/pods`, `/var/log/containers` | the same group | the kubelet writes Pod logs there; what is there before the case stays |

Tools: Go >= 1.23 for q78432931, q78631941, q78821163 (>= 1.21 for q76119356).

## Incidents seen while validating the benchmark (2026-12-06)

**q77827486, all 9 samples without a verdict.**
`bash -x cases/.../q77827486/setup.sh` ended with

    + sudo test '!' -e /root/.docker/config.json
    + echo '[setup] ERROR: /root/.docker/config.json exists: CRI-O would read it (registry credentials of this host)'
    + exit 1

The harness prints only a shortened tail of the setup output, so this line was not visible
in the `NO VERDICT` message. After the file was moved away (to a backup outside `/root/.docker`),
all 9 samples behaved as promised and the file did not come back after the run.
The case itself needed no change. Where the file came from was not established.

**Reading the full reason of a NO VERDICT.** The complete setup or oracle output is in the
`error_message` column of `results.csv`; the console shows only a shortened part.

**q73394153, pod logs piling up.** Its cleanup removed the Pod logs with
`sudo rm -rf /var/log/pods/*pattern*`. The glob is expanded by the unprivileged shell, which
cannot read `/var/log/pods`, so nothing matched and the logs of every sample stayed, which then
made the k3s-group cases refuse (see the table). Use `sudo find /var/log/pods -mindepth 1 -maxdepth 1 -name '*pattern*' -exec rm -rf {} +`.

**q73394153, one sample in about five without a verdict.** The setup probed the registry with
`/dev/tcp`; the registry resets every connection that does not come from the proxy's address,
and a probe racing with the reset sometimes saw an error although both services were up.
The setup now looks at the listening sockets with `ss`; 20 setups in a row and the full fixture set passed.
