#!/usr/bin/env python3
"""Collect provider-reported project token counters from local assistant transcripts."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import stat
import time
from contextlib import closing
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

PROJECT = Path(__file__).resolve().parents[1]
CODEX = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects" / re.sub(r"[^a-zA-Z0-9]", "-", str(PROJECT))
from project import DATA
DB = DATA / "usage-actual.sqlite3"
METRICS = ("input_tokens", "cached_input_tokens", "cache_write_tokens", "output_tokens", "reasoning_tokens")

def rows(path, errors=None):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                value = json.loads(line)
            except ValueError:
                if errors is not None and line.strip():
                    errors.append(True)
                continue  # An active transcript may end in a partial JSON line.
            if isinstance(value, dict):
                yield value

def number(value):
    return value if type(value) is int and value >= 0 else None

def duration(start, end):
    if not start or not end:
        return None
    try:
        return max(0, (datetime.fromisoformat(end.replace("Z", "+00:00")) -
                       datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds())
    except ValueError:
        return None

def codex_usage(data):
    return (number(data.get("input_tokens")), number(data.get("cached_input_tokens")),
            number(data.get("cache_write_input_tokens")), number(data.get("output_tokens")),
            number(data.get("reasoning_output_tokens")))

def claude_usage(data):
    values = [number(data.get(key)) for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")]
    return (sum(values) if None not in values else None, values[1], values[2],
            number(data.get("output_tokens")), number((data.get("output_tokens_details") or {}).get("thinking_tokens")))

def in_project(cwd):
    return isinstance(cwd, str) and (Path(cwd).resolve() == PROJECT or PROJECT in Path(cwd).resolve().parents)

def codex_records(path, profiles=None, errors=None):
    events = iter(rows(path, errors))
    first = next(events, {})
    metadata = first.get("payload", {})
    if first.get("type") != "session_meta" or not in_project(metadata.get("cwd")):
        return [], []
    session = metadata.get("id") or metadata.get("session_id")
    if not session:
        return [], []
    turns, usage = {}, {}
    responses = defaultdict(dict)
    active, previous, baseline = None, None, None
    for row in events:
        payload = row.get("payload", {})
        if not isinstance(payload, dict):
            continue
        kind = payload.get("type", row.get("type"))
        turn = payload.get("turn_id") or active
        ts = row.get("timestamp")
        if kind == "task_started":
            active = turn
            baseline = previous
            if turn:
                turns.setdefault(turn, {}).update(start=ts)
        elif kind == "turn_context" and turn:
            active = turn
            turns.setdefault(turn, {}).update(model=payload.get("model"), effort=payload.get("effort"))
        elif kind == "token_usage_record" and turn:
            detail = payload.get("usage")
            response = payload.get("response_id")
            if profiles is not None and isinstance(detail, dict) and isinstance(response, str) and response:
                responses[turn][response] = codex_usage(detail)
            counters = payload.get("turn_token_usage")
            if isinstance(counters, dict):
                turns.setdefault(turn, {})
                usage[turn] = (codex_usage(counters), "codex_turn", payload.get("model"))
        elif kind == "token_count":
            counters = (payload.get("info") or {}).get("total_token_usage")
            if isinstance(counters, dict):
                previous = codex_usage(counters)
                if active and (active not in usage or usage[active][1] == "codex_delta"):
                    origin = baseline or (0, 0, 0, 0, 0)
                    values = tuple(v - b if v is not None and b is not None and v >= b else None
                                   for v, b in zip(previous, origin))
                    usage[active] = (values, "codex_delta", None)
        elif kind in ("task_complete", "turn_aborted") and turn:
            turns.setdefault(turn, {}).update(end=ts, status="completed" if kind == "task_complete" else "interrupted")
    metrics = []
    summaries = []
    for turn, (counts, source, model) in usage.items():
        info = turns.get(turn, {})
        # Only finalized turns are recorded; the next hook reconciles late counters.
        if not info.get("end"):
            continue
        metrics.append(("Codex", f"{session}:{turn}", session, turn, model or info.get("model"),
                        info.get("effort"), info.get("end"), source, *counts))
        # Keep turn totals authoritative. Never infer requests from cumulative snapshots.
        samples = list(responses[turn].values())
        if profiles is not None and samples and counts[0] is not None and all(
                total is None or (all(row[i] is not None for row in samples)
                                  and sum(row[i] for row in samples) == total)
                for i, total in enumerate(counts)):
            profiles.append((f"{session}:{turn}", json.dumps([row[:3] for row in samples])))
    for turn, info in turns.items():
        if info.get("end"):
            summaries.append(("Codex", session, turn, info.get("start"), info["end"], info.get("status"),
                              duration(info.get("start"), info["end"])))
    return metrics, summaries

def user_prompt(row):
    if row.get("isMeta") or row.get("isSidechain") or "toolUseResult" in row or "sourceToolAssistantUUID" in row:
        return False
    content = (row.get("message") or {}).get("content")
    return isinstance(content, str) or (isinstance(content, list) and
        any(isinstance(block, dict) and block.get("type") in ("text", "image") for block in content)
        and not any(isinstance(block, dict) and block.get("type") == "tool_result" for block in content))

def claude_records(path, parent_session=None, errors=None):
    active = None
    session = parent_session or path.stem
    turns, usage = {}, {}
    for row in rows(path, errors):
        kind = row.get("type")
        ts = row.get("timestamp")
        if parent_session is None and row.get("sessionId") and row["sessionId"] != session:
            continue  # A resumed/forked transcript can contain earlier session records.
        if row.get("cwd") and not in_project(row["cwd"]):
            continue
        if kind == "user" and user_prompt(row):
            if active and active != (row.get("promptId") or row.get("uuid")):
                turns.setdefault(active, {}).setdefault("status", "completion_unconfirmed")
            active = row.get("promptId") or row.get("uuid")
            if active:
                turns.setdefault(active, {}).setdefault("start", ts)
        elif kind == "assistant":
            msg = row.get("message") or {}
            counters = msg.get("usage")
            key = msg.get("id") or row.get("requestId")
            if not isinstance(counters, dict) or not key:
                continue
            turn = row.get("turnPromptId") or row.get("promptId") or active
            if parent_session:
                turn = "subagent:" + path.stem
            turn = turn or "unattributed:" + session
            info = turns.setdefault(turn, {})
            info["end"] = ts
            effort = row.get("perTurnEffort") or row.get("effort")
            if not isinstance(effort, str):
                effort = None
            counts = claude_usage(counters)
            record = ("Claude Code", str(key), session, turn, msg.get("model"), effort, ts,
                      "claude_message", *counts)
            # Streaming assistant blocks repeat the same message ID. Keep the latest
            # reported usage snapshot, with the largest output count on ties.
            old = usage.get(key)
            if old is None or (number(record[-2]) or 0) >= (number(old[-2]) or 0):
                usage[key] = record
        elif kind == "system" and row.get("subtype") == "turn_duration" and active:
            info = turns.setdefault(active, {})
            info.update(end=ts, status="completed", seconds=number(row.get("durationMs")))
    summaries = []
    for turn, info in turns.items():
        if "end" not in info:
            continue
        seconds = info.get("seconds")
        summaries.append(("Claude Code", session, turn, info.get("start"), info["end"],
                          info.get("status", "completion_unconfirmed"),
                          seconds / 1000 if seconds is not None else None))
    return list(usage.values()), summaries

def database(path, timeout=30):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=timeout)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS claude_reminder_previews (session_id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS codex_reminder_previews (session_id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS usage (
            assistant TEXT, record_id TEXT, session_id TEXT, turn_id TEXT,
            model TEXT, effort TEXT, timestamp TEXT, source TEXT,
            input_tokens INTEGER, cached_input_tokens INTEGER, cache_write_tokens INTEGER,
            output_tokens INTEGER, reasoning_tokens INTEGER,
            PRIMARY KEY (assistant, record_id));
        CREATE TABLE IF NOT EXISTS turns (
            assistant TEXT, session_id TEXT, turn_id TEXT, started TEXT, ended TEXT,
            status TEXT, seconds REAL, PRIMARY KEY (assistant, session_id, turn_id));
        CREATE TABLE IF NOT EXISTS labels (
            assistant TEXT, session_id TEXT, turn_id TEXT, task TEXT, phase TEXT,
            PRIMARY KEY (assistant, session_id, turn_id));
        CREATE TABLE IF NOT EXISTS codex_profiles (
            record_id TEXT PRIMARY KEY, samples TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS usage_files (
            file_id TEXT PRIMARY KEY, signature TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS usage_checks (
            scope TEXT PRIMARY KEY, last_success TEXT NOT NULL);
    """)
    return con

def store(con, usage, turns, profiles=(), checkpoint=None):
    # Count inserts under the same write lock as the upserts and checkpoint.
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")
    before = con.execute("SELECT count(*) FROM usage").fetchone()[0]
    con.executemany("""
        INSERT INTO usage VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(assistant,record_id) DO UPDATE SET
          model=excluded.model, effort=excluded.effort, timestamp=excluded.timestamp,
          source=excluded.source, input_tokens=excluded.input_tokens,
          cached_input_tokens=excluded.cached_input_tokens, cache_write_tokens=excluded.cache_write_tokens,
          output_tokens=excluded.output_tokens, reasoning_tokens=excluded.reasoning_tokens
        WHERE usage.session_id=excluded.session_id AND usage.turn_id=excluded.turn_id
          AND (usage.source!='codex_turn' OR excluded.source='codex_turn')
          AND (usage.output_tokens IS NULL OR excluded.output_tokens>=usage.output_tokens)
    """, usage)
    con.executemany("""
        INSERT INTO turns VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(assistant,session_id,turn_id) DO UPDATE SET
          started=COALESCE(excluded.started,turns.started), ended=excluded.ended,
          status=excluded.status, seconds=COALESCE(excluded.seconds,turns.seconds)
        WHERE turns.status!='completed' OR excluded.status='completed'
    """, turns)
    con.executemany("""
        INSERT INTO codex_profiles VALUES (?,?)
        ON CONFLICT(record_id) DO UPDATE SET samples=excluded.samples
    """, profiles)
    if checkpoint:
        con.execute("INSERT OR REPLACE INTO usage_files VALUES (?,?)", checkpoint)
    added = con.execute("SELECT count(*) FROM usage").fetchone()[0] - before
    con.commit()
    return added

def transcripts(assistant, on_error):
    # Discover children independently. A worker can finish after its parent stops writing.
    for name, root in (("Codex", CODEX), ("Claude Code", CLAUDE)):
        if assistant and name != assistant:
            continue
        try:
            root.stat()
        except FileNotFoundError:
            continue  # The other assistant may never have been installed.
        except OSError as exc:
            on_error(exc)
            continue
        for folder, dirs, files in os.walk(root, onerror=on_error):
            directory = Path(folder)
            parts = directory.relative_to(root).parts
            if name == "Claude Code" and parts:
                dirs[:] = ["subagents"] if len(parts) == 1 and "subagents" in dirs else []
                if len(parts) != 2:
                    continue
            for filename in sorted(files):
                if filename.endswith(".jsonl") and (name != "Codex" or filename.startswith("rollout-")):
                    yield name, directory / filename, parts[0] if name == "Claude Code" and parts else None

def signature(path):
    info = path.lstat()
    if stat.S_ISREG(info.st_mode):
        return f"{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"

def sync_file(con, name, path, parent=None, force=False):
    # Persist only an opaque key and file metadata, including for out-of-project rollouts.
    key = hashlib.sha256(os.fsencode(f"{PROJECT}:{name}:{path}")).hexdigest()
    stamp = signature(path)
    if not stamp or (not force and con.execute(
            "SELECT 1 FROM usage_files WHERE file_id=? AND signature=?", (key, stamp)).fetchone()):
        return 0, 0, 0
    errors, profiles = [], []
    if name == "Codex":
        usage, turns = codex_records(path, profiles, errors)
    else:
        usage, turns = claude_records(path, parent, errors)
    # Keep valid records, but retry a partial or changing file next time.
    complete = not errors and signature(path) == stamp
    added = store(con, usage, turns, profiles, (key, stamp) if complete else None)
    return 1, added, int(not complete)

def reconcile(con, assistant=None, *, force=False, deadline=None):
    failures = 0
    scanned = added = 0
    def failed(_):
        nonlocal failures
        failures += 1

    for name, path, parent in transcripts(assistant, failed):
        if deadline is not None and time.monotonic() >= deadline:
            failures += 1
            break
        try:
            read, new, incomplete = sync_file(con, name, path, parent, force)
            scanned += read
            added += new
            failures += incomplete
        except (OSError, ValueError, TypeError, AttributeError, OverflowError, sqlite3.Error):
            con.rollback()
            failures += 1

    scope = assistant or "both"
    if not failures:
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        con.execute("INSERT OR REPLACE INTO usage_checks VALUES (?,?)", (scope, stamp))
        con.commit()
    last = con.execute("SELECT last_success FROM usage_checks WHERE scope=?", (scope,)).fetchone()
    return dict(scanned=scanned, added=added, failed=failures, last_success=last[0] if last else "never")

def summary(check):
    return "Usage reconciliation " + " ".join(f"{key}={value}" for key, value in check.items())

def collect(con, assistant=None, transcript=None):
    if transcript is None:
        return reconcile(con, assistant, force=True)["scanned"]
    if assistant == "Claude Code" and transcript.parent.resolve() != CLAUDE.resolve():
        return 0
    scanned, _, _ = sync_file(con, assistant, transcript)
    if assistant == "Claude Code":
        for child in sorted((transcript.parent / transcript.stem / "subagents").glob("*.jsonl")):
            if child.resolve().is_relative_to(CLAUDE.resolve()):
                sync_file(con, assistant, child, transcript.stem)
    return scanned

def complete_sum(values):
    values = list(values)
    return sum(values) if values and None not in values else None

def difference(left, right):
    return left - right if None not in (left, right) else None

def profile(rows):
    samples = []
    for row in rows:
        if row["assistant"] == "Claude Code":
            samples.append([row[key] for key in METRICS[:3]])
        elif row["samples"]:
            detail = json.loads(row["samples"])
            if any(row[key] is not None and complete_sum(v[i] for v in detail) != row[key]
                   for i, key in enumerate(METRICS[:3])):
                return []
            samples.extend(detail)
        else:
            return []
    return samples

def summarize(name, turns, spike):
    records = [r for group in turns for r in group]
    def names(field):
        return ",".join(sorted({r[field] for r in records})) if all(r[field] for r in records) else None
    totals = {key: complete_sum(r[key] for r in records) for key in METRICS}
    total, cached, writes, output, reasoning = (totals[key] for key in METRICS)
    uncached = difference(total, cached)
    statuses = defaultdict(int)
    measurements = defaultdict(list)
    samples = []
    covered = 0
    for rows in turns:
        statuses[rows[0]["status"] or "unknown"] += 1
        detail = profile(rows)
        if detail:
            covered += 1
            samples.extend(detail)
        measurements["seconds"].append(rows[0]["seconds"])
        measurements["requests"].append(len(detail) or None)
        measurements["context_growth"].append(difference(detail[-1][0], detail[0][0]) if detail else None)
        measurements["uncached_input"].append(complete_sum(
            difference(r["input_tokens"], r["cached_input_tokens"]) for r in rows))
        measurements["output"].append(complete_sum(r["output_tokens"] for r in rows))
    seconds = complete_sum(measurements["seconds"])
    medians = {k: round(median(v), 3) if None not in v else None for k, v in measurements.items()}
    complete = covered == len(turns)
    contexts = [row[0] for row in samples] if complete else []
    cache_writes = [row[2] for row in samples] if complete else []
    if None in contexts:
        contexts = []
    if None in cache_writes:
        cache_writes = []
    return dict(assistant=name, records=len(records), turns=len(turns), models=names("model"),
                efforts=names("effort"), phases=names("phase"), turn_status=dict(statuses),
                seconds=round(seconds, 3) if seconds is not None else None,
                input=total, cached_read=cached, cache_write=writes, uncached_input=uncached,
                fresh_input=difference(uncached, writes), output=output, reasoning=reasoning,
                profiled_turns=covered, observed_requests=len(samples), requests=len(samples) if complete else None,
                first_input=contexts[0] if contexts else None, last_input=contexts[-1] if contexts else None,
                peak_input=max(contexts, default=None),
                mean_request_input=round(sum(contexts)/len(contexts), 1) if contexts else None,
                peak_cache_write=max(cache_writes, default=None), spike_threshold=spike,
                cache_write_spikes=sum(n >= spike for n in cache_writes) if cache_writes else None,
                median_per_turn=medians)

def aggregates(con, assistant=None, turn=None, task=None, phase=None, model=None,
               effort=None, completed=False, since=None, until=None, spike=50000, work=False):
    where, values = ["(u.model IS NULL OR u.model != '<synthetic>')"], []
    for column, value in (("u.assistant", assistant), ("u.turn_id", turn), ("l.task", task),
                          ("l.phase", phase), ("u.model", model), ("u.effort", effort)):
        if value:
            where.append(column + "=?")
            values.append(value)
    if completed:
        where.append("t.status='completed'")
    if work:
        where.append("u.model IS NOT 'codex-auto-review'")
    if since:
        where.append("julianday(t.started)>=julianday(?)")
        values.append(since)
    if until:
        where.append("julianday(t.ended)<julianday(?)")
        values.append(until)
    query = """SELECT u.*,t.status,t.seconds,l.phase,p.samples
               FROM usage u LEFT JOIN labels l USING(assistant,session_id,turn_id)
               LEFT JOIN turns t USING(assistant,session_id,turn_id)
               LEFT JOIN codex_profiles p ON u.assistant='Codex' AND u.record_id=p.record_id
               WHERE """ + " AND ".join(where) + " ORDER BY t.started, u.timestamp, u.rowid"
    cursor = con.cursor()
    cursor.row_factory = sqlite3.Row
    groups = defaultdict(lambda: defaultdict(list))
    for row in cursor.execute(query, values):
        groups[row["assistant"]][row["session_id"], row["turn_id"]].append(row)
    return [summarize(name, list(by_turn.values()), spike) for name, by_turn in sorted(groups.items())]

def report(con, *args, **filters):
    records = aggregates(con, *args, **filters)
    for record in records:
        print(json.dumps(record, ensure_ascii=False))
    if not records:
        print("No matching usage records.")
    return records

def compare(con, baseline, candidate, phase=None):
    old = aggregates(con, task=baseline, phase=phase)
    new = aggregates(con, task=candidate, phase=phase)
    if len(old) != 1 or len(new) != 1:
        raise ValueError("Each comparison task must have records from one assistant")
    before, after = old[0], new[0]
    keys = ("assistant", "models", "efforts")
    matched = all(before[k] == after[k] and before[k] and "," not in before[k] for k in keys)
    # A label can already exist for work that has no finalized counters yet.
    def finished(task, record):
        expected = con.execute("SELECT COUNT(*) FROM labels WHERE task=? AND (? IS NULL OR phase=?)",
                               (task, phase, phase)).fetchone()[0]
        return expected == record["turns"] and set(record["turn_status"]) == {"completed"}
    comparable = bool(matched and before["phases"] == after["phases"]
                      and finished(baseline, before) and finished(candidate, after))
    metrics = ("seconds", "requests", "input", "cached_read", "cache_write", "uncached_input",
               "fresh_input", "output", "reasoning", "cache_write_spikes")
    result = dict(baseline=baseline, candidate=candidate, same_assistant_model_effort=bool(matched),
                  completed_and_matched=comparable, before=before, after=after,
                  baseline_minus_candidate={key: difference(before[key], after[key])
                                            for key in metrics} if comparable else None)
    print(json.dumps(result, ensure_ascii=False))
    return result

def recent(con, limit):
    query = """SELECT t.assistant,t.session_id,t.turn_id,t.ended,t.status,l.task,l.phase
               FROM turns t LEFT JOIN labels l USING(assistant,session_id,turn_id)
               ORDER BY t.ended DESC LIMIT ?"""
    for record in con.execute(query, (limit,)):
        print(json.dumps(dict(zip(("assistant","session","turn","ended","status","task","phase"),record))))


def hook(assistant):
    result = {}
    try:
        event = json.load(sys.stdin)
        if not in_project(event.get("cwd")):
            return
        if event.get("hook_event_name") == "SessionStart":
            try:
                with closing(database(DB, timeout=0.5)) as con:
                    check = reconcile(con, deadline=time.monotonic() + 15)
                if check["failed"] or check["added"]:
                    result["systemMessage"] = summary(check)
            except (OSError, sqlite3.Error):
                result["systemMessage"] = "Usage reconciliation unavailable. Retry with report."
            return
        path = event.get("transcript_path")
        if not isinstance(path, str):
            return
        transcript = Path(path).expanduser().resolve()
        root = CODEX if assistant == "Codex" else CLAUDE
        if root.resolve() not in transcript.parents or not transcript.is_file():
            return
        with closing(database(DB)) as con, con:
            collect(con, assistant, transcript)
            if event.get("hook_event_name") in ("Stop", "UserPromptSubmit"):
                from reminders import notify
                result = notify(con, assistant, transcript, event)
    except (OSError, ValueError, TypeError, AttributeError, sqlite3.Error):
        # Hooks are observational. Collection can be retried with the backfill.
        return
    finally:
        if result or assistant == "Codex":
            print(json.dumps(result))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB)
    sub = parser.add_subparsers(dest="command", required=True)
    backfill = sub.add_parser("collect")
    backfill.add_argument("--assistant", choices=["Codex", "Claude Code"])
    show = sub.add_parser("report")
    show.add_argument("--assistant", choices=["Codex", "Claude Code"])
    show.add_argument("--turn")
    show.add_argument("--task")
    show.add_argument("--phase", choices=["plan", "implementation", "followup"])
    show.add_argument("--model")
    show.add_argument("--effort")
    show.add_argument("--completed", action="store_true")
    show.add_argument("--work", action="store_true", help="Exclude separate Codex auto-review turns")
    show.add_argument("--since", help="Turn starts at or after this ISO timestamp (UTC by default)")
    show.add_argument("--until", help="Turn ends before this ISO timestamp (UTC by default)")
    show.add_argument("--spike", type=int, default=50000, help="Minimum cache write per request to flag")
    mark = sub.add_parser("label")
    mark.add_argument("--assistant", choices=["Codex", "Claude Code"], required=True)
    mark.add_argument("--session", required=True)
    mark.add_argument("--turn", required=True)
    mark.add_argument("--task", required=True)
    mark.add_argument("--phase", choices=["plan", "implementation", "followup"], default="implementation")
    comparison = sub.add_parser("compare")
    comparison.add_argument("--baseline", required=True)
    comparison.add_argument("--candidate", required=True)
    comparison.add_argument("--phase", choices=["plan", "implementation", "followup"])
    listing = sub.add_parser("recent")
    listing.add_argument("--limit", type=int, default=10)
    replay = sub.add_parser("reminders", help="Simulate historical context reminders without sending them")
    replay.add_argument("--assistant", choices=["Codex", "Claude Code"])
    replay.add_argument("--details", action="store_true")
    preview = sub.add_parser("preview-reminder", help="Queue one native test warning for this chat")
    preview.add_argument("--assistant", choices=["Codex", "Claude Code"])
    hooks = sub.add_parser("hook")
    hooks.add_argument("--assistant", choices=["Codex", "Claude Code"], required=True)
    args = parser.parse_args()
    from project import tracking
    if args.command in ("collect", "hook", "reminders", "preview-reminder") and not tracking():
        if args.command == "hook":
            if args.assistant == "Codex":
                print("{}")
            return
        parser.error("Local tracking is disabled. Run the installer with --tracking to opt in.")
    if args.command == "hook":
        hook(args.assistant)
        return
    if args.command == "reminders":
        from reminders import replay
        replay(args.assistant, args.details)
        return
    with closing(database(args.db)) as con, con:
        # An alternate ledger is a snapshot. Never silently mix live data into it.
        if args.db == DB and args.command in ("report", "recent", "compare") and tracking():
            print(summary(reconcile(con)), file=sys.stderr)
        if args.command == "preview-reminder":
            assistant = args.assistant or ("Claude Code" if os.getenv("CLAUDE_CODE_SESSION_ID") else "Codex")
            if assistant == "Claude Code":
                session = os.getenv("CLAUDE_CODE_SESSION_ID")
                insert = "INSERT OR IGNORE INTO claude_reminder_previews VALUES (?)"
            else:
                session = os.getenv("CODEX_THREAD_ID")
                insert = "INSERT OR IGNORE INTO codex_reminder_previews VALUES (?)"
            if not session:
                parser.error(f"Run preview-reminder from the target {assistant} chat")
            con.execute(insert, (session,))
            print(f"Queued one test warning for the next Stop or UserPromptSubmit in this {assistant} chat.")
        elif args.command == "collect":
            check = reconcile(con, args.assistant, force=True)
            print(f"Scanned {check['scanned']} transcript files")
            print(summary(check), file=sys.stderr)
            if check["failed"]:
                raise SystemExit(1)
        elif args.command == "report":
            if args.spike < 1:
                parser.error("--spike must be positive")
            for stamp in (args.since, args.until):
                if stamp and con.execute("SELECT julianday(?)", (stamp,)).fetchone()[0] is None:
                    parser.error("Invalid timestamp")
            report(con, assistant=args.assistant, turn=args.turn, task=args.task, phase=args.phase,
                   model=args.model, effort=args.effort, completed=args.completed,
                   since=args.since, until=args.until, spike=args.spike, work=args.work)
        elif args.command == "compare":
            try:
                compare(con, args.baseline, args.candidate, args.phase)
            except ValueError as exc:
                parser.error(str(exc))
        elif args.command == "recent":
            recent(con, args.limit)
        elif args.command == "label":
            con.execute("INSERT OR REPLACE INTO labels VALUES (?,?,?,?,?)",
                        (args.assistant, args.session, args.turn, args.task, args.phase))
            con.commit()

if __name__ == "__main__":
    main()
