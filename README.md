# page-change-watch

CLI для отслеживания изменений публичных веб-страниц. Использует allowlist доменов, проверяет robots.txt, ограничивает размер ответа и сохраняет хеш последнего состояния в SQLite. Междоменные HTTP-редиректы блокируются.

## Возможности
- Явный allowlist через --allow-host.
- Проверка robots.txt перед загрузкой страницы; при сетевой ошибке или запрете проверка прекращается. HTTP 404 означает, что файл robots.txt отсутствует.
- Междоменные редиректы блокируются, чтобы запрос не вышел за пределы разрешённого хоста.
- Интервал по умолчанию 5 минут, минимум 60 секунд для циклического режима.
- SQLite хранит только URL, хеш и время проверки.
- Необязательные Telegram-уведомления через переменные окружения.

## Запуск
Требуется Python 3.10+; сторонние зависимости не нужны.

~~~bash
python pagewatch.py \
  --url https://example.com/changelog \
  --allow-host example.com \
  --once
~~~

Для периодической проверки убери --once и при необходимости укажи --interval 300. Для Telegram задай WATCH_BOT_TOKEN и WATCH_CHAT_ID.

## Ответственное использование
Проверяй только страницы, к которым у тебя есть законный доступ. Соблюдай условия сайта, robots.txt и разумную частоту запросов. Не используй инструмент для обхода авторизации, paywall или технических ограничений.

## Тесты
~~~bash
python -m unittest discover -s tests
~~~

---

# English

A CLI tool for monitoring changes on public web pages. It uses an explicit host allowlist, checks robots.txt, limits response size and stores the last content hash in SQLite. Cross-host HTTP redirects are blocked.

## Features
- Explicit host allowlist via --allow-host.
- Checks robots.txt before fetching; refuses to continue if it is blocked or cannot be retrieved. HTTP 404 means the file is absent.
- Cross-host redirects are blocked so a request cannot leave the allowed host.
- Five-minute default interval and a 60-second minimum in polling mode.
- SQLite stores only the URL, content hash and check time.
- Optional Telegram notifications via environment variables.

## Run
Requires Python 3.10+. No third-party dependencies.

~~~bash
python pagewatch.py --url https://example.com/changelog --allow-host example.com --once
~~~

Remove --once for periodic checks. Set WATCH_BOT_TOKEN and WATCH_CHAT_ID for Telegram notifications.

Use only on pages you are allowed to access. Respect website terms, robots.txt and reasonable request rates. Never use it to bypass authentication, paywalls or technical restrictions.

## Tests
~~~bash
python -m unittest discover -s tests
~~~