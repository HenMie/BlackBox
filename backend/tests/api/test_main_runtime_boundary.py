"""Main app boundary tests for the shipped Python API runtime."""

from app.main import app


def test_python_api_app_does_not_own_taskiq_broker_lifecycle():
    """The shipped FastAPI app should not start or stop TaskIQ broker."""

    startup_names = {
        getattr(fn, "__name__", None)
        for fn in app.router.on_startup
    }
    shutdown_names = {
        getattr(fn, "__name__", None)
        for fn in app.router.on_shutdown
    }

    assert startup_names == {"ensure_admin"}
    assert shutdown_names == set()
