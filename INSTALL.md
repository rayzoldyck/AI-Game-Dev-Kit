# Setup and upgrades

First ask which language to use. Offer English, Українська, Русский and a free choice. Wait for the answer, then guide the owner in that language. Use --language en, --language uk, --language ru or a language name with setup.py. The guided prompts and native context warnings include English, Ukrainian and Russian. Other languages use English tool prompts with assistant translation. Shared reference files and diagnostic output remain in English. The selection lives in local Git metadata and can be changed by rerunning setup with --language and --apply.

Keep the extracted kit separate from the game. Open Terminal in the extracted kit directory or ask the assistant to run these commands. No package installation, GitHub account, network call, editor launch or global configuration change is part of setup.

## 1. Choose the project

Use a separate empty directory or the root of a reviewed Git project. Start with the generic workflow or give your engine a name, such as Godot, Unreal or a custom engine. New projects need an engine decision from the owner. Setup initializes an empty folder on main. It never installs an engine or creates assets. For existing games review ignore rules, close the editor and initialize Git first. Keep each project outside other Git repositories.

| Host | Preview a generic installation |
|---|---|
| Windows PowerShell | `python -B setup.py "../My Game"` |
| Linux or macOS | `python3 -B setup.py "../My Game"` |

Use the Python 3.10+ command available on your machine for all examples below. The optional hooks expect `python` on Windows and `python3` on other hosts. Review the hook commands when moving between operating systems.

## 2. Preview

```sh
python3 -B setup.py "../My Game" --guided
```

For an assistant or a repeatable command, use explicit options. Replace the sample path with your project. Omit --engine for the generic workflow. Use --engine godot or another name for a named project. Only --engine unity installs the optional Unity adapter.

```sh
python3 -B setup.py "../My Game" --engine generic --profile shareable
python3 -B setup.py "../My Game" --engine generic --profile shareable --apply
```

The first command previews. Run the second only after approving the changes. A name collision blocks installation. Review existing instructions, hooks and settings before integrating. Never overwrite them just to pass setup. The installer refuses links and active kit writer locks. A blocked Unity process check must be resolved before applying.

## 3. Select local preferences

| Choice | Result |
|---|---|
| --profile shareable | Default. Tracking and automatic push preference off |
| --profile personal | Enables local tracking by default on first selection. No automatic push permission |
| --tracking or --no-tracking | Enable local hooks or stop collection without deleting history |
| --notes "/path/to/folder" | Optional existing Obsidian project folder outside the game |
| --editor "/path/to/Unity" | Optional executable matching the approved Unity version |
| --auto-push or --no-auto-push | Records a preference for the assistant. Only a separately approved private remote and branch may be used |

Guided setup explicitly asks about tracking. Repeat your selected options with --apply. For example, to request a personal preview run `python3 -B setup.py "../My Game" --engine generic --profile personal --tracking`.

Local choices live under the Git metadata directory in gamekit-local.json. Run setup.py again with the desired local flags to reconfigure. Switching profiles resets machine-specific preferences. When tracking is enabled the hook files become managed project files. Disabling tracking leaves those files in place and prevents collection. Collaborators and fresh clones without local consent default to disabled. Keep the hook commands under review and approve trust only in clients you use. The kit never copies global settings, access tokens, identity or sandbox permissions.

## 4. Verify and start

From the game directory run `git status --short`, `python3 -B Tools/workflow.py check` and `python3 -B -m unittest discover -s Tools`. Follow Tools/README.md for the lock, optional usage checks, test evidence and exports. Check PROJECT.md, STATUS.md and MILESTONES.md with the owner. Commit the reviewed managed files including .gamekit/managed.json when authorized. Never add local usage records. Start a fresh Codex or Claude Code session in the game folder.

## Upgrade from a newer extracted kit

```sh
python3 -B update.py "../My Game" --diff
python3 -B update.py "../My Game" --apply
```

Review the diff first and commit existing work before updating. The manifest tracks managed instructions, tools and enabled integrations. Local edits or missing managed files stop the update before writing. Move intended project-specific rules into PROJECT.md with approval and reconcile managed files manually. Retired files remain for review. Updates preserve project records, gamekit.json, local preferences and usage history. Run setup.py after updating to opt into features. Recover through a reviewed new Git revert commit if necessary. No history is rewritten.
