# AI Game Dev Kit

Plan, build, test and hand over game projects with Codex, Claude Code or both. Use your existing engine, a custom toolchain or no engine at all. The core runs on Python and Git. Start with the same project rules on Windows, Linux and macOS.

**Quick start** · Download the versioned ZIP from [Releases](https://github.com/rayzoldyck/AI-Game-Dev-Kit/releases), extract it outside the project and follow [the setup guide](INSTALL.md). You need Python 3.10+ and Git 2.31+. No engine installation is required to try the workflow.

## Choose your language

Run `python3 -B setup.py "../My Game" --guided` (Windows: `python`). The first question selects your working language. Each person chooses independently.

**Українська.** Розпакуйте ZIP за межами гри. Попросіть асистента прочитати INSTALL.md, працювати українською й показати зміни перед GO. У майстрі виберіть 2.

**Русский.** Распакуйте ZIP вне папки игры. Попросите ассистента прочитать INSTALL.md, работать на русском и показать изменения до GO. В мастере выберите 3.

## Start a project

Unzip the kit **outside** your game. Open the game folder in your assistant. Give it the extracted folder's location and paste the following.

> First ask which language to use. Offer English, Українська, Русский or another language. Continue in my choice. Read the kit's INSTALL.md. Ask about my game, recommend an engine and agree on a version with me. Use the shareable profile unless I request personal settings. Show the installer preview, permissions and conflicts. Wait for GO before applying. Keep my Git identity and existing project notes. Verify the installation. Ask before sending anything online.

For your own projects, choose the personal profile if you want local transcript usage metrics and context reminders. Start a fresh session in the game folder after setup. Read [INSTALL.md](INSTALL.md) for manual setup, updates and troubleshooting.

## What you get

- Shared assistant instructions with an approval step, milestones, playtest gates, bug investigation, reviews, handovers and model selection.
- Editable project records and a tuning and disclosure log. Keep project preferences in PROJECT.md so upgrades preserve them.
- One-writer checks, targeted file reads, grouped commands with full logs, optional transcript metrics and fresh-chat reminders.
- Test and build commands you configure for any engine. Optional integrations include Unity desktop builds and Obsidian notes.

## Share one file

Send the versioned ZIP only. It contains the reviewed source kit, instructions, blank templates and tests. No Git history, configured projects, local profiles, credentials, editor, game content or account access are needed. Each recipient supplies their own clients and selects their own permissions. Review the contents before using the kit with a private project.

## Maintain the kit

Run `python3 -B -m unittest discover -s tests` and `python3 -B -m unittest discover -s Tools`. Build a new archive with `python3 -B bundle.py /path/to/new.zip`. The packer accepts only an explicit inventory of reviewed text sources, rejects links, checks common private data patterns and verifies hashes against release-manifest.json. It refuses to overwrite an existing archive.

For a new version review every change, update VERSION and CHANGELOG.md, review the file list in bundle.py, and regenerate the manifest only after review. Run both suites, install the extracted ZIP in a clean project, and publish the matching checksum. The manifest detects accidental changes. Obtain the ZIP and its checksum from a trusted sender.
