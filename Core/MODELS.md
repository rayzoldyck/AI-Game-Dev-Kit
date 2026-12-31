# Model and session choices

Check the models and effort controls the owner has available. Use the least expensive option that can handle the risk. Avoid assuming model availability. The owner controls changes.

| Task | Codex | Claude Code | Starting effort |
|---|---|---|---|
| Small edits and summaries | Lightweight | Haiku | Low |
| Normal development | General coding model | Sonnet | Medium |
| Difficult physics, repeated failures or major audits | Strong reasoning model | Opus | High |

Record preferred available names in PROJECT.md. End a plan with “Before GO, set model … and effort …” and one short reason. State the observed settings if they differ. Recheck official guidance when capabilities change. Use project evidence to review choices.

For related work in a long chat, prefer a suitable current model. Consider lower effort for simpler work, higher effort or a stronger model when necessary. A model switch may rebuild cached context. Avoid claiming savings without measurements. Reassess failed approaches and follow BUGFIX.md.

At a reminder, assess the actual next task in the normal reply. At the first level consider a fresh session for unrelated work. At the second, recommend restarting if little will carry over. At the highest, prefer restarting after safe handover. Preserve useful context for related fixes. Never split a plan from GO and implementation.

Before a new milestone, major audit, implementer change or complex unrelated task, save the decisions and exact owner feedback. Give a copyable prompt containing the task, required files, verified state, unresolved issues, next authorized action, recommended model and effort. Ask the owner to open a new Codex chat or use /clear in Claude Code. Never switch settings automatically.

At the end of a verified task, give one short recommendation about continuing this chat or starting fresh. Base it on the next task's dependencies and the context it needs. If the next task is unknown, explain when each choice makes sense.
