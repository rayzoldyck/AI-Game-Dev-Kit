# Install AI Game Dev Kit from a terminal

Use these steps once per game. If you prefer Codex or Claude Code to run the commands, follow [Install with your assistant](README.md#install-with-your-assistant).

## 1. Check Python and Git

Open PowerShell on Windows or Terminal on macOS or Linux. Run `git --version` and check for **2.31 or newer**. Then run the Python command for your system.

| System | Command | Required version |
|---|---|---|
| Windows | `python --version` | Python 3.10 or newer |
| macOS or Linux | `python3 --version` | Python 3.10 or newer |

If either command is missing or too old, install [Python](https://www.python.org/downloads/) or [Git](https://git-scm.com/downloads), reopen the terminal and check again.

## 2. Put the ZIP in the game folder

Download the versioned ZIP under **Assets** on the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest). Leave it zipped and keep its filename. In the commands below, replace `X.Y.Z` with the version in that filename. Open a terminal in the folder that contains it. For a new game, this folder should contain only the ZIP and be outside other Git projects. For an existing game, use its own Git repository root and close the editor. Keep the ZIP untracked.

## 3. Preview

| System | Run in the game folder |
|---|---|
| Windows | `python -I -B AI-Game-Dev-Kit-X.Y.Z.zip --guided` |
| macOS or Linux | `python3 -I -B AI-Game-Dev-Kit-X.Y.Z.zip --guided` |

The preview extracts the kit into its own temporary folder inside the game. It leaves the game files untouched.

On a first install, the wizard asks these questions in order.

| Prompt | What to enter |
|---|---|
| Language | Enter `1` for English, `2` for Українська, `3` for Русский, or type another language name. Other languages use English tool prompts and your assistant can translate. |
| Profile | Press Enter for `shareable`, the default for a shared project. |
| Allow local chat logs? | Press Enter to leave tracking off. Choose yes if you want token usage and context reminders based on your local chat logs. |
| Engine | Enter your existing engine name, such as `godot` or `unreal`. Press Enter for `generic` if you haven't chosen one. Enter `unity` to include the Unity adapter. |

Check the printed game path, preferences and file list. The preview ends with a message asking you to repeat with `--apply`. If setup reports a conflict, review the named file before proceeding.

## 4. Apply the preview

Run the command for your system and **give the same answers** as in the preview.

| System | Run in the same game folder |
|---|---|
| Windows | `python -I -B AI-Game-Dev-Kit-X.Y.Z.zip --guided --apply` |
| macOS or Linux | `python3 -I -B AI-Game-Dev-Kit-X.Y.Z.zip --guided --apply` |

## 5. Check the result

The installer checks the workspace, runs the installed tool tests and checks the managed files against the release. When you see **Installation verified**, the ZIP and temporary installer folder have been removed. Run `git status --short` to review the installed files. Open a fresh chat in the game folder and ask your assistant to help fill in `PROJECT.md`.

If installation or verification stops, keep the ZIP and temporary folder. Read the error, resolve it and repeat the apply command. The installer preserves unexpected files in its temporary folder and reports conflicts for review.

## Try a token warning

After installing with tracking enabled, start a chat in your game folder and review the project hooks if prompted. If you chose the default setup with tracking off, download the release ZIP again and rerun guided setup, choose yes when asked about local chat logs, review the preview and repeat with `--apply`.

| In this chat | How to request the preview |
|---|---|
| Codex | Ask Codex to run `python3 -B Tools/usage.py preview-reminder --assistant Codex` in the game folder. |
| Claude Code | Enter `! python3 -B Tools/usage.py preview-reminder --assistant "Claude Code"`, then send a normal prompt. |

On Windows use `python` in place of `python3`. Look for **TEST** (or **ТЕСТ**) when the reply ends or you send the next prompt. It appears once in the chat that requested it. Regular warnings still follow your configured thresholds.

## If setup stops

- **Python cannot open the ZIP.** Check the filename and open the terminal in the game folder containing it.
- **Setup asks for an empty directory or a Git repo.** Check the printed path. For a new game choose an empty, separate folder. For existing files, use the root of a reviewed Git project.
- **An existing file conflicts.** Read the named instructions or settings with your assistant and agree on what to preserve before retrying.
- **A writer lock or editor check blocks setup.** Finish the active work and close the editor, then rerun the preview.

## Change preferences or upgrade later

Download the same version again and run the ZIP with `--help` to see options for language, tracking, notes and editor paths. Run the ZIP with the desired options, preview first, then apply. Local preferences are stored in Git metadata. Disabling tracking stops collection and preserves earlier records.

From version 1.7.0, ask your assistant to update the kit or follow [Update or leave the kit](Tools/README.md#update-or-leave-the-kit).

To upgrade from an older version, commit your current work and extract the newer release into a separate folder. Open the extracted folder containing `update.py`. From there run the following commands, replacing `python3` with `python` on Windows.

```sh
python3 -B update.py "../My Game" --diff
```

Review the diff. If you approve it, run:

```sh
python3 -B update.py "../My Game" --apply
```

Repeat the verification steps from the game folder. Updates preserve project records and local preferences. Files you changed stay as they are when the kit has no new version of them. If a changed or missing file blocks the upgrade, review it with your assistant and put project-specific instructions in `PROJECT.md` before retrying. If the update was cut off, follow [these steps](Tools/README.md#if-an-update-was-cut-off).

### Repair missing Codex events

With local tracking on, updates list missing Codex events even when the manifest has `"hooks": false`. That flag means setup skipped managing the hook templates. A local tracking preference alone does not change it during an update.

From the extracted kit, preview the update and repair together. On Windows use `python` in place of `python3`.

```sh
python3 -B update.py "../My Game" --repair-codex-hooks --diff
```

Review the commands before repeating with `--apply`. Repair adds missing events from the template and preserves existing commands. A customized Codex file stays under your control. Repair does not opt you into Claude hooks. Normal managed updates still apply.

Check SessionStart, UserPromptSubmit, Stop, SessionEnd and Interrupt in Codex Settings → Hooks. The installer checks for command entries only. Review trust prompts and confirm the Python launcher works on your machine.
