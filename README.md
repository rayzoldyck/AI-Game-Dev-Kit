# AI Game Dev Kit

<a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.md"><kbd>English</kbd></a> <a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.ru.md"><kbd>Русский</kbd></a> <a href="https://github.com/rayzoldyck/AI-Game-Dev-Kit/blob/main/README.uk.md"><kbd>Українська</kbd></a>

The kit helps Codex and Claude Code plan changes to your game, test them, and remember where you stopped. It works on Windows, macOS and Linux. You can use it without a GitHub account.

## Install with your assistant

### 1. Open the right folder

**Starting a new game?** If you have picked an engine, create a project with that engine's project browser, save it and close the editor. Open the new game's folder in Codex or Claude Code. If you are still choosing an engine, create an empty folder such as `My First Game` outside other projects. Open it in your assistant and choose `generic` during setup.

**Already have a game?** Save your work, make a backup or commit, and close the editor. Find the folder using the table below. Open that folder in your assistant. Tell the assistant if the game is part of a larger Git repository so it can check the install location before writing files.

| Engine | How to recognize the game folder | What to choose in setup |
|---|---|---|
| Godot | Contains `project.godot` | `godot` uses the shared workflow. Keep using your project's Godot test and export commands. |
| Unity | Contains `Assets`, `Packages` and `ProjectSettings` together | `unity` also installs the Unity test and desktop build adapter. |
| Unreal Engine | Contains your game's `.uproject` file | `unreal` uses the shared workflow. Keep using your project's Unreal test and packaging commands. |

### 2. Let your assistant install the kit

1. **Copy the message below into the chat you opened in the game folder.**

   > Help me install the AI Game Dev Kit. Ask which language I prefer. Find my game folder and check whether Git is already set up for it. Use the existing setup if there is one. If this game needs Git, help me set it up locally. I want to keep my game on my computer during installation.
   >
   > Check that I have Git 2.31 or newer and Python 3.10 or newer. If I need to install something myself, tell me exactly what to click. Download the versioned kit ZIP from the Assets section of https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest into the correct folder and leave it zipped. Keep my current engine, or choose generic if I haven’t picked one. Use the shareable profile with tracking off.
   >
   > Preview the installation. Explain in plain language what will change and flag any files that conflict with my existing setup. Wait for me to say GO before applying the kit. Then run the checks and tell me whether installation was verified.

2. **Read the preview.** If the changes look right, reply **GO**. When your assistant confirms **Installation verified**, start a fresh chat in the same game folder and say **“Help me fill in PROJECT.md for my game.”**

If your assistant asks you to download the ZIP, open the [latest release](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases/latest), look under **Assets**, and click the ZIP with the kit name and version number. Leave it zipped and tell your assistant where you saved it.

If you prefer to run the commands yourself, use the [terminal installation guide](INSTALL.md).

## Share the kit

Send your friend this README. They can open their own game folder and copy the message above.

## After setup

Keep game-specific rules in `PROJECT.md`, milestone goals in `MILESTONES.md` and current progress in `STATUS.md`. See the [workflow tools](Tools/README.md) for everyday commands. The [Unity adapter](Engines/Unity/UNITY.md) and [Obsidian notes](Integrations/Obsidian/README.md) are optional.

For visible game changes, your assistant shows a screenshot or short clip. For a fix, it compares the original problem with the result when possible. If a second opinion would help, it explains what a reviewer could check and waits for you to ask before starting one.

When a task is finished and the next one can be done from the project files alone, your assistant hands over the work and prompts you to open a new Codex chat or use `/clear` in Claude Code. If you haven’t chosen the next task, it asks first. Token warnings serve as a backup.

## Update, leave or remove the kit

Ask your assistant to **“update my devkit”** or **“update the kit”**. It shows the changelog in your preferred language, including any versions you skipped. You decide how to handle each customized file before you give GO. You can undo an update, stop updates and keep all rules and tools, or remove the kit. See [Update or leave the kit](Tools/README.md#update-or-leave-the-kit). Versions before 1.7.0 need [one manual update](INSTALL.md#change-preferences-or-upgrade-later) first.

## License

The kit is available under the [MIT License](LICENSE). You may use, change and share it, including in commercial games. Keep the license notice with copies of the kit.
