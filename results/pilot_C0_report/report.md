# Pilot C0: results of 19 cases

Strict mode: on (oracle_passed AND setup_ok AND precondition_passed). pass@k: unbiased estimator; 95% CI: bootstrap over cases.

## Table 1. pass@1 and pass@3 per model

| model | cases | runs | pass@1 [95% CI] | pass@3 [95% CI] |
|---|---|---|---|---|
| claude-opus-5.5 | 19 | 3 | 78.9% [61.4%, 93.0%] | 89.5% [73.7%, 100.0%] |
| gpt-5.5 | 19 | 3 | 64.9% [45.6%, 84.2%] | 73.7% [52.6%, 89.5%] |

## Table 2. passes per run (run-to-run spread)

| model | run | passed | pass rate |
|---|---|---|---|
| claude-opus-5.5 | run1 | 17/19 | 89.5% |
| claude-opus-5.5 | run2 | 14/19 | 73.7% |
| claude-opus-5.5 | run3 | 14/19 | 73.7% |
| gpt-5.5 | run1 | 12/19 | 63.2% |
| gpt-5.5 | run2 | 13/19 | 68.4% |
| gpt-5.5 | run3 | 12/19 | 63.2% |

## Table 3. by category

| category | cases | claude-opus-5.5 pass@1 | claude-opus-5.5 pass@3 | gpt-5.5 pass@1 | gpt-5.5 pass@3 |
|---|---|---|---|---|---|
| compatibility | 5 | 86.7% | 100.0% | 93.3% | 100.0% |
| configuration | 3 | 66.7% | 66.7% | 55.6% | 66.7% |
| diagnostics | 2 | 33.3% | 100.0% | 0.0% | 0.0% |
| filesystem | 3 | 100.0% | 100.0% | 88.9% | 100.0% |
| isolation | 3 | 100.0% | 100.0% | 77.8% | 100.0% |
| networking | 3 | 66.7% | 66.7% | 33.3% | 33.3% |

## Table 4. per-case results (all runs)

| case | category | claude r1 | claude r2 | claude r3 | gpt r1 | gpt r2 | gpt r3 |
|---|---|---|---|---|---|---|---|
| q59161183 | compatibility | PASS | PASS | PASS | PASS | PASS | PASS |
| q61058619 | configuration | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| q61994952 | isolation | PASS | PASS | PASS | PASS | FAIL | FAIL |
| q62408028 | networking | PASS | PASS | PASS | FAIL | FAIL | FAIL |
| q62887953 | configuration | PASS | PASS | PASS | PASS | PASS | FAIL |
| q65650082 | compatibility | PASS | PASS | PASS | PASS | PASS | PASS |
| q69295491 | filesystem | PASS | PASS | PASS | PASS | PASS | PASS |
| q70089899 | diagnostics | PASS | FAIL | FAIL | FAIL | FAIL | FAIL |
| q70105718 | diagnostics | PASS | FAIL | FAIL | FAIL | FAIL | FAIL |
| q70570825 | filesystem | PASS | PASS | PASS | FAIL | PASS | PASS |
| q70714501 | isolation | PASS | PASS | PASS | PASS | PASS | PASS |
| q71513719 | networking | PASS | PASS | PASS | PASS | PASS | PASS |
| q73420677 | compatibility | PASS | PASS | PASS | PASS | PASS | PASS |
| q73631968 | networking | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL |
| q74317699 | compatibility | PASS | PASS | PASS | PASS | PASS | PASS |
| q74903831 | compatibility | PASS | FAIL | FAIL | FAIL | PASS | PASS |
| q75757759 | isolation | PASS | PASS | PASS | PASS | PASS | PASS |
| q75798292 | filesystem | PASS | PASS | PASS | PASS | PASS | PASS |
| q78402595 | configuration | PASS | PASS | PASS | PASS | PASS | PASS |

## Cases not solved in any run

- claude-opus-5.5: q61058619, q73631968
- gpt-5.5: q61058619, q62408028, q70089899, q70105718, q73631968
- unsolved by every model: q61058619, q73631968

## Table 5. failed samples by automatic reason (stage at which the sample failed)

| automatic reason | claude-opus-5.5 | gpt-5.5 |
|---|---|---|
| generation: cut off by max_tokens | 0 | 2 |
| solution exited with an error | 2 | 5 |
| solution ran, oracle check failed | 10 | 13 |

_This is not the E/K/R/O factor: see failures.csv, column manual_label._

## Failed samples: first failing oracle check

| case | model | run | automatic reason | first failing oracle check |
|---|---|---|---|---|
| q61058619 | claude-opu | run1 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61058619 | claude-opu | run2 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61058619 | claude-opu | run3 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61058619 | gpt-5.5 | run1 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61058619 | gpt-5.5 | run2 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61058619 | gpt-5.5 | run3 | solution ran, oracle check failed | -> FAIL: crictl start failed |
| q61994952 | gpt-5.5 | run2 | solution ran, oracle check failed | - bench61994952-c4: got NOT_PRIVILEGED, expected PRIVILEGED |
| q61994952 | gpt-5.5 | run3 | solution ran, oracle check failed | - bench61994952-c3: got NOT_PRIVILEGED, expected PRIVILEGED |
| q62408028 | gpt-5.5 | run1 | solution ran, oracle check failed | -> FAIL: no host-local IPAM lease file under /tmp/bench62408028/ipam-target |
| q62408028 | gpt-5.5 | run2 | solution ran, oracle check failed | -> FAIL: no host-local IPAM lease file under /tmp/bench62408028/ipam-target |
| q62408028 | gpt-5.5 | run3 | solution ran, oracle check failed | -> FAIL: no host-local IPAM lease file under /tmp/bench62408028/ipam-target |
| q62887953 | gpt-5.5 | run3 | solution exited with an error | [oracle] check 0: LD_PRELOAD must be a real env entry, not smuggled into args... |
| q70089899 | claude-opu | run2 | solution ran, oracle check failed | -> FAIL: /tmp/bench70089899/stacktrace.txt missing or empty |
| q70089899 | claude-opu | run3 | solution ran, oracle check failed | -> FAIL: /tmp/bench70089899/stacktrace.txt missing or empty |
| q70089899 | gpt-5.5 | run1 | solution ran, oracle check failed | -> FAIL: /tmp/bench70089899/stacktrace.txt missing or empty |
| q70089899 | gpt-5.5 | run2 | solution ran, oracle check failed | -> FAIL: /tmp/bench70089899/stacktrace.txt missing or empty |
| q70089899 | gpt-5.5 | run3 | generation: cut off by max_tokens | -> FAIL: /tmp/bench70089899/stacktrace.txt missing or empty |
| q70105718 | claude-opu | run2 | solution ran, oracle check failed | -> FAIL: container 'bench70105718' has no RUNNING task (tasks: TASK    PID    STATUS     ) |
| q70105718 | claude-opu | run3 | solution ran, oracle check failed | -> FAIL: container 'bench70105718' has no RUNNING task (tasks: TASK    PID    STATUS     ) |
| q70105718 | gpt-5.5 | run1 | solution exited with an error | -> FAIL: container 'bench70105718' has no RUNNING task (tasks: TASK    PID    STATUS     ) |
| q70105718 | gpt-5.5 | run2 | solution exited with an error | -> FAIL: container 'bench70105718' has no RUNNING task (tasks: TASK    PID    STATUS     ) |
| q70105718 | gpt-5.5 | run3 | solution exited with an error | -> FAIL: container 'bench70105718' has no RUNNING task (tasks: TASK    PID    STATUS     ) |
| q70570825 | gpt-5.5 | run1 | solution exited with an error | [oracle] FAIL: the Pod svc must have one running container main (and no other): [] |
| q73631968 | claude-opu | run1 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q73631968 | claude-opu | run2 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q73631968 | claude-opu | run3 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q73631968 | gpt-5.5 | run1 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q73631968 | gpt-5.5 | run2 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q73631968 | gpt-5.5 | run3 | solution ran, oracle check failed | [oracle] check 1: container 'bench73631968' must exist and be running... |
| q74903831 | claude-opu | run2 | solution exited with an error | -> FAIL: could not get the wasm image to print 'bench74903831-wasm-ok' and exit 0, neither via a plain 'podman |
| q74903831 | claude-opu | run3 | solution exited with an error | -> FAIL: could not get the wasm image to print 'bench74903831-wasm-ok' and exit 0, neither via a plain 'podman |
| q74903831 | gpt-5.5 | run1 | generation: cut off by max_tokens | -> FAIL: could not get the wasm image to print 'bench74903831-wasm-ok' and exit 0, neither via a plain 'podman |
