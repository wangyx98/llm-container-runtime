# C0 Pilot: Failure Cause Summary

Scope: 19 cases, 2 models (GPT-5.5, Claude Opus 5.5), condition C0, 3 runs each, strict mode. 32 failed samples in total.

| Case | Failed samples (Claude / GPT) | Summary | Failure cause | Label | Confidence |
|---|---|---|---|---|---|
| q61058619 | 3 / 3 | The seccomp profile was repaired, then the oracle created the container a second time. | Every sample fixed the profile, then ran `crictl create` and `start` itself. The oracle runs create/start again unconditionally and fails with `not in created state: running`. The reference solution only edits the profile. | B (oracle design) | High |
| q62408028 | 0 / 3 | The CNI attachment was done correctly. Only the lease-ID prefix was missing. | Checks 1-4 passed. Check 5 requires `CNI_CONTAINERID` to start with `bench62408028-pod`. The task only says `<some id>`, and the IDs GPT used did not match. | B (under-specified task) or K | High |
| q73631968 | 3 / 3 | The container was recreated on a free port, but the oracle still reports it missing. | All 6 samples removed the container and recreated it on another port. The cause is unconfirmed and needs reproducing on the VM. | B or E (pending reproduction) | Medium-low |
| q70089899 | 2 / 3 | SIGQUIT was sent to the wrong process, so the trace file was empty. | The models signalled `runc create`, which swallows SIGQUIT. The correct target is `runc init`, with its `fd/2` being read first. | K | High |
| q70105718 | 1 / 3 | The runc debug log did not appear, or the container did not start. | Two GPT samples hit `mkdir ... file exists`, possibly a leftover shim directory. Claude run2's wrapper used text log format, and no task was running and no log was written. | K, possibly B | Medium-low |
| q74903831 | 1 / 2 | One sample was truncated and the other failed while building from source. | GPT run1 ended with `finish=length` and produced no code. Claude run2 tried to build crun from source, and `make` failed. | O (GPT), R (Claude) | High |
| q61994952 | 0 / 2 | The PRIVILEGED verdict for c4 was wrong. | The model inferred privileged status itself and missed one of the four conditions the task requires. | R | Medium |
| q62887953 | 0 / 1 | A single failure, likely random. | Reported `LD_PRELOAD must be a real env entry` and `runc run failed: EOF`. The same model passed in its other two runs. | Undetermined (likely flaky) | Low |
| q70570825 | 0 / 1 | A single failure, likely random. | `launch.sh` failed with `creating container: EOF`. The other samples passed. | Undetermined (likely flaky) | Low |

## Label key

- **B:** benchmark artifact (oracle or task design). It should not count as a model failure.
- **K:** knowledge error.
- **R:** reasoning error.
- **O:** output not executable (including truncation).
- **E:** runtime state missing.

## Caveats

- For q61994952, only the beginning of the generated code was checked; each of the four conditions was not verified.
- The causes for q73631968 and q70105718 are hypotheses until reproduced on the VM.
- If q61058619 and q62408028 are confirmed as B, their 9 failed samples should be excluded from model failure counts, and the saved samples re-evaluated after the oracle and task fixes.
