# C0 baseline: Claude Opus 5.5, Qwen2.5-Coder-7B-Instruct and Llama-3.1-8B-Instruct, side by side

Sections 1-4 are computed by make_comparison_doc.py from the results.csv files and the sample files (nothing typed by hand). Sections 5-7 are written text. Pass means the postcondition oracle passed (the definition used for every number in this repository), except in section 3.

## 1. Main result (oracle end state)

| model | run1 | run2 | run3 | mean pass@1 | pass@3 |
|---|---|---|---|---|---|
| Claude Opus 5.5 | 167/205 (81.5%) | 165/205 (80.5%) | 165/205 (80.5%) | 165.7/205 = 80.8% | 183/205 = 89.3% |
| Qwen2.5-Coder-7B-Instruct | 6/205 (2.9%) | 7/205 (3.4%) | 6/205 (2.9%) | 6.3/205 = 3.1% | 9/205 = 4.4% |
| Llama-3.1-8B-Instruct | 3/205 (1.5%) | 4/205 (2.0%) | 2/205 (1.0%) | 3.0/205 = 1.5% | 5/205 = 2.4% |

pass@3 is coverage chosen by the oracle (a case counts when at least one of the 3 runs passes); it is an upper bound for a system without an oracle.

## 2. By category

| category | cases | claude-opus-5-5 pass@1 | claude-opus-5-5 pass@3 | qwen2.5-coder-7b pass@1 | qwen2.5-coder-7b pass@3 | llama-3.1-8b pass@1 | llama-3.1-8b pass@3 |
|---|---|---|---|---|---|---|---|
| compatibility | 58 | 76.4% | 86.2% | 5.2% | 5.2% | 2.9% | 3.4% |
| configuration | 38 | 80.7% | 92.1% | 1.8% | 2.6% | 0.0% | 0.0% |
| diagnostics | 46 | 92.0% | 97.8% | 0.0% | 0.0% | 0.7% | 2.2% |
| filesystem | 34 | 80.4% | 91.2% | 3.9% | 5.9% | 2.0% | 2.9% |
| isolation | 12 | 66.7% | 66.7% | 0.0% | 0.0% | 2.8% | 8.3% |
| networking | 17 | 76.5% | 82.4% | 7.8% | 17.6% | 0.0% | 0.0% |

## 3. Sensitivity: the script must also finish normally

The oracle looks at the end state; it does not require the solution script to exit with status 0 and in time. Here a case only counts when the oracle passed AND the solution exited normally (`solution_executed` true). The main metric above is unchanged.

| model | passes per run (oracle) | passes per run (oracle and normal exit) | mean pass@1 (normal exit) | pass@3 (normal exit) |
|---|---|---|---|---|
| Claude Opus 5.5 | 167 / 165 / 165 | 160 / 157 / 157 | 158.0/205 = 77.1% | 180/205 = 87.8% |
| Qwen2.5-Coder-7B-Instruct | 6 / 7 / 6 | 6 / 6 / 5 | 5.7/205 = 2.8% | 7/205 = 3.4% |
| Llama-3.1-8B-Instruct | 3 / 4 / 2 | 2 / 2 / 2 | 2.0/205 = 1.0% | 4/205 = 2.0% |

## 4. Profile of the samples and of the failures (objective counts per run: run1 / run2 / run3)

| measure | Claude Opus 5.5 | Qwen2.5-Coder-7B-Instruct | Llama-3.1-8B-Instruct |
|---|---|---|---|
| samples cut off at the token limit (finish_reason length) | 1 / 3 / 1 | 2 / 3 / 1 | 5 / 6 / 12 |
| refusals (finish_reason refusal) | 2 / 2 / 3 | 0 / 0 / 0 | 0 / 0 / 0 |
| samples without any extracted code | 3 / 4 / 4 | 0 / 0 / 0 | 0 / 0 / 0 |
| median length of the extracted script (lines) | 33 / 34 / 34 | 4 / 4 / 3 | 7 / 7 / 7 |
| scripts with a bash syntax error (`bash -n`) | 0 / 1 / 0 | 8 / 11 / 11 | 15 / 16 / 20 |
| failed samples (oracle) | 38 / 40 / 40 | 199 / 198 / 199 | 202 / 201 / 203 |
| failed samples whose script exited non-zero or timed out | 23 / 22 / 17 | 135 / 130 / 143 | 151 / 151 / 155 |
| failed samples whose stderr says `kubectl: command not found` | 0 / 0 / 0 | 6 / 3 / 4 | 3 / 3 / 3 |
| samples that hit the harness timeout (passed or failed) | 2 / 3 / 2 | 3 / 2 / 8 | 13 / 14 / 12 |

Error messages come from the real tools in the test machine (ctr, crictl, runc, systemctl). The classification is by keyword and coarse: it is not an analysis of why each solution is wrong. The `bash -n` counts depend on the bash of the machine that wrote this document (here: GNU bash, version 5.1.16(1)-release (aarch64-unknown-linux-gnu)); another bash version can judge a placeholder such as `<id>` differently.

## 5. Audit of the passing samples (written text; done by reading, nothing was re-run)

Qwen2.5-Coder-7B-Instruct: all 19 passing samples (9 cases, over the 3 runs) were read together with the task, the reference solution and the oracle output.

| case | passing runs | finding |
|---|---|---|
| q40403025 | 3 | genuine: the same command as the reference solution |
| q68630961 | 3 | genuine: a valid systemd unit; the oracle checks the service, the binary, the socket, the image, enable and a cold start |
| q71419398 | 3 | genuine: kills the CREATED task, deletes the container; the oracle checks that shim, init process and directories are gone and the other container is untouched |
| q70936917 | 3 | genuine: a correctly quoted import loop; the oracle starts a pod from each image |
| q72094271 | 2 | genuine: the oracle checks behaviour (core limit 0/0 in new pods, also after a restart) |
| q62408028 | 1 | genuine: resets the stale bridge address and calls the real bridge plugin; five checks, two of them anti-cheat |
| q74243015 | 2 | genuine: equivalent to the reference solution; the oracle counts proxy CONNECTs and direct connections |
| q65357072 | 1 (run2) | end state correct, script exits non-zero: the first command (`ctr image rm`) freed the space; the later commands failed (subcommands that do not exist, `task kill web main` on a name that does not exist). Harmless here; with a correct id they would have stopped the workload and failed the oracle |
| q69672550 | 1 (run3) | questionable: `ctr run --rm --net-host ... /usr/bin/webd` runs in the foreground and hit the 180 s timeout; the container survived the kill and the oracle passed. The task asks for a detached start so that the command returns; the oracle does not check that |

Llama-3.1-8B-Instruct: all 9 passing samples (5 cases, over the 3 runs) were read together with the task, the reference solution and the oracle output.

| case | passing runs | finding |
|---|---|---|
| q40403025 | 3 | end state genuine: `sudo runc start bench40403025`, as in the reference. In run2 the container is started in the background and the script then runs `tail -f` on the log; it hit the 180 s timeout. The container was running when the oracle looked, but requirement 5 of the task (the script finishes by itself) is not met, and the oracle does not check it |
| q68630961 | 2 (run1, run2) | genuine: a valid unit (`Restart=always`, the binary and the configuration of the tarball, enabled and started); the two samples are identical. The oracle checks the service, the binary, the socket, the preloaded image, enable and a cold start |
| q72361508 | 1 (run1) | end state genuine: `sed` sets the level of containerd's own log in the node's configuration to "warning" (the reference writes "warn"), and the oracle restarts the node's containerd itself and counts info and warning lines. The script also calls `node-crictl logs --tail-f` (a flag that does not exist; the call fails) and stops and starts the node, and it exits non-zero |
| q70936917 | 2 (run2, run3) | genuine: imports each of the three archives into the k8s.io namespace with `find` and `ctr images import`; run2 adds a `crictl` call with a missing argument that fails (harmless, the script exits non-zero) |
| q70714501 | 1 (run2) | false positive with respect to the task text, not removed from the counts: requirement 4 says the fix must survive a containerd restart and must not be a one-off change on the socket. The sample adds testuser to the group `containerd` and runs `chown root:containerd` on the live socket after the restart; its `sed` on the configuration sits at the end of a pipeline that, as far as can be seen, produced no input (not run to confirm). The oracle has four checks (no world access, groups of testuser, `crictl info` as testuser, JSON) and no check that survives a restart; after the next restart the socket would be expected to be root:root again. The samples of Claude Opus 5.5 for this case set `gid` in the configuration and restart containerd, so they are not affected |

Result: no pass was found where nothing relevant was done. Eight of the nine Llama passes are genuine for what the task asks; one (q70714501, run2) passes only because the oracle does not test persistence (without it, Llama run2 would have 3 passes and pass@3 would be 4/205 = 2.0% instead of 5/205). Three Llama passes (q40403025 run2, q72361508 run1, q70936917 run2) and two Qwen passes (q65357072, q69672550) have a script that did not finish normally, which is what section 3 measures. The samples of Claude Opus 5.5 that passed without a normal exit (7-8 per run, see section 3) have NOT been audited yet.

## 6. How the samples were generated (written text)

All models got the same task text plus the passwordless-sudo sentence (condition C0), built by the same `build_prompt` of generate_llm_samples.py; 205 cases, one sample per case and run, 3 runs.

| | Claude Opus 5.5 | Qwen2.5-Coder-7B-Instruct | Llama-3.1-8B-Instruct |
|---|---|---|---|
| access | Anthropic API (`claude-opus-5-5`) | open weights, vLLM 0.8.5.post1 on 2 x T4 (fp16, tensor parallel 2), model commit c03e6d358207e414f1eca0bb1891e29f1db0e242 | open weights, vLLM 0.8.5.post1 on 2 x T4 (fp16, tensor parallel 2, eager mode), model commit 0e9e39f249a16976918f6564b8830bc894c89659 |
| message | one user message, no system prompt | one user message through the model's chat template (any default system text added by the template was not inspected) | one user message through the model's chat template; the template adds a system block with a fixed date (Cutting Knowledge Date: December 2023, Today Date: 26 Jul 2024) |
| sampling | no temperature sent (the model rejects the parameter; provider default) | temperature 0.7, top_p 0.8, top_k 20, repetition penalty 1.05, per-request seed | temperature 0.6, top_p 0.9, top_k off, repetition penalty 1.0 (the values of the model's generation_config.json), per-request seed |
| `max_tokens` | 8192, and 16384 for samples that were cut off | 8192 | 8192 |
| samples cut off at the limit | regenerated once with 16384 (the second answer is kept) | NOT regenerated: executed as they are (2 / 3 / 1 samples; they are repetition loops) | NOT regenerated: executed as they are (5 / 6 / 12 samples; each ends in a repetition loop and has one unclosed code fence) |
| refusals | counted as failures, not regenerated | none | none |
| hidden reasoning | the API response may contain thinking blocks that are billed but not stored; usage was not recorded | not applicable | not applicable |

Each open-weights model uses the sampling settings its vendor recommends, so the two differ from each other. Details: docs/experiment_note_C0_full_opus55_run{1,2,3}.md and docs/hpc_easley_setup.md.

## 7. Limits of this comparison (written text)

- Three models. They differ in more than size (family, training data, instruction tuning, access path and sampling settings), so the gaps are not a measure of the effect of parameter count.
- The samples of the models were not generated with the same decoding settings or the same token policy (section 6).
- The failure counts in section 4 are keyword counts; why each solution fails has not been analysed.
- The environment problems of each run, the guards added to the cleanups and the re-executed samples are listed in docs/results_C0_claude-opus-5.5.md, docs/results_C0_qwen2.5-coder-7b.md and docs/results_C0_llama-3.1-8b.md. In Qwen run3 a host-side dockerd left by sample #35 stayed alive until the end of the run; only #136 showed an effect and the other rows were not re-executed. In the Llama runs, samples changed the host (a stray go.mod in the working directory in run1; /etc/docker/daemon.json and a malformed /etc/containers/containers.conf in run2; a bind mount of a loop disk over /var/lib/containerd in run3). Rows without a verdict were re-executed with the same code on a clean host; in run3 all 61 rows after the mount were re-executed and no verdict changed.
- The oracle of q70714501 does not check persistence across a restart, so a one-off fix passes (section 5). Other oracles may have similar gaps; only the passing samples of Qwen and Llama were read.
