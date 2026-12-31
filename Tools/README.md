# Working in an installed project

Use Python 3.10+ from the project root. Substitute python for python3 on Windows. Start with `python3 -B Tools/workflow.py check`. Read status, HEAD, diff and active work. If checks are unavailable, resolve that first. Use one session ID per writer.

```sh
python3 -B Tools/workflow.py acquire --session task-001 --task "Review and update PROJECT.md"
python3 -B Tools/context.py milestone
python3 -B Tools/context.py extract CLAUDE.md --heading "Work safely"
python3 -B Tools/context.py extract Tools/run.py --find "def main" --around 2
python3 -B Tools/run.py --parallel 2 --job 'git status -sb' --job 'git diff --check'
python3 -B -m unittest discover -s Tools -p 'test_*.py'
python3 -B Tools/workflow.py release --session task-001
```

The runner splits quoted arguments without shell expansion. It runs every command, reports each exit code and keeps full logs. Parallelize independent reads only. Run prerequisites separately. Wait for all jobs before releasing your lock. Review failures and warnings in the logs. Never log secrets.

The sibling folder `.gamekit-data/<project folder>/` holds jobs, usage and test results. Never share it. Use distinct project folders. If moving or renaming a project, review and migrate this data separately. `workflow.py cleanup` lists sizes and never removes anything. With a configured notes folder and an active lock use `workflow.py notes --session task-001` to export STATUS.md.

## Architecture checks

From the Git root, run `python3 -B Tools/architecture.py` and repeat with `--staged` before committing. Use `python` on Windows. With the owner's approval, `--install-hook` adds an automatic pre-commit check for this checkout. Preserve custom hooks. Workflow review runs the check when this hook is installed. On other engines or layouts use a suitable native checker and report coverage gaps.

The checker scans handwritten source in Assets, src, Source and Scripts. C# uses Unity's bundled Roslyn in the editor configuration (set UNITY_SCRIPTING to Resources/Scripting for a nonstandard installation). JavaScript and TypeScript use the project's installed Rolldown parser for relative imports and re-exports. Inspect runtime wiring, aliases, reflection, conditional builds, external dependencies and unsupported languages manually. Install no new packages without approval.

New cycles block (exit 1). An incomplete check returns 2. Keep approved pre-existing exceptions as exact lines such as `- Known cycle: A <-> B` in ARCHITECTURE.md. The staged check reads exceptions from HEAD. Retire each pair when fixed. Review files over 300 lines, methods over 50 and multiple main types. Warnings never require a split by themselves. Save `--json` output beside the audit under a new name. Use `--compare PREVIOUS.json` to review added and resolved findings. A changed line count can appear as a removal and addition.

## Update or leave the kit

Say "update the kit" to your assistant, or run the commands yourself. The tool contacts GitHub only when you run `check` or `preview`, and sends nothing about your project. Release your writer lock first.

| Command after `python3 -B Tools/update_kit.py` | Result |
|---|---|
| `check` | Shows your version and the newest one |
| `preview` | Downloads and checks the new version, then shows what is new and which files change. `--zip PATH` uses a release ZIP you already have |
| `choose --file CLAUDE.md --keep mine` | Records your choice for a file you changed: `mine`, `new` or `combined` |
| `apply` | Installs after GO. Stops if a choice is missing, and asks for it in a terminal |
| `undo` | Restores the files from before the last update |
| `leave` | Stops updates. All rules, tools and notes stay |
| `rejoin` | Turns updates on again |
| `remove` | Lists the kit files it would delete. Deletes them only with the printed code. Your game, notes and changed files stay |

`preview` prints the path of a combined draft for each changed file. If both sides changed the same lines, resolve the marked lines in that draft. `choose` shows the combined result before you apply it. A file you keep or combine stays yours, and you are asked again only when the kit has a new version of it. Old files are saved in `.gamekit-data/<project folder>/updates/backups`. The checksum finds damaged downloads. It cannot prove who published them.

## Test and build with any engine

Put commands in the commands object in gamekit.json. Each entry is an argument array. No shell expansion occurs. Use forward slashes in portable paths. The special first argument {python} selects the interpreter running the tool. For example, configure a test job for your own tests and an optional engine check.

```json
{
  "test": ["{python}", "-m", "unittest", "discover", "-s", "tests"],
  "check": ["godot", "--headless", "--path", ".", "--quit"]
}
```

Replace these examples with commands that match your project. Review the command and any scripts it invokes before running it. Acquire the lock and run `python3 -B Tools/workflow.py run --session task-001 --job test`. The tool records output and propagates failure. Inspect engine-specific results before claiming success. Use your own build tools and CI for targets that need them.

## Optional Unity adapter

Run under your own writer lock, in a committed project with Unity closed. Read UNITY.md. The default editor path follows the installed Unity Hub version. A fresh import can take several minutes and several GB. Review custom build code and local dependencies first.

```sh
python3 -B Tools/unity.py test --session task-001 --platform EditMode
python3 -B Tools/unity.py test --session task-001 --platform PlayMode
python3 -B Tools/unity.py build --session task-001 --development
python3 -B Tools/unity.py build --session task-001
python3 -B Tools/workflow.py handover --result /path/to/result.json
```

Test filters are optional via --filter. Inspect result.json, tests.xml and unity.log for scope. A matching fingerprint covers Assets, Packages, ProjectSettings, Tools and gamekit.json. A single filtered run cannot establish complete coverage. A build records output separately from tests.

## Usage and reminders

With tracking enabled, ask the assistant to run `python3 -B Tools/usage.py preview-reminder` from its chat (Windows: `python`). The next Stop or prompt submission in that chat displays the one-time test message.

Tracking requires local consent. The installer adds project hooks for both clients when enabled. Review hook trust in each client. Hook events run local Python and make no model calls. Use CODEX_HOME or CLAUDE_CONFIG_DIR if the clients use nonstandard locations. Transcript formats and folder encoding can change. Review client hook output and test with your own short chat after installation. No records means unknown usage.

With tracking enabled, starting either client or running `report`, `recent` or `compare` checks both local histories, including sub-agents. After the first scan, a hashed file identifier and file metadata let the tool skip unchanged files. An alternate `--db` stays separate. Use `collect` to force a full scan.

The check summary on stderr shows files read (`scanned`), new Codex turns and Claude Code messages (`added`), problems (`failed`) and the last successful check in UTC (`last_success`). Startup shows a notice if records were added or the check was incomplete. After 15 seconds the startup check stops between files. The next check retries unfinished work. If problems persist, check file access and run `collect`.

```sh
python3 -B Tools/usage.py collect
python3 -B Tools/usage.py recent --limit 5
python3 -B Tools/usage.py report --work --completed
python3 -B Tools/usage.py reminders
```

Backfill reads local transcript files to identify project records. The SQLite ledger contains identifiers, times, settings, numeric counters, reminder state and optional task labels. Never put sensitive data in labels. No prompts or responses are copied. Keep the original logs private. Late records can arrive at the next hook. Reported counters may omit interrupted calls. Auto-review is separate. Reports include cached input, writes, uncached input, output, medians and request coverage. Reasoning is included in output. Use --since and --until for complete turns inside an ISO time range.

Use `usage.py label --assistant Codex --session ID --turn ID --task "Camera" --phase implementation` with real IDs. Then `usage.py compare --baseline "Earlier task" --candidate "Camera" --phase implementation`. Compare equivalent completed outcomes with the same assistant, effort and model. Never infer time or money saved from cached token totals alone.

Stop and prompt hooks use the latest request input, including cache, as a context estimate. Default levels are 100k, 150k and 200k or 85% of known capacity. Configure gamekit.json with three increasing positive integers and an integer percentage. A new session or recorded compaction resets level suppression. The hook makes one suggestion per new level and asks the assistant to assess settings on the next prompt. Only the owner restarts or switches. Replay with `usage.py reminders --details` simulates completed turns. Historical files may lack window sizes.

### Usage and retrospectives

Record elapsed time, retries and verified outcome with task labels; mark estimates. After repeated failures, costly work or a retrospective request, use relevant bug, audit or handover evidence to identify one demonstrated workflow gap. Prefer deterministic checks for recurring mechanical errors. Propose improvements to navigation, checks, feedback-loop speed or instructions for GO.

For workflow changes, compare instruction bytes and words as context-size proxies. Measure actual usage with comparable completed tasks, similar starting context, all related turns, retries and follow-ups. Keep test scope and acceptance criteria equivalent. Missing measurements remain unknown.

These practices are adapted from [Matt Pocock's MIT-licensed engineering skills](https://github.com/mattpocock/skills).

## Review before staging

Run `python3 -B Tools/workflow.py review --session task-001` while holding the writer lock. Add `--result PATH` to verify a test manifest. The command checks ownership, the Unity workspace when applicable, staged and unstaged whitespace, and handover evidence. It lists configured jobs for manual selection. Review untracked files and the full diff separately. No tests or Git writes are requested by the command.

## If your project uses GitHub Issues

Use the native Bug, Feature or Task type where available. Apply the relevant area labels (`game development`, `workflow`, `pipeline`, `AI`). An open issue enters Active when work or verification starts. Remove the Active label when the issue pauses or closes. Record the fix, revision and check before closing a bug. Keep owner acceptance in a linked checklist for that build. If a check needs a second player or a device, keep the bug open and continue other approved work. A checklist result and a milestone decision are recorded separately.

At handoff, compare the live workspace with the recorded approval. Put the baseline, scope, acceptance checks, commits and verification in the issue. At the end of the task, recommend whether to continue the chat or start fresh.
