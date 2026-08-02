"""Rules Service entrypoint."""

from app.config import get_settings
from app.deps import get_rules_service
from app.routes.v1 import router
from libs.service_bootstrap.app_factory import create_service_app

settings = get_settings()


def _ready() -> bool:
    return settings.rules_dir.exists()


def _startup() -> None:
    settings.rules_dir.mkdir(parents=True, exist_ok=True)
    from app.repositories.rules_repo import RulesRepository
    from app.services.rules_service import RulesService

    service = RulesService(RulesRepository(settings.rules_dir), settings.config_rules_dir)
    service.bootstrap_from_config()


app = create_service_app(
    title="Rules Engine Service",
    service_name=settings.service_name,
    log_level=settings.log_level,
    router=router,
    ready_check=_ready,
    on_startup=_startup,
)
