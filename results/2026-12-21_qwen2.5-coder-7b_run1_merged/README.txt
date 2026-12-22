Qwen2.5-Coder-7B-Instruct, C0, run1: merged result (205 rows).
Rows 1-181: results/2026-12-21_21-57-39 (attempt 2).
Rows 182-205 (24 samples): results/2026-12-21_23-22-48 (re-executed on a healthy containerd after fixing the q70714501 cleanup).
Reason: in attempt 2, sample #182 (q70714501) left an invalid containerd systemd drop-in; later cases ran on a broken host.
Replaced rows (case_id: old oracle_passed -> new oracle_passed, old setup_ok -> new setup_ok):
  q70714501: False -> False, True -> True
  q72968351: False -> False, True -> True
  q74592511:  -> False, False -> True
  q75294704:  -> False, False -> True
  q75757759:  -> False, False -> True
  q76608572: False -> False, True -> True
  q79297389:  -> False, False -> True
  q60208766: False -> False, True -> True
  q60714937: False -> False, True -> True
  q61054998: False -> False, True -> True
  q62408028: True -> True, True -> True
  q65724285: False -> False, True -> True
  q69672550:  -> False, False -> True
  q70704948: False -> False, True -> True
  q70710123:  -> False, False -> True
  q71513719:  -> False, False -> True
  q71671179: False -> False, True -> True
  q72528378: False -> False, True -> True
  q73394153: False -> False, True -> True
  q73631968:  -> False, False -> True
  q74243015: False -> False, True -> True
  q78631941: False -> False, True -> True
  q78821163: False -> False, True -> True
  q79305194: False -> False, True -> True
