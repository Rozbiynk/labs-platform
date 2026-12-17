---
id: "1.7"
title: "Закрепление: systemd-таймер и итоговая самопроверка"
week: 1
day: 7
max_points: 100
pass_percent: 70
workdir: "~/devops/week1/lab7"
checks:
  - {id: script, title: "Скрипт uptime-log.sh", points: 10, hint: "Исполняемый, дописывает дату в ISO-формате и вывод uptime -p в uptime.log"}
  - {id: service, title: "Юнит lab-uptime.service", points: 15, hint: "Type=oneshot, ExecStart на твой скрипт, User=, без Restart"}
  - {id: timer_unit, title: "Юнит lab-uptime.timer", points: 15, hint: "OnCalendar=hourly, Persistent=true, WantedBy=timers.target"}
  - {id: timer_active, title: "Таймер включён и активен", points: 10, hint: "sudo systemctl enable --now lab-uptime.timer"}
  - {id: log, title: "Записи в uptime.log", points: 15, hint: "Минимум 2 строки вида 2026-10-27T12:00:00+03:00 up ..."}
  - {id: timers_txt, title: "Список таймеров", points: 5, hint: "timers.txt: вывод systemctl list-timers --all"}
  - {id: answers, title: "Итоговая самопроверка", points: 30, hint: "Файл answers.md с разделами ## 1, ## 2, ## 3 (по 10 баллов)"}
---

# Лабораторная 1.7. Закрепление: systemd-таймер и итоговая самопроверка

## Цель

Собрать всё из недели 1 в один мини-проект: скрипт, сервис, расписание и журнал. Это прообраз будущего автоматического бэкапа. Затем проверить себя без подсказок.

**Время:** 2–3 часа. **Рабочая папка:** `~/devops/week1/lab7`.

## Теория

### 1. Таймеры systemd

Таймер это отдельный юнит `.timer`, который запускает юнит `.service` с тем же именем по расписанию. Это современная замена cron: время запуска, ошибки и вывод попадают в журнал, а таймером можно управлять так же, как любым юнитом.

| | cron | systemd-таймер |
|---|---|---|
| Логи | отдельная настройка | автоматически в journalctl |
| Пропущенный запуск (ПК был выключен) | теряется | `Persistent=true` выполнит при следующей загрузке |
| Зависимости, лимиты, пользователь | почти нет | как у любого сервиса |
| Простота | очень простой | чуть больше файлов |

### 2. Одноразовый сервис (`Type=oneshot`)

Сервис, который запустился, сделал работу и **завершился**, имеет тип `Type=oneshot`. Для таких сервисов не нужен `Restart=`. systemd считает его успешным, если код возврата 0.

Пара юнитов (пример, **не** решение):

```ini
# /etc/systemd/system/demo.service
[Unit]
Description=Демо-задача

[Service]
Type=oneshot
User=tima
ExecStart=/usr/local/bin/demo.sh
```

```ini
# /etc/systemd/system/demo.timer
[Unit]
Description=Раз в день запускать демо

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
```

Включается **таймер**, а не сервис: `sudo systemctl enable --now demo.timer`. Секция `[Install]` в сервисе не нужна.

### 3. Расписание `OnCalendar`

Простые значения: `hourly`, `daily`, `weekly`. Подробные: `*-*-* 03:30:00` (каждый день в 03:30), `Mon *-*-* 09:00` (по понедельникам). Проверить выражение без ожидания: `systemd-analyze calendar "hourly"`.

### 4. Полезные команды

| Команда | Что делает |
|---|---|
| `systemctl list-timers --all` | все таймеры: когда сработал и когда сработает |
| `sudo systemctl start имя.service` | запустить задачу прямо сейчас (для теста, таймер не ждёт) |
| `journalctl -u имя.service` | логи выполнения |
| `date -Is` | дата и время в формате ISO 8601 с часовым поясом |
| `uptime -p` | время работы системы в человекочитаемом виде (`up 3 hours, 5 minutes`) |

## Задания

1. **Скрипт (10).** `~/devops/week1/lab7/uptime-log.sh`: дописывает в `~/devops/week1/lab7/uptime.log` одну строку: дата в формате ISO, пробел, вывод `uptime -p`. Пример: `2026-10-27T12:00:00+03:00 up 3 hours, 5 minutes`. Сделай исполняемым и проверь вручную.
   Подсказка: `echo "$(date -Is) $(uptime -p)" >> файл`.
2. **Сервис (15).** `/etc/systemd/system/lab-uptime.service` с `Type=oneshot`, `User=` твоё имя, `ExecStart=` абсолютный путь на скрипт.
3. **Таймер (15).** `/etc/systemd/system/lab-uptime.timer`: запуск раз в час (`OnCalendar=hourly`), `Persistent=true`, `WantedBy=timers.target`. Проверь оба файла: `systemd-analyze verify`.
4. **Включение (10).** `daemon-reload`, затем `enable --now lab-uptime.timer`.
5. **Запись в лог (15).** Не жди час: запусти сервис вручную два раза (`sudo systemctl start lab-uptime.service`). В `uptime.log` должно быть минимум 2 строки.
6. **Таймеры (5).** Сохрани `systemctl list-timers --all` в `timers.txt` и найди в нём `lab-uptime.timer`.
7. **Итоговая самопроверка (30).** Ответь на три вопроса **без подсказок, без гугла и без `man`** (ответы по памяти!). Если не знаешь, так и напиши и вернись к теории дней 3 и 5.

## Критерии оценки

| № | Проверка | Баллы |
|---|---|---|
| 1 | Скрипт `uptime-log.sh` | 10 |
| 2 | Юнит `lab-uptime.service` | 15 |
| 3 | Юнит `lab-uptime.timer` | 15 |
| 4 | Таймер включён и активен | 10 |
| 5 | Записи в `uptime.log` | 15 |
| 6 | Список таймеров | 5 |
| 7 | Итоговая самопроверка | 30 |
| | **Итого** | **100** |

Зачёт: **70 и более**.

## Вопросы (answers.md): итоговая самопроверка недели

1. Что значит `rwxr-x---`? Расшифруй для владельца, группы и остальных и переведи в число.
2. Чем `systemctl status` отличается от `journalctl -u`?
3. Зачем нужен `enable`, если есть `start`? Что выберешь для программы, которая должна работать всегда?

## Как сдать

```bash
labcheck run 1.7
```

## Итог недели

Неделя считается пройденной, если в каждой из лаб 1.1–1.7 набрано не менее 70 баллов. Загляни на страницу «Прогресс»: слабые места видны по баллам. Всё, что провалено, перечитай в теории, исправь и пересдай: засчитывается лучшая попытка. Дальше неделя 2: bash-скрипты, и таймер из этой лабы превратится в автобэкап мира Minecraft-сервера.

## Уборка (после зачёта)

```bash
sudo systemctl disable --now lab-uptime.timer
sudo rm /etc/systemd/system/lab-uptime.service /etc/systemd/system/lab-uptime.timer
sudo systemctl daemon-reload
```

---

## Спецификация для реализации проверок (не публиковать на сайте)

`workdir` = `~/devops/week1/lab7`. Юниты называются строго `lab-uptime.service` и `lab-uptime.timer`. Общие правила: PLAN.md, раздел 6.

- **script (10):** `uptime-log.sh` существует, бит `x` для владельца; текст содержит `uptime`, `date` и `>>`; нет опасных слов (список в PLAN.md). **Не запускать** (чтобы не засорять лог ученика).
- **service (15):** файл `/etc/systemd/system/lab-uptime.service` существует; `Type=oneshot`; `ExecStart=` указывает на `uptime-log.sh` ученика (абсолютный путь); `User=` равно текущему пользователю; `Restart=` отсутствует или равен `no`; `systemd-analyze verify` для файла возвращает 0 (если утилиты нет, пропустить без потери баллов). Баллы: oneshot 4 + ExecStart 5 + User 3 + Restart 1 + verify 2.
- **timer_unit (15):** файл `/etc/systemd/system/lab-uptime.timer` существует; `OnCalendar=` задан и равен `hourly`, `*-*-* *:00:00` или эквиваленту (достаточно допускать `hourly` и `*:00:00`, `*:0:0`); `Persistent=true`; `[Install]` с `WantedBy=timers.target`; `verify` проходит. Баллы: OnCalendar 6 + Persistent 4 + WantedBy 3 + verify 2.
- **timer_active (10):** `systemctl is-enabled lab-uptime.timer` равно `enabled` (5 баллов), `systemctl is-active lab-uptime.timer` равно `active` (5 баллов).
- **log (15):** `uptime.log` содержит ≥ 2 непустых строк; каждая соответствует `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2} up\b`.
- **timers_txt (5):** `timers.txt` существует и содержит подстроку `lab-uptime.timer`.
- **answers (30):** общие правила, по 10 баллов на вопрос. Ключевые слова: №1: `750` и (`владел` или `user`) и `групп`, и (`чита` или `r-x` или `читать и исполн` или `x`); №2: (`состоян` или `статус` или `сейчас`) и (`журнал` или `лог` или `истори`); №3: (`перезагрузк` или `загрузк` или `автозапуск`) и (`always` или `enable` или `включ` или `постоянно`).
