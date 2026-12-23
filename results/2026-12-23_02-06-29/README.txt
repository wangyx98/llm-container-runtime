Llama-3.1-8B-Instruct C0 run2: raw harness result (205 rows). NOT the final result.
14 rows have no verdict (setup_ok=False): positions 42, 49, 56, 60, 61, 92, 93, 97, 99, 112, 136, 139, 145, 190.
Cause: host state changed by two earlier samples that were executed:
  #35 q72518766 wrote /etc/docker/daemon.json  ({"hosts": ["unix:///tmp/docker.sock"]}), which conflicts with the -H flag of the lab dockerd;
  #44 q74903831 wrote a malformed /etc/containers/containers.conf.
Position 145 (q59763024) was blocked by a registry left running by the failed setup of position 93.
Evidence: logs/llama_run2_host_config_evidence.txt, logs/llama_run2_contamination_check.txt.
Plan: re-execute the same sample code on a clean host and merge (see the merged folder).
