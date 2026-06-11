"""
Shared Redis + RQ queue instance.

Used by the FastAPI app to enqueue jobs and by the worker to process them.
"""

import os
import redis
from rq import Queue

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

redis_conn = redis.Redis.from_url(REDIS_URL)
queue = Queue("campaigns", connection=redis_conn)
