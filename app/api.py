
import os
import time

import mysql.connector
from mysql.connector import Error
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from redis import Redis
from redis.exceptions import RedisError


app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "local-development-key-change-before-deployment"
)


# -------------------------
# DATABASE CONNECTION
# -------------------------

def get_db_connection(retries=10):
    """Connect to MySQL with retry support."""

    last_error = None

    for attempt in range(1, retries + 1):
        try:
            return mysql.connector.connect(
                host=os.environ["DB_HOST"],
                port=int(os.environ["DB_PORT"]),
                database=os.environ["DB_NAME"],
                user=os.environ["DB_USER"],
                password=os.environ["DB_PASSWORD"],
                connection_timeout=5
            )

        except (Error, KeyError, ValueError) as error:
            last_error = error

            if attempt < retries:
                print(f"MySQL connection attempt {attempt}/{retries} failed.")
                time.sleep(2)

    raise RuntimeError("Unable to connect to MySQL.") from last_error


# -------------------------
# REDIS CONNECTION
# -------------------------

def get_redis_connection():
    """Create a Redis client."""

    return Redis(
        host=os.environ["REDIS_HOST"],
        port=int(os.environ["REDIS_PORT"]),
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3
    )


# -------------------------
# TASK STATISTICS
# -------------------------

def get_dashboard_data():
    """Fetch recent tasks and aggregate statistics from MySQL."""
    connection = get_db_connection()
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        # Fetch the latest 50 tasks for the dashboard.
        cursor.execute("""
            SELECT id, title, description, priority, status, created_at
            FROM tasks
            ORDER BY created_at DESC
            LIMIT 50
        """)
        tasks = cursor.fetchall()

        # Calculate statistics across ALL tasks.
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(status = 'pending'), 0) AS pending,
                COALESCE(SUM(status = 'processing'), 0) AS processing,
                COALESCE(SUM(status = 'completed'), 0) AS completed,
                COALESCE(SUM(status = 'failed'), 0) AS failed
            FROM tasks
        """)
        raw_stats = cursor.fetchone()

        stats = {
            key: int(value or 0)
            for key, value in raw_stats.items()
        }

        return tasks, stats

    finally:
        if cursor:
            cursor.close()
        connection.close()
# -------------------------
# HOME PAGE
# -------------------------

@app.get("/")
def home():
    tasks, stats = get_dashboard_data()

    return render_template(
        "index.html",
        tasks=tasks,
        stats=stats
    )

@app.get("/api/tasks")
def api_tasks():
    """Return the latest tasks and dashboard statistics as JSON."""
    tasks, stats = get_dashboard_data()

    # Convert MySQL datetime objects into JSON-compatible strings.
    for task in tasks:
        if task["created_at"]:
            task["created_at"] = task["created_at"].isoformat(
                sep=" ",
                timespec="seconds"
            )

    return jsonify({
        "tasks": tasks,
        "stats": stats
    })
# -------------------------
# CREATE TASK
# -------------------------

@app.post("/tasks")
def create_task():

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "medium").lower()

    if not title:
        flash("Task title is required.", "error")
        return redirect(url_for("home"))

    if len(title) > 150 or len(description) > 1000:
        flash("Task details exceed the allowed length.", "error")
        return redirect(url_for("home"))

    if priority not in {"low", "medium", "high"}:
        flash("Invalid priority selected.", "error")
        return redirect(url_for("home"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Save the task in MySQL first.
        cursor.execute(
            """
            INSERT INTO tasks (title, description, priority, status)
            VALUES (%s, %s, %s, 'pending')
            """,
            (title, description, priority)
        )

        connection.commit()

        task_id = cursor.lastrowid

        # Send the task ID to Redis.
        redis_client = get_redis_connection()

        try:
            redis_client.rpush("task_queue", task_id)

            flash(
                f"Task #{task_id} submitted successfully!",
                "success"
            )

        except RedisError:
            # Mark the task as failed if it could not be queued.
            cursor.execute(
                "UPDATE tasks SET status = 'failed' WHERE id = %s",
                (task_id,)
            )

            connection.commit()

            flash(
                "Task was saved but could not be added to the queue.",
                "error"
            )

        finally:
            redis_client.close()

    except (Error, RuntimeError, KeyError, ValueError):
        if connection and connection.is_connected():
            connection.rollback()

        app.logger.exception("Task submission failed.")
        flash("Unable to submit the task. Please try again.", "error")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("home"))


# -------------------------
# HEALTH CHECK
# -------------------------

@app.get("/health")
def health():

    connection = None
    redis_client = None

    try:
        connection = get_db_connection(retries=1)
        redis_client = get_redis_connection()

        redis_client.ping()

        return {"status": "healthy"}, 200

    except Exception:
        app.logger.exception("Health check failed.")
        return {"status": "unhealthy"}, 503

    finally:
        if connection and connection.is_connected():
            connection.close()

        if redis_client:
            redis_client.close()

