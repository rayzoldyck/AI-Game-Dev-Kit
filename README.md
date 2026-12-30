# AI Game Dev Kit

Give Codex, Claude Code or both a shared set of rules for planning, testing and handing over work on your game. You can use the kit on Windows, macOS or Linux with any engine, or choose an engine later.

## Install with your assistant

1. **Check what you need.** Install Git 2.31 or newer, Python 3.10 or newer, and the assistant you want to use.
2. **Put the release ZIP inside your game folder.** Download the versioned ZIP under **Assets** on the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest). Leave it zipped and keep its filename. For a new game, use an empty folder. For an existing game, follow [Install in an existing project](#install-in-an-existing-project).
3. **Open that folder in Codex or Claude Code** and paste this message.

   > Help me install the AI Game Dev Kit release ZIP in this folder. Ask which language I want (English, Українська, Русский, or another language) and continue in that language. Run the ZIP with Python to preview the installation. Use the shareable profile with tracking off. Keep my existing engine, or choose generic if I haven't picked one. Show me the changes and wait for GO before applying.

4. After you approve, the installer applies the changes, checks the workspace and runs the installed tool tests. On success it removes the downloaded ZIP and its temporary installer folder. Start a fresh chat in the game folder and ask the assistant to help fill in `PROJECT.md`.

**Prefer the terminal?** Follow the [step-by-step installation guide](INSTALL.md). It also covers existing projects, optional tracking and upgrades.

## Install in an existing project

You can install the kit without a GitHub account. The installer uses Git on your computer. Downloading the public release ZIP and installing it locally keeps your game out of GitHub.

### Set up local Git if your game doesn’t use it yet

Install [Git](https://git-scm.com/downloads) 2.31 or newer and [Python](https://www.python.org/downloads/) 3.10 or newer. Close the game editor, open the top-level game folder in Codex or Claude Code, and paste this message.

> Help me set up local Git for this game. Check that I opened the project root and whether it already belongs to a repository. If it has no repository, run `git init` here. Help me set up a `.gitignore` for my engine so Git skips generated files. Show me what would go into a first commit and ask me before making it. Keep everything local.

A first commit is an optional snapshot of your game before installation. Once Git is set up, continue below.

### Install the kit

1. Close the game editor and open the game's Git repository root (the folder containing `.git`) in Codex or Claude Code. You'll need Git 2.31 or newer and Python 3.10 or newer.
2. Download the versioned kit ZIP under **Assets** on the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest). Put it in that folder, leave it zipped and keep it out of Git.
3. Paste this into your assistant:

   > Help me install the AI Game Dev Kit in this existing game. Ask which language I prefer, keep my current engine, and use the shareable profile with tracking off. Run the installation preview. Show me which files the kit would add and flag any conflicts with my existing rules or settings. Wait for my GO before applying.

4. The preview leaves your game files untouched. If setup names a conflicting file, decide with your assistant what to preserve before continuing. Give GO when you're ready. Once you see **Installation verified**, start a fresh chat in the same folder and ask your assistant to help fill in `PROJECT.md` for your game.

## Share the kit

Send a friend the release link or the versioned ZIP. They can use their own assistant, project folder and language.

## After setup

Keep game-specific rules in `PROJECT.md`, milestone goals in `MILESTONES.md` and current progress in `STATUS.md`. See the [workflow tools](Tools/README.md) for everyday commands. The [Unity adapter](Engines/Unity/UNITY.md) and [Obsidian notes](Integrations/Obsidian/README.md) are optional.

For visible game changes, your assistant shows a screenshot or short clip. For a fix, it compares the original problem with the result when possible. If a second opinion would help, it explains what a reviewer could check and waits for you to ask before starting one.

When a task is finished and the next one can be done from the project files alone, your assistant hands over the work and prompts you to open a new Codex chat or use `/clear` in Claude Code. If you haven’t chosen the next task, it asks first. Token warnings serve as a backup.

## Update, leave or remove the kit

Say **"update the kit"** to your assistant. It shows what is new, asks about every kit file you changed, and installs after your GO. You can undo an update, stop updates and keep all rules and tools, or remove the kit. See [Update or leave the kit](Tools/README.md#update-or-leave-the-kit). Versions before 1.7.0 need [one manual update](INSTALL.md#change-preferences-or-upgrade-later) first.

## License

The kit is available under the [MIT License](LICENSE). You may use, change and share it, including in commercial games. Keep the license notice with copies of the kit.
