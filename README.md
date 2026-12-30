# Task Manager with Docker Compose

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1.2-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Buildx](https://img.shields.io/badge/Docker-Buildx-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/build/)

A containerized Task Manager application built to learn Docker Compose through a realistic multi-service application.

The application accepts tasks through a Flask web interface, stores task data in MySQL, queues background work in Redis, and processes each task through a separate Python worker. Nginx acts as the public reverse proxy. The dashboard polls the Flask API to display task status changes without requiring a manual browser refresh.

The project demonstrates:

- Multi-container application architecture using Docker Compose
- Docker images, containers, BuildKit and Buildx
- A custom Python image built from a Dockerfile
- Service discovery and DNS on the Compose default network
- Nginx reverse proxying to an internal Flask service
- MySQL initialization scripts and database persistence
- Redis as a background-job queue
- Worker-based asynchronous processing
- Named volumes and read-only bind mounts
- Environment files and secret exclusion
- Health checks and service startup dependencies
- Development bind mounts and automatic application reloads
- HTTP routes, JSON APIs and browser polling
- Container logs, inspection, debugging and cleanup

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
  - [Service architecture](#service-architecture)
  - [Task-processing lifecycle](#task-processing-lifecycle)
  - [Storage architecture](#storage-architecture)
  - [Network and port mapping](#network-and-port-mapping)
- [Prerequisites](#prerequisites)
- [Clone or Create the Project Directory](#clone-or-create-the-project-directory)
- [Project Structure](#project-structure)
- [Configuration and Environment Files](#configuration-and-environment-files)
- [Application Components](#application-components)
- [Dockerfile Explained](#dockerfile-explained)
- [Docker Compose Configuration](#docker-compose-configuration)
- [Build and Run the Project](#build-and-run-the-project)
  - [Step 1: Check local configuration](#step-1-check-local-configuration)
  - [Step 2: Validate the Compose file](#step-2-validate-the-compose-file)
  - [Step 3: Pull infrastructure images](#step-3-pull-infrastructure-images)
  - [Step 4: Inspect Docker networks and volumes](#step-4-inspect-docker-networks-and-volumes)
  - [Step 5: Start MySQL and Redis](#step-5-start-mysql-and-redis)
  - [Step 6: Verify MySQL](#step-6-verify-mysql)
  - [Step 7: Verify Redis](#step-7-verify-redis)
  - [Step 8: Build the application image with Buildx](#step-8-build-the-application-image-with-buildx)
  - [Step 9: Start the API and worker](#step-9-start-the-api-and-worker)
  - [Step 10: Verify the Flask application](#step-10-verify-the-flask-application)
  - [Step 11: Submit and process a task](#step-11-submit-and-process-a-task)
  - [Step 12: Inspect the database and worker logs](#step-12-inspect-the-database-and-worker-logs)
  - [Step 13: Configure and start Nginx](#step-13-configure-and-start-nginx)
  - [Step 14: Verify the complete application](#step-14-verify-the-complete-application)
- [Live Dashboard Updates](#live-dashboard-updates)
- [Development Workflow with Bind Mounts](#development-workflow-with-bind-mounts)
- [Understanding Docker Compose Behaviour](#understanding-docker-compose-behaviour)
- [Useful Docker Commands](#useful-docker-commands)
- [Troubleshooting and Lessons Learned](#troubleshooting-and-lessons-learned)
- [Verification and Cleanup](#verification-and-cleanup)
- [Important Notes](#important-notes)
- [Useful Documentation](#useful-documentation)
- [Learning Outcomes](#learning-outcomes)

---

## Overview

### Services

The application is split into five containers. Each container has one primary responsibility.

| Service | Image / Technology | Responsibility |
|---|---|---|
| `nginx` | `nginx:alpine` | Public HTTP entry point and reverse proxy |
| `api` | Custom `compose-lab:dev` image | Flask application, HTML dashboard and JSON API |
| `worker` | Custom `compose-lab:dev` image | Consumes queued jobs and updates task status |
| `db` | `mysql:8.4` | Persistent task storage |
| `redis` | `redis:7-alpine` | Background task queue |

The `api` and `worker` services use the same custom image but run different commands. This avoids maintaining two separate application images.

### Technology stack

| Area | Technology |
|---|---|
| Language | Python 3.12 |
| Web framework | Flask 3.1.2 |
| WSGI server | Gunicorn 23.0.0 |
| Database | MySQL 8.4 |
| MySQL driver | `mysql-connector-python` 9.5.0 |
| Queue | Redis 7 |
| Redis client | `redis` 6.4.0 |
| Reverse proxy | Nginx Alpine |
| Container orchestration | Docker Compose |
| Image builder | Docker Buildx / BuildKit |
| Frontend | HTML, CSS, Jinja templates and vanilla JavaScript |

### Application behaviour

1. A user opens the Task Dashboard in a browser.
2. The user submits a task with a title, description and priority.
3. Flask validates the submitted fields and stores the task in MySQL with `pending` status.
4. Flask pushes the new task ID into a Redis list named `task_queue`.
5. The separate worker waits for queue items using Redis `BLPOP`.
6. The worker updates the MySQL status to `processing`.
7. The worker simulates background processing and then marks the task `completed`.
8. If processing fails, the worker attempts to mark the task `failed`.
9. The browser periodically calls `/api/tasks` and updates the dashboard counters and existing task-status badges.

The API request does not wait for the worker to finish. Queueing and processing are separate operations.

---

## Architecture

### Service architecture

All five services are attached to the Compose-created default network. Services discover one another by their Compose service names.

```mermaid
flowchart TB
    B["User browser<br/>http://localhost:8081"]
    subgraph HOST["Host machine"]
      subgraph COMPOSE["Docker Compose project: compose-lab"]
        subgraph NET["Default network: compose-lab_default"]
          N["Nginx<br/>nginx:80"]
          A["Flask API<br/>api:5000"]
          W["Python worker"]
          R[("Redis<br/>redis:6379")]
          D[("MySQL<br/>db:3306")]
          N -->|"proxy_pass"| A
          A -->|"SQL queries"| D
          A -->|"RPUSH task_queue"| R
          W -->|"BLPOP task_queue"| R
          W -->|"status updates"| D
        end
        MV1[("mysql_data")]
        MV2[("redis_data")]
        D --- MV1
        R --- MV2
      end
    end
    B -->|"HTTP :8081 → :80"| N
```

**Important:** The browser reaches Nginx through the host-published port. Flask, MySQL and Redis are not published directly to the host. Internal service-to-service communication uses the Compose network.

### Task-processing lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Browser
    participant Nginx
    participant API as Flask API
    participant DB as MySQL
    participant Redis
    participant Worker

    User->>Browser: Submit task form
    Browser->>Nginx: POST /tasks
    Nginx->>API: Forward request
    API->>DB: INSERT task (pending)
    DB-->>API: Return task ID
    API->>Redis: RPUSH task_queue, task_id
    API-->>Browser: Redirect to dashboard

    Worker->>Redis: BLPOP task_queue
    Redis-->>Worker: Return task ID
    Worker->>DB: UPDATE status = processing
    Note over Worker: Perform background work
    Worker->>DB: UPDATE status = completed

    loop Every 2 seconds
        Browser->>Nginx: GET /api/tasks
        Nginx->>API: Forward request
        API->>DB: Fetch tasks and aggregate statistics
        DB-->>API: Latest task data
        API-->>Nginx: JSON response
        Nginx-->>Browser: JSON response
        Note over Browser: Update counters and status badges
    end
```

The worker is independent of the web request. Redis passes the task identifier to the worker, and MySQL remains the source of truth for task status.

### Storage architecture

| Storage | Compose declaration | Container location | Purpose |
|---|---|---|---|
| MySQL named volume | `mysql_data` | `/var/lib/mysql` | Persistent database files |
| Redis named volume | `redis_data` | `/data` | Redis append-only persistence |
| MySQL initialization bind mount | `./mysql` | `/docker-entrypoint-initdb.d` | SQL initialization files |
| Nginx configuration bind mount | `./nginx/default.conf` | `/etc/nginx/conf.d/default.conf` | Reverse proxy configuration |
| API source bind mount | `./app` | `/app/app` | Development source files |
| Worker source bind mount | `./app` | `/app/app` | Development source files |

The application and Nginx configuration mounts are read-only in the containers. The named volumes are managed by Docker and are separate from these host-directory bind mounts.

```mermaid
flowchart LR
    subgraph HOST["Host project directory"]
      APP["./app"]
      SQL["./mysql"]
      CONF["./nginx/default.conf"]
    end
    subgraph CONTAINERS["Containers"]
      API["api:/app/app"]
      WORKER["worker:/app/app"]
      INIT["db:/docker-entrypoint-initdb.d"]
      NGINX["nginx:/etc/nginx/conf.d/default.conf"]
      MYSQLDATA[("mysql_data<br/>/var/lib/mysql")]
      REDISDATA[("redis_data<br/>/data")]
    end
    APP -. "read-only bind mount" .-> API
    APP -. "read-only bind mount" .-> WORKER
    SQL -. "read-only bind mount" .-> INIT
    CONF -. "read-only bind mount" .-> NGINX
```

### Network and port mapping

| Connection | Address | Visibility |
|---|---|---|
| Browser → Nginx | `localhost:8081` | Published to host |
| Nginx → Flask API | `api:5000` | Internal Compose network |
| Flask API → MySQL | `db:3306` | Internal Compose network |
| Flask API → Redis | `redis:6379` | Internal Compose network |
| Worker → MySQL | `db:3306` | Internal Compose network |
| Worker → Redis | `redis:6379` | Internal Compose network |

The published port uses the format:

```text
HOST_PORT:CONTAINER_PORT
8081:80
```

The host listens on port `8081`, and Docker forwards traffic to port `80` inside the Nginx container. Nginx then forwards application requests to `api:5000`.

---

## Prerequisites

Install or configure:

- Docker Engine
- Docker Compose plugin
- Docker Buildx
- Git (for cloning and version control)
- A terminal with Bash
- Neovim or another text editor

Verify the tools:

```bash
docker --version
docker compose version
docker buildx version
git --version
```

Verify that the Docker daemon is running:

```bash
docker info
```

On a systemd-based Linux distribution, check and start Docker with:

```bash
sudo systemctl status docker
sudo systemctl start docker
```

Check that host port `8081` is available:

```bash
sudo ss -ltnp 'sport = :8081'
```

If the command returns no listener, nothing is currently listening on that port. If it is occupied, select another host port and update the Nginx `ports` mapping in `compose.yaml`.

---

## Clone or Create the Project Directory

Clone the repository after it has been pushed to GitHub:

```bash
git clone <YOUR_REPOSITORY_URL>
cd compose-lab
```

For a local project that has not yet been pushed:

```bash
mkdir -p ~/docker-learning/compose-lab
cd ~/docker-learning/compose-lab
```

Inspect the current directory:

```bash
pwd
ls -la
tree -a
```

The Compose commands in this README are intended to be run from the project root, where `compose.yaml` is located.

---

## Project Structure

```text
compose-lab/
├── app/
│   ├── __init__.py
│   ├── api.py
│   ├── worker.py
│   └── templates/
│       └── index.html
├── config/
│   ├── mysql.env.example
│   ├── app.env.example
│   ├── mysql.env
│   └── app.env
├── mysql/
│   └── init.sql
├── nginx/
│   └── default.conf
├── .dockerignore
├── .gitignore
├── Dockerfile
├── compose.yaml
├── requirements.txt
└── README.md
```

### Directory responsibilities

| Path | Purpose |
|---|---|
| `app/api.py` | Flask routes, form handling, database access and JSON endpoint |
| `app/worker.py` | Redis queue consumer and background task processor |
| `app/templates/index.html` | Jinja-powered Task Dashboard |
| `config/` | Environment templates and local runtime environment files |
| `mysql/init.sql` | Creates the task table and indexes |
| `nginx/default.conf` | Reverse proxy configuration |
| `Dockerfile` | Builds the custom Python application image |
| `compose.yaml` | Defines services, dependencies, networks, volumes and ports |
| `requirements.txt` | Python dependencies |
| `.dockerignore` | Excludes unnecessary files from the Docker build context |
| `.gitignore` | Excludes local configuration, secrets and generated files from Git |

---

## Configuration and Environment Files

### 1. Python dependencies

File: `requirements.txt`

```text
Flask==3.1.2
mysql-connector-python==9.5.0
redis==6.4.0
gunicorn==23.0.0
```

| Package | Role |
|---|---|
| Flask | Web framework and HTTP routes |
| `mysql-connector-python` | MySQL database driver |
| `redis` | Redis client for queue operations |
| Gunicorn | Production-style WSGI server for Flask |

### 2. MySQL initialization script

File: `mysql/init.sql`

```sql
USE compose_lab_db;

CREATE TABLE IF NOT EXISTS tasks (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    description VARCHAR(1000),
    priority ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
    status ENUM('pending', 'processing', 'completed', 'failed') NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_task_status (status),
    INDEX idx_created_at (created_at)
);
```

The table stores:

| Column | Purpose |
|---|---|
| `id` | Unique auto-incrementing task identifier |
| `title` | Required task title, maximum 150 characters |
| `description` | Optional description, maximum 1000 characters |
| `priority` | `low`, `medium` or `high` |
| `status` | `pending`, `processing`, `completed` or `failed` |
| `created_at` | Task creation timestamp |
| `updated_at` | Automatically updated timestamp |

Indexes are created on `status` and `created_at` to support common dashboard queries.

The official MySQL image runs SQL files mounted under `/docker-entrypoint-initdb.d/` when it initializes an **empty database data directory**. It does not rerun these initialization scripts every time the container starts.

### 3. MySQL environment template

File: `config/mysql.env.example`

```env
MYSQL_ROOT_PASSWORD=composeLabRoot_ChangeMe
MYSQL_DATABASE=compose_lab_db
MYSQL_USER=compose_lab_user
MYSQL_PASSWORD=composeLabApp_ChangeMe
```

These are demonstration values. Use private values in the real local `config/mysql.env` file.

### 4. Application environment template

File: `config/app.env.example`

```env
APP_ENV=development
DB_HOST=db
DB_PORT=3306
DB_NAME=compose_lab_db
DB_USER=compose_lab_user
DB_PASSWORD=composeLabApp_ChangeMe
REDIS_HOST=redis
REDIS_PORT=6379
FLASK_SECRET_KEY=replace_with_a_random_secret
```

The hostnames `db` and `redis` are Compose service names. Docker's embedded DNS resolves these names from other services on the same Compose network.

Do not use `localhost` for MySQL or Redis inside the API and worker containers. Inside a container, `localhost` refers to that same container, not another Compose service.

### 5. Create local environment files

From the project root:

```bash
cp config/mysql.env.example config/mysql.env
cp config/app.env.example config/app.env
```

Edit local values:

```bash
nvim config/mysql.env
nvim config/app.env
```

The following values must match:

| MySQL file | Application file |
|---|---|
| `MYSQL_DATABASE` | `DB_NAME` |
| `MYSQL_USER` | `DB_USER` |
| `MYSQL_PASSWORD` | `DB_PASSWORD` |

`DB_HOST`, `DB_PORT`, `REDIS_HOST` and `REDIS_PORT` describe how the application reaches the other Compose services.

Inspect the configuration directory:

```bash
ls config/
ls -la config/
```

### 6. Git ignore configuration

The `.gitignore` should keep actual environment files out of Git while allowing the example templates to be committed.

```gitignore
# Environment files and secrets
**/*.env
!**/*.env.example

# Python
__pycache__/
*.py[cod]
.venv/
venv/

# IDE and OS
.vscode/
.idea/
.DS_Store
Thumbs.db

# Logs
*.log
```

Check whether local environment files are ignored:

```bash
git check-ignore -v config/mysql.env config/app.env
```

Check repository status:

```bash
git status --short
```

Only `.env.example` files should be committed. Never commit real credentials or the actual `.env` files.

### 7. Docker build context exclusions

The `.dockerignore` file excludes files that do not need to be sent to the Docker builder. The project includes exclusions for local environment files, Python caches, bytecode and virtual environments.

Relevant rules:

```dockerignore
# Exclude actual environment files
**/*.env
!**/*.env.example

# Exclude Python cache
**/__pycache__
**/*.pyc
**/.venv
```

`.gitignore` and `.dockerignore` solve different problems:

| File | Applies to | Purpose |
|---|---|---|
| `.gitignore` | Git | Stops untracked files from being added to commits |
| `.dockerignore` | Docker build context | Prevents matching files from being sent to the builder |

A `.dockerignore` rule does not control Compose `env_file` loading or runtime bind mounts.

---

## Application Components

### Flask API — `app/api.py`

The API is responsible for:

- Rendering the dashboard at `GET /`
- Accepting a new task at `POST /tasks`
- Validating title, description and priority
- Creating a `pending` task in MySQL
- Pushing the task ID to Redis list `task_queue`
- Returning live task data from `GET /api/tasks`
- Exposing a basic dependency check at `GET /health`

The dashboard query displays the latest 50 tasks. The aggregate statistics query counts task statuses across the entire table, not just the 50 displayed tasks.

The Flask application uses environment variables to configure database, Redis and session-secret settings. For reliable template reloading during development, enable `TEMPLATES_AUTO_RELOAD` in `app/api.py`:

### Background worker — `app/worker.py`

The worker runs independently from the Flask API.

Its main operations are:

1. Connect to Redis and MySQL.
2. Wait for an item using `BLPOP task_queue`.
3. Read the task ID returned by Redis.
4. Update the task to `processing`.
5. Simulate background work.
6. Update the task to `completed`.
7. Attempt to mark the task `failed` if processing raises an exception.

The worker blocks while waiting for a queue item instead of continuously polling Redis.

The demonstration worker uses a short `time.sleep()` to simulate a background job. Replace that section with real application work when extending the project.

### Dashboard — `app/templates/index.html`

The dashboard is rendered by Flask and Jinja. It is not a standalone static HTML file.

The page displays:

- Total task count
- Pending task count
- Processing task count
- Completed task count
- Recent task cards
- Task priority and current status
- A form for submitting new tasks

The page uses a blue, white and dark-navy visual theme.

### Nginx — `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name localhost;

    location / {
        proxy_pass http://api:5000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Nginx listens on port `80` inside its container. It forwards requests to the `api` service on port `5000`.

The hostname `api` is resolved through Compose service discovery.

---

## Dockerfile Explained

The Dockerfile builds one application image for both Flask API and worker services.

```dockerfile
# syntax=docker/dockerfile:1
ARG PYTHON_VERSION=3.12.16
FROM python:${PYTHON_VERSION}-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

ARG UID=10001
RUN adduser \
    --disabled-password \
    --gecos "" \
    --home "/nonexistent" \
    --shell "/sbin/nologin" \
    --no-create-home \
    --uid "${UID}" \
    appuser

RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=bind,source=requirements.txt,target=requirements.txt \
    python -m pip install -r requirements.txt

USER appuser

COPY --chown=appuser:appuser app/ ./app/

EXPOSE 5000

CMD ["gunicorn", "--bind=0.0.0.0:5000", "app.api:app"]
```

### Important Dockerfile instructions

| Instruction | Purpose |
|---|---|
| `# syntax=docker/dockerfile:1` | Selects the BuildKit Dockerfile frontend |
| `ARG PYTHON_VERSION` | Makes the Python base version configurable at build time |
| `FROM ...-slim` | Starts from the smaller Python slim image |
| `ENV PYTHONDONTWRITEBYTECODE=1` | Prevents writing Python bytecode files |
| `ENV PYTHONUNBUFFERED=1` | Sends Python output directly to container logs |
| `WORKDIR /app` | Sets the application working directory |
| `ARG UID=10001` | Defines the non-root user's numeric ID |
| `RUN adduser ...` | Creates a dedicated application user |
| `RUN --mount=type=cache` | Caches pip downloads across builds |
| `RUN --mount=type=bind` | Temporarily exposes `requirements.txt` to the build step |
| `USER appuser` | Runs the application as a non-root user |
| `COPY --chown` | Copies application source with the correct ownership |
| `EXPOSE 5000` | Documents the application's listening port |
| `CMD` | Provides the default Gunicorn startup command |

The BuildKit cache mount improves repeat builds by reusing downloaded Python packages. The requirements file is mounted for the installation step rather than copied into a separate permanent layer.

### Why one image is used for two services

The API uses the Dockerfile's default command:

```bash
gunicorn --bind=0.0.0.0:5000 app.api:app
```

The worker overrides that command in Compose:

```yaml
command: ["python", "-m", "app.worker"]
```

Both services share the installed dependencies and application source, but execute different processes.

---

## Docker Compose Configuration

File: `compose.yaml`

```yaml
services:
  # Flask API
  api:
    image: compose-lab:dev
    build:
      context: .
    restart: unless-stopped

    env_file:
      - ./config/app.env

    expose:
      - "5000"

    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy

    volumes:
      - ./app:/app/app:ro

    command:
      - gunicorn
      - --reload
      - --bind=0.0.0.0:5000
      - app.api:app

  # Background worker
  worker:
    image: compose-lab:dev
    restart: unless-stopped

    env_file:
      - ./config/app.env

    command: ["python", "-m", "app.worker"]

    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_healthy

    volumes:
      - ./app:/app/app:ro

  # MySQL database
  db:
    image: mysql:8.4
    restart: unless-stopped

    env_file:
      - ./config/mysql.env

    volumes:
      - mysql_data:/var/lib/mysql
      - ./mysql:/docker-entrypoint-initdb.d:ro

    healthcheck:
      test:
        - CMD-SHELL
        - 'mysqladmin ping -h 127.0.0.1 -uroot -p"$${MYSQL_ROOT_PASSWORD}" --silent'
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  # Redis job queue
  redis:
    image: redis:7-alpine
    restart: unless-stopped

    command: ["redis-server", "--appendonly", "yes"]

    volumes:
      - redis_data:/data

    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5

  # Nginx reverse proxy
  nginx:
    image: nginx:alpine
    restart: unless-stopped

    ports:
      - "8081:80"

    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro

    depends_on:
      api:
        condition: service_started

volumes:
  mysql_data:
  redis_data:
```

### Compose concepts demonstrated

| Compose feature | How it is used |
|---|---|
| `services` | Defines the five containers |
| `image` | Selects the image used by a service |
| `build.context` | Defines the directory used to build the custom image |
| `restart: unless-stopped` | Restarts services after unexpected exits unless explicitly stopped |
| `env_file` | Loads application and database environment variables |
| `expose` | Documents the API's internal service port |
| `ports` | Publishes Nginx to the host |
| `depends_on` | Defines service startup ordering and health conditions |
| `healthcheck` | Tests MySQL and Redis readiness |
| `command` | Overrides the image's default process |
| `volumes` | Configures named volumes and bind mounts |
| `:ro` | Makes a bind mount read-only inside the container |

### `depends_on` and health checks

The API and worker depend on MySQL and Redis with `condition: service_healthy`. Compose waits for the dependencies' health checks to pass before starting those dependent services.

Nginx uses `condition: service_started` for the API. This checks that the API container has started; it does not guarantee that the Flask application has completed its startup sequence.

### Named volumes are created automatically

The volume declarations:

```yaml
volumes:
  mysql_data:
  redis_data:
```

are enough for Compose to create the volumes when the project is started. There is no need to run `docker volume create` manually.

With the default Compose project name, the actual volume names are:

```text
compose-lab_mysql_data
compose-lab_redis_data
```

---

# Build and Run the Project

Run all commands from the `compose-lab` project root.

## Step 1: Check local configuration

Inspect environment files:

```bash
ls config/
ls -la config/
```

Expected files:

```text
app.env
app.env.example
mysql.env
mysql.env.example
```

Edit them when needed:

```bash
nvim config/mysql.env
nvim config/app.env
```

Keep actual credentials in the local `.env` files. The example files are templates.

## Step 2: Validate the Compose file

Print the fully resolved Compose configuration:

```bash
docker compose config
```

This resolves YAML, environment-file values, paths, service dependencies, mounts, ports, and named volumes. It is useful for checking what Compose will apply.

For validation without printing the normalized configuration:

```bash
docker compose config --quiet
```

No output indicates that Compose accepted the configuration.

Configuration validation does not start containers.

## Step 3: Pull infrastructure images

Pull MySQL and Redis before starting the infrastructure:

```bash
docker compose pull db redis
```

This downloads the images referenced by the `db` and `redis` services.

The Python image is obtained by the Dockerfile build. The Nginx image is pulled when the Nginx service is brought up if it is not already available locally.

## Step 4: Inspect Docker networks and volumes

List Docker networks:

```bash
docker network ls
```

List named volumes:

```bash
docker volume ls
```

Compose creates a project-scoped default network and named volumes when the services are first started.

The network name for this project is:

```text
compose-lab_default
```

The named volumes are:

```text
compose-lab_mysql_data
compose-lab_redis_data
```

## Step 5: Start MySQL and Redis

Start only the two infrastructure services:

```bash
docker compose up -d db redis
```

| Argument | Purpose |
|---|---|
| `up` | Creates and starts the selected services |
| `-d` | Runs containers in detached/background mode |
| `db redis` | Limits the operation to MySQL and Redis, plus required dependencies |

Compose automatically creates the default network and named volumes declared in `compose.yaml`.

Inspect the services:

```bash
docker compose ps
docker ps
docker container ps
docker container ps -a
docker compose ps -a
```

These commands show running containers or all containers, depending on the command and options.

## Step 6: Verify MySQL

Open a MySQL shell inside the database container:

```bash
docker compose exec db mysql -u compose_lab_user -p compose_lab_db
```

| Argument | Purpose |
|---|---|
| `docker compose exec` | Executes a command in an existing Compose service container |
| `db` | Targets the MySQL service |
| `mysql` | Starts the MySQL client |
| `-u compose_lab_user` | Selects the application database user |
| `-p` | Prompts for the password without putting it in the command |
| `compose_lab_db` | Selects the database |

Inside the MySQL shell, inspect the schema and records:

```sql
SHOW TABLES;

DESCRIBE tasks;

SELECT * FROM tasks;
```

Exit the shell:

```sql
exit
```

The initial database was verified to contain the `tasks` table with the expected seven columns and indexes. Before any task submission, the table was empty.

### Run a one-shot SQL query

To query task records without opening the interactive MySQL shell:

```bash
docker compose exec db mysql \
  -u compose_lab_user \
  -p compose_lab_db \
  -e "SELECT id, title, priority, status, created_at FROM tasks;"
```

The `-e` option means execute the SQL statement and exit. The `-p` option prompts for the database password.

## Step 7: Verify Redis

Run:

```bash
docker compose exec redis redis-cli ping
```

Expected output:

```text
PONG
```

This verifies that the Redis server responds to a command from inside the Redis service container.

## Step 8: Build the application image with Buildx

List available Buildx builders:

```bash
docker buildx ls
```

The development environment showed these builders:

- `llb_builder` — Docker-container BuildKit builder
- `native_builder` — Docker-container BuildKit builder
- `default` — Docker driver
- `desktop-linux` — Docker driver

Select the `native_builder`:

```bash
docker buildx use native_builder
```

Verify the active builder:

```bash
docker buildx ls
```

Bootstrap and inspect the selected builder:

```bash
docker buildx inspect native_builder --bootstrap
```

Build the image:

```bash
docker buildx build --tag compose-lab:dev --load .
```

| Argument | Purpose |
|---|---|
| `buildx build` | Builds an image using Buildx |
| `--tag compose-lab:dev` | Names the image `compose-lab` with tag `dev` |
| `--load` | Loads the built image into the local Docker image store |
| `.` | Uses the current directory as the build context |

The final `.` is required. It tells Buildx where to find the Dockerfile and files used by the build.

`--load` is important when using a Docker-container Buildx builder and then starting containers through the local Docker Engine. Without an export option, the result may remain only in the builder's cache.

The build output showed BuildKit resolving the Dockerfile frontend, using `python:3.12.16-slim`, installing Python requirements, copying the application, and exporting the `compose-lab:dev` image.

Inspect the image:

```bash
docker images
docker image inspect compose-lab:dev
docker image history compose-lab:dev
```

To display the image's root filesystem layer identifiers:

```bash
docker image inspect \
  --format='{{range .RootFS.Layers}}{{println .}}{{end}}' \
  compose-lab:dev
```

The image is shared by both `api` and `worker`.

## Step 9: Start the API and worker

For an initial Compose-managed build and startup, the command used was:

```bash
docker compose up -d --build api worker
```

This asks Compose to build the application image and start the API and worker services.

If the image has already been built explicitly with Buildx, it can be started without another build:

```bash
docker compose up -d api worker
```

For the current development configuration, the API and worker use source bind mounts. To recreate only those two containers after changing their Compose settings:

```bash
docker compose up -d --no-deps --force-recreate api worker
```

| Option | Purpose |
|---|---|
| `-d` | Runs the containers in the background |
| `--no-deps` | Does not restart their dependency services |
| `--force-recreate` | Recreates the selected containers even if Compose considers their configuration unchanged |
| `api worker` | Targets only these services |

This command reuses the existing image. It does not rebuild it.

## Step 10: Verify the Flask application

Inspect API and worker logs:

```bash
docker compose logs --tail=50 api worker
```

The API logs should show Gunicorn starting and listening on `0.0.0.0:5000`. The worker logs should show that the background worker has started.

Test the Flask dashboard from inside the API container:

```bash
docker compose exec api python -c "import urllib.request; r = urllib.request.urlopen('http://127.0.0.1:5000/'); print('HTTP Status:', r.status); print('Content-Type:', r.headers.get('Content-Type')); print('Dashboard rendered:', b'Task Dashboard' in r.read())"
```

Expected result:

```text
HTTP Status: 200
Content-Type: text/html; charset=utf-8
Dashboard rendered: True
```

This verifies that Gunicorn serves the Flask route and that the HTML template renders.

## Step 11: Submit and process a task

A form submission was tested from inside the API container using Python's standard HTTP client:

```bash
docker compose exec api python -c "
from urllib.parse import urlencode
from urllib.request import Request, urlopen

data = urlencode({
    'title': 'Docker Compose Test',
    'description': 'Testing the complete background processing pipeline.',
    'priority': 'high'
}).encode()

request = Request('http://127.0.0.1:5000/tasks', data=data)
response = urlopen(request)

print('HTTP Status:', response.status)
print('Dashboard rendered:', b'Task Dashboard' in response.read())
"
```

Expected result:

```text
HTTP Status: 200
Dashboard rendered: True
```

This exercises the Flask POST route. The task is inserted into MySQL and its ID is pushed into Redis.

## Step 12: Inspect the database and worker logs

Check the background worker:

```bash
docker compose logs --tail=50 api worker
```

The worker log should show messages similar to:

```text
[WORKER] INFO: Background worker started.
[WORKER] INFO: Received item from queue: task_queue
[WORKER] INFO: Received task ID: 1
[WORKER] INFO: Task 1 is processing.
[WORKER] INFO: Task 1 completed successfully.
```

Inspect task records:

```bash
docker compose exec db mysql \
  -u compose_lab_user \
  -p compose_lab_db \
  -e "SELECT id, title, priority, status, created_at FROM tasks;"
```

A successful end-to-end run showed the `Docker Compose Test` task with `high` priority and `completed` status.

The database is the durable record of task state. Redis is used to pass task IDs from the API to the worker.

## Step 13: Configure and start Nginx

Edit the Nginx configuration:

```bash
nvim nginx/default.conf
```

Edit the Compose configuration:

```bash
nvim compose.yaml
```

Validate the configuration:

```bash
docker compose config
```

Start Nginx:

```bash
docker compose up -d nginx
```

### Port 8080 conflict encountered

The first attempt used:

```yaml
ports:
  - "8080:80"
```

Nginx could not start because host port `8080` was already in use by a local Java process.

Inspect the port:

```bash
sudo ss -ltnp 'sport = :8080'
```

The output showed a Java process listening on port `8080`. The process was left untouched.

The Compose mapping was changed to:

```yaml
ports:
  - "8081:80"
```

Nginx was started again:

```bash
docker compose up -d nginx
```

This succeeded. The browser address is therefore:

```text
http://localhost:8081
```

The host uses `8081`; Nginx still listens on container port `80`.

## Step 14: Verify the complete application

Check the containers:

```bash
docker compose ps
```

The verified project state showed all five services running:

| Service | Verified status |
|---|---|
| `api` | Up |
| `worker` | Up |
| `db` | Up (healthy) |
| `redis` | Up (healthy) |
| `nginx` | Up |

Open the dashboard:

```text
http://localhost:8081
```

Submit a task using the browser form. Confirm that the task appears in the activity list.

---

## Live Dashboard Updates

The dashboard initially displayed the latest status only when a page request occurred. A task could be marked `completed` in MySQL by the worker while the browser still showed an older status until the page was reloaded.

This was improved using a JSON API endpoint and browser polling.

### JSON endpoint

The Flask route:

```text
GET /api/tasks
```

returns task records and aggregate statistics as JSON.

The response contains:

- `tasks`: latest 50 task records
- `stats.total`
- `stats.pending`
- `stats.processing`
- `stats.completed`
- `stats.failed`

The API calculates dashboard totals across the entire tasks table, even though the visible task list is limited to the most recent 50 records.

### Test the endpoint through Nginx

```bash
curl -i http://localhost:8081/api/tasks
```

The `-i` option displays the HTTP response headers along with the response body.

The endpoint returned `HTTP/1.1 200 OK`, `Content-Type: application/json`, and the task data.

Example response from the verified test:

```json
{
  "stats": {
    "completed": 2,
    "failed": 0,
    "pending": 0,
    "processing": 0,
    "total": 2
  },
  "tasks": [
    {
      "created_at": "2026-12-30 16:48:43",
      "description": "Testing the workflow. ID=2.",
      "id": 2,
      "priority": "high",
      "status": "completed",
      "title": "TASK_2"
    },
    {
      "created_at": "2026-12-30 16:19:43",
      "description": "Testing the complete background processing pipeline.",
      "id": 1,
      "priority": "high",
      "status": "completed",
      "title": "Docker Compose Test"
    }
  ]
}
```

### Browser polling

The dashboard's JavaScript calls `/api/tasks` every two seconds. It updates:

- Total, pending, processing and completed counters
- Task status badge text
- Status badge color

The browser uses `setTimeout` to schedule the next request after the previous request completes. This avoids overlapping polling requests.

### Verified behaviour

A new task was submitted through the browser. Its status changed automatically and displayed `completed` without a manual page reload.

The live-update path is:

```text
Worker updates MySQL
        ↓
Browser requests /api/tasks
        ↓
Flask reads MySQL
        ↓
Flask returns JSON
        ↓
JavaScript updates the dashboard
```

Polling is a simple learning-friendly approach. It is not the same as WebSockets or Server-Sent Events, which can provide server-pushed updates.

---

## Development Workflow with Bind Mounts

The initial application image contains a copy of the `app/` source directory because the Dockerfile uses:

```dockerfile
COPY --chown=appuser:appuser app/ ./app/
```

For development, Compose additionally mounts the host source directory over `/app/app`:

```yaml
volumes:
  - ./app:/app/app:ro
```

This is configured for both `api` and `worker`.

### Why use both `COPY` and a bind mount?

- `COPY` places application source into the image. This makes the image self-contained when it is run without a development mount.
- The bind mount overlays the source directory with the current host files while the development containers run.
- `:ro` makes the mounted source read-only inside the container.
- The image still contains the source as a fallback when the mount is not present.

### API reload behaviour

Add this setting immediately after creating the Flask application in `app/api.py`:

```python
app.config["TEMPLATES_AUTO_RELOAD"] = True
```

The API command in Compose is:

```yaml
command:
  - gunicorn
  - --reload
  - --bind=0.0.0.0:5000
  - app.api:app
```

Gunicorn's `--reload` watches the application files and restarts the API worker process when Python source changes.

This tells Flask to reload Jinja templates when they change.

### What happens after changing files?

| Changed file | Rebuild image? | Required action |
|---|---:|---|
| `app/api.py` | No | Gunicorn reloads the API process |
| `app/templates/index.html` | No | Flask reloads the template |
| `app/worker.py` | No | Restart the worker to run the updated code |
| `requirements.txt` | Yes | Rebuild to install changed dependencies |
| `Dockerfile` | Yes | Rebuild the image |
| `compose.yaml` | Usually no | Recreate the affected containers if service configuration changed |
| `nginx/default.conf` | No | Restart or reload Nginx to apply the changed Nginx configuration |
| `mysql/init.sql` | No image rebuild | Existing database volumes are not automatically reinitialized |

Restart the worker after editing `worker.py`:

```bash
docker compose restart worker
```

Recreate containers after changing their Compose configuration:

```bash
docker compose up -d --no-deps --force-recreate api worker
```

Rebuild when dependencies or image instructions change:

```bash
docker buildx build --tag compose-lab:dev --load .
```

Then recreate the application services:

```bash
docker compose up -d --no-deps --force-recreate api worker
```

**Development rule:** Ordinary application-source edits are reflected through bind mounts. Dependency and image-layer changes still require a rebuild.

The development configuration uses Gunicorn's reload option. For a production deployment, remove the development bind mounts and `--reload`, build an immutable application image, and use deployment-specific secrets and security settings.

---

## Understanding Docker Compose Behaviour

### `up`, `start`, `restart` and `exec`

| Command | Behaviour |
|---|---|
| `docker compose up -d` | Creates and starts services in the background |
| `docker compose up -d --build` | Builds images when needed and starts services |
| `docker compose start` | Starts existing stopped containers |
| `docker compose stop` | Stops containers without removing them |
| `docker compose restart` | Restarts existing containers |
| `docker compose exec` | Executes a command inside an already-running service container |
| `docker compose logs` | Reads container logs |
| `docker compose down` | Stops and removes the project's containers and default network |

`up` reconciles the declared Compose configuration with the running project. `start` only starts containers that already exist.

### `image`, `build` and Buildx

The application services use both:

```yaml
image: compose-lab:dev
build:
  context: .
```

- `image` gives the resulting image a local name and tag.
- `build` tells Compose how to build the image.
- Buildx provides the BuildKit-backed build process.
- `--load` makes the result available to the local Docker Engine.

A direct Buildx build:

```bash
docker buildx build --tag compose-lab:dev --load .
```

does not itself recreate running containers. After a new image is built, recreate the services to use it.

### `expose` versus `ports`

The API uses:

```yaml
expose:
  - "5000"
```

This documents the internal port used by other services on the Compose network. It does not publish port `5000` on the host.

Nginx uses:

```yaml
ports:
  - "8081:80"
```

This publishes Nginx's container port to the host.

### Named volumes versus bind mounts

| Named volume | Bind mount |
|---|---|
| Managed by Docker | Points to a host filesystem path |
| Appropriate for database files | Appropriate for source and configuration files |
| Data survives container recreation | Host files remain on the host |
| Declared by a volume name | Declared using a host path |
| Example: `mysql_data:/var/lib/mysql` | Example: `./app:/app/app:ro` |

Removing a container does not automatically remove its named volume.

### Health checks versus startup order

`depends_on` with `condition: service_healthy` waits for the configured health check to pass. This is stronger than merely starting a dependency container.

MySQL health check:

```yaml
test:
  - CMD-SHELL
  - 'mysqladmin ping -h 127.0.0.1 -uroot -p"$${MYSQL_ROOT_PASSWORD}" --silent'
```

Redis health check:

```yaml
test: ["CMD", "redis-cli", "ping"]
```

The double dollar sign in `$${MYSQL_ROOT_PASSWORD}` prevents Compose from expanding the variable on the host. The variable is expanded inside the container by the shell.

---

## Useful Docker Commands

Run these from the Compose project root unless the command is explicitly system-wide.

### Compose configuration

```bash
docker compose config
docker compose config --quiet
```

### Pull images

```bash
docker compose pull db redis
```

### Start and inspect services

```bash
docker compose up -d db redis
docker compose up -d --build api worker
docker compose up -d nginx
docker compose up -d --no-deps --force-recreate api worker
docker compose ps
docker compose ps -a
```

### Inspect all containers

```bash
docker ps
docker container ps
docker container ps -a
```

### Logs

```bash
docker compose logs --tail=50 api worker
docker compose logs -f api
docker compose logs -f worker
docker compose logs -f db
docker compose logs -f redis
docker compose logs -f nginx
```

`--tail=50` is an option to `docker compose logs`, not to `docker compose` itself.

### Execute commands inside services

```bash
docker compose exec api python --version
docker compose exec db mysql -u compose_lab_user -p compose_lab_db
docker compose exec redis redis-cli ping
```

### Database checks

```bash
docker compose exec db mysql -u compose_lab_user -p compose_lab_db
```

Inside MySQL:

```sql
SHOW TABLES;
DESCRIBE tasks;
SELECT * FROM tasks;
SELECT id, title, priority, status, created_at FROM tasks;
```

One-shot query:

```bash
docker compose exec db mysql \
  -u compose_lab_user \
  -p compose_lab_db \
  -e "SELECT id, title, priority, status, created_at FROM tasks;"
```

### Redis checks

```bash
docker compose exec redis redis-cli ping
docker compose exec redis redis-cli LLEN task_queue
docker compose exec redis redis-cli LRANGE task_queue 0 -1
```

The last two commands inspect the queue length and its current list items. A task may disappear from the list quickly because the worker consumes it using `BLPOP`.

### Network and volume inspection

```bash
docker network ls
docker volume ls
docker volume inspect compose-lab_mysql_data
docker volume inspect compose-lab_redis_data
```

Inspect the Compose network:

```bash
docker network inspect compose-lab_default
```

### Buildx

```bash
docker buildx ls
docker buildx use native_builder
docker buildx inspect native_builder --bootstrap
docker buildx build --tag compose-lab:dev --load .
```

### Image inspection

```bash
docker images
docker image inspect compose-lab:dev
docker image history compose-lab:dev
```

### HTTP checks

Dashboard through Nginx:

```bash
curl -i http://localhost:8081/
```

JSON API through Nginx:

```bash
curl -i http://localhost:8081/api/tasks
```

Internal Flask dashboard from the API container:

```bash
docker compose exec api python -c "import urllib.request; r = urllib.request.urlopen('http://127.0.0.1:5000/'); print(r.status)"
```

### Port inspection

```bash
sudo ss -ltnp 'sport = :8080'
sudo ss -ltnp 'sport = :8081'
```

### Edit configuration and source

```bash
nvim compose.yaml
nvim Dockerfile
nvim app/api.py
nvim app/worker.py
nvim app/templates/index.html
nvim mysql/init.sql
nvim nginx/default.conf
nvim config/mysql.env
nvim config/app.env
```

---

## Troubleshooting and Lessons Learned

### 1. Host port 8080 is already in use

The first Nginx startup failed with an error similar to:

```text
failed to bind host port 0.0.0.0:8080/tcp:
address already in use
```

Inspect the process:

```bash
sudo ss -ltnp 'sport = :8080'
```

The project environment showed a Java process using port `8080`. The Java process was not terminated.

Change the Compose mapping from:

```yaml
ports:
  - "8080:80"
```

to:

```yaml
ports:
  - "8081:80"
```

Then start Nginx again:

```bash
docker compose up -d nginx
```

Open:

```text
http://localhost:8081
```

### 2. Buildx says that a path argument is required

An incomplete command was tried:

```bash
docker buildx build --tag compose-lab:dev --load
```

Buildx reported that `buildx build` requires a build context argument.

Correct command:

```bash
docker buildx build --tag compose-lab:dev --load .
```

The final `.` is the current directory and build context.

### 3. `docker compose --tail=50` is not a valid command

An incorrect form was tried:

```bash
docker compose --tail=50 api worker
```

The `--tail` option belongs to the logs subcommand.

Correct command:

```bash
docker compose logs --tail=50 api worker
```

### 4. MySQL query option is incorrect

The `-r` option is not the MySQL client's execute option. It means raw output.

Use `-e` to execute an SQL statement:

```bash
docker compose exec db mysql \
  -u compose_lab_user \
  -p compose_lab_db \
  -e "SELECT * FROM tasks;"
```

### 5. Container cannot resolve `db` or `redis`

Inside Compose, use service names as hostnames:

```env
DB_HOST=db
REDIS_HOST=redis
```

The API and worker must be attached to the same Compose network as those services. Compose creates the default network automatically.

Do not use `localhost` for another container's database or Redis service.

### 6. MySQL is not healthy

Inspect MySQL logs:

```bash
docker compose logs --tail=100 db
```

Inspect service state:

```bash
docker compose ps
```

Check the health check from inside the service:

```bash
docker compose exec db \
  sh -c 'mysqladmin ping -h 127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD" --silent'
```

Wait for database initialization to finish before starting dependent services.

### 7. MySQL initialization SQL did not run

The official MySQL image runs scripts under `/docker-entrypoint-initdb.d/` only while initializing an empty data directory.

If `mysql_data` already contains a database, changing `mysql/init.sql` does not automatically rerun the script.

For an existing database, apply the SQL manually or use a fresh volume when you intentionally want to initialize a new database.

### 8. Redis does not respond

Check service state:

```bash
docker compose ps redis
```

Inspect Redis logs:

```bash
docker compose logs --tail=100 redis
```

Test the server:

```bash
docker compose exec redis redis-cli ping
```

Expected:

```text
PONG
```

### 9. API works internally but not through the browser

Check Nginx:

```bash
docker compose ps nginx
docker compose logs --tail=100 nginx
```

Check the Flask service:

```bash
docker compose logs --tail=100 api
```

Confirm that:

- Nginx publishes host port `8081` to container port `80`.
- `nginx/default.conf` contains `proxy_pass http://api:5000;`.
- The API listens on `0.0.0.0:5000`.
- Nginx and API are on the same Compose network.

Test the JSON endpoint:

```bash
curl -i http://localhost:8081/api/tasks
```

### 10. Browser displays Jinja template syntax

`index.html` contains Jinja expressions such as:

```jinja2
{{ task.title }}
{% for task in tasks %}
```

The template must be rendered by Flask. Opening the file directly from the filesystem will not evaluate Jinja expressions.

Use:

```text
http://localhost:8081
```

### 11. A worker code change is not applied

The worker is a long-running Python process. A bind mount exposes the new file, but it does not automatically restart the process.

Restart the worker:

```bash
docker compose restart worker
```

### 12. A dependency change is not available in the container

Changing `requirements.txt` does not install the new dependency into an existing image.

Rebuild:

```bash
docker buildx build --tag compose-lab:dev --load .
```

Recreate the application containers:

```bash
docker compose up -d --no-deps --force-recreate api worker
```

### 13. Environment variable changes do not update an existing MySQL account

The MySQL image uses initialization environment variables when the database directory is first initialized. Changing the password in `config/mysql.env` does not automatically change an already-created MySQL user's password inside a persistent database volume.

Update the database account explicitly or initialize a new database volume for a clean experiment.

### 14. Dashboard shows an old status until polling or a new page request

The worker updates MySQL independently from the browser. The dashboard must request fresh data to see that update.

Check the endpoint:

```bash
curl -i http://localhost:8081/api/tasks
```

Check the API and worker logs:

```bash
docker compose logs --tail=50 api worker
```

The current dashboard polls `/api/tasks` every two seconds. It should update the status badge without manual page reloads.

---

## Verification and Cleanup

### Inspect running services

```bash
docker compose ps
```

### Inspect all containers

```bash
docker ps -a
```

### Inspect images

```bash
docker images
```

### Inspect volumes

```bash
docker volume ls
docker volume inspect compose-lab_mysql_data
docker volume inspect compose-lab_redis_data
```

### Inspect the Compose network

```bash
docker network ls
docker network inspect compose-lab_default
```

### Inspect logs

```bash
docker compose logs --tail=100 api worker db redis nginx
```

### Stop the project but retain its containers

```bash
docker compose stop
```

### Start previously stopped services

```bash
docker compose start
```

### Stop and remove the project containers and default network

```bash
docker compose down
```

This removes the Compose containers and project network, but named volumes remain unless `-v` is supplied.

### Remove the project and its persistent volumes — destructive

```bash
docker compose down -v
```

**Warning:** `-v` removes the Compose-managed named volumes. In this project, that deletes the persisted MySQL database and Redis data. Use it only when you intentionally want to reset the project.

A safer default when preserving task records is:

```bash
docker compose down
```

---

## Important Notes

1. **MySQL is the source of truth for task state.** Redis transports task IDs; MySQL stores titles, descriptions, priorities and statuses.

2. **The API and worker are separate processes.** The API accepts requests and queues work. The worker performs background processing independently.

3. **Redis is a queue in this demonstration.** The worker consumes items using `BLPOP`. A production queue may need acknowledgements, retries, dead-letter handling and stronger delivery guarantees.

4. **The worker's queue operation is a learning implementation.** `BLPOP` removes an item when it is received. If a worker crashes after receiving an item but before completing it, that job may not be automatically requeued.

5. **The worker simulates processing.** The current task operation uses a sleep to demonstrate the pending → processing → completed lifecycle.

6. **The dashboard shows the latest 50 tasks.** Its aggregate counters are calculated across the whole task table.

7. **Polling is not push messaging.** The browser requests updated JSON every two seconds. WebSockets or Server-Sent Events would be alternative designs for server-pushed updates.

8. **Compose service names are internal DNS names.** `api`, `db` and `redis` work as hostnames for containers on the project's default network.

9. **`expose` is not host port publishing.** The Flask API is available to Nginx internally; only Nginx's port is published to the host.

10. **Named volumes persist data.** Recreating or removing a container does not automatically delete the associated named volume.

11. **Initialization SQL is not rerun on every start.** The MySQL entrypoint runs initialization scripts only for an empty database directory.

12. **Read-only bind mounts protect source files from container writes.** The host remains the source of truth for development application files.

13. **Development and production settings differ.** Gunicorn `--reload` and source bind mounts are convenient for development. Remove them from a production deployment.

14. **Protect local credentials.** Commit `.env.example` files, not actual `.env` files. Replace demonstration credentials with secure values before deployment.

15. **The app image is shared by API and worker.** The Compose command determines which process each container executes.

16. **Nginx is the only host-published application service in this setup.** MySQL and Redis remain internal to the Compose network.

---

## Useful Documentation

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Docker Compose CLI Reference](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Buildx Documentation](https://docs.docker.com/build/buildx/)
- [Docker BuildKit Documentation](https://docs.docker.com/build/buildkit/)
- [Docker Networking](https://docs.docker.com/engine/network/)
- [Docker Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Bind Mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Official Python Docker Image](https://hub.docker.com/_/python)
- [Official MySQL Docker Image](https://hub.docker.com/_/mysql)
- [Official Redis Docker Image](https://hub.docker.com/_/redis)
- [Official Nginx Docker Image](https://hub.docker.com/_/nginx)
- [Flask Documentation](https://flask.palletsprojects.com/)
- [Gunicorn Documentation](https://docs.gunicorn.org/)
- [MySQL Documentation](https://dev.mysql.com/doc/)
- [MySQL Connector/Python](https://dev.mysql.com/doc/connector-python/en/)
- [Redis Documentation](https://redis.io/docs/latest/)
- [Redis Python Client](https://redis.readthedocs.io/)
- [Nginx Documentation](https://nginx.org/en/docs/)
- [Git Documentation](https://git-scm.com/doc)

---

## Learning Outcomes

After completing this project, you should understand:

- How to split a web application into independent services.
- How Docker Compose defines and manages a multi-container application.
- How to create and inspect a Compose project network.
- How service-name DNS enables internal communication.
- How a reverse proxy routes external HTTP traffic to an internal application.
- How host port publishing differs from container ports and `expose`.
- How to build a custom Python image using a Dockerfile.
- How BuildKit cache and bind mounts can improve Docker builds.
- How to select and use a Docker Buildx builder.
- How to separate image creation from container lifecycle operations.
- How MySQL initialization scripts work.
- How named volumes preserve database and Redis data.
- How bind mounts support a development workflow.
- How environment files configure services without hardcoding settings in application code.
- How health checks and `depends_on` coordinate service startup.
- How Flask handles form submissions and JSON routes.
- How Redis can pass background work between services.
- How a worker processes jobs independently from HTTP requests.
- How browser polling can refresh a dashboard without a full page reload.
- How to inspect logs, diagnose port conflicts and validate service health.
- How to safely stop a Compose project without deleting persistent data.

**Central learning objective:** Build and understand a complete multi-container application in which Nginx, Flask, MySQL, Redis and a background worker cooperate through Docker Compose, with persistent storage and live task-status updates.
