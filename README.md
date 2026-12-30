# AI Game Dev Kit

<a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.md"><kbd>English</kbd></a> <a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.ru.md"><kbd>Русский</kbd></a> <a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.uk.md"><kbd>Українська</kbd></a>

The kit helps Codex and Claude Code plan changes to your game, test them, and remember where you stopped. It works on Windows, macOS and Linux. You can use it without a GitHub account.

## Install with your assistant

### Install in an existing project

1. **Open your game the way you normally do.** Save your work and close the game editor. In Codex or Claude Code, open the same folder you use when you ask the AI to change your game. If that project is already open in your assistant, stay there. For a brand-new game, open an empty folder instead.
2. **Copy this message and send it to your assistant.**

   > Help me install the AI Game Dev Kit. Ask which language I prefer. Find my game folder and check whether Git is already set up for it. Use the existing setup if there is one. If this game needs Git, help me set it up locally. I want to keep my game on my computer during installation.
   >
   > Check that I have Git 2.31 or newer and Python 3.10 or newer. If I need to install something myself, tell me exactly what to click. Download the versioned kit ZIP from the Assets section of https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest into the correct folder and leave it zipped. Keep my current engine, or choose generic if I haven’t picked one. Use the shareable profile with tracking off.
   >
   > Preview the installation. Explain in plain language what will change and flag any files that conflict with my existing setup. Wait for me to say GO before applying the kit. Then run the checks and tell me whether installation was verified.

3. **Read the preview.** If the changes look right, reply **GO**. When your assistant confirms **Installation verified**, start a fresh chat in the same game folder and say **“Help me fill in PROJECT.md for my game.”**

If your assistant asks you to download the ZIP, open the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest), look under **Assets**, and click the ZIP with the kit name and version number. Leave it zipped and tell your assistant where you saved it.

If you prefer to run the commands yourself, use the [terminal installation guide](INSTALL.md).

## Share the kit

Send your friend this README. They can open their own game folder and copy the message above.

## After setup

Keep game-specific rules in `PROJECT.md`, milestone goals in `MILESTONES.md` and current progress in `STATUS.md`. See the [workflow tools](Tools/README.md) for everyday commands. The [Unity adapter](Engines/Unity/UNITY.md) and [Obsidian notes](Integrations/Obsidian/README.md) are optional.

For visible game changes, your assistant shows a screenshot or short clip. For a fix, it compares the original problem with the result when possible. If a second opinion would help, it explains what a reviewer could check and waits for you to ask before starting one.

When a task is finished and the next one can be done from the project files alone, your assistant hands over the work and prompts you to open a new Codex chat or use `/clear` in Claude Code. If you haven’t chosen the next task, it asks first. Token warnings serve as a backup.

## Update, leave or remove the kit

Say **"update the kit"** to your assistant. It shows what is new, asks about every kit file you changed, and installs after your GO. You can undo an update, stop updates and keep all rules and tools, or remove the kit. See [Update or leave the kit](Tools/README.md#update-or-leave-the-kit). Versions before 1.7.0 need [one manual update](INSTALL.md#change-preferences-or-upgrade-later) first.

## License

The kit is available under the [MIT License](LICENSE). You may use, change and share it, including in commercial games. Keep the license notice with copies of the kit.
