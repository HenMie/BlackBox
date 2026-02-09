from taskiq_redis import ListQueueBroker

from app.config import get_settings

settings = get_settings()

broker = ListQueueBroker(url=settings.REDIS_URL)
