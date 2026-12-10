# Разработка и развёртывание MCUB

## Локальная проверка

Требуется Python **3.11 или новее**. CI проверяет 3.11 и 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r tests/requirements-dev.txt
python -m pip check
python -m ruff check .
python -m pytest
python scripts/update_system_module_hashes.py --check
bash scripts/check-wheel.sh
```

Для основных зависимостей используйте `requirements.in`. После изменения
зависимостей обновите lock-файл командой `bash scripts/compile-requirements.sh`
с Python 3.11. При изменении встроенного модуля обновите его хеш командой
`python scripts/update_system_module_hashes.py`.

Проверка wheel собирает sdist и wheel, устанавливает wheel во временное
окружение и проверяет запуск CLI, переводы и веб-файлы вне папки репозитория.
Тесты не требуют входа в реальный Telegram-аккаунт.

## Docker

```bash
docker compose up --build -d
docker compose logs -f mcub
```

Панель по умолчанию доступна только на <http://127.0.0.1:8080>. На удалённом
сервере используйте SSH-перенаправление порта, а не публикацию панели настройки
в интернет. Контейнер запускается без прав root. Конфигурация, сессии,
локальная БД и пользовательские модули хранятся в именованном томе `mcub-data`
(внутри контейнера — `/app/data`). `docker compose down` оставляет том;
`docker compose down -v` его удаляет.

**При переходе со старого Docker-конфига:** не удаляйте старый контейнер и его
данные до проверки новой установки. Остановите его, сделайте копии
`/app/config.json`, каталога `~/.MCUB` пользователя процесса и, если имеются,
`/app/modules_loaded` и сессий в `/app`. Перенесите их в корень нового тома,
сохраняя имена и структуру (`config.json`, `.MCUB/`, `modules_loaded/`), и
выдайте права владельца пользователю `mcub` внутри нового контейнера. Если
ранее указывался отдельный `db_file`, перенесите и этот файл и проверьте путь.
Не публикуйте эти файлы и не добавляйте их в Git.
