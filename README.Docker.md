# Compose Lab — Docker Quick Reference

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A containerized task-management application built to practise Docker, Docker Compose, Buildx, persistent storage, service discovery, reverse proxying, and background job processing.

This file is the project's **Docker-focused quick reference**. For the full explanation of the architecture, configuration, commands, experiments, and learning outcomes, see [`README.md`](README.md).

## Application architecture

```mermaid
flowchart TB
    B[Browser<br/>http://localhost:8081]
    N[Nginx<br/>Host :8081 → Container :80]
    A[Flask API<br/>Gunicorn :5000]
    W[Background worker]
    R[(Redis 7<br/>Task queue)]
    D[(MySQL 8.4<br/>Task data)]

    B --> N
    N --> A
    A --> D
    A --> R
    R --> W
    W --> D
```

| Service | Image / runtime | Responsibility |
|---|---|---|
| `nginx` | `nginx:alpine` | Public HTTP entry point; forwards requests to the API |
| `api` | `compose-lab:dev` | Flask application, dashboard, form submission, and JSON endpoint |
| `worker` | `compose-lab:dev` | Consumes task IDs from Redis and updates task status in MySQL |
| `db` | `mysql:8.4` | Stores task records and their statuses |
| `redis` | `redis:7-alpine` | Holds the background task queue |

The host publishes **Nginx on port `8081`**. The API's port `5000` is exposed only to other containers on the Compose network; it is not published directly to the host.

## Prerequisites

- Docker Engine
- Docker Compose v2 plugin
- Docker Buildx (included with current Docker CLI installations)
- A terminal with Bash
- A browser

Check the installed tools:

```bash
docker --version
docker compose version
docker buildx version
```

Check that the Docker daemon is running:

```bash
sudo systemctl status docker
```

Start it if required:

```bash
sudo systemctl start docker
```

## Project setup

Run all commands below from the project root, `compose-lab/`.

Create the local environment files from the templates:

```bash
cp config/mysql.env.example config/mysql.env
cp config/app.env.example config/app.env
```

Edit them with your preferred editor:

```bash
nvim config/mysql.env
nvim config/app.env
```

The MySQL application password must match the application's `DB_PASSWORD` value.

| File | Purpose | Commit to Git? |
|---|---|---|
| `config/mysql.env.example` | MySQL environment template | Yes |
| `config/app.env.example` | Flask/API/worker environment template | Yes |
| `config/mysql.env` | Local MySQL credentials | **No** |
| `config/app.env` | Local application configuration and secret | **No** |

The actual `.env` files are excluded by `.gitignore`. Do not commit credentials or secrets.

Validate the fully resolved Compose configuration before starting containers:

```bash
docker compose config
```

This command parses and renders the Compose model. It does not start containers.

## Build and start the application

### 1. Prepare the Buildx builder

List configured builders:

```bash
docker buildx ls
```

To select the `native_builder` builder used during this project's development, run:

```bash
docker buildx use native_builder
```

Bootstrap it and check its status:

```bash
docker buildx inspect native_builder --bootstrap
```

`native_builder` is a builder name from the development machine. On another machine, select an available builder shown by `docker buildx ls` or omit `--builder native_builder` in the build command.

### 2. Pull the service images

```bash
docker compose pull db redis nginx
```

This pulls the MySQL, Redis, and Nginx images declared in `compose.yaml`.

### 3. Start MySQL and Redis

```bash
docker compose up -d db redis
```

Compose creates the project network and declared named volumes automatically when needed. The database and Redis data directories are persisted in those volumes.

Check their status:

```bash
docker compose ps
```

Wait for `db` and `redis` to report `healthy` before proceeding. Their health checks are defined in `compose.yaml`.

### 4. Build the application image with Buildx

```bash
docker buildx build --builder native_builder --tag compose-lab:dev --load .
```

| Part | Meaning |
|---|---|
| `docker buildx build` | Builds an image using Buildx / BuildKit |
| `--builder native_builder` | Selects the configured builder used in this project |
| `--tag compose-lab:dev` | Names the local image `compose-lab:dev` |
| `--load` | Loads the resulting image into the local Docker image store |
| `.` | Uses the current directory as the build context |

If your machine does not have a builder named `native_builder`, use an available builder or run:

```bash
docker buildx build --tag compose-lab:dev --load .
```

### 5. Start the API and worker

```bash
docker compose up -d api worker
```

The API and worker use the same application image. The worker overrides the image's default command to run `app.worker`.

### 6. Start Nginx

```bash
docker compose up -d nginx
```

Alternatively, after building the image and preparing the environment files, start all services together with:

```bash
docker compose up -d
```

### 7. Open the application

Open this address in your browser:

**<http://localhost:8081>**

Do not use `http://localhost:5000` for the browser entry point: port `5000` is internal to the Compose network. Nginx accepts host traffic on `8081` and proxies it to `api:5000`.

## Verify the services

List all containers in this Compose project:

```bash
docker compose ps
```

View recent logs:

```bash
docker compose logs --tail=50
```

Follow logs continuously:

```bash
docker compose logs -f
```

View selected services only:

```bash
docker compose logs --tail=50 api worker
```

Check the Flask health endpoint through Nginx:

```bash
curl -i http://localhost:8081/health
```

Check the dashboard response:

```bash
curl -i http://localhost:8081/
```

Check the task API endpoint:

```bash
curl -i http://localhost:8081/api/tasks
```

The `/api/tasks` endpoint returns JSON containing the latest task records and aggregate status statistics.

## Verify MySQL and Redis

Check Redis connectivity:

```bash
docker compose exec redis redis-cli ping
```

Expected response:

```text
PONG
```

Open a MySQL shell using the application account:

```bash
docker compose exec db mysql -u compose_lab_user -p compose_lab_db
```

Enter the password configured in `config/mysql.env` when prompted. Useful SQL checks:

```sql
SHOW TABLES;
DESCRIBE tasks;
SELECT * FROM tasks ORDER BY created_at DESC;
SELECT status, COUNT(*) FROM tasks GROUP BY status;
```

Exit the MySQL shell:

```sql
exit
```

Run a one-off SQL query without opening an interactive shell:

```bash
docker compose exec db mysql -u compose_lab_user -p compose_lab_db \
  -e "SELECT id, title, priority, status, created_at FROM tasks ORDER BY id;"
```

## Task processing flow

```mermaid
sequenceDiagram
    participant U as Browser
    participant N as Nginx
    participant A as Flask API
    participant D as MySQL
    participant R as Redis
    participant W as Worker

    U->>N: Submit task (POST /tasks)
    N->>A: Forward request
    A->>D: Insert task with pending status
    A->>R: Push task ID to task_queue
    A-->>U: Redirect to dashboard
    W->>R: BLPOP task_queue
    W->>D: Set status to processing
    Note over W: Perform background work
    W->>D: Set status to completed or failed
    U->>N: Poll GET /api/tasks
    N->>A: Forward request
    A->>D: Read tasks and aggregate counters
    A-->>U: Return JSON
    Note over U: JavaScript updates counters and badges
```

The worker processes tasks independently of the browser request. The dashboard polls the JSON endpoint every two seconds and updates task counters and status badges without a full-page reload.

To test the flow:

1. Open <http://localhost:8081>.
2. Submit a task using the form.
3. Watch its status badge and the summary counters.
4. Check the worker logs if you want to observe the background processing:

```bash
docker compose logs -f worker
```

The demonstration worker waits approximately five seconds while processing a task. Browser polling is separate from the worker's processing time, so a short task may appear to move through statuses quickly.

## Development workflow: bind mounts

The API and worker services mount the local `app/` directory into `/app/app` as read-only:

```yaml
volumes:
  - ./app:/app/app:ro
```

The API runs with Gunicorn's reload option:

```yaml
command: ["gunicorn", "--reload", "--bind=0.0.0.0:5000", "app.api:app"]
```

The worker runs:

```yaml
command: ["python", "-m", "app.worker"]
```

This is a **development configuration**. The bind mount overlays the application directory from the image with the files on the host.

| File changed on host | Rebuild image? | Additional action |
|---|---:|---|
| `app/api.py` | No | Gunicorn detects Python changes and reloads the API |
| `app/templates/index.html` | No | Flask template auto-reload must be enabled in `api.py` |
| `app/worker.py` | No | Restart the worker to run the changed code |
| `requirements.txt` | Yes | Rebuild the image so the new dependency is installed |
| `Dockerfile` | Yes | Rebuild the image |
| `compose.yaml` | Usually no | Recreate the affected service containers to apply service changes |
| `nginx/default.conf` | No | Validate and reload Nginx to apply configuration changes |
| `mysql/init.sql` | No | The official MySQL image runs init scripts only for a fresh data directory |

After changing `worker.py`, restart the worker:

```bash
docker compose restart worker
```

After changing dependency versions or the Dockerfile, rebuild with Buildx and recreate the application containers:

```bash
docker buildx build --builder native_builder --tag compose-lab:dev --load .
docker compose up -d --no-deps --force-recreate api worker
```

If `native_builder` is not present on another machine, omit the `--builder native_builder` option.

After changing the Nginx configuration, validate it:

```bash
docker compose exec nginx nginx -t
```

If the test succeeds, reload Nginx:

```bash
docker compose exec nginx nginx -s reload
```

### Why the Dockerfile still contains `COPY`

The Dockerfile copies application code into the image so the image can run without a development bind mount. In development, the Compose bind mount overlays `/app/app` with the host's `./app` directory. This allows rapid edits without rebuilding for every source change. For a deployment image, do not use development-only bind mounts or Gunicorn's `--reload` option.

## Configuration and storage

### Environment variables

`config/mysql.env` provides the MySQL image with its initialization credentials and database name. `config/app.env` provides the API and worker with database and Redis connection settings.

Inside the Compose network, services connect using their Compose service names:

| Setting | Value in this project | Reason |
|---|---|---|
| `DB_HOST` | `db` | MySQL service DNS name |
| `DB_PORT` | `3306` | MySQL container port |
| `REDIS_HOST` | `redis` | Redis service DNS name |
| `REDIS_PORT` | `6379` | Redis container port |

Do not use `localhost` as the database or Redis host from the API/worker containers. Inside a container, `localhost` refers to that same container, not another Compose service.

### Named volumes and bind mounts

| Mount | Type | Container destination | Purpose |
|---|---|---|---|
| `mysql_data` | Named volume | `/var/lib/mysql` | Persistent MySQL data |
| `redis_data` | Named volume | `/data` | Redis append-only persistence data |
| `./mysql` | Read-only bind mount | `/docker-entrypoint-initdb.d` | MySQL initialization SQL scripts |
| `./nginx/default.conf` | Read-only bind mount | `/etc/nginx/conf.d/default.conf` | Nginx reverse-proxy configuration |
| `./app` | Read-only bind mount | `/app/app` | Development source code for API and worker |

Compose creates the named volumes automatically when the services are started. Inspect them with:

```bash
docker volume ls
docker volume inspect compose-lab_mysql_data
docker volume inspect compose-lab_redis_data
```

The exact volume names use the Compose project name as a prefix. If the project name changes, the generated names may differ.

**Important:** MySQL initialization scripts in `/docker-entrypoint-initdb.d` are executed when the database data directory is initialized for the first time. Editing `mysql/init.sql` does not automatically rerun it against an existing named volume. Apply later schema changes manually or use a separate fresh database volume for a new experiment.

## Troubleshooting

### Port 8081 is already in use

Check which process is listening:

```bash
sudo ss -ltnp 'sport = :8081'
```

Choose an unused host port and update the Nginx mapping in `compose.yaml`, keeping container port `80` unchanged. For example:

```yaml
ports:
  - "8082:80"
```

Then recreate Nginx:

```bash
docker compose up -d --no-deps --force-recreate nginx
```

Use the new host port in the browser and `curl` commands.

### Port 8080 was already occupied during development

The original Nginx mapping used host port `8080`, but a Java process was listening on that port. The process was left running, and the project was changed to use `8081:80` instead.

The process was identified with:

```bash
sudo ss -ltnp 'sport = :8080'
```

This is why the project uses `http://localhost:8081` rather than `http://localhost:8080`.

### A service is not healthy or keeps restarting

Check status:

```bash
docker compose ps
```

Inspect service logs:

```bash
docker compose logs --tail=100 db redis api worker nginx
```

Follow one service:

```bash
docker compose logs -f api
```

### API cannot resolve MySQL or Redis

Check that the services are running and healthy:

```bash
docker compose ps
```

Check the application configuration:

```bash
nvim config/app.env
```

The expected internal service addresses are `DB_HOST=db` and `REDIS_HOST=redis`. The API and worker must be attached to the same Compose network as those services; Compose does this automatically for services in the same project.

### Dashboard loads but task submission fails

Inspect API and worker logs:

```bash
docker compose logs --tail=100 api worker
```

Check MySQL and Redis independently:

```bash
docker compose exec db mysqladmin ping -h 127.0.0.1 -uroot -p
docker compose exec redis redis-cli ping
```

Verify that the database name, application username, and password agree between `config/mysql.env` and `config/app.env`.

### `/api/tasks` returns 404

Confirm the Flask API includes the `/api/tasks` route and that the updated source is mounted into the API container:

```bash
docker compose exec api sh -c 'grep -n "api_tasks" /app/app/api.py'
```

Then inspect API logs:

```bash
docker compose logs --tail=100 api
```

### The task status does not refresh automatically

Check the endpoint directly:

```bash
curl -i http://localhost:8081/api/tasks
```

If it returns JSON, inspect the browser developer console for JavaScript errors. Also confirm the dashboard template contains the polling script and that the Flask API has template auto-reloading enabled.

### Worker code changes do not take effect

The worker does not run with a file-watching reload process. Restart it after editing `app/worker.py`:

```bash
docker compose restart worker
```

### MySQL initialization script did not run again

This is expected when the named volume already contains a database. MySQL initialization scripts run against an empty data directory, not on every restart. Apply schema changes manually or create a separate fresh volume for a new experiment. Do not delete the existing database volume unless its data is disposable.

## Stop and remove the project

Stop and remove the project's containers and default network:

```bash
docker compose down
```

This does **not** remove the named MySQL and Redis volumes. Their data remains available when the project is started again.

Start the project again:

```bash
docker compose up -d
```

To remove containers, networks, **and** the named volumes:

```bash
docker compose down -v
```

> **Destructive operation:** `docker compose down -v` deletes the Compose-managed named volumes, including the MySQL database and Redis persisted data. Use it only when you intentionally want to erase the stored data.

## Build and publish an image

The application image is shared by the `api` and `worker` services. Build it for the target platform and push it to a registry with Buildx:

```bash
docker buildx build \
  --platform linux/amd64 \
  --tag <registry>/<namespace>/compose-lab:<tag> \
  --push .
```

Replace the registry, namespace, and tag placeholders with your values. For a multi-platform image, provide the platforms supported by the target environment, for example `linux/amd64,linux/arm64`, if the builder supports them.

Before deploying, update the `api` and `worker` image references in the deployment Compose configuration to the published image. Configure production secrets outside the repository, use persistent storage for database data, and do not deploy the development bind mounts or Gunicorn `--reload` command. The current Compose file is a local learning/development setup; a cloud deployment also needs appropriate network exposure, secret management, backups, and persistent database services.

## References

- [Docker Compose documentation](https://docs.docker.com/compose/)
- [Docker Buildx documentation](https://docs.docker.com/build/buildx/)
- [Docker build context and `.dockerignore`](https://docs.docker.com/build/concepts/context/)
- [Docker volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
- [Docker networking](https://docs.docker.com/engine/network/)
- [Docker Python guide](https://docs.docker.com/language/python/)
- [Flask documentation](https://flask.palletsprojects.com/)
- [Gunicorn documentation](https://docs.gunicorn.org/)
- [MySQL Docker image documentation](https://hub.docker.com/_/mysql)
- [Redis documentation](https://redis.io/docs/latest/)
- [Nginx documentation](https://nginx.org/en/docs/)
