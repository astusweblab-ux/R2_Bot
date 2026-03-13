import os
from pathlib import Path


def test_installation_checks_runs():
    from test_installation import run_checks

    result = run_checks(verbose=False)
    assert "python_version" in result
    assert "python_path" in result


def test_config_loader():
    from src.utils.config_loader import ConfigLoader

    cfg = ConfigLoader().load_config("config/settings.py")
    assert isinstance(cfg, dict)
    assert "game_region" in cfg
    assert "classes" in cfg


def test_helpers_history():
    from src.utils.helpers import History

    h = History(max_size=3)
    h.add(1)
    h.add(2)
    h.add(3)
    h.add(4)
    assert len(h) == 3
    assert h.get() == 4


def test_logger_no_file():
    from src.utils.logger import Logger

    logger = Logger("SmokeTest", log_to_file=False)
    logger.info("ok")
