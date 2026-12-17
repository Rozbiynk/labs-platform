---
id: "1.5"
title: "systemd: свой сервис"
week: 1
day: 5
max_points: 100
pass_percent: 70
workdir: "~/devops/week1/lab5"
checks:
  - {id: script, title: "Скрипт clock.sh", points: 10, hint: "Исполняемый, цикл while, sleep 10, печатает tick и время"}
  - {id: unit_valid, title: "Юнит lab-clock.service", points: 15, hint: "/etc/systemd/system/lab-clock.service: ExecStart, User, Restart, WantedBy"}
  - {id: enabled, title: "Автозапуск включён", points: 10, hint: "sudo systemctl enable lab-clock"}
  - {id: active, title: "Сервис работает", points: 10, hint: "sudo systemctl start lab-clock"}
  - {id: logfile, title: "Файл clock.log обновляется", points: 10, hint: "clock.log менялся за последние 30 секунд"}
  - {id: restart, title: "Автоперезапуск сработал", points: 15, hint: "Убей главный процесс через kill -9, systemd должен его поднять"}
  - {id: journal, title: "Логи из journalctl", points: 10, hint: "journal.txt: journalctl -u lab-clock -n 20 --no-pager, минимум 3 строки tick"}
  - {id: answers, title: "Ответы на вопросы", points: 20, hint: "Файл answers.md с разделами ## 1, ## 2, ## 3"}
---

# Лабораторная 1.5. systemd: свой сервис

## Цель

Оформить собственную программу как системный сервис: с автозапуском, автоперезапуском и логами. Это основа эксплуатации серверов.

**Время:** 2–3 часа. **Рабочая папка:** `~/devops/week1/lab5`.

## Теория

### 1. Что такое systemd

`systemd` это первый процесс системы (PID 1). Он запускает остальные службы, следит за ними и собирает их логи. Работает он с **юнитами**: файлами-описаниями. Самые частые типы: `.service` (программа), `.timer` (расписание, лаба 1.7), `.socket`, `.target` (группа юнитов, «режим работы»).

Системные юниты лежат в `/etc/systemd/system/` (твои) и `/usr/lib/systemd/system/` (от пакетов).

### 2. Процесс и сервис

Процесс это просто запущенная программа. **Сервис** это процесс плюс управление: systemd запускает его при загрузке, перезапускает при падении, ограничивает права, собирает вывод в журнал, умеет остановить корректно.

### 3. Структура юнита

Пример (для вымышленной программы, **не** для задания):

```ini
[Unit]
Description=Моя демо-программа
After=network.target

[Service]
ExecStart=/usr/local/bin/demo --port 8080
User=tima
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
```

- `[Unit]`: описание и порядок запуска (`After=` запуск после указанного юнита).
- `[Service]`: что запускать. `ExecStart` обязательно **абсолютный путь**. `User=` от чьего имени. `Restart=` когда перезапускать: `no` (никогда), `on-failure` (при ненулевом коде или убийстве сигналом), `always` (всегда). `RestartSec=` пауза перед перезапуском.
- `[Install]`: куда подключить при `enable`. `multi-user.target` это обычный режим работы сервера.

### 4. Управление

| Команда | Что делает |
|---|---|
| `sudo systemctl daemon-reload` | перечитать файлы юнитов (после **любого** изменения файла юнита) |
| `sudo systemctl start имя` | запустить сейчас |
| `sudo systemctl stop имя` | остановить |
| `sudo systemctl restart имя` | остановить и запустить |
| `sudo systemctl enable имя` | включить автозапуск при загрузке (сам не запускает) |
| `sudo systemctl enable --now имя` | включить и сразу запустить |
| `systemctl status имя` | состояние, PID, последние строки лога |
| `systemctl is-active имя`, `is-enabled имя` | короткий ответ для скриптов |
| `systemctl cat имя` | показать файл юнита |
| `systemd-analyze verify файл` | проверить юнит на ошибки |

`start` и `enable` независимы: `start` влияет на «сейчас», `enable` на «после перезагрузки».

### 5. Журнал

Всё, что сервис печатает в stdout и stderr, попадает в журнал systemd. Читают его через `journalctl`:

```bash
journalctl -u имя              # весь журнал юнита
journalctl -u имя -n 20        # последние 20 строк
journalctl -u имя -f           # следить в реальном времени
journalctl -u имя --since "10 min ago"
journalctl -b -p err           # ошибки с текущей загрузки
```

`systemctl status` показывает состояние сервиса и несколько последних строк, `journalctl -u` полную историю. Чтобы читать системный журнал без `sudo`, пользователь должен входить в группу `wheel`, `adm` или `systemd-journal` (в CachyOS обычно уже так).

## Задания

1. **Скрипт (10).** В `~/devops/week1/lab5/clock.sh`: бесконечный цикл `while true; do ... done`, на каждом шаге печатает в stdout строку `tick ЧЧ:ММ:СС` (команда `date +%T`), дописывает **эту же** строку в `~/devops/week1/lab5/clock.log` и делает `sleep 10`. Сделай исполняемым и проверь запуск вручную (остановить `Ctrl+C`).
   Подсказка: `echo "tick $(date +%T)"`, дописать и вывести одновременно можно через `tee -a файл`.
2. **Юнит (15).** Создай `/etc/systemd/system/lab-clock.service` (`sudo nano ...`) с `ExecStart` на твой `clock.sh` (абсолютный путь!), `User=` твоё имя, `Restart=on-failure`, `RestartSec=2`, `WantedBy=multi-user.target`. Проверь `systemd-analyze verify`.
3. **Автозапуск (10) и запуск (10).** `daemon-reload`, затем `enable --now`. Убедись, что `systemctl status lab-clock` показывает `active (running)`.
4. **Проверка лога (10).** Подожди 30 секунд и убедись, что `clock.log` растёт (`tail -f`).
5. **Перезапуск (15).** Найди главный процесс: `systemctl show -p MainPID --value lab-clock`. Убей его: `sudo kill -9 PID`. Через пару секунд проверь `status`: сервис должен снова работать с **другим** PID. В `status` счётчик перезапусков.
6. **Журнал (10).** Сохрани `journalctl -u lab-clock -n 20 --no-pager` в `~/devops/week1/lab5/journal.txt`.
7. **Ответы (20).** Заполни `answers.md`.

## Критерии оценки

| № | Проверка | Баллы |
|---|---|---|
| 1 | Скрипт `clock.sh` | 10 |
| 2 | Юнит `lab-clock.service` | 15 |
| 3 | Автозапуск включён | 10 |
| 4 | Сервис работает | 10 |
| 5 | `clock.log` обновляется | 10 |
| 6 | Автоперезапуск сработал | 15 |
| 7 | Логи из `journalctl` | 10 |
| 8 | Ответы | 20 |
| | **Итого** | **100** |

Зачёт: **70 и более**. Сдавай, пока сервис ещё работает.

## Вопросы (answers.md)

1. Чем `start` отличается от `enable`? Что произойдёт после перезагрузки, если сделать только `start`?
2. Зачем нужен `daemon-reload` и когда его нужно запускать?
3. Чем `systemctl status` отличается от `journalctl -u`?

## Как сдать

```bash
labcheck run 1.5
```

## Уборка (после зачёта)

```bash
sudo systemctl disable --now lab-clock
sudo rm /etc/systemd/system/lab-clock.service
sudo systemctl daemon-reload
```

---

## Спецификация для реализации проверок (не публиковать на сайте)

`workdir` = `~/devops/week1/lab5`. Юнит называется строго `lab-clock.service`. Общие правила: PLAN.md, раздел 6.

- **script (10):** `clock.sh` существует, бит `x` для владельца, в тексте есть `while`, `sleep` и `date`, и подстрока `tick`. **Не запускать** (бесконечный цикл).
- **unit_valid (15):** файл `/etc/systemd/system/lab-clock.service` существует. Прочитать через `systemctl cat lab-clock` (или напрямую). Условия: `ExecStart=` указывает на путь к `clock.sh` ученика (абсолютный, совпадает после раскрытия `~`); `User=` равно текущему пользователю; `Restart=` равно `on-failure` или `always`; секция `[Install]` с `WantedBy=multi-user.target`; `systemd-analyze verify /etc/systemd/system/lab-clock.service` завершается с кодом 0 (если утилиты нет, пропустить этот пункт без потери баллов). Баллы: ExecStart 5 + User 3 + Restart 3 + WantedBy 2 + verify 2.
- **enabled (10):** `systemctl is-enabled lab-clock` выводит `enabled`.
- **active (10):** `systemctl is-active lab-clock` выводит `active`.
- **logfile (10):** `clock.log` существует; `time.time() - mtime <= 30`; не менее 3 строк, каждая вида `tick HH:MM:SS`.
- **restart (15):** `systemctl show lab-clock -p NRestarts --value` целое число ≥ 1. Если `NRestarts` недоступен (старый systemd), провал с подсказкой обновить систему либо проверка через `ActiveEnterTimestamp` (сервис запущен позже, чем создан юнит), на усмотрение реализации.
- **journal (10):** `journal.txt` содержит не менее 3 строк, содержащих `tick`. Если файл пуст из-за нехватки прав на журнал, подсказка: «добавь себя в группу systemd-journal и перелогинься».
- **answers (20):** общие правила. Ключевые слова: №1: `загрузк` или `перезагрузк`, и `автозапуск` или `сейчас`; №2: `перечит` или `файл` или `юнит`, и `измен` или `правк`; №3: `состоян` или `статус`, и `журнал` или `истори` или `полн`. Баллы 7 + 7 + 6.
