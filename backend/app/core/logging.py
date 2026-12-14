import logging
from logging.handlers import RotatingFileHandler

from app.core.config import get_settings


def setup_logging() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_vexora_configured", False):
        return
    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    root.setLevel(settings.log_level)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    file = RotatingFileHandler(settings.data_dir / "vexora.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    file.setFormatter(fmt)
    root.addHandler(console)
    root.addHandler(file)
    root._vexora_configured = True  # type: ignore[attr-defined]
