# Bug investigation

Preserve the owner's words and the exact failing version, device, settings and steps. Keep logs outside the project. Separate actual from expected behavior. Preserve the original case and minimize it to a repeatable check of the exact symptom. Use recorded inputs, seeds or repeated runs; report intermittent failure rates and missing evidence. Use source and version history to rank plausible causes with distinct predictions. Test one at a time with targeted logs, debugger or profiler. Record the cause and affected part before fixing it. Tag temporary probes and remove them after verification. Verify the original case and related behavior.

After three failed fixes stop. Preserve evidence, isolate your own unsuccessful changes and explain two alternatives with risks. Obtain approval before any destructive rollback. Avoid changing unrelated systems or weakening acceptance criteria. Record unresolved issues in STATUS.md.

## Projects using GitHub Issues

When the owner chooses GitHub for issue tracking, keep one issue per problem and link it from STATUS.md. Search open and closed issues before filing. Reopen the original issue if the symptom returns.

Set the native type where available. Use Bug for unexpected behavior, Feature for new functionality and Task for defined work such as a playtest or documentation. Apply every relevant area label: `game development`, `workflow`, `pipeline`, `AI`. Revisit the type and labels when the scope changes.

An open issue without `Active` is queued. Add `Active` while someone is implementing or verifying it. Remove the label when work pauses or the issue closes. Close a resolved bug with the fix, commit or version and the outcome of the original check. Where the owner requires playtest acceptance, keep it open until they confirm. Record which checklist marks the owner accepts as confirmation.

When the owner asks Codex or Claude Code to fix a bug tracked in a GitHub issue, that request authorizes closing that issue once the fix is verified. Repeat the original check, record the fix and the result in the issue, then close it without asking again. Keep it open if the check fails, a required playtest is pending or the owner asks to leave it open.

Give each playtest a checklist with the build, actions, criteria and links to the bugs. Record the owner's results there. For checks deferred until a device or another player is available, leave the bug open, link the checklist and continue other approved work. Milestone approval remains a separate owner decision.

For a coding handoff, record the baseline, approved scope, open decisions and acceptance checks in the issue. Link verification and commits back to it. When assistants have separate authorized accounts, use the writing assistant's identity and preserve its byline on edits.
