base file: results/2026-12-28_05-10-34/results.csv
replaced rows taken from: results/2026-12-28_18-04-03/results.csv
reason: (1) rows marked 'no verdict' had no verdict (setup failed) because containerd was unusable on the host from 2026-12-28 03:29:32 on: the sample at position 44 restarted containerd while a containerd daemon left running by the sample at position 6 held the metadata database lock. (2) the row marked 'VM pause' (position 190) was executing during a virtual machine pause (04:49:45 to 05:06:40 wall clock). All replaced rows were re-executed unchanged on a clean host.
replaced rows (position, case_id, reason):
  58, q78814823, no verdict
  82, q74562978, no verdict
  83, q74595635, no verdict
  84, q74849789, no verdict
  160, q71218538, no verdict
  168, q74595501, no verdict
  170, q75385049, no verdict
  179, q65393959, no verdict
  182, q70714501, no verdict
  184, q74592511, no verdict
  186, q75757759, no verdict
  190, q60714937, VM pause
all other rows unchanged
supplementary evidence: logs/phi-3.5-mini_run3_rerun_vs_original.txt (positions 44-205 were re-executed on a clean host)
