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

The checker scans handwritten source in Assets, src, Source and Scripts. C# uses the Roslyn compiler and .NET runtime bundled with the project's Unity version, in the editor configuration. Both the older layout and the DotNetSdk layout of Unity 6.7 work without setup. Set UNITY_SCRIPTING to Resources/Scripting only for a nonstandard installation. If the message says the compiler is incomplete, repair that editor in Unity Hub. JavaScript and TypeScript use the project's installed Rolldown parser for relative imports and re-exports. Inspect runtime wiring, aliases, reflection, conditional builds, external dependencies and unsupported languages manually. Install no new packages without approval.

New cycles block (exit 1). An incomplete check returns 2. Keep approved pre-existing exceptions as exact lines such as `- Known cycle: A <-> B` in ARCHITECTURE.md. The staged check reads exceptions from HEAD. Retire each pair when fixed. Review files over 300 lines, methods over 50 and multiple main types. Warnings never require a split by themselves. Save `--json` output beside the audit under a new name. Use `--compare PREVIOUS.json` to review added and resolved findings. A changed line count can appear as a removal and addition.

## Update or leave the kit

Ask your assistant to “update my devkit” or “update the kit”. It summarizes each new version in your chosen language before asking for GO. If you run the commands yourself, the terminal preview may include several languages. The tool contacts GitHub only when you run `check` or `preview`, and sends nothing about your project. Release your writer lock first.

| Command after `python3 -B Tools/update_kit.py` | Result |
|---|---|
| `check` | Shows your version and the newest one |
| `preview` | Downloads and checks the new version, then shows what is new and which files change. `--zip PATH` uses a release ZIP you already have |
| `choose --file CLAUDE.md --keep mine` | Records your choice for a file you changed: `mine`, `new` or `combined` |
| `apply` | Installs after GO. Stops if a choice is missing, and asks for it in a terminal. If anything fails, puts the old version back, or stops and shows how to finish when that is unsafe |
| `undo` | Restores the files from before the last update |
| `recover` | Puts the old files back after an update was cut off, for example by a power cut. Clients from 1.9.0 and earlier do not have it, see [interrupted updates](#if-an-update-was-cut-off) |
| `leave` | Stops updates. All rules, tools and notes stay |
| `rejoin` | Turns updates on again |
| `remove` | Lists the kit files it would delete. Deletes them only with the printed code. Your game, notes and changed files stay |

`preview` prints the path of a combined draft for each changed file. If both sides changed the same lines, resolve the marked lines in that draft. `choose` shows the combined result before you apply it. A file you keep or combine stays yours, and you are asked again only when the kit has a new version of it. Old files are saved in `.gamekit-data/<project folder>/updates/backups`. The checksum finds damaged downloads. It cannot prove who published them.

## Update safety checks

Before applying, check project and engine compatibility, disk space, permissions, active editors and competing writers. Compare the preview with the current files. Verify a restorable backup of affected files, permissions and kit metadata before replacing anything. Protect local rules, language, tracking choices, hooks and assistant settings. Change only approved kit files and required update records. Leave game code, assets, saves, Git history and unrelated work untouched.

Verify the installed version, kit checks, project integrity and applicable Claude Code and Codex instructions, hooks and configuration. Never overwrite intervening edits. If recovery is unsafe, preserve the backup and report the affected paths and recovery options. Verify restoration against the original state.

The updater does most of this itself, also when an older client starts it.

1. It checks the engine, disk space, permissions, writer lock, an open Unity editor and the tests in Tools. If tests already fail, it changes nothing and names them. Fix them, or let the owner accept them with the exact command it prints. With a 1.10.0 or newer client, `apply --accept-failures` does the same. New failures still stop the update.
2. It tries the new version in a separate copy and saves the old files with their permissions. Each updated file keeps its group and permissions. If your account or the disk cannot keep a file's group or a special permission, such as the sticky bit, the update stops before replacing that file and puts the old version back.
3. It writes, runs the tests again and checks the Claude Code and Codex hook files. After a failure it puts the old version back and checks it. If a file changed in the meantime or the disk refuses, it stops instead, keeps the backup and prints the command to continue.

### If an update was cut off

After a power cut, `python3 -B Tools/workflow.py check` or the next update command names the backup folder. If neither does, take the newest folder in `.gamekit-data/<project folder>/updates/backups`. `.gamekit-data` is next to the project folder. There are two ways to put the old files back:

| | From the project | From the backup folder |
|---|---|---|
| Command | `python3 -B Tools/update_kit.py recover` | `python3 -B "<backup folder>/recover.py"` |
| Use it when | The project has the 1.10.0 or newer client | The client is older, does not know `recover`, or the project's tools are damaged |
| Leave a file you changed as it is | add `--file NAME --keep mine` | add `--keep NAME` |
| Save a copy of it and put the old file back | add `--file NAME --keep new` | add `--replace NAME` |

If you changed a file or only its permissions or group in the meantime, recovery stops before touching anything and names it. Choose one of the last two rows for each file and put all choices into one command. Naming a file without a choice is refused, even if you did not change it. Without changes of your own, `recover` needs no names. Each choice applies only to its own file:

```sh
python3 -B Tools/update_kit.py recover --file AUDIT.md --keep mine --file Tools/run.py --keep new
python3 -B "<backup folder>/recover.py" --keep AUDIT.md --replace Tools/run.py
```

If a choice is missing, contradictory or not clearly tied to one file, recovery changes none of your files and says why. The copy, with its permissions and group, is saved in the `edited` folder inside the backup folder. If recovery finds a file named like one of its own temporary files and cannot prove that it made it, it leaves the file and names it. Recovery can be repeated. If it still cannot finish, keep the backup folder. The old files are in its `files` folder.

Updates start from version 1.0.0. Versions before 1.7.0 need a manual update, which has the same protection. Commit your work, extract the newer release into a separate folder and open that folder. Preview there, then apply after reviewing the changes. Use the path to your own game, and `python` instead of `python3` on Windows:

```sh
python3 -B update.py "../My Game" --diff
python3 -B update.py "../My Game" --apply
```

`INSTALL.md` in the extracted release explains each step under “Change preferences or upgrade later”. The installer does not copy that file into your project.

The updater cannot see whether an editor other than Unity is open, so close it first. It does not start Claude Code or Codex. Open each one once after an update to confirm that its instructions and hooks load.

### Release requirements

Before distributing an update, demonstrate safe automatic rollback on failure, recovery after interruption and verified restoration without losing subsequent edits. Test every supported upgrade path, including the first upgrade through older clients, customized projects and both assistants. Run the full suites and test on isolated copies of real maintainer projects before release. Block publication if any required protection remains unverified.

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

### Task continuity

Only with local tracking consent, Codex and Claude Code identify the first meaningful task in a chat. Check the current goal, handover and existing labels first. Reuse the same short, non-sensitive label for related work, including corrections and reviews. Start a new label for a different goal. Leave simple questions and settings changes without a development task label. If the connection is uncertain, leave the turn unlabeled until clarified.

Use `python3 -B Tools/usage.py recent` to confirm recorded turns. Apply labels only to verified assistant, session and turn IDs. Never overwrite an existing owner label. Use the actual phase (`plan`, `implementation` or `followup`). Include the label and phase in the continuation prompt when restarting mid-task. After a restart, verify the goal and use the new session's own IDs. Labels do not grant approval.

Use `usage.py label --assistant Codex --session ID --turn ID --task "Camera" --phase implementation` with real IDs. Substitute `--assistant "Claude Code"` for Claude Code. Then `usage.py compare --baseline "Earlier task" --candidate "Camera" --phase implementation`. Compare equivalent completed outcomes with the same assistant, effort and model. Never infer time or money saved from cached token totals alone.

### Reminder levels

Stop and prompt hooks use the latest request input, including cache, as a context estimate. Default levels are 100k, 150k and 200k or 85% of known capacity. Configure gamekit.json with three increasing positive integers and an integer percentage. A new session or recorded compaction resets level suppression. The hook makes one suggestion per new level and asks the assistant to assess settings on the next prompt. Only the owner restarts or switches. Replay with `usage.py reminders --details` simulates completed turns. Historical files may lack window sizes.

### Usage and retrospectives

Record elapsed time, retries and verified outcome with task labels; mark estimates. After repeated failures, costly work or a retrospective request, use relevant bug, audit or handover evidence to identify one demonstrated workflow gap. Prefer deterministic checks for recurring mechanical errors. Propose improvements to navigation, checks, feedback-loop speed or instructions for GO.

For workflow changes, compare instruction bytes and words as context-size proxies. Measure actual usage with comparable completed tasks, similar starting context, all related turns, retries and follow-ups. Keep test scope and acceptance criteria equivalent. Missing measurements remain unknown.

These practices are adapted from [Matt Pocock's MIT-licensed engineering skills](https://github.com/mattpocock/skills).

## Review before staging

Run `python3 -B Tools/workflow.py review --session task-001` while holding the writer lock. Add `--result PATH` to verify a test manifest. The command checks ownership, the Unity workspace when applicable, staged and unstaged whitespace, and handover evidence. It lists configured jobs for manual selection. Review untracked files and the full diff separately. No tests or Git writes are requested by the command.

The kit's tools always print UTF-8. If Windows PowerShell shows wrong characters when it captures or redirects their output, first run `[Console]::OutputEncoding = [Text.UTF8Encoding]::new()` in the same window. Read saved logs with `Get-Content -Encoding UTF8`.


## If your project uses GitHub Issues

Follow [issue and playtest tracking](../BUGFIX.md#projects-using-github-issues), [handover checks](../HANDOVER.md) and [session recommendations](../MODELS.md#session-handover).
