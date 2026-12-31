# Release history

## 1.9.0

**English**

The shared rules cover GitHub issue types, area labels, open and active work, closure evidence, coding handoffs and deferred playtests. They also cover startup checks and advice on continuing a chat, research before costly system decisions, milestone audit scope and comparisons of failing tests. The handover and Unity guides describe how to preserve the last playable build, verify a restore and record desktop package provenance.

**Русский**

Общие правила описывают типы и метки задач GitHub, переходы между состояниями, подтверждение исправлений, передачу работы и отложенные плейтесты. Добавлены сверка проекта при старте сессии, выбор чата для следующей задачи, изучение вариантов перед дорогими изменениями, выбор объёма аудита и сравнение неудачных прогонов тестов. Руководства объясняют, как сохранить последнюю игровую сборку, проверить восстановление и зафиксировать происхождение настольных сборок.

**Українська**

Спільні правила описують типи й мітки задач GitHub, переходи між станами, підтвердження виправлень, передавання роботи та відкладені плейтести. Додано звірку проєкту на початку сесії, вибір чату для наступної задачі, вивчення варіантів перед витратними змінами, визначення обсягу аудиту й порівняння невдалих прогонів тестів. Посібники пояснюють, як зберегти останню придатну для гри збірку, перевірити відновлення та зафіксувати походження настільних збірок.

## 1.8.0

- Check staged source for new dependency cycles with an optional local Git hook. Warn on large files and methods. Compare recorded findings at milestone audits.
- Ask about goals and challenge assumptions before meaningful decisions. Explore edge cases and trade-offs while keeping implementation approval separate.
- With local tracking enabled, Claude Code and Codex recover missing usage at session start and before reports. This includes late records and separate worker logs.
- Skip unchanged files, retry incomplete reads and show the last successful check. Reports on a separate database stay isolated.

## 1.7.4

- Require a milestone audit before every PASS request, including repeat handovers after FAIL.
- Check project documentation against implementation and test evidence during milestone audits.
- Include all ten Russian and Ukrainian guides in the release archive.

## 1.7.3

Updated Core/CLAUDE.md.

## 1.7.2

See visible changes in chat as work progresses. Your assistant shows screenshots or clips of new features and compares fixes with the original problem when available.

## 1.7.1

Your assistant now suggests a second opinion when it could change a decision. It explains what each reviewer would check and starts read-only sub-agents only when you ask.

## 1.7.0

Say "update the kit" to get a new version. The update shows what is new, asks about every kit file you changed (keep yours, take the new one or combine both), saves the old files and can be undone. You can also stop updates and keep all rules and tools, rejoin later, or remove the kit. Versions before 1.7.0 need one manual update first.

## 1.6.1

The kit now has an MIT license. The terminal guide links to the latest release and works for every version. The Unity check also finds an open project when its path ends with a slash or a closing quote.

## 1.6.0

Improve difficult bug diagnosis, test-first implementation, architecture reviews and design decisions. Load specialist guidance only when relevant and keep a single language-preference check. Use targeted retrospectives and comparable usage metrics to evaluate workflow changes without reducing test coverage.

## 1.5.1

Clarified how to tackle one job at a time, record evidence for each substep and verify the combined result before finishing a step.

## 1.5.0

Review workspace and test evidence together before staging. Unity test results now require a passing record for every reported case. Added guidance for comparing parallel test runs.

## 1.4.1

Updates warn about missing Codex events when local tracking is on. Preview repairs with `update.py PROJECT --repair-codex-hooks --diff`. Setup checks all five event registrations after installation.

## 1.4.0

Run the release ZIP from the game folder. After the workspace, tool tests and managed files pass verification, setup removes the ZIP and its temporary installer folder. Failed verification keeps both for retry.

## 1.3.0

Preview a token warning once in the current Codex or Claude Code chat when local tracking is enabled. Codex session-end and interrupt hooks now use the supported three-second timeout.

## 1.2.1

Rewrote the installation guide with a copyable assistant prompt, terminal commands for each platform, and checks for a successful install.

## 1.2.0

Guided setup asks which language to use. Assistants follow each contributor's local choice. Added Ukrainian and Russian setup prompts and reminders. Database handles now close explicitly on Windows.

## 1.1.0

The default setup works without an engine. Projects can name their engine and register test and build commands. Setup includes Windows, Linux and macOS instructions. The optional Unity adapter selects the host desktop target. The core test matrix exercises all three operating systems.

## 1.0.0

Guided installation, updates, local preferences, workflow rules, usage metrics and context reminders for both assistants.
