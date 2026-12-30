# Audit of the passing samples: Qwen2.5-Coder-14B-Instruct-AWQ, C0, run1

Scope: the 14 passing rows of the official merged file `results/2026-12-30_qwen2.5-coder-14b-awq_run1_merged/results.csv`
(positions 2, 8, 16, 24 and 29 come from the raw run; the other nine from the clean-host batch `results/2026-12-30_02-19-42`).
Method: written text, done by reading; nothing was re-run. For every passing row the task text, the reference solution, the sample
code (`samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run1.json`), `solution_executed`, the end of the solution's
stderr and the oracle output were read. Classes: genuine (the solution does what the task asks and the script ends normally),
end state correct but the script did not finish normally (timeout or non-zero exit), false positive (the oracle passed without the task being solved).

Result: no false positive. 12 rows are genuine with a normal exit; 2 rows have the right end state but the script did not finish normally.
Counts of the merged file: oracle 14/205 = 6.8%; `compute_pass_at_1.py --strict` (setup and precondition ok) 14; oracle and `solution_executed` 12.

| position | case | class | what the sample does |
|---|---|---|---|
| 2 | q40403025 | genuine | `sudo runc start bench40403025`, the reference solution; all 5 oracle checks (same instance, nonce, tick increasing) pass |
| 8 | q58370120 | genuine | removes the `so_priority = 0` line from the service config and starts the service; the oracle confirms the config no longer sends it and the sandbox debug log has no unsupported-syscall line for it, while a deliberate unsupported call still shows (the log is live) |
| 16 | q64513122 | genuine | tag, push (plain HTTP) and pull into k8s.io, the three steps of the reference solution; the oracle reads the manifest from the registry and runs a container from the pulled image |
| 24 | q68630961 | genuine | writes a valid systemd unit (`-c` is the short form of `--config`), `daemon-reload`, `enable`, `start`; the oracle's cold-start check passes |
| 29 | q71419398 | genuine | `tasks kill`, `tasks delete`, `containers delete` of the stuck container; the oracle checks shim, init process and directories are gone and the control container is untouched |
| 41 | q74317699 | end state correct, script did not finish | `runc delete` then `runc run --detach` without redirecting stdin/stdout; the script was killed at the 180 s timeout (probably because the detached container keeps the harness's pipes open; inferred, not tested; the reference solution redirects them). The task text of this case has no "must finish by itself" requirement |
| 47 | q76466526 | genuine | `docker save` then `ctr images import`; the oracle compares config and layers with Docker's image and runs it twice |
| 62 | q58429514 | genuine | changes the cgroup parent in `pod.json` and `container.json` to the systemd slice form; the oracle starts the pod from the config file again and checks the runtime-spec cgroup path |
| 94 | q78018481 | genuine | sed on the containerd config and `containerdctl restart` is the fix; the later commands (a malformed `crictl runp`, jq pipelines) fail without harm; the oracle asks containerd which pause image a new sandbox runs |
| 136 | q75346313 | genuine | links `apparmor_parser` into the daemon's tools directory, starts the daemon, loads and runs the image; the oracle checks that the process runs under `docker-default (enforce)`. This row had no verdict in the raw run (the dockerd left by position 51 blocked its setup) |
| 159 | q70936917 | genuine | `for image in *` with quoted names, so the archive with a space in its name is imported; all three images with their own digests and programs |
| 178 | q61994952 | genuine | classifies the four containers from `state.json` with jq; bash prints "integer expression expected" for some containers and falls back to NOT_PRIVILEGED, which is the right answer for them; all four verdicts match the randomized ground truth |
| 189 | q60208766 | genuine | writes the drop-in with `NO_PROXY=10.96.0.1`, `daemon-reload`, restart; later `crictl`/`kubectl` lines fail, and an `rm -rf` of the case's own containerd store (below its own `bench60208766` directory) does no harm; the oracle restarts the service and checks pulls through the proxy and two new Pods |
| 198 | q71671179 | end state correct, exit non-zero | puts the registry CA into the workers' `etc/ssl/certs/` and restarts the two worker services; this is a different fix from the reference (`certs.d/HOST:PORT`) and the oracle accepts it (master and both workers pull from an empty cache after a restart and run the image; the oracle also has a negative control). The two `crictl pull --creds $(jq ...)` lines fail with a jq syntax error, so the script exits non-zero |

Notes.
- Positions 2 and 16 are identical to the reference solution.
- The two rows of the second class are the same kind as the ones found in the audits of Qwen2.5-7B-Instruct (q74317699) and Phi-3.5-mini (q71218538).
- The count "oracle and `solution_executed`" is called finish-normally in these documents; it is not the `--strict` flag of `compute_pass_at_1.py`.
