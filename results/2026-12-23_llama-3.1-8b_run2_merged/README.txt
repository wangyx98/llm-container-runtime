Llama-3.1-8B-Instruct C0 run2, merged result (205 rows).
Base: results/2026-12-23_02-06-29/results.csv (raw run). Replaced rows come from results/2026-12-23_14-31-04/results.csv.
Reason: 14 samples had no verdict (setup_ok=False) because earlier executed samples changed host state:
  #35 q72518766 wrote /etc/docker/daemon.json; #44 q74903831 wrote a malformed /etc/containers/containers.conf;
  #145 q59763024 was blocked by a registry left running by the failed setup of #93.
The same sample code was re-executed unchanged on a clean host (snapshot ready-7; /etc/docker/daemon.json and
/etc/containers/containers.conf absent at the start, see logs/full_llama-3.1-8b_prerun_check_rerun2.txt, not committed).
Replaced rows (position in run, case_id): #42 q74677606, #49 q76666855, #56 q77663923, #60 q49877639, #61 q54303822, #92 q77602468, #93 q77827486, #97 q48616250, #99 q57009928, #112 q68471241, #136 q75346313, #139 q76119356, #145 q59763024, #190 q60714937
All other 191 rows are the original rows, unchanged.
