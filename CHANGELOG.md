# Release history

## 1.10.0

**English**

Ask your assistant to “update my devkit” to preview changes in your preferred language. The summary includes skipped versions, file conflicts and actions to take before installation. You still choose how to handle each customized file and when to install.

Codex and Claude Code now reserve high-token models and high reasoning effort for demanding tasks. They explain why a task needs more resources and recommend switching back afterward. You control all changes.

Both assistants now follow the same startup, review and handover instructions.

Each project can authorize commits, pushes, merges and releases separately in PROJECT.md. Existing projects keep their settings.

Choose Codex, Claude Code or both in PROJECT.md and assign planning, research, coding, testing and documentation separately. Updates preserve existing assignments.

Read-only analysis and existing checks need no extra GO. A direct request to correct documentation or update an existing rule authorizes that edit alone.

Keep related work in one chat. If you restart mid-task, your assistant gives you a prompt to resume with your decisions and approvals intact.

Each feature gets its own branch and a local build for playtesting. Integration requires verification and your acceptance. Individual features do not get releases.

Only completed steps that pass combined testing and completed milestones you accept qualify for release. Your assistant must obtain release permission and verify each uploaded package.

Find the latest verified playable build for each platform in STATUS.md. Playtest guides now include checked launch instructions, and earlier results stay linked to the builds tested.

If a request conflicts with a rule, your assistant explains the consequences, recommends an alternative and waits for your decision.

Before integration, your assistant checks the README against the tested build, corrects discrepancies on the feature branch and records the result.

Compatible test runners can reuse idle workspaces while keeping results separate for each run. The Unity adapter still uses a fresh copy.

Before creating a workspace, your assistant checks disk space and flags persistent test workspaces unused for at least 7 days. You decide which ones to remove after reviewing space savings and recovery options.

Updates now try the new version in a separate copy first and save your old files. If anything fails, your previous version normally comes back automatically. If that would overwrite newer work or cannot finish, the update stops, keeps the backup and shows the command to continue. This also protects your first update from an older version.

If an update is cut off, for example by a power cut, run `recover`. If your older updater does not know that command, run `recover.py` from the backup folder. `python3 -B Tools/workflow.py check` prints the folder. If you changed files or their permissions in the meantime, recovery stops and lets you decide for each one.

When you ask Codex or Claude Code to fix a GitHub issue, they now close it once the original check confirms the fix. The issue stays open if it still needs your playtest or you ask to leave it open.

If checks already fail in your project, the update names them and changes nothing until you, the project owner, accept them with the command it prints.

Projects that use only Claude Code can now update with usage tracking on.

The architecture check works with Unity 6.7 without extra setup.

The kit's tools now print Ukrainian, Russian and other languages correctly when Windows saves or redirects their output.

The handover guide now has a short checklist. Before handing work over, your assistant confirms that the next action is clear, its conditions are written beside it, the records agree about milestones and approvals, and the links work.

With local tracking enabled, both assistants reuse task labels across related chats and leave simple questions unlabeled.

Multiplayer projects now have guidance for local testing, comparing player logs under simulated network delay and recording real-player feedback separately.

You can approve one local playtest with explicitly listed test failures. The build stays UNVERIFIED and cannot be integrated or released under this exception.

**Українська**

Напишіть асистенту «онови набір», щоб переглянути зміни вашою мовою. Ви побачите зміни в пропущених версіях, конфлікти файлів і потрібні дії. Ви вирішуєте, як обробити кожен змінений файл і коли встановити оновлення.

Codex і Claude Code рекомендують моделі з великими витратами токенів і високий рівень міркування лише для складних або ризикованих завдань. Вони пояснюють причину й радять, коли повернутися до легшої моделі. Ви самі змінюєте налаштування.

Обидва асистенти тепер дотримуються спільних правил початку роботи, перевірки та передавання завдань.

У PROJECT.md кожного проєкту можна окремо дозволити коміти, надсилання змін, злиття гілок і випуски. Налаштування наявних проєктів зберігаються.

У PROJECT.md виберіть Codex, Claude Code або обох асистентів і окремо розподіліть планування, дослідження, програмування, тестування та підготовку документації. Оновлення зберігає чинний розподіл ролей.

Аналіз без змін і наявні перевірки не потребують додаткового GO. Пряме прохання виправити документацію або оновити чинне правило дозволяє лише цю правку.

Продовжуйте пов’язану роботу в одному чаті. Якщо ви змінюєте чат посеред завдання, асистент підготує текст для продовження зі збереженням рішень і погоджень.

Кожна функція отримує окрему гілку й локальну збірку для тестування. Для інтеграції потрібні успішна перевірка та ваше схвалення. Окремі функції не публікують як релізи.

Випускати можна лише завершені кроки після успішної спільної перевірки всіх підкроків або завершені етапи, які ви схвалили. Асистент має отримати дозвіл на випуск і перевірити кожен опублікований пакет.

У STATUS.md для кожної платформи вказано останню перевірену збірку для гри. Посібники з тестування містять перевірені інструкції із запуску, а попередні результати залишаються пов’язаними з відповідними збірками.

Якщо запит суперечить правилу, асистент пояснить наслідки, запропонує кращий варіант і зачекає на ваше рішення.

Перед інтеграцією асистент звіряє README з перевіреною збіркою, виправляє розбіжності в гілці функції та записує результат.

Сумісні засоби тестування можуть повторно використовувати вільні робочі каталоги, зберігаючи результати кожного запуску окремо. Адаптер Unity й далі створює нову копію.

Перед створенням робочого каталогу асистент перевіряє місце на диску й позначає постійні тестові каталоги, які не використовували щонайменше 7 днів. Ви вирішуєте, що видалити, оцінивши обсяг місця, яке можна звільнити, та способи відновлення.

Тепер оновлення спершу перевіряє нову версію в окремій копії та зберігає ваші попередні файли. Якщо щось піде не так, попередня версія зазвичай повернеться автоматично. Якщо це зачепило б новіші зміни або не вдалося завершити, оновлення зупиниться, збереже резервну копію й покаже команду для продовження. Це захищає й перше оновлення зі старішої версії.

Якщо оновлення перервалося, наприклад через вимкнення живлення, виконайте `recover`. Якщо ваш старіший інструмент оновлення не знає цієї команди, запустіть `recover.py` з папки резервної копії. Шлях до неї покаже `python3 -B Tools/workflow.py check`. Якщо за цей час ви змінили файли або їхні права доступу, відновлення зупиниться й дасть вам вибрати, що робити з кожним із них.

Коли ви просите Codex або Claude Code виправити задачу на GitHub, вони тепер самі закривають її, щойно початкова перевірка підтвердить виправлення. Задача залишиться відкритою, якщо потрібен ваш плейтест або ви попросите її не закривати.

Якщо перевірки у вашому проєкті не проходили ще до оновлення, ви побачите їхній список і команду, якою можна погодитися на оновлення. Без вашої згоди як власника проєкту нічого не зміниться.

Проєкти, де використовують лише Claude Code, тепер можна оновити з увімкненим відстеженням.

Перевірка архітектури працює з Unity 6.7 без додаткових налаштувань.

Інструменти набору тепер правильно виводять українську, російську та інші мови, коли Windows зберігає або перенаправляє їхній вивід.

Посібник із передавання роботи тепер містить короткий перелік перевірок. Перш ніж передати роботу, асистент переконується, що наступна дія зрозуміла, її умови записані поруч, записи про етапи й погодження збігаються, а посилання працюють.

Якщо локальне відстеження ввімкнено, обидва асистенти зберігають мітку завдання в пов’язаних чатах і не позначають прості запитання.

Для багатокористувацьких проєктів додано рекомендації щодо локальних перевірок, порівняння журналів гравців за штучної затримки мережі й окремого запису відгуків гравців.

Ви можете погодити одне локальне тестування з точним переліком невдалих тестів. Збірка залишається з позначкою UNVERIFIED. Цей виняток не дозволяє інтеграцію чи випуск.

**Русский**

Напишите ассистенту «обнови набор», чтобы увидеть изменения на вашем языке. В обзоре указаны пропущенные версии, конфликты файлов и необходимые действия. Вы решаете, как поступить с каждым изменённым файлом и когда установить обновление.

Codex и Claude Code рекомендуют модели с большим расходом токенов и высокий уровень рассуждения только для сложных или рискованных задач. Они объясняют причину и подсказывают, когда вернуться к более лёгкой модели. Настройки меняете вы.

Оба ассистента теперь следуют общим правилам начала работы, проверки и передачи задач.

В PROJECT.md каждого проекта можно отдельно разрешить коммиты, отправку изменений, слияние веток и выпуск релизов. Настройки существующих проектов сохраняются.

В PROJECT.md выберите Codex, Claude Code или обоих ассистентов и отдельно распределите планирование, исследования, программирование, тестирование и подготовку документации. При обновлении роли сохраняются.

Анализ без изменений и имеющиеся проверки не требуют дополнительного GO. Прямая просьба исправить документацию или обновить действующее правило разрешает только эту правку.

Продолжайте связанную работу в одном чате. Если вы меняете чат в ходе задачи, ассистент подготовит текст для продолжения с сохранением решений и согласований.

Для каждой функции создают отдельную ветку и локальную сборку для тестирования. Для интеграции нужны успешная проверка и ваше одобрение. Отдельные функции не публикуют как релизы.

Выпускать можно только завершённые шаги после успешной совместной проверки всех подшагов или завершённые этапы, которые вы одобрили. Ассистент должен получить разрешение на выпуск и проверить каждый опубликованный пакет.

В STATUS.md для каждой платформы указана последняя проверенная игровая сборка. Руководства по тестированию содержат проверенные инструкции по запуску, а прежние результаты остаются привязаны к соответствующим сборкам.

Если запрос противоречит правилу, ассистент объяснит последствия, предложит лучший вариант и дождётся вашего решения.

Перед интеграцией ассистент сверяет README с проверенной сборкой, исправляет расхождения в ветке функции и записывает результат.

Совместимые средства тестирования могут повторно использовать свободные рабочие каталоги, сохраняя результаты каждого запуска отдельно. Адаптер Unity по-прежнему создаёт новую копию.

Перед созданием рабочего каталога ассистент проверяет место на диске и отмечает постоянные тестовые каталоги, которые не использовались не менее 7 дней. Вы решаете, что удалить, оценив объём освобождаемого места и способы восстановления.

Теперь обновление сначала проверяет новую версию в отдельной копии и сохраняет ваши прежние файлы. Если что-то пойдёт не так, прежняя версия обычно вернётся автоматически. Если это затронуло бы более новые изменения или не удалось завершить, обновление остановится, сохранит резервную копию и покажет команду для продолжения. Это защищает и первое обновление со старой версии.

Если обновление прервалось, например из-за отключения питания, выполните `recover`. Если ваш прежний инструмент обновления не знает этой команды, запустите `recover.py` из папки резервной копии. Путь к ней покажет `python3 -B Tools/workflow.py check`. Если за это время вы изменили файлы или их права доступа, восстановление остановится и даст вам выбрать, что делать с каждым из них.

Когда вы просите Codex или Claude Code исправить задачу на GitHub, они теперь сами закрывают её, как только исходная проверка подтвердит исправление. Задача останется открытой, если нужен ваш плейтест или вы попросите её не закрывать.

Если проверки в вашем проекте не проходили ещё до обновления, вы увидите их список и команду, которой можно согласиться на обновление. Без вашего согласия как владельца проекта ничего не изменится.

Проекты, где используют только Claude Code, теперь можно обновить с включённым отслеживанием.

Проверка архитектуры работает с Unity 6.7 без дополнительных настроек.

Инструменты набора теперь правильно выводят русский, украинский и другие языки, когда Windows сохраняет или перенаправляет их вывод.

Руководство по передаче работы теперь содержит короткий список проверок. Перед передачей ассистент убеждается, что следующее действие понятно, его условия записаны рядом, записи об этапах и согласованиях совпадают, а ссылки работают.

При включённом локальном отслеживании оба ассистента сохраняют метку задачи в связанных чатах и не помечают простые вопросы.

Для многопользовательских проектов добавлены рекомендации по локальным проверкам, сравнению журналов игроков при имитации сетевой задержки и отдельной записи отзывов игроков.

Вы можете одобрить одно локальное тестирование с точным списком непройденных тестов. Сборка сохраняет пометку UNVERIFIED. Это исключение не разрешает интеграцию или выпуск.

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
