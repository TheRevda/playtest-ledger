# Playtest Ledger

[![checks](https://github.com/TheRevda/playtest-ledger/actions/workflows/ci.yml/badge.svg)](https://github.com/TheRevda/playtest-ledger/actions/workflows/ci.yml)

A local Python/SQLite tool for asking what happened in a set of playtest encounters.

It imports complete session snapshots from JSONL, keeps duplicate imports from inflating the results, and groups metrics by build, map and creature. Reports are available as JSON or a self-contained HTML file. There is no telemetry collector, account system or network service.

The included sessions are invented fixtures, not player records.

## Run the example

Use Python 3.11 or newer. There are no runtime dependencies.

```console
python -m playledger import examples/sessions.jsonl --db out/playtest.db
python -m playledger report --db out/playtest.db
python -m playledger compare 1.0.0 1.1.0 --db out/playtest.db
python -m playledger report --db out/playtest.db --html out/report.html
```

Open `out/report.html` in a browser. It includes labeled DPS bars, cohort sizes and a table, without external scripts or requests.

To hide very small cohorts, add `--minimum-sessions 10` to `report` or `compare`. The four-session example intentionally disappears at that threshold.

## Input format

Each JSONL line represents one complete encounter:

```json
{"session_id":"run_001","build":"1.0.0","map":"marsh","creature":"reed_runner","duration":30,"outcome":"win","events":[{"id":"r1_damage","at":5,"kind":"damage","amount":300}]}
```

Times are seconds relative to the encounter start. Events may be `damage`, `heal` or `death`; death events have no amount. Damage/heal events require an amount. Outcomes are `win`, `loss` or `abandoned`. IDs and cohort labels use letters, numbers, dots, underscores or hyphens. These labels are for local analysis, not names or account identifiers.

Session and event IDs must be stable. Importing the same normalized snapshot again does nothing, even if its event array is reordered. Reusing a session ID for changed data is an error. Event IDs are globally unique, and a conflicting event rolls back the entire import batch.

## Reading the numbers

The SQL view starts with one row per session, including sessions with zero events. Reports then group those rows by build, map and creature.

- **Weighted DPS:** total damage divided by total session duration. It is not the average of per-session DPS values.
- **Win rate:** wins divided by wins plus losses. Abandoned encounters remain visible but are excluded from that denominator. An entirely abandoned cohort has `null` win rate.
- **Comparison:** matches map/creature cohorts between two builds, includes both sample sizes, and reports DPS changes and win-rate changes in percentage points. A zero baseline DPS produces `null` percent change.

For example, the first two sessions deal 420 damage over 90 seconds: **4.667 DPS**. Averaging their individual 10 and 2 DPS values would give 6, which overweights the shorter encounter.

The example's apparent win-rate improvement is not evidence of better balance. It has only two sessions per build, different encounter durations, and an abandoned run. The tool exposes those counts instead of treating a percentage as a conclusion.

## Database and tests

The SQL files live in `playledger/sql`. They include foreign keys, numeric checks, an event-time trigger, a session view, parameterized cohort summaries and a CTE-based build comparison.

```console
python -m unittest discover -s tests -v
```

Tests cover idempotency, conflicting IDs, transaction rollback, time bounds, non-finite input, zero-event sessions, abandoned runs, cohort filters, SQL constraints and HTML escaping. CI runs on Windows and Linux.

## Current limits

Inputs are complete snapshots, not partial live streams. Files are capped at 16 MiB, 5,000 sessions and 10,000 events per session. There is no statistical significance test, causal inference, automatic sampling correction, or privacy/anonymization pipeline. SQL comparisons show matched cohorts, not groups present in only one build. Import immutability is an application policy; this does not stop someone with direct database access from editing the database.

The fixtures, queries and tests are included so the results can be checked directly.
