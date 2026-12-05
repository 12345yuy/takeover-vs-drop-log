<!-- Classify why a remote channel dropped: user takeover, channel drop, or unknown — from evidence, never from a guess. (shell: pure functions only) -->
# takeover-vs-drop-log

A log that classifies **why** a remote channel went away — user takeover,
channel drop, or unknown — with evidence fields attached to every verdict.
It exists so a dropped session is never misreported as "the user took over"
(or the reverse). It records observations; it does not reconnect anything,
and it never guesses a cause without evidence.

## Where the idea comes from

Distilled from two real observations. First, a phone in-app browser session
only lives while the user is actively messaging and drops the moment it goes
to background — which looks exactly like a user takeover if you do not
record the timing. Second, a cloud browser task that was migrated mid-run
after its first browser was lost, where the handoff had to distinguish
"browser lost" from "user took over". The lesson in both cases: record the
last-user-activity time, the last heartbeat, and the background transitions,
then classify from that evidence — never from how the drop felt.

## Design notes

- **Never infer a cause without evidence.** When the evidence cannot
  decide, the verdict is `unknown` and the record says what is missing.
- **Takeover vs drop is a classification, not a feeling.** An explicit
  takeover signal, a user action seconds before the drop, and a missed
  heartbeat are three different kinds of evidence with different weight.
- **Timestamps are the only evidence.** A verdict without its evidence
  list is not a verdict — it is a guess wearing a label.
- **No auto-reconnect, by design.** Classifying a drop is a separate job
  from recovering from it, and this shell does only the first one.
- **A misreport is a first-class fact.** When a record claims a cause that
  disagrees with its classified verdict, that disagreement is itself
  recorded instead of silently overwritten.

## Usage

```bash
# Record one observation (appended as a JSON line to drops.jsonl)
python -m src.cli record --channel phone-browser \
    --last-user-activity 2026-12-05T14:20:00+08:00 \
    --last-heartbeat 2026-12-05T14:24:30+08:00 \
    --drop-at 2026-12-05T14:25:00+08:00 --backgrounded

# Classify every line in the log
python -m src.cli classify

# Count verdicts
python -m src.cli summary
```

Verdict rules (see `src/classifier.py` for the exact logic):

| evidence | verdict |
|---|---|
| explicit takeover signal | `user_takeover` (high confidence) |
| user active within the takeover window before the drop | `user_takeover` (low confidence) |
| heartbeat missed beyond the timeout, or no heartbeat ever | `channel_drop` |
| none of the above decides | `unknown` (with what is missing) |

Configuration lives in `config.example.yaml` — copy it to `config.yaml`
and adjust the windows. The real log file is git-ignored by design.

## Tests

```bash
python -m unittest discover -s test -v
```

Tests cover only the pure functions in `src/classifier.py`: explicit
takeover, recent user activity, stale heartbeat, no heartbeat ever, the
unknown case, invalid timestamps, verdict counts, and misreport detection.

## License

MIT — see `LICENSE`.
