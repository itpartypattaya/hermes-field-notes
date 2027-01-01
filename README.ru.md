# hermes-field-notes

[![Hermes Agent: Plugin](https://img.shields.io/badge/Hermes%20Agent-Plugin-purple)](https://github.com/NousResearch/hermes-agent)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue)](LICENSE)
[![Hermes: v0.21.6+](https://img.shields.io/badge/Hermes-v0.21.6%2B-green)](#установка)
[![Tests](https://github.com/itpartypattaya/hermes-field-notes/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/itpartypattaya/hermes-field-notes/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/itpartypattaya/hermes-field-notes)](https://github.com/itpartypattaya/hermes-field-notes/releases/latest)

![hermes-field-notes — pitfalls and core patches for Hermes Agent](docs/banner.png)

**Полевые заметки установки Hermes Agent:** грабли с причиной и обходом, локальные патчи ядра
Hermes с проверкой после каждого `hermes update` и, по желанию, закреплённый дашборд в Telegram.

[English version](README.md)

Любая долго живущая установка Hermes копит два вида дорогого знания, которое тихо теряется:

- **грабли** — «cron молчал, потому что у пользовательского сервиса не было linger», «двоеточие без
  кавычек в описании скилла — и загрузчик плагинов молча его выбрасывает». В первый раз это час
  диагностики, через месяц — тот же час, если никто не записал;
- **локальные патчи ядра** — маленькие правки внутри `hermes-agent`, которые `hermes update` стирает.
  Узнаёшь об этом, когда баг возвращается.

Скилл даёт агенту одно место для обоих и делает патчи проверяемыми.

## Что умеет

![Notes: search before debugging, record after. Patches: doctor after every update. Watch: an hourly no_agent job and a pinned dashboard](docs/how-it-works.png)

- **Искать до починки.** `fieldnotes.py search <текст ошибки>` ищет по вашим заметкам и по
  встроенному списку проверенных граблей Hermes
  ([`known-pitfalls.md`](skills/hermes-field-notes/references/known-pitfalls.md), на английском).
- **Записывать после разбора.** Заметка — Markdown-файл с коротким frontmatter; `INDEX.md`
  собирается командой, руками не правится. `lint` ловит битые поля, устаревшие заметки и то, что
  похоже на секреты.
- **Каждая правка ядра — заметка-патч** с декларативным файлом проверок: какие признаки должны быть
  в каком файле ядра для какой версии и какие признаки значат, что фикс уже в апстриме.
- **После апдейта `doctor`** только чтением показывает, какие патчи `OK`, `MISSING`, `UPSTREAMED`,
  `N/A` или `UNKNOWN` (с причиной), какие файлы ядра изменены мимо реестра и какие заметки
  проверялись на другом ядре.
- **Закреплённый дашборд** (по желанию): одно сообщение в Telegram, бот агента правит его на месте, а
  отдельная строка-алерт приходит, только когда что-то изменилось. Работает cron-задачей `no_agent` —
  без вызова модели и без токенов. С настройкой `"memory": true` там же видно, сколько фактов помнит
  [память holographic](https://github.com/itpartypattaya/hermes-plugin-holographic) этого агента.
- **Грабли из вашего журнала.** Пометьте их знаком 🪤 в хендоффе или дневнике, и `candidates` предложит новые, слово в
  слово. Вы говорите, какие станут заметками; остальные больше не предлагаются
  ([`candidates.md`](skills/hermes-field-notes/references/candidates.md), на английском).
- **Черновики для апстрима.** `issue-draft <id>` делает из заметки-багфикса черновик issue с
  маскировкой. Публикует всегда человек.

- **Рецепты патчей.** [`patch-recipes.md`](skills/hermes-field-notes/references/patch-recipes.md) (на английском):
  пять исправлений ядра и пять настроек, которые годами живут на боевой установке, — где в ядре, что
  править, что положить в `checks.json` и статус в апстриме. Отправная точка, а не скрипт, который правит за вас.

Скилл не правит ядро и не запускает патч-скрипты: он записывает, проверяет и напоминает.

## Установка

Плагином (ставится выключенным, поэтому его надо включить). В нём и скилл, и команда `hermes field-notes`,
которая публикует закреплённый дашборд:

```bash
hermes plugins install itpartypattaya/hermes-field-notes
hermes plugins enable hermes-field-notes
```

Или один скилл, без закреплённого дашборда. Заметки, проверка патчей и алерты работают так же, только адрес алертов
укажите сами: `install_cron.py --deliver telegram`. Спросить у Hermes домашний канал один скилл не может:

```bash
hermes skills install itpartypattaya/hermes-field-notes/skills/hermes-field-notes
```

**Переход со скилла (1.4 и старше) на плагин:** включив плагин, уберите старую копию скилла, иначе агент видит
два скилла с одним именем, и один из них — со старым кодом: `hermes skills uninstall hermes-field-notes`, а если
копировали руками — удалите `~/.hermes/skills/hermes-field-notes`. Заметки, `field-notes.json` и закреплённое
сообщение лежат отдельно и останутся. После этого запустите `install.py` плагина, как ниже.

Затем хранилище и конфиг, и проверка (у скилла без плагина скрипты лежат в
`~/.hermes/skills/hermes-field-notes/scripts/`):

```bash
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install.py
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install.py --check
```

Ежечасная проверка и дашборд — сначала поправьте `~/.hermes/field-notes.json`
(`dashboard.enabled`, `chat_id`, `thread_id`, `language: "ru"`, `timezone`), затем:

```bash
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install_cron.py --dry-run
python3 ~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/install_cron.py
```

Нужно: Hermes Agent ≥ 0.21.6 (скрипты проверены на 1.1.2, грабли — на 0.22.0), Python 3.11+, только стандартная библиотека.
Для проверки патчей ядро должно лежать каталогом; для `drift` — ещё и быть git-чекаутом,
а на сборке из `main` — с веткой `origin/main` внутри, иначе свои коммиты не отличить от коммитов Hermes.

## Как пользоваться

Просто просите агента: «что мы знаем про эту ошибку?», «запиши это», «патчи пережили апдейт?»,
«покажи дашборд». Или запускайте скрипт сами:

```bash
FN=~/.hermes/plugins/hermes-field-notes/skills/hermes-field-notes/scripts/fieldnotes.py
python3 $FN search "no_agent" "silent"
python3 $FN new cron-linger --area cron --title "Cron-воркер не стартует без linger"
python3 $FN new quota-auth --type patch --area gateway --title "429 показывается как ошибка авторизации"
python3 $FN index && python3 $FN lint
python3 $FN doctor
python3 $FN dashboard --format md
```

`--read-only` гарантирует: ни записи, ни сети (`tick`, точка входа cron, его не принимает).
Без `.git` версию ядра даёт его `install-stamp.json` (Docker, Nix, десктоп-приложение); для голой копии добавьте
`--core-version X.Y.Z` (её `pyproject.toml` не называет релиз).

![The life of one patch: a bugfix lives until the core fixes it; a customization stays local forever](docs/patch-lifecycle.png)

## Что на дашборде

Дашборд написан для владельца, а не для инженера. Первая строка — вердикт словами, она одна видна
в плашке закрепа: «всё в порядке», «слетело патчей: 1 — нужно переприменить» или «нужно посмотреть: …»,
плюс «вышел Hermes X», если есть новый релиз. Ниже — ядро (версия, релиз это или сборка из main, когда
установлено, насколько свежий main ушёл вперёд, правки ядра без описания), мои патчи группами «слетели /
не удалось проверить / уже исправлено в Hermes / работают» с описанием каждого простыми словами,
и заметки. Когда все патчи работают, их список свёрнут. Пустые строки не показываются.
Зачем каждая цифра — [`dashboard.md`](skills/hermes-field-notes/references/dashboard.md).

## Приватность и безопасность

- Заметки остаются на вашей машине (`$HERMES_HOME/field-notes/`), никуда не выгружаются.
- Сеть — Telegram Bot API, только при включённом дашборде и только в заданный чат (токен бота
  команда плагина `hermes field-notes` получает от Hermes, и только своего агента; скрипты его не видят, `.env` не читают и из
  окружения токен не берут), и публичный GitHub API без
  ключей: пара запросов раз в 12 часов, чтобы сравнить ядро с последним релизом (`upstream.check: false`
  выключает только эти запросы к GitHub).
- `dashboard.memory` (по умолчанию выключено) отправляет в этот чат два числа: сколько фактов в памяти агента и сколько
  из них новых за неделю. Их даёт `hermes holographic stats`; текстов фактов в ответе нет.
- В тексте для Telegram маскируется то, что похоже на секреты; заметка-патч с секретом видна там только по id,
  с предупреждением. Саму заметку назовёт `lint`.
- Запись — хранилище заметок, `$HERMES_HOME/cache/field-notes-state.json`, копия cron-скрипта в
  `$HERMES_HOME/scripts/` и cron-задача, если запустить `install_cron.py`. Ядро только читается.

## Тесты

```bash
python -m unittest discover -s tests
```

Только стандартная библиотека, без сети (Telegram подменён).

Вопросы и пулреквесты приветствуются.

## Автор

Антон Васьков — Telegram [@passone](https://t.me/passone), GitHub [itpartypattaya](https://github.com/itpartypattaya).

## Лицензия

[MIT](LICENSE)
