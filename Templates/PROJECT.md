# Project decisions and local workflow

The owner and assistant fill this in together. Keep machine paths, identity and credentials local.

- Working name, goal, players and core loop
- Engine, exact version, platforms and input devices
- Target performance, accessibility and build limits
- Build locations by platform and [playtest guides](HANDOVER.md#latest-playable-builds)
- Team, milestones, art rules and playtest goals
- Design references and tuning source
- Test commands and acceptance criteria
- Available Codex and Claude Code models
- Approved exceptions and project-specific requirements

## Assistant responsibilities

Choose Codex only, Claude Code only or both. Assign each area independently under the [shared role rules](CLAUDE.md#assistant-responsibilities).

- Enabled assistants — both
- Planning — any enabled assistant
- Research — any enabled assistant
- Coding — any enabled assistant
- Testing — any enabled assistant
- Documentation — any enabled assistant

## Branch settings

Record project choices for [feature branches and playtesting](CLAUDE.md#feature-branches-and-playtesting).

- Integration branch — unset
- Feature branch pattern — `feature/<topic>`
- Experiment branch pattern — `playtest/<version>-<topic>`
- Integration method — unset

## Git permissions

Follow [Git and delivery](CLAUDE.md#git-and-delivery). Record the owner's decision for each action, including repository, branches, scope and conditions.

- Commit — unset
- Push — unset
- Merge — unset
- Release — unset

## Release settings

Record project choices for [game releases](CLAUDE.md#game-releases).

- Platforms — unset
- Visibility — unset
- Version scheme — unset
