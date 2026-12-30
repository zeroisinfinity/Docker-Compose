
import os
import time
import logging

import mysql.connector
from mysql.connector import Error
from redis import Redis
from redis.exceptions import RedisError


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [WORKER] %(levelname)s: %(message)s"
)


# -------------------------
# MYSQL CONNECTION
# -------------------------

def get_db_connection():
    """Connect to MySQL with retry support."""

    for attempt in range(1, 21):
        try:
            return mysql.connector.connect(
                host=os.environ["DB_HOST"],
                port=int(os.environ["DB_PORT"]),
                database=os.environ["DB_NAME"],
                user=os.environ["DB_USER"],
                password=os.environ["DB_PASSWORD"],
                connection_timeout=5
            )

        except Error as error:
            logging.warning(
                "MySQL connection attempt %s/20 failed: %s",
                attempt,
                error
            )

            if attempt == 20:
                raise

            time.sleep(2)


# -------------------------
# REDIS CONNECTION
# -------------------------

def get_redis_connection():
    """Connect to Redis."""

    return Redis(
        host=os.environ["REDIS_HOST"],
        port=int(os.environ["REDIS_PORT"]),
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=10
    )


# -------------------------
# UPDATE TASK STATUS
# -------------------------

def update_task_status(task_id, status):
    """Update the task status in MySQL."""

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "UPDATE tasks SET status = %s WHERE id = %s",
            (status, task_id)
        )

        connection.commit()
        cursor.close()

    finally:
        connection.close()


# -------------------------
# PROCESS TASK
# -------------------------

def process_task(task_id):

    logging.info("Received task ID: %s", task_id)

    try:
        update_task_status(task_id, "processing")

        logging.info("Task %s is processing.", task_id)

        # Simulate a background operation.
        time.sleep(5)

        update_task_status(task_id, "completed")

        logging.info("Task %s completed successfully.", task_id)

    except Exception:
        logging.exception("Task %s failed.", task_id)

        try:
            update_task_status(task_id, "failed")

        except Exception:
            logging.exception(
                "Could not update task %s to failed.",
                task_id
            )


# -------------------------
# WORKER MAIN LOOP
# -------------------------

def main():

    logging.info("Background worker started.")

    redis_client = get_redis_connection()

    while True:

        try:
            # Wait for a task ID from Redis.
            result = redis_client.blpop("task_queue", timeout=5)

            if result is None:
                continue

            queue_name, task_id = result

            logging.info("Received item from queue: %s", queue_name)

            process_task(int(task_id))

        except RedisError:
            logging.exception("Redis connection error.")

            redis_client.close()

            time.sleep(3)

            redis_client = get_redis_connection()


if __name__ == "__main__":
    main()

