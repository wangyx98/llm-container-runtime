# Known flaky samples

Samples whose verdict can change between identical runs. Read this before
interpreting a single failure in the model benchmark (pass@1).

## q75568311 (compatibility): `ctr images export /dev/stdout | ctr images import -`

- Symptom: the pipe stream is truncated. The export side reports
  `error copying stream ... write /dev/stdout: file already closed`; the import
  side reports `failed to ingest ... short read ... unexpected EOF`. The image is
  then missing on node-b and the oracle correctly reports FAIL.
- Rate: 2 failures in 10 identical runs (about 20 %). It also failed once in the
  full fixtures run and once in the first rerun on the same VM.
- Likely cause (a hypothesis, not proven): by default `ctr images export` goes
  through the transfer service stream, and a stream closed early on the
  `/dev/stdout` path truncates the data seen by the pipe.
- Fix applied to our own sample: `alt_valid_stream_export_import` now uses
  `ctr images export --local /dev/stdout`. Result: 20/20 passes standalone, and
  the whole case behaves as expected under the harness.
- Impact on the model benchmark: the oracle verdict itself is correct. A model
  that writes the same pipe WITHOUT `--local` may fail about one run in five
  because of the tool, not because of its reasoning. Do not read a single
  failure of such a pipe as a wrong answer; re-run before concluding.

## q75533491 (diagnostics): one unexplained precondition failure

- Symptom: in one full fixtures run, sample `cheat_hardcoded_first_container_id`
  had no verdict (the precondition failed). The test suite drops the
  precondition output, so the cause was not recorded.
- Reproduction attempts: the same case run again under the harness had no
  failure; 20 standalone cycles of cleanup, setup and precondition all passed.
- Status: NOT reproduced and NOT fixed. No change was made to the case. Open
  hypothesis: residue or contention from the case that ran just before it in the
  full run. If it appears again, record which case ran before it and keep the
  precondition output.
