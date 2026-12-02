from typing import Callable
from src.core.config import Config
from core.src.core.logger import log
from core.src.drivers.virtual_display import VirtualDisplayManager
from core.src.services.cast_service import CastService


class BrowserSessionRunner:
    """
    Orquestrador genérico de sessão Chromium com perfil persistente, monitor virtual,
    modo tela cheia via CDP e espelhamento Google Cast (Desktop Mirroring).
    Recebe um callback específico do sistema (ex: IDS Saúde, Gesuas) para executar
    a trilha de autenticação e navegação na página.
    """

    @staticmethod
    def run(
        credentials: dict,
        on_page_ready: Callable,
        enable_autoplay: bool = True,
        cast_timeout_sec: float = 4.0,
    ):
        if not credentials:
            log.error("Cancelado: Nenhuma credencial capturada.")
            return

        monitor_count = VirtualDisplayManager.get_monitor_count()
        pos_x, pos_y = VirtualDisplayManager.get_last_monitor_coordinates()
        capture_source = f"Tela {monitor_count}" if monitor_count > 1 else "Tela inteira"
        target_cast = (credentials.get("dispositivo_cast") or "").strip()

        user_data_dir = Config.get_browser_profile_path()
        log.info(
            f"Inicializando Chromium (Perfil: '{user_data_dir}') nas coordenadas X={pos_x}, Y={pos_y} "
            f"(Fonte de captura automática: '{capture_source}', TV alvo: '{target_cast or 'Nenhuma'}')"
        )

        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser_kwargs = {
                "user_data_dir": user_data_dir,
                "headless": False,
                "chromium_sandbox": True,
                "viewport": {"width": 1920, "height": 1080},
                "ignore_default_args": Config.get_cast_ignore_default_args(),
                "args": [
                    f"--window-position={pos_x},{pos_y}",
                    "--window-size=1920,1080",
                    "--disable-infobars",
                    f"--auto-select-desktop-capture-source={capture_source}",
                    *Config.get_cast_browser_args(enable_autoplay=enable_autoplay),
                ],
            }

            browser_executable_path = Config.get_browser_executable_path()
            if browser_executable_path:
                browser_kwargs["executable_path"] = browser_executable_path

            context = p.chromium.launch_persistent_context(**browser_kwargs)
            page = context.pages[0] if context.pages else context.new_page()

            cdp_client = context.new_cdp_session(page)

            # Coloca em tela cheia imediatamente antes mesmo do carregamento da página
            try:
                window_id = cdp_client.send("Browser.getWindowForTarget").get("windowId")
                log.info("Forçando modo tela cheia definitivo (Fullscreen via CDP)...")
                cdp_client.send(
                    "Browser.setWindowBounds",
                    {"windowId": window_id, "bounds": {"windowState": "fullscreen"}},
                )
            except Exception as fs_err:
                log.warning(f"Não foi possível aplicar fullscreen inicial: {fs_err}")

            discovered_sinks: list[str] = []
            cast_state = {"started": False}

            if target_cast:
                try:
                    discovered_sinks, cast_state = CastService.setup_cdp_cast_mirroring(
                        cdp_client, target_cast
                    )
                except Exception as cast_init_err:
                    log.error(f"Falha ao habilitar o domínio Cast no CDP: {cast_init_err}")

            try:
                # Delega o fluxo específico de login e navegação para o sistema alvo
                on_page_ready(page, credentials, cdp_client)

                if target_cast and not cast_state.get("started"):
                    CastService.ensure_desktop_cast(
                        cdp_client,
                        target_cast,
                        discovered_sinks,
                        cast_state,
                        timeout_sec=cast_timeout_sec,
                    )

                page.wait_for_event("close", timeout=0)
                log.info("O operador fechou o navegador. Encerrando o processo de automação...")
            except Exception as e:
                log.error(f"Finalizado por interrupção ou erro inesperado: {e}")
                raise
            finally:
                try:
                    context.close()
                except Exception:
                    pass
