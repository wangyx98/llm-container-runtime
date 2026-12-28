base file: results/2026-12-27_20-16-52/results.csv
replaced rows taken from: results/2026-12-28_02-29-55/results.csv
reason: the rows below had no verdict (setup failed) because containerd was unusable on the host from about 19:03:38 on 2026-12-27; the harness restart of containerd during the setup of position 82 collided with containerd daemons left running by earlier samples (positions 6 and 51), which held the metadata database lock. The rows were re-executed unchanged on a clean host.
replaced rows (position, case_id):
  82, q74562978
  83, q74595635
  84, q74849789
  160, q71218538
  168, q74595501
  170, q75385049
  179, q65393959
  182, q70714501
  184, q74592511
  186, q75757759
all other rows unchanged
supplementary evidence: logs/phi-3.5-mini_run2_rerun_vs_original.txt (positions 82-205 were re-executed on a clean host)
