Qwen2.5-Coder-7B-Instruct, C0, run3: merged result (205 rows).
Base: results/2026-12-22_02-27-33 (raw run3).
Replaced rows #136 and #201-#205 (6 samples) by results/2026-12-22_03-10-41 (re-executed on a clean host after fixing the q73394153 cleanup).
Reasons: #136 (q75346313) setup failed because #35 (q72518766) left a host-side dockerd running; #200 (q73394153) overwrote /etc/environment with a proxy,
which made the setups of #201 and #203 fail and ran #202, #204, #205 on a polluted host.
Row #200 is kept from the raw run (the host was clean while it ran).
Limitation: the dockerd from #35 was alive from #35 to the end of the raw run; only #136 showed an effect, the other rows #36-#200 were not re-executed.
Replaced rows (position case_id: old oracle_passed -> new oracle_passed, old setup_ok -> new setup_ok):
  #136 q75346313:  -> False, False -> True
  #201 q73631968:  -> False, False -> True
  #202 q74243015: True -> True, True -> True
  #203 q78631941:  -> False, False -> True
  #204 q78821163: False -> False, True -> True
  #205 q79305194: False -> False, True -> True
