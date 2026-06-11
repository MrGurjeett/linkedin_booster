import os
import socket
import logging
import redis
from rq import Worker, Queue

logger = logging.getLogger(__name__)

redis_url = os.environ.get("REDIS_URL", "redis://redis:6379/0")
redis_conn = redis.Redis.from_url(redis_url)
queue_names = [q.strip() for q in os.environ.get("RQ_QUEUES", "campaigns").split(",") if q.strip()]


def _job_exception_handler(job, exc_type, exc_value, traceback):
    message = str(exc_value)
    if "LinkedIn session expired. Reconnect required." in message:
        logger.error("LinkedIn reconnect required: job=%s error=%s", getattr(job, "id", "unknown"), message)
    return True

if __name__ == "__main__":
    # Generate unique worker name using container hostname
    # When Docker Compose scales workers (e.g., --scale worker=5),
    # each container gets a unique hostname like 'boostlink-staging-worker-1', etc.
    # This ensures no RQ worker name conflicts across scaled instances.
    worker_name = os.environ.get("WORKER_NAME") or socket.gethostname()
    
    logger.info("Starting RQ worker: %s queues=%s", worker_name, queue_names)
    worker = Worker(
        queues=[Queue(name, connection=redis_conn) for name in queue_names],
        connection=redis_conn,
        exception_handlers=[_job_exception_handler],
        name=worker_name,
    )
    worker.work()