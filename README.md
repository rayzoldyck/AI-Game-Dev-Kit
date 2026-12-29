# AI Game Dev Kit

Give Codex, Claude Code or both a shared set of rules for planning, testing and handing over work on your game. You can use the kit on Windows, macOS or Linux with any engine, or choose an engine later.

## Install with your assistant

1. **Check what you need.** Install Git 2.31 or newer, Python 3.10 or newer, and the assistant you want to use.
2. **Download the kit.** Open the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest). Under **Assets**, download the file named `AI-Game-Dev-Kit-<version>.zip`. Extract it beside your game folder. Inside the extracted kit, find the folder containing `setup.py` and copy its path.
3. **Open your game folder** in Codex or Claude Code. For a new game, create an empty folder first. For an existing game, open the folder at the root of its Git repository.
4. **Paste this message**, replacing the text in brackets with the path you copied.

   > Help me install AI Game Dev Kit from "[path to extracted kit]" into this game folder. First ask which language I want: English, Українська, Русский, or another language. Continue in my language. Follow INSTALL.md. Use the shareable profile with tracking off. Keep my existing engine, or use generic if I haven't chosen one. Show me the target folder, files and any conflicts. Wait for my GO before applying. Then run the verification steps and tell me whether they passed.

5. **Review the preview.** Check the game folder and proposed files. If they look right, reply `GO`. After verification passes, start a fresh chat in the **game folder** and ask the assistant to help fill in `PROJECT.md`.

**Prefer the terminal?** Follow the [step-by-step installation guide](INSTALL.md). It also covers existing projects, optional tracking and upgrades.

## Share the kit

Send a friend the release link or the versioned ZIP. They can use their own assistant, project folder and language.

## After setup

Keep game-specific rules in `PROJECT.md`, milestone goals in `MILESTONES.md` and current progress in `STATUS.md`. See the [workflow tools](Tools/README.md) for everyday commands. The [Unity adapter](Engines/Unity/UNITY.md) and [Obsidian notes](Integrations/Obsidian/README.md) are optional.
