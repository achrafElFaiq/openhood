from celery import Celery

from app.config import BROKER_URL, REDIS_URL

celery_app = Celery("videos", broker=BROKER_URL, backend=REDIS_URL, include=["app.worker.tasks"])
