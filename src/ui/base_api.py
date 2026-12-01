from abc import ABC
import ctypes
import os
from pathlib import Path
import sys
import webview
from core.src.core.logger import log


class BaseWebviewAPI(ABC):
    """
    Classe base que fornece métodos utilitários compartilhados para interfaces PyWebView
    (fechamento de janela, UAC para tela administrativa, carregamento de credenciais e busca de TVs Cast).
    """

    def close_window(self):
        """
        Fecha a janela do PyWebView.
        """
        if webview.windows:
            webview.windows[0].destroy()

    def show_alert(self, message: str):
        """
        Exibe um alerta na janela do PyWebView (ou loga de forma segura).
        """
        log.info(f"[UI Alert] {message}")
        if webview.windows:
            safe_message = message.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
            try:
                webview.windows[0].evaluate_js(f"alert('{safe_message}');")
            except Exception:
                pass

    def ask_admin_config(self):
        """
        Abre a janela de configuração administrativa solicitando elevação UAC.
        """
        try:
            current_dir = os.getcwd()
            if getattr(sys, "frozen", False) or "__compiled__" in globals():
                executable, params = sys.argv[0], "--config"
                current_dir = os.path.dirname(os.path.abspath(executable))
            else:
                from src.core.config import Config
                executable, params = sys.executable, "-m src.main --config"
                current_dir = Config._project_root()

            ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", executable, params, current_dir, 1)
            if ret <= 32:
                log.error(f"Erro ao solicitar elevação (UAC). Código: {ret}")
        except Exception as e:
            log.error(f"Falha no ask_admin_config: {e}")

    def load_initial_data(self) -> dict:
        """
        Carrega as credenciais salvas na máquina para pré-preenchimento do formulário.
        """
        from core.src.core.credentials_repo import CredentialsRepository
        return CredentialsRepository.load()

    def fetch_cast_devices(self, force_scan: bool = False) -> list[str]:
        """
        Lista as TVs / dispositivos Google Cast disponíveis na rede local via mDNS.
        """
        from core.src.services.cast_service import CastService
        try:
            log.info(f"Recebida requisição JS para fetch_cast_devices (force_scan={force_scan})...")
            devices = CastService.fetch_cast_devices(force_scan=force_scan)
            log.info(f"fetch_cast_devices retornando {len(devices)} dispositivo(s) ao JS.")
            return devices
        except Exception as e:
            log.error(f"Erro ao processar fetch_cast_devices: {e}")
            return []
