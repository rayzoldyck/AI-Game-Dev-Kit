# Install AI Game Dev Kit from a terminal

Use these steps once per game. If you prefer Codex or Claude Code to run the commands, follow [Install with your assistant](README.md#install-with-your-assistant).

## 1. Check Python and Git

Open PowerShell on Windows or Terminal on macOS or Linux. Run `git --version` and check for **2.31 or newer**. Then run the Python command for your system.

| System | Command | Required version |
|---|---|---|
| Windows | `python --version` | Python 3.10 or newer |
| macOS or Linux | `python3 --version` | Python 3.10 or newer |

If either command is missing or too old, install [Python](https://www.python.org/downloads/) or [Git](https://git-scm.com/downloads), reopen the terminal and check again.

## 2. Open the extracted kit

Download the versioned ZIP under **Assets** on the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest) and extract it. Open a terminal in the folder containing `setup.py`. Keep the kit and game folders separate. The commands below assume this layout:

```text
Projects/
  AI-Game-Dev-Kit-1.3.0/    ← run setup.py here
  My Game/                  ← your game files go here
```

For a new game, `My Game` can be empty or the installer can create it. Choose a location outside any other Git repository. For an existing game, save your work, close the editor and use the root of the game's own Git repository. If it doesn't have one yet, review its ignore rules and initialize Git there first. Replace `"../My Game"` in the commands with the path to your game, keeping the quotes.

## 3. Preview the installation

| System | Run from the extracted kit |
|---|---|
| Windows | `python -B setup.py "../My Game" --guided` |
| macOS or Linux | `python3 -B setup.py "../My Game" --guided` |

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

| System | Run from the extracted kit |
|---|---|
| Windows | `python -B setup.py "../My Game" --guided --apply` |
| macOS or Linux | `python3 -B setup.py "../My Game" --guided --apply` |

On a fresh install, the final message reports how many files were applied. Setup creates a local Git repository for a new game. You decide when to commit or push.

## 5. Verify and start your first session

In the same terminal, run `cd "../My Game"` (use your actual game path), then `git status --short` to review the added files. Run both checks from this **game folder**.

| System | Check the workspace | Test the installed tools |
|---|---|---|
| Windows | `python -B Tools/workflow.py check` | `python -B -m unittest discover -s Tools` |
| macOS or Linux | `python3 -B Tools/workflow.py check` | `python3 -B -m unittest discover -s Tools` |

When the workspace check succeeds and the tests end in `OK`, open a fresh Codex or Claude Code chat in the game folder. Ask it to read the project instructions and help you fill in `PROJECT.md`. Review the new files, including `.gamekit/managed.json`, before committing them.

## Try a token warning

After installing with tracking enabled, start a chat in your game folder and review the project hooks if prompted. If you chose the default setup with tracking off, rerun guided setup, choose yes when asked about local chat logs, review the preview and repeat with `--apply`.

| In this chat | How to request the preview |
|---|---|
| Codex | Ask Codex to run `python3 -B Tools/usage.py preview-reminder --assistant Codex` in the game folder. |
| Claude Code | Enter `! python3 -B Tools/usage.py preview-reminder --assistant "Claude Code"`, then send a normal prompt. |

On Windows use `python` in place of `python3`. Look for **TEST** (or **ТЕСТ**) when the reply ends or you send the next prompt. It appears once in the chat that requested it. Regular warnings still follow your configured thresholds.

## If setup stops

- **Python can't open setup.py.** Open the extracted folder containing the file. Some ZIP tools create an extra folder level.
- **Setup asks for an empty directory or a Git repo.** Check the printed path. For a new game choose an empty, separate folder. For existing files, use the root of a reviewed Git project.
- **An existing file conflicts.** Read the named instructions or settings with your assistant and agree on what to preserve before retrying.
- **A writer lock or editor check blocks setup.** Finish the active work and close the editor, then rerun the preview.

## Change preferences or upgrade later

From the extracted kit, run `setup.py --help` with the same Python command as above to see options for language, tracking, notes and editor paths. Repeat setup with the desired options, preview first, then apply. Local preferences are stored in Git metadata. Disabling tracking stops collection and preserves earlier records.

To upgrade, commit your current work and extract the newer release into a separate folder. From that folder run the following commands, replacing `python3` with `python` on Windows.

```sh
python3 -B update.py "../My Game" --diff
```

Review the diff. If you approve it, run:

```sh
python3 -B update.py "../My Game" --apply
```

Repeat the verification steps from the game folder. Updates preserve project records and local preferences. If an edited or missing managed file blocks an upgrade, review it with your assistant and put project-specific instructions in `PROJECT.md` before retrying.
