"""project context reminders from individual provider requests, without model calls."""
import json
import re
from collections import Counter
from dataclasses import dataclass, replace

import usage_collect as usage

# Review points for this project. A known window can trigger the last level earlier.
from project import local, settings
config = settings()
THRESHOLDS = tuple(config.get("context_tokens", [100000, 150000, 200000]))
WINDOW_PERCENT = config.get("window_percent", 85)
if (len(THRESHOLDS) != 3 or any(type(x) is not int for x in THRESHOLDS)
        or not 0 < THRESHOLDS[0] < THRESHOLDS[1] < THRESHOLDS[2]
        or type(WINDOW_PERCENT) is not int or not 0 < WINDOW_PERCENT <= 100):
    raise ValueError("Invalid context thresholds in gamekit.json")
LEVELS = ("quiet", "consider", "recommend", "strong")

@dataclass(frozen=True)
class Sample:
    session: str
    epoch: str = "initial"
    timestamp: str = ""
    tokens: int = None
    window: int = None
    model: str = None
    effort: str = None

    @property
    def level(self):
        if not self.tokens or self.model in ("codex-auto-review", "<synthetic>"):
            return 0
        if self.window and 100 * self.tokens >= WINDOW_PERCENT * self.window:
            return 3
        return sum(self.tokens >= limit for limit in THRESHOLDS)

def codex_samples(path):
    events = iter(usage.rows(path))
    first = next(events, {})
    meta = first.get("payload") or {}
    if first.get("type") != "session_meta" or not isinstance(meta, dict) or not usage.in_project(meta.get("cwd")):
        return
    session = meta.get("id") or meta.get("session_id")
    if not session:
        return
    current = Sample(session)
    for index, row in enumerate(events):
        data = row.get("payload") or {}
        if not isinstance(data, dict):
            continue
        kind = data.get("type", row.get("type"))
        ts = row.get("timestamp") or ""
        if row.get("type") == "compacted" or kind == "context_compacted":
            current = Sample(session, ts or str(index), model=current.model, effort=current.effort)
            yield current, None
        elif kind == "task_started":
            current = Sample(session, current.epoch)
        elif kind == "turn_context":
            current = replace(current, model=data.get("model"), effort=data.get("effort"))
        elif kind == "token_usage_record":
            tokens = usage.number((data.get("usage") or {}).get("input_tokens"))
            current = replace(current, timestamp=ts, tokens=tokens, model=data.get("model") or current.model)
        elif kind == "token_count":
            info = data.get("info") or {}
            last = info.get("last_token_usage")
            if isinstance(last, dict):
                current = replace(current, timestamp=ts, tokens=usage.number(last.get("input_tokens")),
                                  window=usage.number(info.get("model_context_window")))
        elif kind == "task_complete":
            yield current, True
        elif kind == "turn_aborted":
            current = Sample(session, current.epoch)
            yield current, None
    # Stop can run before task_complete is written.
    yield current, False

def claude_samples(path):
    session = path.stem
    current = Sample(session)
    for index, row in enumerate(usage.rows(path)):
        if row.get("sessionId", session) != session or row.get("isSidechain"):
            continue
        if row.get("cwd") and not usage.in_project(row["cwd"]):
            continue
        kind = row.get("type")
        ts = row.get("timestamp") or ""
        if kind == "system" and row.get("subtype") == "compact_boundary":
            current = Sample(session, row.get("uuid") or ts or str(index))
            yield current, None
        elif kind == "user" and usage.user_prompt(row):
            current = Sample(session, current.epoch)
        elif kind == "assistant":
            msg = row.get("message") or {}
            current = Sample(session, current.epoch, ts, usage.claude_usage(msg.get("usage") or {})[0],
                             model=msg.get("model"), effort=row.get("perTurnEffort") or row.get("effort"))
        elif kind == "system" and row.get("subtype") == "turn_duration":
            yield current, True
    yield current, False

def samples(assistant, path):
    return codex_samples(path) if assistant == "Codex" else claude_samples(path)

def label(value):
    # Only provider identifiers may appear in a warning or model-visible note.
    return value if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", value) else "unknown"

def description(sample):
    size = f"{sample.tokens:,} input tokens"
    if sample.window:
        size += f" ({100 * sample.tokens / sample.window:.1f}% of {sample.window:,})"
    return f"Last project request used {size} with {label(sample.model)}, effort {label(sample.effort)}."

def settings_advice(sample):
    model, effort = label(sample.model), label(sample.effort).lower()
    if "unknown" in (model, effort):
        return "Confirm model and effort when the next task is known."
    lower = {"high": "Medium", "medium": "Low"}.get(effort)
    if lower:
        return f"For simpler related work, consider keeping {model} and lowering effort to {lower} if supported."
    return f"Keep {model} at {effort} for similar work. Reassess before harder tasks."

def warning(assistant, sample):
    lang = local().get("language")
    if lang in ("uk", "ru"):
        uk = lang == "uk"
        size = str(sample.tokens) + (f" ({100*sample.tokens/sample.window:.1f}%)" if sample.window else "")
        action = (("новий чат Codex" if uk else "новый чат Codex") if assistant == "Codex" else "/clear в Claude Code")
        intro = "Вхідних токенів" if uk else "Входных токенов"
        timing = (("", "Для іншого завдання розгляньте", "Після завершення завдання рекомендую",
                   "За першої безпечної нагоди після завершення роботи наполегливо рекомендую") if uk else
                  ("", "Для другой задачи рассмотрите", "После завершения задачи рекомендую",
                   "При первой безопасной возможности после завершения работы настоятельно рекомендую"))
        advice = ("Для простіших завдань можна зменшити рівень міркування. Збережіть план і GO в одному чаті."
                  if uk else "Для более простых задач можно снизить уровень рассуждения. Оставьте план и GO в одном чате.")
        return f"{intro} {size}. {label(sample.model)} ({label(sample.effort)}). {timing[sample.level]} {action}. {advice}"
    action = "a new Codex chat" if assistant == "Codex" else "/clear in Claude Code"
    advice = ("", f"Consider {action} for unrelated work.",
              f"Use {action} after handover if the next task needs little current context.",
              f"Strongly recommend {action} at the next safe handover.")[sample.level]
    restart = (' After handover, paste "Read AGENTS.md, CLAUDE.md and STATUS.md. '
               'Confirm the next project task and recommend model and effort before planning."')
    return (f"{description(sample)} {advice} Keep the plan, GO and implementation together. "
            + settings_advice(sample) + (restart if sample.level >= 2 else ""))

def prepare_state(con):
    con.execute("""CREATE TABLE IF NOT EXISTS reminder_state (
        assistant TEXT, session_id TEXT, epoch TEXT, channel TEXT, level INTEGER, stamp TEXT, capacity INTEGER,
        PRIMARY KEY (assistant, session_id, epoch, channel))""")

def claim(con, assistant, sample, channel):
    changed = con.execute("""INSERT INTO reminder_state VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(assistant,session_id,epoch,channel) DO UPDATE SET
          level=excluded.level, stamp=excluded.stamp, capacity=excluded.capacity
        WHERE reminder_state.level < excluded.level""",
        (assistant, sample.session, sample.epoch, channel, sample.level, sample.timestamp, sample.window))
    return changed.rowcount == 1

def notify(con, assistant, path, event):
    kind = event.get("hook_event_name")
    if kind not in ("Stop", "UserPromptSubmit") or event.get("agent_id") or event.get("stop_hook_active"):
        return {}
    if assistant == "Claude Code" and path.parent != usage.CLAUDE.resolve():
        return {}
    last = previous = None
    for sample, finished in samples(assistant, path):
        if finished:
            previous = sample
        elif finished is None:  # Compaction or interruption invalidates earlier context.
            previous = None
        last = sample
    if not last or event.get("session_id", last.session) != last.session:
        return {}
    # A newly submitted prompt may already be present with no response of its own.
    if kind == "UserPromptSubmit" and not last.timestamp and previous and previous.epoch == last.epoch:
        last = previous
    prepare_state(con)
    window = usage.number((event.get("context_window") or {}).get("context_window_size"))
    if kind == "UserPromptSubmit" and not window and not last.window and last.timestamp:
        # Claude may only supply the capacity on Stop. Reuse it for that exact sample.
        saved = con.execute("""SELECT capacity FROM reminder_state WHERE assistant=?
            AND session_id=? AND epoch=? AND channel='warning' AND stamp=?""",
            (assistant, last.session, last.epoch, last.timestamp)).fetchone()
        window = saved[0] if saved else None
    if window:
        last = replace(last, window=window)
    result = {}
    if event.get("session_id") == last.session:
        delete = ("DELETE FROM codex_reminder_previews WHERE session_id=?" if assistant == "Codex"
                  else "DELETE FROM claude_reminder_previews WHERE session_id=?")
        claimed = con.execute(delete, (last.session,))
        if claimed.rowcount:
            result["systemMessage"] = {
                "uk": "ТЕСТ — нагадування про використання токенів. Це замовлене вами одноразове повідомлення.",
                "ru": "ТЕСТ — напоминание об использовании токенов. Это запрошенное вами разовое сообщение.",
            }.get(local().get("language"), "TEST — token usage reminder. This is the one-time preview you requested.")
    if not last.level:
        return result
    if claim(con, assistant, last, "warning"):
        result["systemMessage"] = (result.get("systemMessage", "") + "\n" + warning(assistant, last)).strip()
    if kind == "UserPromptSubmit" and claim(con, assistant, last, "advice"):
        note = (f"{description(last)} Context level {LEVELS[last.level]}. At the next task boundary apply "
                "CLAUDE.md and MODELS.md. Assess relatedness, difficulty and failed fixes. Recommend "
                "keeping settings, changing effort or switching model. Give a restart prompt if needed. "
                "Never split a plan from GO and implementation.")
        result["hookSpecificOutput"] = {"hookEventName": kind, "additionalContext": note}
    return result

def replay(assistant=None, details=False):
    """Simulate completed-turn warnings without consuming live reminders."""
    for name, paths in (("Codex", usage.CODEX.glob("**/rollout-*.jsonl")),
                        ("Claude Code", usage.CLAUDE.glob("*.jsonl"))):
        if assistant and assistant != name:
            continue
        counts = Counter()
        highest = Counter()
        for path in sorted(paths):
            for sample, finished in samples(name, path):
                if not finished or sample.model in ("codex-auto-review", "<synthetic>"):
                    continue
                if not sample.tokens:
                    counts["missing"] += 1
                    continue
                counts["measured"] += 1
                counts["known_window"] += bool(sample.window)
                key = sample.session, sample.epoch
                if sample.level <= highest[key]:
                    continue
                highest[key] = sample.level
                counts[LEVELS[sample.level]] += 1
                if details:
                    print(json.dumps(dict(assistant=name, session=sample.session, timestamp=sample.timestamp,
                                          level=LEVELS[sample.level], tokens=sample.tokens, window=sample.window,
                                          model=label(sample.model), effort=label(sample.effort))))
        print(json.dumps(dict(assistant=name, simulated=True, **{
            key: counts[key] for key in ("measured", "missing", "known_window", *LEVELS[1:])})))
