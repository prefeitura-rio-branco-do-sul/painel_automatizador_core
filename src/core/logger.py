import glob
import logging
import os
import sys
from datetime import datetime


def _cleanup_old_logs(logs_dir: str, max_files: int = 10):
    """
    Mantém apenas os 'max_files' arquivos de log mais recentes na pasta de logs,
    deletando os excedentes para garantir o limite configurado.
    """
    if not os.path.exists(logs_dir):
        return

    log_files = glob.glob(os.path.join(logs_dir, "*.log"))
    log_files.sort(key=os.path.getmtime)

    while len(log_files) >= max_files:
        oldest_file = log_files.pop(0)
        try:
            os.remove(oldest_file)
        except Exception:
            pass


def _resolve_default_logs_dir(app_folder_name: str | None = None) -> str:
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        folder = app_folder_name
        if not folder:
            exe_name = os.path.splitext(os.path.basename(sys.executable))[0]
            folder = f"PMRBS {exe_name}" if exe_name else "PMRBS Painel Automatizador"
        base_dir = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            folder,
        )
    else:
        # Em desenvolvimento com submódulo (repo/core/src/core/logger.py), sobe para a raiz do projeto hospedeiro
        here = os.path.abspath(os.path.dirname(__file__))
        core_root = os.path.abspath(os.path.join(here, "../../.."))
        if os.path.basename(core_root).lower() == "core":
            base_dir = os.path.abspath(os.path.join(core_root, ".."))
        else:
            base_dir = core_root

    return os.path.join(base_dir, "logs")


def _setup_logger(app_folder_name: str | None = None) -> logging.Logger:
    """
    Configura o logger principal da aplicação de forma genérica (multi-sistema).
    """
    logs_dir = _resolve_default_logs_dir(app_folder_name)
    try:
        os.makedirs(logs_dir, exist_ok=True)
        _cleanup_old_logs(logs_dir, max_files=10)
    except Exception:
        pass

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = os.path.join(logs_dir, f"app_{timestamp}.log")

    app_logger = logging.getLogger("PainelAutomatizador")
    app_logger.setLevel(logging.INFO)

    if not app_logger.handlers:
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | [%(module)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        app_logger.addHandler(console_handler)

        try:
            file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
            file_handler.setFormatter(formatter)
            app_logger.addHandler(file_handler)
        except Exception:
            pass

    logging.getLogger("pywebview").setLevel(logging.ERROR)
    logging.getLogger("comtypes").setLevel(logging.ERROR)

    return app_logger


def configure_logger_app(app_folder_name: str):
    """
    Reconfigura o manipulador de arquivo do logger para apontar exatamente para a pasta
    de dados do sistema hospedeiro (ex: 'PMRBS Inicializador do Painel Gesuas').
    """
    if not app_folder_name:
        return
    if not (getattr(sys, "frozen", False) or "__compiled__" in globals()):
        return

    logs_dir = _resolve_default_logs_dir(app_folder_name)
    try:
        os.makedirs(logs_dir, exist_ok=True)
        _cleanup_old_logs(logs_dir, max_files=10)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_file = os.path.join(logs_dir, f"app_{timestamp}.log")

        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | [%(module)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        for handler in list(log.handlers):
            if isinstance(handler, logging.FileHandler):
                log.removeHandler(handler)
                try:
                    handler.close()
                except Exception:
                    pass

        file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
        file_handler.setFormatter(formatter)
        log.addHandler(file_handler)
    except Exception:
        pass


log = _setup_logger()
