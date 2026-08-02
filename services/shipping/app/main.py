"""Shipping Service entrypoint."""

from app.config import get_settings
from app.routes.v1 import router
from libs.service_bootstrap.app_factory import create_service_app

settings = get_settings()


def _ready() -> bool:
    return settings.shipping_dir.exists()


def _startup() -> None:
    settings.shipping_dir.mkdir(parents=True, exist_ok=True)
    settings.outbox_dir.mkdir(parents=True, exist_ok=True)


app = create_service_app(
    title="Shipping Service",
    service_name=settings.service_name,
    log_level=settings.log_level,
    router=router,
    ready_check=_ready,
    on_startup=_startup,
)
