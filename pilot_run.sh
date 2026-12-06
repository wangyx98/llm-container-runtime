#!/usr/bin/env bash
# One pilot run = generate samples for the pilot cases -> run the harness -> log the results file.
#
#   ./pilot_run.sh <C0|C1> <provider> <model-id> <label> <run-number> [extra generate_llm_samples.py args]
#
#   ./pilot_run.sh C0 anthropic claude-opus-5-5-YYYYMMDD claude-opus-5.5 1
#   ./pilot_run.sh C0 openai    gpt-5.5-YYYY-MM-DD       gpt-5.5         1 --max-tokens 8192
#   ./pilot_run.sh C1 anthropic claude-opus-5-5-YYYYMMDD claude-opus-5.5 1     # needs snapshots/C1/
#
# <label> only names the folder (samples/generated/pilot/<cond>/<label>/run<k>.json); the
# "model" field inside the samples stays the exact --model id, which is what pass@k groups by.
# Environment overrides:  TEMP (default 0.7)   CASES (comma list)   EXCLUDE (comma list)
#   PRIVILEGE_NOTE=0 to leave out the "passwordless sudo" sentence (default: it is added)
# Default case list: the 19 pilot cases (q72392812 is x86_64-only and cannot run on an arm64 VM).
set -euo pipefail
cd "$(dirname "$0")"

COND=$1; PROVIDER=$2; MODEL=$3; LABEL=$4; K=$5; shift 5
TEMP=${TEMP:-0.7}
EXCLUDE=${EXCLUDE:-}
CASES=${CASES:-q74317699,q65650082,q62887953,q61058619,q75798292,q69295491,q70714501,q61994952,q62408028,q73631968,q74903831,q59161183,q70089899,q73420677,q78402595,q70570825,q75757759,q71513719,q70105718}
PRIVILEGE_NOTE=${PRIVILEGE_NOTE:-1}

OUT=samples/generated/pilot/$COND/$LABEL/run$K.json
EXTRA=()
[ "$COND" = "C1" ] && EXTRA+=(--snapshot-dir snapshots/C1)
[ -n "$EXCLUDE" ] && EXTRA+=(--exclude "$EXCLUDE")
[ "$PRIVILEGE_NOTE" = "1" ] && EXTRA+=(--privilege-note)

rm -f "$OUT"                                            # a re-run replaces its own file only
python3 generate_llm_samples.py --provider "$PROVIDER" --model "$MODEL" --cases "$CASES" \
    --temperature "$TEMP" --tag "${COND}_run${K}" --out "$OUT" --sleep 1 \
    ${EXTRA[@]+"${EXTRA[@]}"} "$@"

# stop before the harness if generation left out any case (e.g. API credits ran out)
python3 - "$OUT" "$CASES" "$EXCLUDE" <<'PY' || { echo "incomplete sample file - fix generation first, harness not run" >&2; exit 1; }
import json, sys
have = {s["case_id"] for s in json.load(open(sys.argv[1]))}
want = {c for c in sys.argv[2].split(",") if c} - {c for c in sys.argv[3].split(",") if c}
if want - have:
    print("missing samples:", sorted(want - have), file=sys.stderr); sys.exit(1)
PY

BEFORE=$(ls -1d results/20*/ 2>/dev/null | sort | tail -1 || true)
python3 run_benchmark.py --samples "$OUT" ${EXCLUDE:+--exclude "$EXCLUDE"}
AFTER=$(ls -1d results/20*/ | sort | tail -1)
[ "$AFTER" != "$BEFORE" ] || { echo "no new results folder was written" >&2; exit 1; }

# condition  label  run  results.csv      (one line per run; compute_pass_at_*.py take explicit paths)
printf "%s\t%s\t%s\t%sresults.csv\n" "$COND" "$LABEL" "$K" "$AFTER" >> "${MANIFEST:-results/manifest.tsv}"
echo "logged: $COND $LABEL run$K -> ${AFTER}results.csv"
