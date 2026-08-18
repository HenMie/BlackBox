from taskiq_redis import ListQueueBroker

from app.config import get_settings

settings = get_settings()

broker = ListQueueBroker(url=settings.REDIS_URL)


def _import_tasks() -> None:
    """Import all task modules so the worker discovers @broker.task functions."""
    import app.services.error_log  # noqa: F401


_import_tasks()
