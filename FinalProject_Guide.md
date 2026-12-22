# Финальный проект DevOps — пошаговая инструкция

**Проект:** гостевая книга (Guestbook) — Flask + PostgreSQL в AKS, сборка в GitHub Actions, выкатка через Argo CD, мониторинг Prometheus + Grafana + Loki + Alloy + Alertmanager.

**Для кого:** студент курса, хост — Windows 11 с Docker Desktop, терминал — PowerShell 7.

Делаем только обязательную часть задания и самым простым способом. Дополнительные задания не трогаем.

## Как читать эту инструкцию

- Все команды написаны для **PowerShell**. Запускай их из корня проекта `C:\Users\avila\devops\devops-final-project`, если не сказано иначе.
- Символ <code>`</code> (обратная кавычка) в конце строки — это перенос длинной команды в PowerShell. После него **не должно быть пробелов**.
- После каждого шага есть блок **«Проверка»**. Не иди дальше, пока проверка не проходит.
- Блок **«Если не работает»** — типичные ошибки и что с ними делать.
- Код файлов лучше копировать из файла `FinalProject_Guide.md` (лежит рядом с этим PDF): при копировании из PDF часто теряются отступы, а для YAML это критично.
- Все файлы из этой инструкции я проверил на твоём компьютере: приложение собрано и запущено в Docker, чарт прошёл `helm lint`, Terraform прошёл `terraform validate`, конфиги мониторинга отрендерены с указанными версиями чартов. В облаке я ничего не создавал — это твоя часть работы.

### Что мы строим

| Часть задания | Наше решение | Почему так |
|---|---|---|
| Приложение | Flask: страница с формой, сообщения сохраняются в базу | Минимум кода, Python был на курсе |
| Хранилище | PostgreSQL в кластере (StatefulSet + диск PVC) | Не нужны лишние ресурсы Azure |
| Реестр | GHCR (`ghcr.io`) | Pipeline входит встроенным `GITHUB_TOKEN`, свои токены не нужны |
| Тег образа | Первые 7 символов SHA коммита | По тегу видно, из какого коммита собран образ |
| Инфраструктура | Terraform: группа ресурсов + AKS (1 узел `Standard_B2as_v2`, East US) | Требование задания |
| State | Azure Blob Storage | Требование: state не в репозитории |
| Выкатка | Pipeline пишет тег в `values.yaml`, Argo CD выкатывает | Как на занятии 35 |
| Секреты | Kubernetes Secret создаётся командой `kubectl`, в git его нет | Самый простой разрешённый способ |
| Мониторинг | kube-prometheus-stack, Loki, Alloy — три Helm-чарта | Стандартный набор |

### Имена, которые используются дальше

Подписка Azure общая с другими студентами, поэтому во всех именах есть `avi`.

| Что | Значение |
|---|---|
| Папка проекта | `C:\Users\avila\devops\devops-final-project` |
| GitHub-репозиторий | `nyurkadu/devops-final-project` (публичный) |
| Образ | `ghcr.io/nyurkadu/devops-final-project` |
| Тег первого собранного образа | `77bcd52` |
| Группа ресурсов для state | `rg-tfstate-avi` |
| Storage account для state | `tfstateavi31765` (контейнер `tfstate`) |
| Группа ресурсов проекта | `rg-finalproject-avi` |
| Кластер AKS | `aks-finalproject-avi` |
| Namespace приложения | `guestbook` |
| Namespace Argo CD | `argo-cd` |
| Namespace мониторинга | `monitoring` |

Если твой логин на GitHub не `nyurkadu` — замени его везде. Имя образа в GHCR должно быть **только маленькими буквами**.

### Порядок этапов

В задании чарт (этап 3) идёт раньше pipeline (этап 4). Я немного поменял порядок: сначала делаем половину pipeline — сборку образа. Тогда для установки чарта уже есть образ в реестре, и не нужно создавать личный токен для ручного `docker push`.

| Этап | Что делаем | Что видно в конце |
|---|---|---|
| 0 | Подготовка | Инструменты работают, пустой репозиторий создан |
| 1 | Приложение и Dockerfile | Страница открывается из контейнера, данные сохраняются |
| 2 | GitHub и сборка образа | После push образ с тегом-SHA лежит в GHCR |
| 3 | Terraform | `kubectl get nodes` показывает узел в Azure |
| 4 | Helm-чарт | Приложение установлено руками, открывается по адресу из облака |
| 5 | Argo CD и выкатка | Правка в коде после push сама доезжает до страницы |
| 6 | Мониторинг и логи | Дашборд показывает приложение, в логах находится твой запрос |
| 7 | README и репетиция | Проект поднят с нуля по твоей инструкции |
| 8 | Подготовка к защите | Сценарий показа и ответы на вопросы |

### Итоговая структура репозитория

```text
devops-final-project/
├── .github/workflows/ci.yaml      # pipeline
├── app/                           # приложение
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── templates/index.html
│   └── static/style.css, app.js
├── terraform/                     # инфраструктура
│   ├── versions.tf, variables.tf, main.tf, outputs.tf
├── chart/guestbook/               # Helm-чарт
│   ├── Chart.yaml, values.yaml
│   └── templates/deployment.yaml, service.yaml, postgres.yaml
├── argocd/                        # Argo CD
│   ├── values-argocd.yaml
│   └── guestbook.yaml
├── monitoring/                    # настройки чартов мониторинга
│   ├── values-prometheus.yaml, values-loki.yaml, values-alloy.yaml
│   └── guestbook-dashboard.json
├── .gitignore
└── README.md
```

## Этап 0. Подготовка

### Шаг 0.1. Проверить инструменты

Всё нужное у тебя уже установлено. Убедись, что всё отвечает:

```powershell
docker version --format '{{.Server.Version}}'
git --version
az version --query '\"azure-cli\"' -o tsv
terraform version
kubectl version --client
helm version --short
```

Разбор команд:

- `docker version --format '{{.Server.Version}}'` — `--format` выводит только одно поле (версию сервера). Если сервер не запущен, будет ошибка — так мы сразу проверяем, что Docker Desktop работает.
- `git --version`, `terraform version`, `helm version --short` — печатают версию; `--short` — короткий вид в одну строку.
- `az version --query '\"azure-cli\"' -o tsv` — `--query` выбирает одно поле из ответа (язык запросов JMESPath), `-o tsv` (output) печатает его простым текстом без кавычек и JSON.
- `kubectl version --client` — `--client` показывает только версию самой программы и не пытается подключиться к кластеру (его ещё нет).

**Проверка:** каждая команда печатает номер версии, а не ошибку.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| `failed to connect to the docker API` | Docker Desktop не запущен. Запусти его из меню «Пуск» и подожди, пока значок в трее перестанет мигать. |
| `terraform: The term is not recognized` | Открой новое окно PowerShell. Terraform у тебя лежит в `C:\Users\avila\devops\Terraform` — эта папка должна быть в переменной PATH. |
| Команда `az` долго думает | Это нормально, первая команда `az` в новом окне бывает медленной. |

### Шаг 0.2. Войти в Azure

```powershell
az login
az account show --query "{subscription:name, user:user.name, state:state}" -o table
```

Разбор команд:

- `az login` — открывает браузер для входа. После входа терминал запоминает тебя.
- `az account show` — показывает подписку, с которой сейчас работает `az`.
- `--query "{subscription:name, user:user.name, state:state}"` — оставить в ответе только три поля и дать им короткие имена.
- `-o table` — вывести таблицей.

**Проверка:** в таблице подписка курса (`DevOps test`), твой пользователь и состояние `Enabled`.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| Показана не та подписка | `az account list -o table`, затем `az account set --subscription "<имя или id>"`. |
| Браузер не открылся | `az login --use-device-code` — команда напечатает код, который нужно ввести на странице https://microsoft.com/devicelogin. |

### Шаг 0.3. Создать папку проекта и репозиторий

Папку делаем **рядом** с `CloudLessons`, а не внутри: `CloudLessons` — уже git-репозиторий, а вкладывать один репозиторий в другой нельзя.

```powershell
New-Item -ItemType Directory C:\Users\avila\devops\devops-final-project
Set-Location C:\Users\avila\devops\devops-final-project
git init -b main
```

Разбор команд:

- `New-Item -ItemType Directory <путь>` — создать папку. `-ItemType Directory` говорит, что создаём папку, а не файл.
- `Set-Location <путь>` — перейти в папку (то же, что `cd`).
- `git init -b main` — создать в папке пустой git-репозиторий. `-b main` (branch) сразу называет основную ветку `main`: именно на эту ветку будет реагировать pipeline.

Теперь создай репозиторий на GitHub:

1. Открой https://github.com/new.
2. **Repository name:** `devops-final-project`.
3. Видимость — **Public** (тогда Argo CD читает его без пароля, а преподаватель — без приглашения).
4. Галочки *Add a README*, *.gitignore*, *license* **не ставь** — репозиторий должен быть пустым.
5. Нажми **Create repository**.

Привяжи локальную папку к репозиторию:

```powershell
git remote add origin https://github.com/nyurkadu/devops-final-project.git
git remote -v
```

Разбор команд:

- `git remote add origin <адрес>` — запомнить адрес удалённого репозитория под именем `origin` (общепринятое имя для «главного» удалённого репозитория).
- `git remote -v` — показать сохранённые адреса; `-v` (verbose) выводит и сами URL.

### Шаг 0.4. Создать .gitignore

Создай в корне проекта файл `.gitignore`. Он перечисляет файлы, которые git не должен замечать — в первую очередь state Terraform и локальные секреты.

```text
# Terraform: local cache and state must never get into git
.terraform/
*.tfstate
*.tfstate.*
*.tfvars

# Python
__pycache__/
*.pyc

# Local secrets and kubeconfig files
.env
kubeconfig*
```

**Проверка:**

```powershell
git status
```

Вывод: `On branch main`, `No commits yet` и в списке неотслеживаемых файлов только `.gitignore`. Команда `git remote -v` показывает две строки с твоим адресом.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| `error: remote origin already exists` | Адрес уже добавлен. Исправить: `git remote set-url origin <правильный адрес>`. |
| Ветка называется `master` | `git branch -M main` — переименовать текущую ветку в `main` (`-M` — переименовать, даже если такое имя уже есть). |

## Этап 1. Приложение и Dockerfile

**Цель этапа:** страница открывается из контейнера на твоей машине, данные сохраняются.

### Шаг 1.1. Создать папки

```powershell
New-Item -ItemType Directory -Force app\templates, app\static
```

- `-Force` — не выдавать ошибку, если папка уже есть, и создать промежуточные папки (`app`).
- Через запятую перечислены две папки — они создаются одной командой.

### Шаг 1.2. Backend: app\app.py

```python
import logging
import os
import time

import psycopg2
from flask import Flask, jsonify, render_template, request

# Logs go to the container output (stdout/stderr). Alloy picks them up from there.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("guestbook")

app = Flask(__name__)


def get_conn():
    # All connection settings come from environment variables.
    # In Kubernetes the user and password come from a Secret.
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def query(sql, params=None, fetch=False) -> list[tuple]:
    # Returns the rows when fetch=True, otherwise an empty list.
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:  # "with conn" commits the transaction
            cur.execute(sql, params)
            return cur.fetchall() if fetch else []
    finally:
        conn.close()


def init_db():
    # The database may start later than the app, so we retry for about a minute.
    for attempt in range(1, 31):
        try:
            query(
                "CREATE TABLE IF NOT EXISTS messages ("
                "id SERIAL PRIMARY KEY, "
                "name TEXT NOT NULL, "
                "text TEXT NOT NULL, "
                "created_at TIMESTAMP NOT NULL DEFAULT now())"
            )
            log.info("database is ready")
            return
        except psycopg2.OperationalError as err:
            log.warning("database is not ready, attempt %d/30: %s", attempt, str(err).strip())
            time.sleep(2)
    raise RuntimeError("database is not reachable")


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    # Kubernetes calls this address to check that the process is alive.
    return jsonify(status="ok")


@app.get("/api/messages")
def list_messages():
    rows = query(
        "SELECT name, text, created_at FROM messages ORDER BY id DESC LIMIT 50",
        fetch=True,
    )
    return jsonify(
        [{"name": r[0], "text": r[1], "created_at": r[2].strftime("%Y-%m-%d %H:%M:%S")} for r in rows]
    )


@app.post("/api/messages")
def add_message():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:50]
    text = str(data.get("text", "")).strip()[:500]
    if not name or not text:
        return jsonify(error="name and text are required"), 400
    query("INSERT INTO messages (name, text) VALUES (%s, %s)", (name, text))
    log.info("new message saved: name=%s text=%s", name, text)
    return jsonify(status="saved"), 201


init_db()
```

Что здесь важно понимать (об этом спросят на защите):

- **Настройки подключения к базе** берутся из переменных окружения (`DB_HOST`, `DB_USER`, `DB_PASSWORD`...). В коде нет ни адресов, ни паролей — один и тот же образ работает и локально, и в кластере.
- **`/health`** отвечает `{"status":"ok"}`. Kubernetes будет опрашивать этот адрес. Он намеренно **не ходит в базу**: если база ненадолго недоступна, Kubernetes не должен из-за этого перезапускать исправный backend.
- **`init_db()`** создаёт таблицу при старте и до 30 раз ждёт базу: в кластере backend может запуститься раньше PostgreSQL.
- **`log.info("new message saved ...")`** — эту строку ты потом найдёшь в Loki.
- В запросах используются параметры `%s`, а не склейка строк — это защита от SQL-инъекций.

### Шаг 1.3. Зависимости: app\requirements.txt

```text
Flask==3.1.3
gunicorn==23.0.0
psycopg2-binary==2.9.13
```

- `flask` — веб-фреймворк; `gunicorn` — сервер, который запускает Flask в контейнере (встроенный сервер Flask только для разработки); `psycopg2-binary` — драйвер PostgreSQL.
- Версии указаны точно (`==`), чтобы сборка сегодня и через месяц давала один и тот же результат.
- Все три строки обязательны. Без `gunicorn` образ соберётся, но контейнер не запустится: `exec: "gunicorn": executable file not found in $PATH`, статус контейнера — `Created`, а `http://localhost:8000` не открывается.

#### Локальное окружение для редактора (необязательно)

Чтобы VS Code не подчёркивал импорты `flask` и `psycopg2`, нужен виртуальный env с зависимостями. Он используется только редактором и `mypy`; в образ не попадает.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

- `requirements-dev.txt` (в корне проекта) подключает `app/requirements.txt` и добавляет `types-psycopg2` и `mypy` — они нужны только для проверки типов.
- Интерпретатор `.venv` уже указан в `.vscode\settings.json`. Если ошибки остались — `Ctrl+Shift+P` → **Python: Select Interpreter** → `.venv`.
- Проверка типов: `python -m mypy app\app.py` — должно быть `Success: no issues found`.
- Папка `.venv` в git не попадает (она в `.gitignore`).

### Шаг 1.4. Страница: три файла

`app\templates\index.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Guestbook</title>
  <link rel="stylesheet" href="/static/style.css">
</head>
<body>
  <main>
    <h1>Guestbook v1</h1>

    <form id="form">
      <input id="name" placeholder="Your name" maxlength="50" required>
      <input id="text" placeholder="Your message" maxlength="500" required>
      <button type="submit">Send</button>
    </form>

    <p id="status"></p>
    <ul id="messages"></ul>
  </main>
  <script src="/static/app.js"></script>
</body>
</html>
```

`app\static\style.css`:

```css
body {
  font-family: Arial, sans-serif;
  background: #f2f4f8;
  margin: 0;
}

main {
  max-width: 600px;
  margin: 40px auto;
  background: white;
  padding: 24px;
  border-radius: 8px;
}

form {
  display: flex;
  gap: 8px;
}

input {
  flex: 1;
  padding: 8px;
}

button {
  padding: 8px 16px;
  cursor: pointer;
}

li {
  padding: 6px 0;
  border-bottom: 1px solid #ddd;
}

small {
  color: #777;
}
```

`app\static\app.js`:

```javascript
const form = document.getElementById("form");
const statusLine = document.getElementById("status");
const list = document.getElementById("messages");

// Read all messages from the backend and show them on the page.
async function loadMessages() {
  const response = await fetch("/api/messages");
  const messages = await response.json();
  list.innerHTML = "";
  for (const m of messages) {
    const li = document.createElement("li");
    li.textContent = m.name + ": " + m.text + " ";
    const time = document.createElement("small");
    time.textContent = "(" + m.created_at + ")";
    li.appendChild(time);
    list.appendChild(li);
  }
}

// Send the form to the backend without reloading the page.
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = {
    name: document.getElementById("name").value,
    text: document.getElementById("text").value,
  };
  const response = await fetch("/api/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.ok) {
    statusLine.textContent = "Saved!";
    document.getElementById("text").value = "";
    loadMessages();
  } else {
    statusLine.textContent = "Error: " + response.status;
  }
});

loadMessages();
```

Как это работает: форма не перезагружает страницу. JavaScript отправляет `POST /api/messages` с JSON, backend пишет строку в базу, после ответа JavaScript запрашивает `GET /api/messages` и перерисовывает список. Это и есть цепочка «Пользователь» из задания.

### Шаг 1.5. Dockerfile

`app\Dockerfile`:

```dockerfile
FROM python:3.12-slim

# Print logs immediately, without buffering
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies first: this layer is cached while requirements.txt does not change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--access-logfile", "-", "app:app"]
```

Разбор по строкам:

| Строка | Что делает |
|---|---|
| `FROM python:3.12-slim` | Базовый образ: Python 3.12 в уменьшенном варианте Debian. |
| `ENV PYTHONUNBUFFERED=1` | Python печатает логи сразу, а не копит их в буфере — иначе логи появлялись бы с задержкой. |
| `WORKDIR /app` | Рабочая папка внутри образа. Все следующие команды выполняются в ней. |
| `COPY requirements.txt .` | Копируем **только** список зависимостей. |
| `RUN pip install --no-cache-dir -r requirements.txt` | Ставим зависимости. `-r` — читать список из файла; `--no-cache-dir` — не сохранять кэш pip, образ получается меньше. |
| `COPY . .` | Копируем остальной код. Он меняется часто, поэтому идёт после установки зависимостей: слой с зависимостями берётся из кэша, и сборка занимает секунды. |
| `EXPOSE 8000` | Документация: приложение слушает порт 8000. Сам порт не открывает. |
| `CMD [...]` | Команда запуска контейнера (см. ниже). |

Разбор команды запуска `gunicorn`:

- `--bind 0.0.0.0:8000` — слушать порт 8000 на всех сетевых интерфейсах. С `127.0.0.1` приложение было бы недоступно снаружи контейнера.
- `--workers 1` — один рабочий процесс. Приложение маленькое; к тому же при одном процессе таблица создаётся один раз, без гонки.
- `--threads 4` — четыре потока в процессе, чтобы обрабатывать несколько запросов одновременно (например, запрос пользователя и проверку `/health`).
- `--access-logfile -` — писать журнал HTTP-запросов; `-` означает «в стандартный вывод», откуда его заберёт Docker, а потом Alloy.
- `app:app` — «в файле `app.py` взять объект `app`».

`app\.dockerignore` — файлы, которые не нужно копировать в образ:

```text
__pycache__/
*.pyc
Dockerfile
.dockerignore
```

### Шаг 1.6. Запустить локально

Нужны два контейнера: база и приложение. Чтобы они видели друг друга по имени, создаём общую сеть.

```powershell
docker network create guestbook-net
```

- `docker network create <имя>` — создать виртуальную сеть. Контейнеры в одной такой сети находят друг друга по имени контейнера.

```powershell
docker run -d --name guestbook-db `
  --network guestbook-net `
  -e POSTGRES_USER=guestbook `
  -e POSTGRES_PASSWORD=localpass `
  -e POSTGRES_DB=guestbook `
  -v guestbook-data:/var/lib/postgresql/data `
  postgres:16-alpine
```

Разбор команды:

- `docker run` — создать и запустить контейнер.
- `-d` (detached) — в фоне, терминал остаётся свободным.
- `--name guestbook-db` — имя контейнера. По этому же имени его найдёт приложение.
- `--network guestbook-net` — подключить к нашей сети.
- `-e ИМЯ=значение` (environment) — переменная окружения внутри контейнера. Образ `postgres` при первом запуске создаёт пользователя (`POSTGRES_USER`), пароль (`POSTGRES_PASSWORD`) и базу (`POSTGRES_DB`).
- `-v guestbook-data:/var/lib/postgresql/data` (volume) — том Docker с именем `guestbook-data` подключается в папку, где PostgreSQL хранит данные. Контейнер можно удалить — данные в томе останутся.
- `postgres:16-alpine` — образ и тег: PostgreSQL 16 на маленьком Alpine Linux.

Пароль `localpass` — только для локальной проверки. Он нигде не сохраняется в файлах проекта.

```powershell
docker build -t guestbook:local ./app
```

- `docker build` — собрать образ по Dockerfile.
- `-t guestbook:local` (tag) — имя образа `guestbook` и тег `local`.
- `./app` — контекст сборки: папка, в которой лежит Dockerfile и файлы для `COPY`.

```powershell
docker run -d --name guestbook-app `
  --network guestbook-net `
  -p 8000:8000 `
  -e DB_HOST=guestbook-db `
  -e DB_NAME=guestbook `
  -e DB_USER=guestbook `
  -e DB_PASSWORD=localpass `
  guestbook:local
```

- `-p 8000:8000` (publish) — порт 8000 твоего компьютера пробрасывается на порт 8000 контейнера. Формат: `порт_хоста:порт_контейнера`.
- `-e DB_HOST=guestbook-db` — адрес базы: имя контейнера с PostgreSQL.
- Остальные `-e` — имя базы, пользователь и пароль, те же, что заданы для PostgreSQL.

### Проверка этапа 1

1. Открой http://localhost:8000 — видна страница **Guestbook v1** с формой.
2. Введи имя и сообщение, нажми **Send** — появилось `Saved!`, сообщение в списке.
3. Обнови страницу (F5) — сообщение на месте.
4. Проверь `/health` и логи:

```powershell
Invoke-RestMethod http://localhost:8000/health
docker logs guestbook-app --tail 10
```

- `Invoke-RestMethod <адрес>` — сделать HTTP-запрос и показать ответ. Ожидаем `status : ok`.
- `docker logs <контейнер>` — показать вывод контейнера. `--tail 10` — только последние 10 строк. Среди них должна быть строка `new message saved: name=... text=...`.

5. Главная проверка — данные переживают **удаление** контейнера приложения:

```powershell
docker rm -f guestbook-app
```

- `docker rm` — удалить контейнер; `-f` (force) — даже если он работает.

Теперь запусти контейнер приложения заново — той же командой, что и в шаге 1.6:

```powershell
docker run -d --name guestbook-app `
  --network guestbook-net `
  -p 8000:8000 `
  -e DB_HOST=guestbook-db `
  -e DB_NAME=guestbook `
  -e DB_USER=guestbook `
  -e DB_PASSWORD=localpass `
  guestbook:local
```

- Запускать нужно **только приложение**. Контейнер базы `guestbook-db` мы не удаляли, он продолжает работать. Если повторить команду `docker run ... postgres:16-alpine`, Docker ответит `Conflict. The container name "/guestbook-db" is already in use` — это не поломка, просто пропусти эту команду.
- Образ пересобирать не нужно: `guestbook:local` уже собран, новый контейнер создаётся из него за секунду.
- Проверь, что работают оба контейнера: `docker ps --filter name=guestbook` — в списке `guestbook-app` и `guestbook-db` со статусом `Up`.

Открой `http://localhost:8000` — сообщения на месте, потому что они лежат в базе (в томе `guestbook-data`), а не в контейнере приложения. Удалённый контейнер приложения не хранил ничего, кроме самого процесса.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| Страница не открывается | `docker ps -a` (`-a` — показать и остановленные контейнеры). Если у `guestbook-app` статус `Exited` — смотри `docker logs guestbook-app`. |
| В логах `database is not ready` много раз, потом `database is not reachable` | Приложение не видит базу. Проверь, что оба контейнера запущены с `--network guestbook-net`, а `DB_HOST` совпадает с именем контейнера базы. |
| В логах `password authentication failed` | Пароль в `DB_PASSWORD` не совпадает с `POSTGRES_PASSWORD`. Если ты менял пароль после первого запуска — старый остался в томе: `docker rm -f guestbook-db`, `docker volume rm guestbook-data` и запусти базу заново. |
| Контейнер `guestbook-app` в статусе `Created`, в `docker inspect` ошибка `"gunicorn": executable file not found` | В `app\requirements.txt` нет `gunicorn`. Добавь строку из шага 1.3, пересобери образ (`docker build -t guestbook:local ./app`), удали контейнер (`docker rm guestbook-app`) и запусти его заново. |
| `port is already allocated` | Порт 8000 занят. Используй другой порт хоста: `-p 8001:8000` и открывай http://localhost:8001. |
| `The container name ... is already in use` | Контейнер с таким именем уже есть: `docker rm -f <имя>` и повтори. |
| Изменил код, а страница старая | Образ нужно пересобрать: `docker build ...`, затем `docker rm -f guestbook-app` и `docker run ...` заново. В браузере — Ctrl+F5. |

### Уборка после этапа 1

```powershell
docker rm -f guestbook-app guestbook-db
docker network rm guestbook-net
docker volume rm guestbook-data
```

- `docker network rm`, `docker volume rm` — удалить сеть и том. Том удаляем осознанно: вместе с ним исчезают тестовые данные.

## Этап 2. GitHub и сборка образа

**Цель этапа:** после `git push` GitHub Actions сам собирает образ и кладёт его в GHCR с тегом из SHA коммита.

### Шаг 2.1. Создать workflow

```powershell
New-Item -ItemType Directory -Force .github\workflows
```

Создай файл `.github\workflows\ci.yaml`. Это **первая версия** — только сборка. Шаг выкатки добавим на этапе 5.

```yaml
name: build-and-deploy

on:
  push:
    branches: [main]
    paths:
      - "app/**"
      - ".github/workflows/ci.yaml"

permissions:
  contents: write   # the pipeline commits the new tag to values.yaml
  packages: write   # the pipeline pushes the image to GHCR

env:
  IMAGE: ghcr.io/${{ github.repository }}

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v7

      - name: Make image tag from commit SHA
        run: echo "TAG=${GITHUB_SHA::7}" >> "$GITHUB_ENV"

      - name: Log in to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push image
        uses: docker/build-push-action@v7
        with:
          context: ./app
          push: true
          tags: ${{ env.IMAGE }}:${{ env.TAG }}
```

Разбор файла:

| Часть | Что делает |
|---|---|
| `name` | Имя pipeline на вкладке Actions. |
| `on: push: branches: [main]` | Запускать при push в ветку `main`. |
| `paths:` | ...но только если изменились файлы в `app/` или сам workflow. Правка README или чарта не пересобирает образ. |
| `permissions: packages: write` | Разрешить встроенному токену публиковать образы в GHCR. |
| `permissions: contents: write` | Разрешить токену делать коммиты в репозиторий. Понадобится на этапе 5. |
| `env: IMAGE` | Имя образа: `ghcr.io/` + `владелец/репозиторий`. `${{ github.repository }}` GitHub подставляет сам. |
| `runs-on: ubuntu-latest` | Задание выполняется на временной виртуальной машине GitHub с Ubuntu. |
| `actions/checkout@v7` | Скачать код репозитория на эту машину. |
| `echo "TAG=${GITHUB_SHA::7}" >> "$GITHUB_ENV"` | `GITHUB_SHA` — полный SHA коммита; `${GITHUB_SHA::7}` — его первые 7 символов. Запись в файл `$GITHUB_ENV` делает переменную `TAG` доступной следующим шагам. |
| `docker/login-action@v4` | Войти в реестр `ghcr.io`. Логин — `${{ github.actor }}` (кто запустил pipeline), пароль — `${{ secrets.GITHUB_TOKEN }}`. |
| `docker/build-push-action@v7` | Собрать образ из папки `./app` (`context`), отправить в реестр (`push: true`) под именем `IMAGE:TAG` (`tags`). |

Про секреты: `GITHUB_TOKEN` — это секрет из GitHub Secrets, который GitHub **сам** создаёт на время каждого запуска. Он живёт несколько минут и нигде не записан. Своих токенов в репозитории нет — требование «pipeline берёт секреты из GitHub Secrets» выполнено.

### Шаг 2.2. Первый коммит и push

```powershell
git add .
git status
git commit -m "Add guestbook app, Dockerfile and CI workflow"
git push -u origin main
```

Разбор команд:

- `git add .` — подготовить к коммиту все новые и изменённые файлы в текущей папке (`.`).
- `git status` — посмотреть, что попадёт в коммит. **Привычка перед каждым коммитом:** убедись, что в списке нет файлов с паролями.
- `git commit -m "..."` — сохранить коммит; `-m` (message) — текст сообщения.
- `git push -u origin main` — отправить ветку `main` в репозиторий `origin`. `-u` (upstream) запоминает эту связку, дальше достаточно писать просто `git push`.

При первом push Windows может открыть окно входа в GitHub — войди через браузер.

### Шаг 2.3. Сделать образ публичным

Образ в GHCR по умолчанию создаётся приватным, и кластер не сможет его скачать. Один раз меняем видимость:

1. Открой https://github.com/nyurkadu?tab=packages и выбери пакет `devops-final-project`.
2. Справа внизу **Package settings**.
3. В самом низу, в разделе **Danger Zone** → **Change visibility** → **Public** → подтверди, введя имя пакета.

Публичный образ — не нарушение требований: в образе только код, секретов в нём нет.

### Проверка этапа 2

1. На GitHub во вкладке **Actions** запуск `build-and-deploy` зелёный.
2. Узнай короткий SHA последнего коммита:

```powershell
git rev-parse --short=7 HEAD
```

- `git rev-parse HEAD` — напечатать SHA текущего коммита; `--short=7` — только первые 7 символов.

3. На странице пакета есть тег с **этим же** значением. Тега `latest` нет.
4. Образ скачивается без входа в реестр (подставь свой SHA):

```powershell
docker logout ghcr.io
docker pull ghcr.io/nyurkadu/devops-final-project:<SHA>
```

- `docker logout ghcr.io` — выйти из реестра, чтобы проверить именно анонимный доступ (как у кластера).
- `docker pull <образ>:<тег>` — скачать образ.

**Запиши этот SHA — он понадобится на этапе 4.**

**Если не работает:**

| Симптом | Что делать |
|---|---|
| Во вкладке Actions пусто | Файл лежит не там или назван иначе. Путь должен быть точно `.github/workflows/ci.yaml`. Ветка должна быть `main`. |
| `denied: installation not allowed to Create organization package` или `403` на шаге push образа | Проверь блок `permissions:` в workflow. Затем на GitHub: **Settings → Actions → General → Workflow permissions → Read and write permissions**. |
| `repository name must be lowercase` | В имени пользователя или репозитория есть большие буквы. Впиши имя образа в `env: IMAGE` вручную маленькими буквами. |
| `docker pull` отвечает `unauthorized` или `denied` | Пакет ещё приватный — повтори шаг 2.3. |
| `git push` отклонён: `refusing to allow ... to create or update workflow` | У сохранённого токена нет права `workflow`. Самое простое: `gh auth login` и выбрать вход через браузер, затем `gh auth setup-git`. |
| Сборка падает на `pip install` | Опечатка в `requirements.txt`. Сверь с шагом 1.3. |

## Этап 3. Terraform

**Цель этапа:** кластер в облаке создан кодом, `kubectl get nodes` показывает узел.

### Шаг 3.1. Создать хранилище для state

Terraform запоминает, что он создал, в файле state. По заданию этот файл хранится не в репозитории, а в удалённом backend — у нас это контейнер в Azure Storage.

Здесь есть «проблема курицы и яйца»: хранилище для state нельзя создать тем же Terraform, который в нём хранит state. Поэтому создаём его **один раз** тремя командами `az`. Оно живёт отдельно и не удаляется по `terraform destroy`.

Имя storage account должно быть уникальным во всём Azure: только маленькие буквы и цифры, от 3 до 24 символов. Придумай своё, например `tfstateavi` и несколько случайных цифр:

```powershell
$SA = "tfstateavi" + (Get-Random -Minimum 10000 -Maximum 99999)
$SA
```

- `$SA = ...` — переменная PowerShell. Она живёт, пока открыто это окно терминала.
- `Get-Random -Minimum 10000 -Maximum 99999` — случайное пятизначное число.
- Вторая строка печатает получившееся имя. **Запиши его** — оно понадобится в файле `versions.tf`.
- У тебя этот шаг уже выполнен, аккаунт называется **`tfstateavi31765`**. Заново его создавать не нужно. В новом окне терминала задай переменную так: `$SA = "tfstateavi31765"`.

```powershell
az group create --name rg-tfstate-avi --location eastus
```

- `az group create` — создать группу ресурсов (папку для ресурсов Azure).
- `--name rg-tfstate-avi` — имя группы.
- `--location eastus` — регион East US.

```powershell
az storage account create `
  --name $SA `
  --resource-group rg-tfstate-avi `
  --location eastus `
  --sku Standard_LRS `
  --min-tls-version TLS1_2 `
  --allow-blob-public-access false
```

- `az storage account create` — создать аккаунт хранения.
- `--name $SA` — имя из переменной.
- `--resource-group rg-tfstate-avi` — в какой группе создать.
- `--sku Standard_LRS` — самый дешёвый тариф: обычные диски, три копии в одном дата-центре.
- `--min-tls-version TLS1_2` — принимать подключения только по TLS 1.2 и новее. Без этого параметра аккаунт создаётся с минимальной версией `TLS1_0`, которая выведена из эксплуатации.
- `--allow-blob-public-access false` — запретить анонимный доступ к файлам. В state бывают чувствительные данные.
- Предупреждение `The --min-tls-version argument values TLS1_0 and TLS1_1 have been retired ...` Azure CLI печатает при каждом создании аккаунта. Это не ошибка: команда выполнена, если в ответе есть `"provisioningState": "Succeeded"`.

`tfstateavi31765` был создан ещё без `--min-tls-version`, поэтому у него осталась версия `TLS1_0`. Исправь это один раз:

```powershell
az storage account update `
  --name tfstateavi31765 `
  --resource-group rg-tfstate-avi `
  --min-tls-version TLS1_2
```

- `az storage account update` — изменить настройки существующего аккаунта. Данные и контейнер `tfstate` при этом не затрагиваются.
- Проверка: `az storage account show --name tfstateavi31765 --resource-group rg-tfstate-avi --query minimumTlsVersion -o tsv` — вывод `TLS1_2`.

```powershell
az storage container create `
  --name tfstate `
  --account-name $SA `
  --auth-mode key
```

- `az storage container create` — создать контейнер (папку для файлов) внутри аккаунта.
- `--name tfstate` — имя контейнера.
- `--account-name $SA` — в каком аккаунте.
- `--auth-mode key` — для доступа использовать ключ аккаунта; `az` сам получит его через твой вход.

**Проверка:**

```powershell
az storage container list --account-name $SA --auth-mode key --query "[].name" -o tsv
```

- `--query "[].name"` — из списка контейнеров взять только имена.

Вывод: `tfstate`.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| `The storage account named ... is already taken` | Имя занято кем-то в мире. Выполни строку с `Get-Random` ещё раз. |
| При создании контейнера длинное сообщение `There are no credentials provided in your command and environment...` | Это не ошибка, а справка: с `--auth-mode key` Azure CLI сам запросил ключ аккаунта через твой `az login`. Контейнер создан, если в конце есть `"created": true`. |
| `AuthorizationFailed` при создании группы | У твоего пользователя нет права создавать группы ресурсов. Спроси преподавателя, в какой группе тебе можно работать, и используй её имя вместо `rg-tfstate-avi` (и здесь, и в `versions.tf`). |
| `$SA` пустая | Ты открыл новое окно терминала. Задай заново: `$SA = "tfstateavi31765"`. |

### Шаг 3.2. Файлы Terraform

```powershell
New-Item -ItemType Directory -Force terraform
```

`terraform\versions.tf` — версии и backend. В `storage_account_name` стоит имя твоего storage account из шага 3.1 — `tfstateavi31765`. Если создашь хранилище заново с другим именем, поменяй его здесь.

```hcl
terraform {
  required_version = ">= 1.5"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }

  # Remote state: the file lives in Azure Blob Storage, not in the repository
  backend "azurerm" {
    resource_group_name  = "rg-tfstate-avi"
    storage_account_name = "tfstateavi31765"
    container_name       = "tfstate"
    key                  = "final-project.tfstate"
  }
}

provider "azurerm" {
  features {}
  # The subscription ID is read from the ARM_SUBSCRIPTION_ID environment variable
}
```

- `required_version` — минимальная версия Terraform.
- `required_providers` — какой плагин нужен: `azurerm` (Azure) версии 4.x. `~> 4.0` значит «любая 4.x, но не 5.0».
- `backend "azurerm"` — где лежит state: группа, аккаунт, контейнер и имя файла (`key`). В этом блоке нельзя использовать переменные, поэтому значения написаны прямо. Ключей доступа здесь нет: Terraform получает доступ через твой `az login`.
- `provider "azurerm"` с `features {}` — обязательный, пусть и пустой, блок настроек.

`terraform\variables.tf` — то, что может меняться:

```hcl
variable "prefix" {
  description = "Name prefix for all resources (the subscription is shared with other students)"
  type        = string
  default     = "finalproject-avi"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus"
}

variable "node_size" {
  description = "VM size of the cluster node"
  type        = string
  default     = "Standard_B2as_v2"
}
```

`terraform\main.tf` — сами ресурсы:

```hcl
resource "azurerm_resource_group" "rg" {
  name     = "rg-${var.prefix}"
  location = var.location
}

resource "azurerm_kubernetes_cluster" "aks" {
  name                = "aks-${var.prefix}"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  dns_prefix          = var.prefix
  sku_tier            = "Free"

  default_node_pool {
    name       = "default"
    node_count = 1
    vm_size    = var.node_size
  }

  identity {
    type = "SystemAssigned"
  }

  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
  }

  # "Manual" is the default: nodes come only from the node pool above.
  # Written out explicitly because the VS Code Terraform extension reports
  # a false "Too few blocks specified" error when the block is missing.
  node_provisioning_profile {
    mode = "Manual"
  }
}
```

Разбор `main.tf`:

| Строка | Что значит |
|---|---|
| `azurerm_resource_group` | Группа ресурсов `rg-finalproject-avi` в East US. |
| `azurerm_kubernetes_cluster` | Кластер AKS `aks-finalproject-avi`. |
| `location = azurerm_resource_group.rg.location` | Ссылка на другой ресурс. Так Terraform понимает порядок: сначала группа, потом кластер. |
| `dns_prefix` | Начало DNS-имени API-сервера кластера. |
| `sku_tier = "Free"` | Бесплатный управляющий слой (control plane). Платим только за узел. |
| `default_node_pool` | Группа узлов: **один** узел (`node_count = 1`) размера `Standard_B2as_v2` — как требует задание. Автомасштабирование не включаем. |
| `identity { type = "SystemAssigned" }` | Azure сам создаёт для кластера служебную учётную запись. Кластеру она нужна, чтобы создавать балансировщики и диски. Паролей при этом нет. |
| `network_profile` | Сеть: плагин Azure CNI в режиме overlay — поды получают адреса из отдельной внутренней сети. Это современный вариант по умолчанию. |
| `node_provisioning_profile { mode = "Manual" }` | Узлы берутся только из группы узлов выше, Azure не добавляет их сам (режим `Auto`). `Manual` — значение по умолчанию; блок записан явно, потому что без него расширение Terraform в VS Code показывает ложную ошибку `Too few blocks specified`. `terraform validate` проходит в обоих случаях. |

`terraform\outputs.tf` — что напечатать после создания:

```hcl
output "resource_group" {
  value = azurerm_resource_group.rg.name
}

output "cluster_name" {
  value = azurerm_kubernetes_cluster.aks.name
}
```

### Шаг 3.3. Создать кластер

Провайдеру `azurerm` версии 4 нужно явно знать ID подписки. Чтобы не писать его в файлы, передаём через переменную окружения:

```powershell
$env:ARM_SUBSCRIPTION_ID = (az account show --query id -o tsv)
```

- `$env:ИМЯ = ...` — переменная окружения для этого окна терминала.
- `az account show --query id -o tsv` — напечатать только ID текущей подписки.
- **Эту команду нужно повторять в каждом новом окне терминала перед работой с Terraform.**

```powershell
terraform -chdir=terraform init
```

- `-chdir=terraform` — выполнить команду так, как будто мы находимся в папке `terraform`. Позволяет не уходить из корня проекта.
- `init` — скачать плагин `azurerm` и подключиться к backend. Выполняется один раз (и после изменения блока `backend` или версий).
- Плагин у тебя уже скачан (`azurerm` 4.81.0, версия записана в `terraform\.terraform.lock.hcl`) командой `terraform -chdir=terraform init -backend=false` — она скачивает плагины, но не подключается к backend. Поэтому обычный `init` всё равно нужен: он подключит хранилище state. Ожидаемая строка в выводе: `Successfully configured the backend "azurerm"!`

```powershell
terraform -chdir=terraform fmt
terraform -chdir=terraform validate
terraform -chdir=terraform plan
```

- `fmt` — выровнять отступы в файлах по стандарту.
- `validate` — проверить синтаксис и имена полей. В облако не ходит.
- `plan` — показать, что Terraform **собирается** сделать, ничего не меняя. Ожидаем в конце: `Plan: 2 to add, 0 to change, 0 to destroy`.

```powershell
terraform -chdir=terraform apply
```

- `apply` — выполнить план. Terraform ещё раз покажет план и спросит подтверждение — введи `yes`. Создание кластера занимает 5–10 минут.

### Шаг 3.4. Подключить kubectl к кластеру

```powershell
az aks get-credentials `
  --resource-group rg-finalproject-avi `
  --name aks-finalproject-avi `
  --overwrite-existing
```

- `az aks get-credentials` — скачать данные для подключения к кластеру и записать их в файл `C:\Users\avila\.kube\config`.
- `--resource-group`, `--name` — группа и имя кластера (их же печатает `terraform output`).
- `--overwrite-existing` — заменить старую запись с таким же именем. Нужно после пересоздания кластера, иначе `kubectl` будет стучаться по старым данным.

Команда также переключает `kubectl` на новый кластер.

### Проверка этапа 3

```powershell
kubectl config current-context
kubectl get nodes -o wide
terraform -chdir=terraform output
az storage blob list --account-name tfstateavi31765 --container-name tfstate --auth-mode key --query "[].name" -o tsv
git status
```

- `kubectl config current-context` — к какому кластеру сейчас подключён `kubectl`. Ожидаем `aks-finalproject-avi`.
- `kubectl get nodes` — список узлов. `-o wide` добавляет столбцы с версией, IP и ОС. Ожидаем **один** узел в статусе `Ready`.
- `terraform output` — напечатать значения из `outputs.tf`.
- `az storage blob list ...` — список файлов в контейнере. Ожидаем `final-project.tfstate` — доказательство, что state лежит в облаке.
- `git status` — в списке файлов нет `.terraform/` и `*.tfstate` (их скрывает `.gitignore`).

У тебя на компьютере есть и другие кластеры (Docker Desktop, minikube). **Перед любой командой `kubectl` или `helm` проверяй контекст.** Переключиться: `kubectl config use-context <имя>`, список: `kubectl config get-contexts`.

Закоммить результат:

```powershell
git add terraform
git commit -m "Add Terraform for AKS"
git push
```

Файл `terraform/.terraform.lock.hcl` тоже попадает в коммит — это правильно: в нём записаны точные версии плагинов.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| `subscription ID could not be determined` | Не задана переменная `ARM_SUBSCRIPTION_ID` — выполни первую команду шага 3.3. |
| `Error: Failed to get existing workspaces` / ошибка 404 или 403 при `init` | Неправильное имя storage account, группы или контейнера в `versions.tf`. После исправления: `terraform -chdir=terraform init -reconfigure` (`-reconfigure` — забыть старые настройки backend). |
| `RequestDisallowedByPolicy` при `apply` | Сработало ограничение подписки курса. Проверь: `node_count = 1`, размер `Standard_B2as_v2`, регион `eastus`, автомасштабирование не включено. |
| `QuotaExceeded` или размер VM недоступен | В регионе закончилась квота на этот размер. Сообщи преподавателю — размер менять нельзя. |
| `AuthorizationFailed` | Нет прав на создание ресурсов — к преподавателю. |
| `Error acquiring the state lock` | Прошлый запуск был прерван, и блокировка осталась. `terraform -chdir=terraform force-unlock <ID из сообщения>`. Делай это, только если уверен, что другой `terraform` сейчас не работает. |
| `az login` истёк (`AADSTS...`, `token expired`) | `az login` заново. |
| `kubectl get nodes` показывает узел `minikube` или `docker-desktop` | Не тот контекст: `kubectl config use-context aks-finalproject-avi`. |

### Деньги: останавливай кластер

Между сеансами работы кластер нужно останавливать или удалять.

```powershell
az aks stop --resource-group rg-finalproject-avi --name aks-finalproject-avi
az aks start --resource-group rg-finalproject-avi --name aks-finalproject-avi
```

- `az aks stop` — выключить кластер: узел удаляется, за него не платим. Всё, что установлено в кластере, и диски с данными **сохраняются**.
- `az aks start` — включить обратно (несколько минут). Внешний IP приложения может измениться.

`terraform -chdir=terraform destroy` удаляет всё полностью, включая диск с базой. После него этапы 4–6 нужно пройти заново (список команд — в этапе 7). Хранилище state при этом остаётся.

#### За что платишь, когда кластер остановлен

`az aks stop` убирает только главную статью расходов — виртуальную машину узла. Часть ресурсов остаётся и продолжает стоить денег. Цены ниже — примерные, для региона East US; точные смотри в портале Azure, раздел **Cost Management**.

| Ресурс | Платишь при остановленном кластере? | Примерно |
|---|---|---|
| Виртуальная машина узла (`Standard_B2as_v2`) | Нет — в группе узлов 0 машин | $0 |
| Диск ОС узла (128 ГБ) | Нет — удаляется вместе с машиной | $0 |
| Управляющий слой AKS | Нет — тариф `Free` | $0 |
| Балансировщик `kubernetes` (Standard) | Да — оплата идёт за настроенные правила, а одно исходящее правило остаётся | около $18 в месяц |
| Публичный IP-адрес (Standard, статический) | Да | около $3,60 в месяц |
| Диски PVC (PostgreSQL и Loki) — появятся после этапов 4 и 6. Prometheus и Grafana с нашими настройками дисков не создают | Да — диски с данными сохраняются | зависит от размера |
| Storage account `tfstateavi31765` с файлом state | Да, но файл занимает десятки килобайт | меньше цента в месяц |
| Виртуальная сеть, группа безопасности, managed identity | Нет — бесплатны | $0 |

Итого остановленный кластер стоит примерно $20 в месяц, а после установки приложения и мониторинга — больше, из-за дисков.

Посмотреть, что осталось в Azure:

```powershell
az aks show --resource-group rg-finalproject-avi --name aks-finalproject-avi --query powerState.code -o tsv
az resource list --resource-group MC_rg-finalproject-avi_aks-finalproject-avi_eastus --query "[].{name:name, type:type}" -o table
```

- Первая команда печатает состояние кластера: `Stopped` или `Running`.
- `MC_rg-finalproject-avi_aks-finalproject-avi_eastus` — служебная группа ресурсов, которую AKS создаёт сам. В ней лежат узел, балансировщик, IP-адрес и диски.

#### Перерыв на несколько дней и дольше: удаляй кластер

Если не работаешь с проектом неделю, остановки мало — балансировщик и IP продолжают стоить денег. Удали кластер через Terraform. Останется только хранилище state, которое почти ничего не стоит.

Перед перерывом:

```powershell
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
terraform -chdir=terraform destroy
```

- Terraform покажет, что удалит (группу ресурсов и кластер), и спросит подтверждение — введи `yes`.
- Удаление занимает несколько минут. Запускать остановленный кластер перед этим не нужно.

Проверь, что ничего не осталось:

```powershell
az group list --query "[?contains(name, 'finalproject-avi')].name" -o tsv
```

- Пустой вывод — удалены и группа проекта, и служебная группа `MC_...`. Если `MC_...` ещё в списке, подожди несколько минут и повтори команду.

Когда возвращаешься к работе:

```powershell
$env:ARM_SUBSCRIPTION_ID = az account show --query id -o tsv
terraform -chdir=terraform apply
az aks get-credentials --resource-group rg-finalproject-avi --name aks-finalproject-avi --overwrite-existing
kubectl get nodes
```

- `apply` заново создаёт такой же кластер по твоему коду.
- `az aks get-credentials` обязателен: у нового кластера новые ключи доступа, старая запись в kubeconfig не подойдёт.
- Дальше повтори установку из этапов 4–6, которые уже успел пройти (список команд — в этапе 7).

Что удаление **не** затрагивает:

- код в репозитории и образы в GHCR;
- группу `rg-tfstate-avi` и storage account `tfstateavi31765`. **Не удаляй их:** в файле state записано, что создал Terraform, без него `apply` и `destroy` не работают.

Что теряется: всё, что установлено в кластере, и данные на дисках — сообщения гостевой книги, метрики и логи.

| Вариант | Сколько стоит простой | Что нужно при возвращении |
|---|---|---|
| `az aks stop` | около $20 в месяц плюс диски | `az aks start`, несколько минут |
| `terraform destroy` | меньше цента в месяц | `terraform apply` и повторная установка этапов 4–6 |

## Этап 4. Helm-чарт

**Цель этапа:** приложение установлено в кластер руками, страница открывается по адресу из облака.

### Шаг 4.1. Создать чарт

```powershell
New-Item -ItemType Directory -Force chart\guestbook\templates
```

Чарт пишем руками, без `helm create`: та команда создаёт десяток лишних файлов, которые потом трудно объяснять.

`chart\guestbook\Chart.yaml` — паспорт чарта:

```yaml
apiVersion: v2
name: guestbook
description: Guestbook backend (Flask) with PostgreSQL
type: application
version: 0.1.0
appVersion: "1.0"
icon: https://raw.githubusercontent.com/nyurkadu/devops-final-project/main/chart/guestbook/icon.svg
```

- `icon` — адрес картинки чарта. Поле необязательное: без него `helm lint` печатает `[INFO] Chart.yaml: icon is recommended` — это подсказка, а не ошибка. Сама картинка лежит в репозитории: `chart\guestbook\icon.svg`. Адрес начнёт открываться после `git push`.

`chart\guestbook\values.yaml` — всё, что может меняться. В `tag` стоит SHA из этапа 2 — тег первого образа, который собрал pipeline: `77bcd52`. Потом эту строку будет переписывать сам pipeline.

```yaml
# Number of backend pods
replicaCount: 1

image:
  repository: ghcr.io/nyurkadu/devops-final-project
  # The pipeline rewrites this line on every push (short commit SHA)
  tag: "77bcd52"

service:
  type: LoadBalancer
  port: 80          # port of the cloud load balancer
  targetPort: 8000  # port of the application inside the container

db:
  name: guestbook
  port: "5432"
  # Kubernetes Secret with keys DB_USER and DB_PASSWORD.
  # It is created by hand with kubectl and is NOT stored in git.
  secretName: guestbook-db

postgres:
  image: postgres:16-alpine
  storage: 1Gi

resources:
  requests:
    cpu: 50m
    memory: 64Mi
  limits:
    memory: 256Mi
```

`chart\guestbook\templates\deployment.yaml` — backend:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  labels:
    app: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: app
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          ports:
            - containerPort: {{ .Values.service.targetPort }}
          env:
            - name: DB_HOST
              value: {{ .Release.Name }}-postgres
            - name: DB_PORT
              value: {{ .Values.db.port | quote }}
            - name: DB_NAME
              value: {{ .Values.db.name }}
            - name: DB_USER
              valueFrom:
                secretKeyRef:
                  name: {{ .Values.db.secretName }}
                  key: DB_USER
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ .Values.db.secretName }}
                  key: DB_PASSWORD
          readinessProbe:
            httpGet:
              path: /health
              port: {{ .Values.service.targetPort }}
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: {{ .Values.service.targetPort }}
            initialDelaySeconds: 15
            periodSeconds: 20
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

Что здесь важно:

- `{{ .Release.Name }}` — имя релиза, которое мы дадим при установке (`guestbook`). `{{ .Values.... }}` — значения из `values.yaml`.
- `DB_HOST` — имя сервиса PostgreSQL (`guestbook-postgres`). Внутри кластера сервисы находят друг друга по имени.
- `DB_USER` и `DB_PASSWORD` приходят из Kubernetes Secret через `secretKeyRef`. В чарте только **имя** секрета, значений нет.
- `readinessProbe` (готовность): пока `/health` не отвечает, под не получает трафик от Service.
- `livenessProbe` (живость): если `/health` перестал отвечать, Kubernetes перезапускает контейнер.
- `initialDelaySeconds` — сколько ждать после старта до первой проверки, `periodSeconds` — как часто проверять.
- `resources`: `requests` — сколько ресурсов под просит у планировщика, `limits` — потолок памяти.
- `{{- toYaml .Values.resources | nindent 12 }}` — вставить блок из values как YAML с отступом 12 пробелов.

`chart\guestbook\templates\service.yaml` — вход в приложение:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}
spec:
  type: {{ .Values.service.type }}
  selector:
    app: {{ .Release.Name }}
  ports:
    - port: {{ .Values.service.port }}
      targetPort: {{ .Values.service.targetPort }}
```

Тип `LoadBalancer` заставляет Azure создать балансировщик с публичным IP. Он принимает запросы на порт 80 и передаёт их в под на порт 8000.

`chart\guestbook\templates\postgres.yaml` — база данных:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}-postgres
spec:
  selector:
    app: {{ .Release.Name }}-postgres
  ports:
    - port: 5432
      targetPort: 5432
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: {{ .Release.Name }}-postgres
spec:
  serviceName: {{ .Release.Name }}-postgres
  replicas: 1
  selector:
    matchLabels:
      app: {{ .Release.Name }}-postgres
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}-postgres
    spec:
      containers:
        - name: postgres
          image: {{ .Values.postgres.image }}
          ports:
            - containerPort: 5432
          env:
            - name: POSTGRES_DB
              value: {{ .Values.db.name }}
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: {{ .Values.db.secretName }}
                  key: DB_USER
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ .Values.db.secretName }}
                  key: DB_PASSWORD
            # A subfolder is required: a new cloud disk has a "lost+found" folder in its root
            - name: PGDATA
              value: /var/lib/postgresql/data/pgdata
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
    - apiVersion: v1
      kind: PersistentVolumeClaim
      metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: {{ .Values.postgres.storage }}
```

Что здесь важно:

- **StatefulSet**, а не Deployment: у пода постоянное имя (`guestbook-postgres-0`) и свой постоянный диск.
- `volumeClaimTemplates` — запрос диска (PVC) на 1 ГиБ. AKS сам создаёт Azure Disk. Под можно удалить — диск и данные останутся.
- Service для базы без `type` — значит `ClusterIP`: база доступна только внутри кластера, наружу не торчит.
- Пароль PostgreSQL берётся из **того же** секрета, что и у backend.

### Шаг 4.2. Создать секрет (вне git)

```powershell
kubectl create namespace guestbook
```

- `kubectl create namespace <имя>` — создать пространство имён: отдельную «папку» в кластере для объектов приложения.

```powershell
$pw = -join ((48..57) + (97..122) | Get-Random -Count 20 | ForEach-Object { [char]$_ })
kubectl -n guestbook create secret generic guestbook-db `
  --from-literal=DB_USER=guestbook `
  --from-literal=DB_PASSWORD=$pw
```

Разбор команд:

- Первая строка генерирует случайный пароль из 20 символов: `48..57` — коды цифр, `97..122` — коды маленьких латинских букв; `Get-Random -Count 20` выбирает 20 из них; `[char]` превращает код в символ; `-join` склеивает в строку. Знать этот пароль тебе не нужно — его знают только база и backend.
- `kubectl -n guestbook` — `-n` (namespace): в каком пространстве имён работать.
- `create secret generic guestbook-db` — создать секрет типа «обычный» (`generic` — произвольные пары ключ-значение) с именем `guestbook-db`.
- `--from-literal=КЛЮЧ=значение` — добавить в секрет пару, значение взять прямо из командной строки.

Секрет создан командой, и в git его нет — требование «Kubernetes Secret создаётся вне git» выполнено.

### Шаг 4.3. Проверить и установить чарт

```powershell
helm lint chart/guestbook
helm template guestbook chart/guestbook
```

- `helm lint <папка>` — проверить чарт на ошибки.
- `helm template <релиз> <папка>` — показать готовые манифесты, **не обращаясь к кластеру**. Просмотри вывод: в `image:` должен стоять твой образ с SHA.

```powershell
helm install guestbook chart/guestbook `
  --namespace guestbook `
  --wait --timeout 5m
```

- `helm install <релиз> <чарт>` — установить чарт. `guestbook` — имя релиза, `chart/guestbook` — путь к папке чарта.
- `--namespace guestbook` — в какое пространство имён.
- `--wait` — ждать, пока все поды станут готовы, а балансировщик получит IP.
- `--timeout 5m` — ждать не дольше 5 минут; иначе команда завершится ошибкой.

### Проверка этапа 4

```powershell
kubectl -n guestbook get pods,svc,pvc
```

- `get pods,svc,pvc` — показать сразу три вида объектов: поды, сервисы, запросы дисков.

Ожидаем: два пода (`guestbook-...` и `guestbook-postgres-0`) в статусе `Running` и `READY 1/1`; у сервиса `guestbook` в столбце `EXTERNAL-IP` стоит адрес; PVC в статусе `Bound`.

```powershell
kubectl -n guestbook get svc guestbook -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
```

- `-o jsonpath='...'` — вывести одно поле из объекта: внешний IP балансировщика.

1. Открой в браузере `http://<EXTERNAL-IP>` — та же страница, теперь из облака.
2. Отправь сообщение, обнови страницу — оно на месте.
3. Удали под backend и под базы — данные должны пережить и то, и другое:

```powershell
kubectl -n guestbook delete pod -l app=guestbook
kubectl -n guestbook delete pod guestbook-postgres-0
kubectl -n guestbook get pods -w
```

- `delete pod -l app=guestbook` — удалить поды с меткой `app=guestbook`; `-l` (label) — выбор по метке.
- `delete pod guestbook-postgres-0` — удалить под по имени.
- `get pods -w` — `-w` (watch): показывать изменения в реальном времени. Выход — Ctrl+C.

Kubernetes сам создаст новые поды. Через минуту обнови страницу — сообщения на месте.

Закоммить чарт:

```powershell
git add chart
git commit -m "Add Helm chart"
git push
```

Этот push **не** запускает pipeline: в `paths` указаны только `app/**` и сам workflow.

**Если не работает:**

| Симптом | Как посмотреть | Что делать |
|---|---|---|
| Под `ImagePullBackOff` или `ErrImagePull` | `kubectl -n guestbook describe pod <имя>` — причина в разделе Events внизу | Неверный тег в `values.yaml` или пакет в GHCR приватный (шаг 2.3). |
| Под `CreateContainerConfigError` | `kubectl -n guestbook describe pod <имя>` | Нет секрета `guestbook-db` или в нём не те ключи — повтори шаг 4.2. |
| Под backend `CrashLoopBackOff` | `kubectl -n guestbook logs deploy/guestbook` | Обычно база недоступна. Проверь под `guestbook-postgres-0` и его логи: `kubectl -n guestbook logs guestbook-postgres-0`. |
| В логах `password authentication failed` | — | Секрет пересоздан с новым паролем, а на диске база со старым. Удалить базу с диском: `kubectl -n guestbook delete statefulset guestbook-postgres`, затем `kubectl -n guestbook delete pvc data-guestbook-postgres-0`, затем `helm upgrade guestbook chart/guestbook -n guestbook`. **Данные пропадут.** |
| `EXTERNAL-IP` долго `<pending>` | `kubectl -n guestbook describe svc guestbook` | Подожди 2–3 минуты. Если в Events ошибка про квоту публичных IP — к преподавателю. |
| Под `Pending` | `kubectl -n guestbook describe pod <имя>` | Если `unbound PersistentVolumeClaim` — подожди минуту, диск создаётся. Если `Insufficient memory` — на узле что-то лишнее. |
| `helm install` завис и упал по таймауту | `kubectl -n guestbook get pods` | Найди проблемный под по таблице выше, исправь, затем `helm upgrade guestbook chart/guestbook -n guestbook --wait`. |
| `cannot re-use a name that is still in use` | `helm list -n guestbook` | Релиз уже есть. Используй `helm upgrade` вместо `helm install`. |

Полезные команды диагностики (пригодятся и на защите):

- `kubectl describe <вид> <имя>` — подробности об объекте и список событий.
- `kubectl logs <под>` — вывод контейнера. `deploy/guestbook` — «взять под из этого Deployment»; `--previous` — логи предыдущего, упавшего запуска; `-f` — следить в реальном времени.
- `kubectl -n guestbook get events --sort-by=.lastTimestamp` — все события в namespace по времени.

## Этап 5. Argo CD и автоматическая выкатка

**Цель этапа:** правка в коде после push сама доезжает до страницы.

Как это будет работать:

1. Ты делаешь `git push` с правкой в `app/`.
2. GitHub Actions собирает образ с тегом-SHA и кладёт его в GHCR.
3. Тот же pipeline записывает новый тег в `chart/guestbook/values.yaml` и коммитит.
4. Argo CD в кластере видит новый коммит и приводит кластер к тому, что записано в git.

Плюс такой схемы: у GitHub нет доступа к кластеру вообще. Кластер сам забирает изменения из git.

### Шаг 5.1. Удалить ручной релиз

На этапе 4 приложение ставил Helm. Теперь им будет управлять Argo CD. Чтобы у одних и тех же объектов не было двух хозяев, ручной релиз удаляем:

```powershell
helm uninstall guestbook --namespace guestbook
```

- `helm uninstall <релиз>` — удалить релиз и все объекты, которые он создал.

Секрет `guestbook-db` и диск с базой (PVC) при этом **остаются**: секрет создавал не Helm, а диски StatefulSet Helm не удаляет. Данные вернутся, когда Argo CD поставит приложение заново.

### Шаг 5.2. Установить Argo CD

Так же, как на занятии 35.

```powershell
New-Item -ItemType Directory -Force argocd
```

`argocd\values-argocd.yaml`:

```yaml
configs:
  params:
    server.insecure: true    # UI over plain HTTP, so no certificate warnings behind port-forward
dex:
  enabled: false             # no SSO, we log in as admin
notifications:
  enabled: false             # not needed in this project
```

```powershell
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update
helm upgrade --install argo-cd argo/argo-cd `
  --namespace argo-cd --create-namespace `
  -f argocd/values-argocd.yaml `
  --version 10.18.0 `
  --wait --timeout 10m
```

Разбор команд:

- `helm repo add <имя> <адрес>` — подключить хранилище чартов под именем `argo`.
- `helm repo update` — скачать свежий список чартов.
- `helm upgrade --install <релиз> <чарт>` — обновить релиз, а если его нет — установить. Команду можно запускать повторно.
- `argo-cd` — имя релиза; `argo/argo-cd` — чарт `argo-cd` из хранилища `argo`.
- `--namespace argo-cd` — куда ставить; `--create-namespace` — создать namespace, если его нет.
- `-f argocd/values-argocd.yaml` (file) — файл с нашими настройками поверх настроек по умолчанию.
- `--version 10.18.0` — точная версия чарта (та же, что на занятии). Если такой версии нет в `helm search repo argo/argo-cd --versions`, убери эту строку.
- `--wait --timeout 10m` — ждать готовности подов до 10 минут.

Пароль администратора:

```powershell
$b64 = kubectl -n argo-cd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}'
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b64))
```

- Первая строка достаёт поле `password` из секрета. В секретах Kubernetes значения хранятся в кодировке base64.
- Вторая строка декодирует base64 в обычный текст. Скопируй напечатанный пароль.

Открой интерфейс — в **отдельном окне** терминала, оно должно оставаться открытым:

```powershell
kubectl -n argo-cd port-forward service/argo-cd-argocd-server 8889:443
```

- `port-forward service/<имя> 8889:443` — пробросить порт 8889 твоего компьютера на порт 443 сервиса в кластере. Формат: `локальный_порт:порт_сервиса`.

- В подсказке, которую Helm печатает после установки Argo CD, стоит порт `8080`. У тебя он занят другой программой, поэтому берём `8889`. Локальный порт можно выбрать любой свободный — меняется только число слева от двоеточия.

Открой **http://localhost:8889** (именно `http`), логин `admin`, пароль — из предыдущей команды.

**Проверка:** `kubectl -n argo-cd get pods` — все поды `Running`; в браузере открылась пустая страница Applications.

### Шаг 5.3. Описать приложение для Argo CD

`argocd\guestbook.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guestbook
  namespace: argo-cd               # Applications live next to Argo CD
spec:
  project: default
  source:                          # where the truth is
    repoURL: https://github.com/nyurkadu/devops-final-project.git
    targetRevision: main
    path: chart/guestbook
  destination:                     # where to deploy
    server: https://kubernetes.default.svc
    namespace: guestbook
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

Разбор:

| Поле | Что значит |
|---|---|
| `metadata.namespace: argo-cd` | Объект Application живёт рядом с Argo CD, а не рядом с приложением. |
| `source.repoURL` | Твой репозиторий. Он публичный, поэтому пароль не нужен. |
| `source.targetRevision: main` | За какой веткой следить. |
| `source.path: chart/guestbook` | Папка с чартом. Argo CD сам понимает, что это Helm-чарт, и берёт `values.yaml` из неё. |
| `destination` | Куда ставить: этот же кластер, namespace `guestbook`. |
| `automated` | Синхронизировать автоматически, без кнопки. |
| `prune: true` | Удалять из кластера то, что удалено из git. |
| `selfHeal: true` | Отменять ручные правки в кластере. |
| `CreateNamespace=true` | Создать namespace, если его нет. |

Сначала push, потом apply — Argo CD читает чарт из GitHub, а не с твоего диска:

```powershell
git add argocd
git commit -m "Add Argo CD application"
git push
kubectl apply -f argocd/guestbook.yaml
```

- `kubectl apply -f <файл>` — создать или обновить объект, описанный в файле. `-f` (file) — путь к файлу.

**Проверка:**

```powershell
kubectl -n argo-cd get application guestbook
kubectl -n guestbook get pods,svc
```

Ожидаем `SYNC STATUS: Synced` и `HEALTH STATUS: Healthy` (может занять 1–2 минуты). У сервиса новый `EXTERNAL-IP` — открой его в браузере: страница работает, и **старые сообщения на месте**.

### Шаг 5.4. Добавить выкатку в pipeline

Открой `.github\workflows\ci.yaml` и добавь в конец последний шаг. Полный файл теперь выглядит так:

```yaml
name: build-and-deploy

on:
  push:
    branches: [main]
    paths:
      - "app/**"
      - ".github/workflows/ci.yaml"

permissions:
  contents: write   # the pipeline commits the new tag to values.yaml
  packages: write   # the pipeline pushes the image to GHCR

env:
  IMAGE: ghcr.io/${{ github.repository }}

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v7

      - name: Make image tag from commit SHA
        run: echo "TAG=${GITHUB_SHA::7}" >> "$GITHUB_ENV"

      - name: Log in to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push image
        uses: docker/build-push-action@v7
        with:
          context: ./app
          push: true
          tags: ${{ env.IMAGE }}:${{ env.TAG }}

      - name: Write new tag to values.yaml and push
        run: |
          sed -i "s/^  tag: .*/  tag: \"${TAG}\"/" chart/guestbook/values.yaml
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add chart/guestbook/values.yaml
          git commit -m "ci: deploy image ${TAG}"
          git pull --rebase origin main
          git push origin main
```

Разбор нового шага:

| Команда | Что делает |
|---|---|
| `sed -i "s/^  tag: .*/  tag: \"${TAG}\"/" chart/guestbook/values.yaml` | Заменить строку с тегом в values. `sed` — потоковый редактор; `-i` (in-place) — править сам файл; `s/что/на что/` — замена; `^  tag: .*` — «строка, которая начинается с двух пробелов и `tag: `»; новая строка — `  tag: "<SHA>"`. |
| `git config user.name / user.email` | Представиться git: коммит будет от имени бота GitHub Actions. |
| `git add` + `git commit -m "ci: deploy image ${TAG}"` | Закоммитить изменённый values. |
| `git pull --rebase origin main` | Если за время сборки в `main` появились новые коммиты — подтянуть их и поставить наш коммит сверху. `--rebase` — без лишнего коммита слияния. |
| `git push origin main` | Отправить коммит. Право на это даёт `permissions: contents: write`. |

Два важных вопроса, которые любят задавать:

- **Почему pipeline не запускает сам себя бесконечно?** Во-первых, коммит бота меняет только `chart/...`, а pipeline реагирует на `app/**`. Во-вторых, GitHub не запускает workflow от коммитов, сделанных встроенным `GITHUB_TOKEN`.
- **Почему в `values.yaml` нельзя добавлять второй ключ `tag:` с отступом в два пробела?** Команда `sed` заменит обе строки.

```powershell
git add .github
git commit -m "CI: write image tag to values for Argo CD"
git push
```

Этот push меняет файл workflow, поэтому pipeline запустится, соберёт образ и сам обновит тег.

**После каждого запуска pipeline в репозитории появляется коммит бота. Перед следующей работой всегда делай:**

```powershell
git pull --rebase
```

- `git pull` — забрать новые коммиты с GitHub; `--rebase` — поставить свои локальные коммиты поверх них.

### Проверка этапа 5 — цепочка «Изменение»

1. В `app\templates\index.html` поменяй заголовок `Guestbook v1` на `Guestbook v2`.
2. Отправь:

```powershell
git pull --rebase
git add app
git commit -m "Change page title to v2"
git push
```

3. GitHub → **Actions**: запуск зелёный, все шаги выполнены (1–2 минуты).
4. В репозитории появился коммит `ci: deploy image <SHA>`, в `values.yaml` новый тег.
5. Argo CD (http://localhost:8889): приложение `guestbook` стало `OutOfSync`, затем `Synced`. Argo CD проверяет git раз в 3 минуты; чтобы не ждать, нажми **REFRESH**.
6. Убедись, что в кластере новый образ:

```powershell
kubectl -n guestbook get deployment guestbook -o jsonpath='{.spec.template.spec.containers[0].image}'
```

- Команда печатает образ, с которым сейчас работает Deployment. Тег должен совпасть с SHA твоего коммита.

7. Обнови страницу в браузере (Ctrl+F5) — заголовок **Guestbook v2**. Ни одной ручной команды в кластере ты не выполнял.

**Если не работает:**

| Симптом | Что делать |
|---|---|
| `git push` отклонён: `rejected ... fetch first` | На GitHub есть коммит бота, которого нет у тебя: `git pull --rebase`, затем `git push`. |
| В pipeline на последнем шаге `403` или `Permission denied to github-actions[bot]` | Нет права записи. Проверь `permissions: contents: write`. Затем **Settings → Actions → General → Workflow permissions → Read and write permissions**. |
| На последнем шаге `nothing to commit` | Строка в values не изменилась: `sed` не нашёл строку. Проверь, что в `values.yaml` строка `tag:` имеет отступ ровно в два пробела. |
| Приложение в Argo CD `Unknown` / `ComparisonError` | Нажми на приложение и прочитай сообщение. Обычно ошибка в `repoURL` или `path`, либо чарт ещё не запушен. |
| Argo CD `Synced`, а страница старая | Ctrl+F5 в браузере. Проверь образ командой из пункта 6. |
| Приложение `Degraded`, новый под `ImagePullBackOff` | Тег в values не существует в GHCR. Посмотри, какой тег записан, и есть ли он на странице пакета. |
| Интерфейс Argo CD: `Unable to load data` | Оборвался port-forward — перезапусти команду из шага 5.2. |
| `kubectl apply`: `no matches for kind "Application"` | Argo CD не установлен или подключён не тот кластер (`kubectl config current-context`). |

## Этап 6. Мониторинг и логи

**Цель этапа:** дашборд показывает приложение, в логах находится твой запрос.

Ставим три Helm-чарта в namespace `monitoring`:

| Чарт | Что даёт |
|---|---|
| `kube-prometheus-stack` | Prometheus (собирает метрики), Grafana (показывает), kube-state-metrics и node-exporter (источники метрик о кластере) |
| `loki` | Хранилище логов |
| `alloy` | Сборщик: читает логи подов и отправляет в Loki |

Мониторинг ставим командами `helm`, а не через Argo CD — так проще. Команды будут записаны в README.

### Шаг 6.1. Файлы настроек

```powershell
New-Item -ItemType Directory -Force monitoring
```

`monitoring\values-prometheus.yaml`:

```yaml
# Values for the kube-prometheus-stack chart (Prometheus + Grafana)

grafana:
  admin:
    # Login and password come from a Secret created by hand (not stored in git)
    existingSecret: grafana-admin
    userKey: admin-user
    passwordKey: admin-password
  additionalDataSources:
    - name: Loki
      type: loki
      uid: loki
      access: proxy
      url: http://loki.monitoring.svc:3100

# Alertmanager receives alerts from Prometheus and shows them in its own UI.
# No recipients (e-mail, chat) are configured: alerts are only visible in the UI.
alertmanager:
  enabled: true

# In AKS the control plane is managed by Azure and cannot be scraped
kubeControllerManager:
  enabled: false
kubeScheduler:
  enabled: false
kubeEtcd:
  enabled: false
kubeProxy:
  enabled: false
```

- `grafana.admin.existingSecret` — логин и пароль Grafana берутся из секрета, который мы создадим руками. В файле только имя секрета и имена ключей.
- `additionalDataSources` — сразу подключить Loki как источник данных в Grafana.
- `alertmanager.enabled: true` — установить Alertmanager: он принимает оповещения (alerts) от Prometheus. В задании он не обязателен, включаем его для показа. Получателей (почта, мессенджер) не настраиваем — оповещения видны только в его интерфейсе. Как на него посмотреть — в шаге 6.7.
- Четыре блока `kube...: enabled: false` — в AKS управляющие компоненты спрятаны у Azure, собрать с них метрики нельзя. Без этих строк Prometheus показывал бы ложные ошибки.

`monitoring\values-loki.yaml`:

```yaml
# Values for the loki chart: one small pod, logs are stored on a disk

deploymentMode: SingleBinary

loki:
  auth_enabled: false
  commonConfig:
    replication_factor: 1
  storage:
    type: filesystem
  schemaConfig:
    configs:
      - from: "2024-04-01"
        store: tsdb
        object_store: filesystem
        schema: v13
        index:
          prefix: loki_index_
          period: 24h

singleBinary:
  replicas: 1

# Everything below is switched off: these parts are for big installations
read:
  replicas: 0
write:
  replicas: 0
backend:
  replicas: 0
gateway:
  enabled: false
chunksCache:
  enabled: false
resultsCache:
  enabled: false
lokiCanary:
  enabled: false
test:
  enabled: false
```

- `deploymentMode: SingleBinary` — весь Loki в одном поде. По умолчанию чарт разворачивает много подов для больших нагрузок.
- `auth_enabled: false` — без разделения на арендаторов (tenants), иначе пришлось бы настраивать заголовки.
- `storage.type: filesystem` — хранить логи на диске пода, а не в облачном хранилище.
- `schemaConfig` — формат хранения индекса; значения взяты из документации Loki для режима одного пода.
- `chunksCache` и `resultsCache: enabled: false` — **важно**: по умолчанию кэш просит около 8 ГБ памяти, на нашем узле он не запустится.
- `gateway`, `lokiCanary`, `test` — вспомогательные компоненты, без них проще. Loki доступен по адресу `http://loki.monitoring.svc:3100`.

`monitoring\values-alloy.yaml`:

```yaml
# Values for the alloy chart: Alloy reads pod logs and sends them to Loki

controller:
  type: deployment
  replicas: 1

alloy:
  configMap:
    content: |
      // 1. Find all pods in the "guestbook" namespace
      discovery.kubernetes "pods" {
        role = "pod"
        namespaces {
          names = ["guestbook"]
        }
      }

      // 2. Turn Kubernetes metadata into short labels for Loki
      discovery.relabel "pods" {
        targets = discovery.kubernetes.pods.targets

        rule {
          source_labels = ["__meta_kubernetes_namespace"]
          target_label  = "namespace"
        }
        rule {
          source_labels = ["__meta_kubernetes_pod_name"]
          target_label  = "pod"
        }
        rule {
          source_labels = ["__meta_kubernetes_pod_label_app"]
          target_label  = "app"
        }
      }

      // 3. Read the logs of these pods through the Kubernetes API
      loki.source.kubernetes "pods" {
        targets    = discovery.relabel.pods.output
        forward_to = [loki.write.default.receiver]
      }

      // 4. Send the logs to Loki
      loki.write "default" {
        endpoint {
          url = "http://loki.monitoring.svc:3100/loki/api/v1/push"
        }
      }
```

- `controller.type: deployment` — один под Alloy. Он читает логи через API Kubernetes, поэтому ему не нужно стоять на каждом узле.
- Конфигурация — это цепочка из четырёх блоков: найти поды → подписать метками `namespace`, `pod`, `app` → читать логи → отправить в Loki.
- Собираем логи только namespace `guestbook`: по заданию нужны логи backend, а лишние логи тратят память.

### Шаг 6.2. Секрет для Grafana

Придумай пароль для Grafana (он тебе понадобится для входа) и создай секрет:

```powershell
kubectl create namespace monitoring
kubectl -n monitoring create secret generic grafana-admin `
  --from-literal=admin-user=admin `
  --from-literal=admin-password='<твой пароль>'
```

- Одинарные кавычки вокруг пароля нужны, чтобы PowerShell не трактовал спецсимволы (`$`, `!` и другие).
- Ключи `admin-user` и `admin-password` — те самые имена, что указаны в `values-prometheus.yaml`.
- Обратная кавычка в конце строки обязательна. Без неё последняя строка не попадёт в команду, секрет создастся без ключа `admin-password`, и Grafana не запустится.

**Проверка:** в секрете должно быть оба ключа.

```powershell
kubectl -n monitoring describe secret grafana-admin
```

В разделе `Data` — две строки: `admin-password` и `admin-user`. Сами значения команда не показывает, только их длину.

### Шаг 6.3. Установить чарты

```powershell
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update
```

```powershell
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack `
  --namespace monitoring `
  -f monitoring/values-prometheus.yaml `
  --version 94.2.2 `
  --wait --timeout 15m
```

```powershell
helm upgrade --install loki grafana/loki `
  --namespace monitoring `
  -f monitoring/values-loki.yaml `
  --version 7.7.0 `
  --wait --timeout 10m
```

```powershell
helm upgrade --install alloy grafana/alloy `
  --namespace monitoring `
  -f monitoring/values-alloy.yaml `
  --version 1.16.0 `
  --wait --timeout 5m
```

Разбор (флаги те же, что при установке Argo CD):

- `upgrade --install <релиз> <чарт>` — установить или обновить. Релизы называются `monitoring`, `loki`, `alloy` — от имени релиза зависят имена сервисов, на которые мы ссылаемся (`monitoring-grafana`, `loki`).
- `--namespace monitoring` — всё в одном namespace.
- `-f <файл>` — наши настройки.
- `--version` — точные версии чартов, с которыми я проверял файлы настроек. С другими версиями ключи в values могут отличаться.
- `--wait --timeout` — ждать готовности. Первый чарт большой, ему даём 15 минут.

**Проверка:**

```powershell
kubectl -n monitoring get pods
helm list -n monitoring
kubectl top nodes
```

- `helm list -n monitoring` — список релизов; все три в статусе `deployed`.
- `kubectl top nodes` — сколько процессора и памяти занято на узле. Памяти должно быть занято заметно меньше 100%.

Все поды `Running`. Должны быть: `monitoring-grafana-...`, `prometheus-monitoring-...-0`, `alertmanager-monitoring-...-0`, `monitoring-kube-state-metrics-...`, `monitoring-prometheus-node-exporter-...`, оператор, `loki-0`, `alloy-...`.

### Шаг 6.4. Открыть Grafana

В отдельном окне терминала:

```powershell
kubectl -n monitoring port-forward service/monitoring-grafana 3000:80
```

Открой http://localhost:3000, логин `admin`, пароль — тот, что ты придумал в шаге 6.2.

**Проверка:** слева **Connections → Data sources** — в списке есть `Prometheus` и `Loki`. Открой `Loki` и нажми внизу **Save & test** — должно быть зелёное сообщение.

### Шаг 6.5. Создать дашборд приложения

**Dashboards → New → New dashboard → Add visualization → Prometheus.** Сделай четыре панели. Для каждой: вставь запрос (переключатель **Code** справа от поля запроса), задай заголовок справа в поле **Title**, вернись к дашборду и добавь следующую панель.

То же самое по шагам (у тебя Grafana 13; названия кнопок в других версиях могут немного отличаться):

Первая панель:

1. После **New dashboard** открывается пустой дашборд в режиме редактирования. Раскладку **Auto grid** в середине экрана не меняй. Справа открыта боковая панель **Add**: в разделе **Panel** нажми на картинку графика с синим плюсом (подпись `Drag or click to add a panel`). Если боковой панели нет — нажми кнопку **+** вверху слева или синий **+** на правой полоске.
2. На дашборде появится пустая панель. Нажми в ней кнопку **Configure visualization** (или наведи на панель, открой меню ⋮ и выбери **Edit**; то же делает клавиша `e`). Если спросит источник данных — выбери **Prometheus**. Откроется редактор панели: сверху график, снизу запрос, справа настройки.
3. В нижней части, в строке запроса **A**, найди справа переключатель **Builder / Code** и нажми **Code**. Поле запроса станет обычной текстовой строкой.
4. Вставь в это поле запрос из первой строки таблицы ниже (панель `Pods running`).
5. Нажми **Run queries** (или `Shift+Enter`) — на графике сверху появится линия.
6. Справа сначала выбери вид графика: на вкладке **Suggestions** нажми на первую карточку **Time series**. Только после этого в правой колонке появятся настройки панели. Вверху, в разделе **Panel options**, в поле **Title** напиши заголовок: `Pods running`. В поле запроса заголовок писать нельзя — будет ошибка `parse error`.
7. Вверху справа нажми **Back to dashboard**. Панель появилась на дашборде.

Вторая, третья и четвёртая панели:

1. Снова открой боковую панель **Add** (кнопка **+** вверху слева) и нажми на картинку графика в разделе **Panel**. Если кнопки **+** нет, дашборд не в режиме редактирования — сначала нажми **Edit** вверху справа.
2. Повтори шаги 2–7 с запросом и заголовком из следующей строки таблицы.

Если после **Run queries** написано `No data` — проверь, что запрос скопирован целиком и кавычки в нём прямые (`"`), а вверху справа выбран интервал времени `Last 1 hour` или больше.

| Панель | Запрос (PromQL) | Что показывает |
|---|---|---|
| Pods running | `sum(kube_pod_status_phase{namespace="guestbook", phase="Running"})` | Сколько подов приложения работает |
| CPU by pod | `sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="guestbook", container!=""}[5m]))` | Процессор по подам, в ядрах |
| Memory by pod | `sum by (pod) (container_memory_working_set_bytes{namespace="guestbook", container!=""})` | Память по подам, в байтах |
| Restarts | `sum by (pod) (kube_pod_container_status_restarts_total{namespace="guestbook"})` | Число перезапусков контейнеров |

Как читать запросы:

- `{namespace="guestbook"}` — фильтр: только наш namespace.
- `container!=""` — убрать служебные строки без имени контейнера, иначе значения удвоятся.
- `rate(...[5m])` — скорость роста счётчика за 5 минут. Счётчик процессора — это накопленные секунды, а `rate` превращает их в «сколько ядер занято сейчас».
- `sum by (pod)` — сложить значения, сгруппировав по поду: на графике по одной линии на под.

Для панели Memory справа в **Standard options → Unit** выбери `bytes (IEC)`.

Сохрани дашборд (**Save dashboard**) с именем `Guestbook`.

Дашборд, созданный в интерфейсе, пропадёт при пересоздании кластера. Поэтому сохраняем его в репозиторий: на дашборде **Export → Export as JSON** (если есть выбор формата — классический, `Classic`), сохрани файл как `monitoring\guestbook-dashboard.json`.

Чтобы после пересоздания кластера дашборд появился сам, его загружают как ConfigMap с особой меткой:

```powershell
kubectl -n monitoring create configmap guestbook-dashboard `
  --from-file=monitoring/guestbook-dashboard.json
kubectl -n monitoring label configmap guestbook-dashboard grafana_dashboard=1
```

- `create configmap <имя> --from-file=<файл>` — создать ConfigMap, положив в него содержимое файла.
- `label configmap <имя> grafana_dashboard=1` — повесить метку. Рядом с Grafana работает помощник (sidecar), который ищет ConfigMap с такой меткой и загружает из них дашборды.

Сейчас эти две команды выполнять не обязательно — дашборд у тебя уже есть. Они нужны при развёртывании с нуля.

### Шаг 6.6. Найти свой запрос в логах

1. Открой приложение и отправь сообщение с уникальным текстом, например `defense-test-777`.
2. В Grafana: **Explore** → вверху выбери источник **Loki** → переключатель **Code** → вставь запрос:

```text
{namespace="guestbook", app="guestbook"} |= "defense-test-777"
```

3. Нажми **Run query**.

- `{namespace="guestbook", app="guestbook"}` — выбрать логи по меткам (их расставил Alloy).
- `|= "текст"` — оставить только строки, содержащие этот текст.

**Проверка:** найдена строка `INFO new message saved: name=... text=defense-test-777`.

Ещё полезные запросы:

- `{namespace="guestbook", app="guestbook"} |= "POST /api/messages"` — все отправки формы из журнала запросов.
- `{namespace="guestbook", app="guestbook"} != "/health"` — всё, кроме проверок Kubernetes (`!=` — исключить строки с текстом).

### Шаг 6.7. Alertmanager: оповещения

Как устроена цепочка:

- **Prometheus** постоянно проверяет правила (rules). Правило — это запрос PromQL с условием, например «под не готов дольше 15 минут». Чарт `kube-prometheus-stack` ставит готовый набор правил для Kubernetes.
- Когда условие правила выполняется, Prometheus отправляет оповещение (alert) в **Alertmanager**.
- **Alertmanager** группирует оповещения, умеет их временно заглушать (silence) и рассылает получателям — в почту или мессенджер. Получателей мы не настраивали, поэтому оповещения видны только в его интерфейсе.

Если мониторинг был установлен раньше с `alertmanager.enabled: false`, примени изменение той же командой из шага 6.3: `helm upgrade --install monitoring ...`. При установке с нуля ничего дополнительно делать не нужно.

Проверь, что под работает:

```powershell
kubectl -n monitoring get pods -l app.kubernetes.io/name=alertmanager
```

- `-l <метка>=<значение>` — показать только поды с этой меткой.
- Ожидаем под `alertmanager-monitoring-kube-prometheus-alertmanager-0` в состоянии `2/2 Running`.

Открой интерфейс. В отдельном окне терминала:

```powershell
kubectl -n monitoring port-forward service/monitoring-kube-prometheus-alertmanager 9093:9093
```

Открой `http://localhost:9093`. Логина и пароля нет.

**Проверка:** на вкладке **Alerts** есть оповещение `Watchdog`. Оно появляется через 1–2 минуты после установки.

- `Watchdog` («сторож») горит **всегда**, так задумано. Это контрольный сигнал: раз он дошёл до Alertmanager, вся цепочка «правило → Prometheus → Alertmanager» работает. В настоящих проектах его отправляют во внешний сервис, который поднимает тревогу, если сигнал **пропал**.
- Рядом могут быть и другие оповещения — это нормально, набор правил большой.
- Нажми на оповещение, чтобы увидеть его метки: `alertname`, `severity`, `prometheus`.
- Вкладка **Status** показывает конфигурацию. Получатель там один — `null`, то есть «никуда не отправлять».
- Вкладка **Silences** — заглушки: можно временно отключить оповещение по меткам, например на время плановых работ.

Посмотреть, какие правила установлены:

```powershell
kubectl -n monitoring get prometheusrules
```

- `PrometheusRule` — объект Kubernetes с набором правил. Их читает оператор и передаёт в Prometheus. Правило `Watchdog` лежит в наборе `monitoring-kube-prometheus-general.rules`.

Те же правила видны в Grafana: слева **Alerting → Alert rules** (в Grafana 13 пункты меню могут называться немного иначе).

Своих правил для приложения мы не добавляли: готовые правила срабатывают медленно (обычно через 15 минут после сбоя), поэтому на защите показываем `Watchdog` и сам интерфейс.

Закоммить:

```powershell
git pull --rebase
git add monitoring
git commit -m "Add monitoring values and dashboard"
git push
```

**Если не работает:**

| Симптом | Что делать |
|---|---|
| Под `Pending` | `kubectl -n monitoring describe pod <имя>`. Если `Insufficient memory` — проверь, что в `values-loki.yaml` выключены `chunksCache` и `resultsCache`. |
| `helm` падает по таймауту | `kubectl -n monitoring get pods` — найди под не в `Running`, посмотри `describe` и `logs`. После исправления повтори ту же команду `helm upgrade --install`. |
| Установка `monitoring` падает: `resource Deployment/monitoring/monitoring-grafana not ready. status: Failed, message: Progress deadline exceeded`, под `monitoring-grafana-...` в статусе `CreateContainerConfigError` | В секрете `grafana-admin` нет нужного ключа. Проверь: `kubectl -n monitoring describe pod -l app.kubernetes.io/name=grafana` — в конце будет `couldn't find key admin-password in Secret monitoring/grafana-admin`. Пересоздай секрет с обоими ключами: `kubectl -n monitoring create secret generic grafana-admin --from-literal=admin-user=admin --from-literal=admin-password='<пароль>' --dry-run=client -o yaml \| kubectl apply -f -`. Под запустится сам за 1–2 минуты (`3/3 Running`). Затем повтори команду `helm upgrade --install monitoring ...` — релиз перейдёт из `failed` в `deployed`. |
| `secrets "grafana-admin" already exists` | `kubectl create` не перезаписывает существующий секрет. Используй вариант с `--dry-run=client -o yaml \| kubectl apply -f -` из строки выше. |
| В Alertmanager нет `Watchdog` | Подожди 2 минуты после установки. Проверь, что работают оба пода: `kubectl -n monitoring get pods` — `prometheus-monitoring-...-0` и `alertmanager-monitoring-...-0`. |
| Нет пода `alertmanager-...-0` | В `values-prometheus.yaml` должно быть `alertmanager: enabled: true`. Повтори `helm upgrade --install monitoring ...` из шага 6.3. |
| Порт 9093 занят | Возьми другой локальный порт: `port-forward service/monitoring-kube-prometheus-alertmanager 9094:9093` и открывай `http://localhost:9094`. |
| В Grafana не подходит пароль | Пароль читается из секрета только при первом запуске. Проверь секрет: `kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.admin-password}'` и декодируй, как пароль Argo CD. |
| На панелях `No data` | Проверь имя namespace в запросе. В **Explore → Prometheus** выполни `up` — если пусто, смотри под `prometheus-...-0`. Данные появляются через 1–2 минуты после установки. |
| Loki: `Save & test` с ошибкой | `kubectl -n monitoring get svc loki` — сервис должен существовать, порт 3100. Проверь адрес в `values-prometheus.yaml`. |
| В Loki нет логов | `kubectl -n monitoring logs deploy/alloy` — ищи ошибки отправки. Проверь адрес Loki в `values-alloy.yaml`. Расширь интервал времени в Grafana (вверху справа) до `Last 1 hour`. |
| `error validating data` или неизвестный ключ в values | Версия чарта отличается от указанной. Верни `--version` из инструкции. |
| `kubectl top nodes`: `Metrics API not available` | Подожди пару минут после создания кластера: metrics-server в AKS стартует не сразу. |
| Порт 3000 занят | Возьми другой локальный порт: `port-forward service/monitoring-grafana 3001:80`. |

## Этап 7. README и репетиция

**Цель этапа:** проект поднят с нуля по твоей же инструкции.

### Шаг 7.1. Написать README.md

README должен содержать пять разделов из задания. Ниже — каркас. **Перепиши его своими словами**: на защите спросят, понимаешь ли ты написанное.

````markdown
# Guestbook — финальный проект курса DevOps

## Что делает проект

Гостевая книга: пользователь вводит имя и сообщение, backend (Flask) сохраняет их
в PostgreSQL и показывает список сообщений на странице.

Вокруг приложения построено всё, что нужно для его эксплуатации:

- инфраструктура описана кодом (Terraform, кластер AKS);
- образ собирается в GitHub Actions и публикуется в GHCR с тегом из SHA коммита;
- новую версию выкатывает Argo CD по коммиту в git;
- метрики собирает Prometheus, логи — Alloy и Loki, всё видно в Grafana;
- оповещения от Prometheus принимает Alertmanager.

## Архитектура

```mermaid
flowchart LR
    dev[git push] --> gha[GitHub Actions]
    gha -->|образ с тегом SHA| ghcr[(GHCR)]
    gha -->|коммит тега в values.yaml| repo[(GitHub repo)]
    tf[Terraform] -->|создаёт| aks

    subgraph aks[AKS, 1 узел]
        argo[Argo CD] -->|выкатывает чарт| app[Flask backend]
        app --> db[(PostgreSQL + PVC)]
        prom[Prometheus] -->|метрики| app
        prom -->|оповещения| am[Alertmanager]
        alloy[Alloy] -->|логи| loki[Loki]
        grafana[Grafana] --> prom
        grafana --> loki
    end

    repo --> argo
    ghcr --> app
    user[Браузер] -->|LoadBalancer| app
```

## Как развернуть с нуля

Нужны: Azure CLI, Terraform, kubectl, Helm, git. Все команды — из корня репозитория.

### 1. Хранилище для Terraform state (один раз)

```powershell
az login
az group create --name rg-tfstate-avi --location eastus
az storage account create --name tfstateavi31765 --resource-group rg-tfstate-avi --location eastus --sku Standard_LRS --min-tls-version TLS1_2 --allow-blob-public-access false
az storage container create --name tfstate --account-name tfstateavi31765 --auth-mode key
```

Имя `tfstateavi31765` записано в `storage_account_name` в `terraform/versions.tf`. Оно уникально во всём Azure: если разворачиваешь проект в другой подписке, придумай своё имя и поменяй его в обоих местах.

### 2. Кластер

```powershell
$env:ARM_SUBSCRIPTION_ID = (az account show --query id -o tsv)
terraform -chdir=terraform init
terraform -chdir=terraform apply
az aks get-credentials --resource-group rg-finalproject-avi --name aks-finalproject-avi --overwrite-existing
kubectl get nodes
```

### 3. Секреты (в git их нет)

```powershell
kubectl create namespace guestbook
kubectl -n guestbook create secret generic guestbook-db --from-literal=DB_USER=guestbook --from-literal=DB_PASSWORD='<пароль>'

kubectl create namespace monitoring
kubectl -n monitoring create secret generic grafana-admin --from-literal=admin-user=admin --from-literal=admin-password='<пароль>'
```

### 4. Argo CD и приложение

```powershell
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update
helm upgrade --install argo-cd argo/argo-cd --namespace argo-cd --create-namespace -f argocd/values-argocd.yaml --version 10.18.0 --wait --timeout 10m
kubectl apply -f argocd/guestbook.yaml
```

### 5. Мониторинг

```powershell
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack --namespace monitoring -f monitoring/values-prometheus.yaml --version 94.2.2 --wait --timeout 15m
helm upgrade --install loki grafana/loki --namespace monitoring -f monitoring/values-loki.yaml --version 7.7.0 --wait --timeout 10m
helm upgrade --install alloy grafana/alloy --namespace monitoring -f monitoring/values-alloy.yaml --version 1.16.0 --wait --timeout 5m

kubectl -n monitoring create configmap guestbook-dashboard --from-file=monitoring/guestbook-dashboard.json
kubectl -n monitoring label configmap guestbook-dashboard grafana_dashboard=1
```

## Как проверить

1. Приложение: `kubectl -n guestbook get svc guestbook` — открыть `http://<EXTERNAL-IP>`,
   отправить сообщение, обновить страницу — сообщение на месте.
2. Данные переживают перезапуск: `kubectl -n guestbook delete pod -l app=guestbook`,
   дождаться нового пода, обновить страницу.
3. Выкатка: изменить заголовок в `app/templates/index.html`, сделать `git push`.
   Через несколько минут новая версия видна в браузере. Тег образа:
   `kubectl -n guestbook get deployment guestbook -o jsonpath='{.spec.template.spec.containers[0].image}'`.
4. Argo CD: `kubectl -n argo-cd port-forward service/argo-cd-argocd-server 8889:443`,
   открыть http://localhost:8889 — приложение `guestbook` в состоянии Synced и Healthy.
5. Мониторинг: `kubectl -n monitoring port-forward service/monitoring-grafana 3000:80`,
   открыть http://localhost:3000 — дашборд `Guestbook`.
6. Логи: Grafana → Explore → Loki, запрос
   `{namespace="guestbook", app="guestbook"} |= "<текст сообщения>"`.
7. Оповещения: `kubectl -n monitoring port-forward service/monitoring-kube-prometheus-alertmanager 9093:9093`,
   открыть `http://localhost:9093` — на вкладке Alerts есть оповещение `Watchdog`.

## Как всё удалить

```powershell
terraform -chdir=terraform destroy
az group delete --name rg-tfstate-avi --yes
```

Первая команда удаляет кластер вместе с приложением, дисками и балансировщиком.
Вторая — хранилище Terraform state (выполнять после первой).
````

Схема написана на языке Mermaid — GitHub сам рисует её на странице репозитория.

```powershell
git pull --rebase
git add README.md
git commit -m "Add README"
git push
```

### Шаг 7.2. Проверить, что в репозитории нет секретов

```powershell
git grep -n -i -E "password|token|secret|key" -- . ":!README.md"
git log --all --oneline -- "*.tfstate" "*.tfvars" ".env"
```

- `git grep` — искать текст во всех файлах, которые отслеживает git. `-n` — показывать номера строк; `-i` — без учёта регистра; `-E` — расширенные регулярные выражения (чтобы работал знак `|` — «или»).
- `-- . ":!README.md"` — искать везде, кроме README.
- `git log --all --oneline -- <файлы>` — были ли такие файлы когда-либо закоммичены. `--all` — во всех ветках, `--oneline` — по строке на коммит.

**Проверка:** первая команда показывает только **имена** секретов и ключей (`secretName: guestbook-db`, `key: DB_PASSWORD`, `existingSecret`, `secrets.GITHUB_TOKEN`), но ни одного **значения**. Вторая команда не выводит ничего.

Если пароль всё-таки попал в git — просто удалить строку недостаточно, он остаётся в истории. Смени этот пароль и скажи преподавателю.

### Шаг 7.3. Репетиция с нуля

Это самая важная проверка. Удали всё и подними заново **только по своему README**:

```powershell
terraform -chdir=terraform destroy
```

- `destroy` — удалить всё, что создал Terraform. Покажет список и спросит подтверждение — введи `yes`.

Затем пройди раздел «Как развернуть» из README. Если где-то пришлось вспоминать команду, которой нет в README, — допиши её туда.

**Проверка:** прошёл весь раздел «Как проверить» из README; на всё ушло 30–40 минут.

После пересоздания кластера данные в базе новые (старый диск удалён), а IP приложения другой.

## Этап 8. Подготовка к защите

### Сценарий показа

Заранее открой: страницу приложения, вкладку Actions на GitHub, Argo CD (port-forward 8889), Grafana (port-forward 3000), Alertmanager (port-forward 9093), терминал в папке проекта. Проверь `kubectl config current-context`.

| Шаг защиты | Что показать |
|---|---|
| 1. Действие и результат | Отправь сообщение `defense-<время>`, обнови страницу — оно на месте. |
| 2. Изменение | Поменяй заголовок в `index.html` → `git pull --rebase`, `git add app`, `git commit`, `git push` → Actions → коммит бота → Argo CD (REFRESH) → Ctrl+F5 в браузере. |
| 3. Объекты и чарт | `kubectl -n guestbook get deploy,sts,svc,pvc,secret,pods`. Открой `values.yaml` и `deployment.yaml` — покажи, как значение из values попадает в манифест. Покажи дерево в Argo CD. |
| 4. Дашборд, логи и оповещения | Дашборд `Guestbook`; в Explore найди сообщение из шага 1. Alertmanager (`http://localhost:9093`): покажи оповещение `Watchdog` и объясни цепочку «правило → Prometheus → Alertmanager». |
| 5. Сбой | Два варианта ниже. |
| 6. Вопросы | См. список ниже. |

**Сбой, вариант А — удалить под:**

```powershell
kubectl -n guestbook delete pod -l app=guestbook
kubectl -n guestbook get pods -w
```

Что рассказать: Deployment заметил, что подов меньше, чем `replicas`, и создал новый. Пока новый под не прошёл `readinessProbe`, сайт недоступен, потому что реплика одна. Данные не пострадали — они в базе на диске. На дашборде видно, что старый под исчез и появился новый.

**Сбой, вариант Б — тег, которого нет.** В `chart/guestbook/values.yaml` впиши `tag: "nosuchtag"`, сделай commit и push.

```powershell
kubectl -n guestbook get pods
kubectl -n guestbook describe pod <имя нового пода>
```

Что рассказать: новый под в `ImagePullBackOff`, но **старый продолжает работать** — Deployment не удаляет рабочий под, пока новый не готов (стратегия RollingUpdate). Сайт доступен. В Argo CD приложение `Progressing` или `Degraded`. Починка — `git revert HEAD` и `git push`: откат — это тоже коммит.

- `git revert HEAD` — создать новый коммит, который отменяет последний. История не переписывается.

### Вопросы «почему так» и короткие ответы

| Вопрос | Ответ |
|---|---|
| Почему тег — SHA, а не `latest`? | По тегу видно, из какого коммита образ. `latest` не меняется от версии к версии: Kubernetes не видит повода обновлять под, а откатиться к прошлой версии нельзя. |
| Почему state в Azure Storage? | В state бывают чувствительные данные, и он должен быть один на всех. В хранилище есть блокировка от одновременных запусков. |
| Зачем `readinessProbe` и `livenessProbe`, если адрес один? | Действия разные: readiness убирает под из балансировки, liveness перезапускает контейнер. |
| Почему `/health` не проверяет базу? | Иначе при сбое базы Kubernetes стал бы перезапускать исправный backend — это не помогает и только добавляет шума. |
| Почему PostgreSQL — StatefulSet? | Нужны постоянное имя пода и постоянный диск. |
| Почему секрет создаётся руками? | Это самый простой способ не хранить пароль в git. Минус — ручной шаг при развёртывании. |
| Почему Argo CD, а не `helm upgrade` из pipeline? | GitHub не нужен доступ к кластеру. Git — единственный источник правды: видно, кто и что менял; откат — это `git revert`. |
| Что делает `selfHeal`? | Возвращает кластер к состоянию из git, если кто-то поправил его руками. |
| Откуда Grafana берёт метрики пода? | Процессор и память — от kubelet (cAdvisor), состояние и перезапуски — от kube-state-metrics. Prometheus опрашивает их сам. |
| Зачем Alertmanager и что такое `Watchdog`? | Prometheus проверяет правила и отправляет сработавшие оповещения в Alertmanager; тот группирует их, заглушает и рассылает. Получателей мы не настраивали — оповещения видны в интерфейсе. `Watchdog` горит всегда: это контрольный сигнал, что цепочка работает. |
| Как лог попадает в Grafana? | Приложение пишет в stdout → Alloy читает лог пода через API Kubernetes → отправляет в Loki → Grafana запрашивает Loki. |

**Что бы я сделал иначе в настоящем проекте** (это и есть дополнительные задания — возможно, какие-то выберем позже):

- База — управляемый сервис Azure с резервными копиями, а не под в кластере.
- Секреты — через SOPS или External Secrets, без ручных команд.
- Вход по доменному имени с HTTPS через Ingress или Gateway API вместо голого IP.
- Две реплики backend, чтобы удаление пода не давало простоя.
- Свои метрики приложения и свои правила оповещений (например, «backend недоступен дольше минуты») с отправкой из Alertmanager в почту или мессенджер.
- Тесты в pipeline перед сборкой образа.
- Terraform из pipeline, а не с ноутбука.
- Мониторинг тоже под управлением Argo CD.

### После защиты — удалить всё

```powershell
terraform -chdir=terraform destroy
az group delete --name rg-tfstate-avi --yes
az group list --query "[?contains(name, 'avi')].name" -o tsv
```

- `terraform destroy` — удалить кластер и группу ресурсов проекта.
- `az group delete --name <группа>` — удалить группу с хранилищем state. `--yes` — не спрашивать подтверждение. Делай это **после** `terraform destroy`: без state Terraform не знает, что удалять.
- `az group list --query "[?contains(name, 'avi')].name"` — показать группы, в имени которых есть `avi`. `[?...]` — фильтр в языке JMESPath.

**Проверка:** последняя команда ничего не выводит (группа `MC_...` удаляется вместе с кластером).

## Шпаргалка: ежедневная работа

| Задача | Команда |
|---|---|
| Начать сеанс | `az login` (если истёк), `az aks start --resource-group rg-finalproject-avi --name aks-finalproject-avi` |
| Проверить, куда смотрит kubectl | `kubectl config current-context` |
| Перед работой с Terraform | `$env:ARM_SUBSCRIPTION_ID = (az account show --query id -o tsv)` |
| Перед каждым коммитом | `git pull --rebase`, `git status` |
| Адрес приложения | `kubectl -n guestbook get svc guestbook` |
| Argo CD | `kubectl -n argo-cd port-forward service/argo-cd-argocd-server 8889:443` → http://localhost:8889 |
| Grafana | `kubectl -n monitoring port-forward service/monitoring-grafana 3000:80` → http://localhost:3000 |
| Alertmanager | `kubectl -n monitoring port-forward service/monitoring-kube-prometheus-alertmanager 9093:9093` → `http://localhost:9093` |
| Что не так с подом | `kubectl -n <ns> describe pod <имя>`, `kubectl -n <ns> logs <имя>` |
| Закончить сеанс | `az aks stop --resource-group rg-finalproject-avi --name aks-finalproject-avi` |
