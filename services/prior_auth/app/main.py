"""Prior Auth Service entrypoint."""

from app.config import get_settings
from app.routes.v1 import router
from libs.service_bootstrap.app_factory import create_service_app

settings = get_settings()


def _ready() -> bool:
    return settings.prior_auth_dir.exists()


def _startup() -> None:
    settings.prior_auth_dir.mkdir(parents=True, exist_ok=True)


app = create_service_app(
    title="Prior Authorization Service",
    service_name=settings.service_name,
    log_level=settings.log_level,
    router=router,
    ready_check=_ready,
    on_startup=_startup,
)
