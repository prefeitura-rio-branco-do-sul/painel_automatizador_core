import ctypes
from ctypes import wintypes
import json
import os
import shutil
import sys
import winreg
from core.src.core.logger import log


class BaseConfig:
    """
    Configurações base compartilhadas para aplicações desktop de painéis eletrônicos.
    As subclasses específicas de cada sistema (IDS Saúde, Gesuas, etc.) devem sobrescrever
    apenas os atributos de classe necessários.
    """

    TITULO_APP = "Painel de Chamamento - Inicializador Autônomo"
    APP_VERSION = "1.0.0"
    REGISTRY_PATH = r"SOFTWARE\PMRBS\InicializadorPainel"
    APP_DATA_FOLDER_NAME = "PMRBS Inicializador do Painel"

    DEFAULT_PANEL_URL = ""
    DEFAULT_EXTENSION_ID = ""
    DEFAULT_EXTENSION_URL = ""
    DEFAULT_GITHUB_REPO = ""
    EXTENSION_FORCELIST_SLOT = "1"

    ADMIN_URL_LABEL = "URL Base do Painel"
    LOGO_URL = ""
    BACKGROUND_IMAGE_URL = ""
    THEME_CSS_NAME = "theme.css"
    UPDATER_USER_AGENT = "PMRBS-PainelAutomatizador-Updater"

    CHROME_FORCELIST_PATH = r"SOFTWARE\Policies\Google\Chrome\ExtensionInstallForcelist"
    EDGE_FORCELIST_PATH = r"SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"

    @staticmethod
    def is_compiled() -> bool:
        """
        Verifica se a aplicação está empacotada/compilada (PyInstaller ou Nuitka).
        """
        return getattr(sys, "frozen", False) or "__compiled__" in globals()

    @staticmethod
    def is_network_path(path: str) -> bool:
        """
        Verifica se o caminho reside em um compartilhamento de rede (UNC ou unidade mapeada SMB).
        Chrome e Edge WebView2 exigem disco local NTFS para locks de perfil e bancos SQLite.
        """
        if not path:
            return False
        abs_path = os.path.abspath(path)
        if abs_path.startswith("\\\\"):
            return True
        drive = os.path.splitdrive(abs_path)[0]
        if not drive:
            return False
        try:
            # DRIVE_REMOTE = 4
            return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4
        except Exception:
            return False

    @classmethod
    def _project_root(cls) -> str:
        """
        Retorna a raiz do repositório hospedeiro (em modo desenvolvimento) ou a pasta do executável.
        """
        if cls.is_compiled():
            if hasattr(sys, "_MEIPASS"):
                return sys._MEIPASS
            return os.path.dirname(sys.executable)

        # Resolve a partir do módulo da subclasse (src/core/config.py -> raiz do projeto)
        mod = sys.modules.get(cls.__module__)
        mod_file = getattr(mod, "__file__", None)
        if mod_file:
            return os.path.abspath(os.path.join(os.path.dirname(mod_file), "../.."))

        # Fallback a partir de core/src/core/base_config.py -> raiz do projeto
        here = os.path.abspath(os.path.dirname(__file__))
        core_root = os.path.abspath(os.path.join(here, "../../.."))
        if os.path.basename(core_root).lower() == "core":
            return os.path.abspath(os.path.join(core_root, ".."))
        return core_root

    @classmethod
    def _ui_base_path(cls) -> str:
        if cls.is_compiled():
            if hasattr(sys, "_MEIPASS"):
                return sys._MEIPASS
            return os.path.dirname(sys.executable)
        return os.path.join(cls._project_root(), "src")

    @classmethod
    def _find_extension_policy_entry(cls, pol_path: str, target_ext_id: str) -> tuple[str | None, str | None]:
        """
        Procura na chave ExtensionInstallForcelist uma entrada pertencente ao target_ext_id.
        Retorna (value_name, entry_value) ou (None, None).
        """
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pol_path) as pol_key:
                i = 0
                while True:
                    try:
                        name, val, _ = winreg.EnumValue(pol_key, i)
                        i += 1
                        if isinstance(val, str) and ";" in val:
                            ext_id = val.split(";", 1)[0].strip()
                            if target_ext_id and ext_id.lower() == target_ext_id.lower():
                                return name, val
                    except OSError:
                        break
        except WindowsError:
            pass
        return None, None

    @classmethod
    def get_app_config(cls) -> dict:
        """
        Retorna as configurações seguindo a hierarquia de prioridades:
        1. Variáveis de Ambiente (.env)
        2. Registro do Windows (HKLM da aplicação ou políticas corporativas do navegador)
        3. Fallback (Arquivo local config.json em ProgramData ou LocalAppData)
        4. Valores padrão definidos na classe Config
        """
        env_url = os.getenv("PAINEL_URL")
        env_ext_url = os.getenv("PAINEL_EXTENSION_URL")
        env_ext_id = os.getenv("PAINEL_EXTENSION_ID")
        env_repo = os.getenv("GITHUB_REPO")
        env_auto_update = os.getenv("AUTO_UPDATE_ENABLED")

        reg_url = None
        reg_ext_url = None
        reg_ext_id = None
        reg_repo = None
        reg_auto_update = None

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cls.REGISTRY_PATH) as key:
                for reg_name, target in [
                    ("UrlPainel", "url"),
                    ("UrlExtensao", "ext_url"),
                    ("IdExtensao", "ext_id"),
                    ("UpdateRepo", "repo"),
                    ("AutoUpdateEnabled", "auto_update"),
                ]:
                    try:
                        val, _ = winreg.QueryValueEx(key, reg_name)
                        if target == "url":
                            reg_url = val
                        elif target == "ext_url":
                            reg_ext_url = val
                        elif target == "ext_id":
                            reg_ext_id = val
                        elif target == "repo":
                            reg_repo = val
                        elif target == "auto_update":
                            reg_auto_update = val
                    except WindowsError:
                        pass
        except WindowsError:
            pass

        # Se a extensão não foi encontrada na chave da aplicação, procura na política do Chrome/Edge pelo ID deste app
        if not reg_ext_url and cls.DEFAULT_EXTENSION_ID:
            for pol_path in [cls.CHROME_FORCELIST_PATH, cls.EDGE_FORCELIST_PATH]:
                _, val = cls._find_extension_policy_entry(pol_path, reg_ext_id or cls.DEFAULT_EXTENSION_ID)
                if val and ";" in val:
                    parts = val.split(";", 1)
                    if not reg_ext_id:
                        reg_ext_id = parts[0].strip()
                    reg_ext_url = parts[1].strip()
                    break

        fallback_url = None
        fallback_ext_url = None
        fallback_ext_id = None
        fallback_repo = None
        fallback_auto_update = None
        fallback_paths = [
            os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), cls.APP_DATA_FOLDER_NAME, "config.json"),
            os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), cls.APP_DATA_FOLDER_NAME, "config.json"),
        ]
        for fallback_path in fallback_paths:
            if os.path.exists(fallback_path):
                try:
                    with open(fallback_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        fallback_url = data.get("url")
                        fallback_ext_url = data.get("extension_url")
                        fallback_ext_id = data.get("extension_id")
                        fallback_repo = data.get("github_repo")
                        fallback_auto_update = data.get("auto_update")
                        break
                except Exception:
                    pass

        final_url = env_url or reg_url or fallback_url or cls.DEFAULT_PANEL_URL
        final_ext_url = env_ext_url if env_ext_url is not None else (reg_ext_url or fallback_ext_url or cls.DEFAULT_EXTENSION_URL)
        final_ext_id = env_ext_id if env_ext_id is not None else (reg_ext_id or fallback_ext_id or cls.DEFAULT_EXTENSION_ID)
        final_repo = env_repo or reg_repo or fallback_repo or cls.DEFAULT_GITHUB_REPO

        if env_auto_update is not None:
            final_auto_update = env_auto_update.strip().lower() not in ("0", "false", "no", "disabled")
        elif reg_auto_update is not None:
            final_auto_update = bool(reg_auto_update)
        elif fallback_auto_update is not None:
            final_auto_update = bool(fallback_auto_update)
        else:
            final_auto_update = True

        return {
            "url": final_url.strip() if final_url else "",
            "extension_url": final_ext_url.strip() if final_ext_url else "",
            "extension_id": final_ext_id.strip() if final_ext_id else cls.DEFAULT_EXTENSION_ID,
            "github_repo": final_repo.strip() if final_repo else cls.DEFAULT_GITHUB_REPO,
            "auto_update": final_auto_update,
        }

    @classmethod
    def save_app_config(
        cls,
        url: str,
        extension_url: str = None,
        extension_id: str = None,
        github_repo: str = None,
    ) -> bool:
        """
        Salva as configurações no Registro do Windows (HKLM) da aplicação e sincroniza
        a política corporativa ExtensionInstallForcelist sem sobrescrever outros sistemas.
        """
        try:
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, cls.REGISTRY_PATH, 0, winreg.KEY_ALL_ACCESS) as key:
                winreg.SetValueEx(key, "UrlPainel", 0, winreg.REG_SZ, url.strip())
                if extension_url is not None:
                    winreg.SetValueEx(key, "UrlExtensao", 0, winreg.REG_SZ, extension_url.strip())
                if extension_id is not None:
                    winreg.SetValueEx(key, "IdExtensao", 0, winreg.REG_SZ, extension_id.strip())
                if github_repo is not None:
                    winreg.SetValueEx(key, "UpdateRepo", 0, winreg.REG_SZ, github_repo.strip())

            ext_url = (extension_url if extension_url is not None else cls.DEFAULT_EXTENSION_URL).strip()
            ext_id = (
                extension_id if extension_id is not None and extension_id.strip() else cls.DEFAULT_EXTENSION_ID
            ).strip()

            cls.set_extension_force_policy(ext_id, ext_url)
            return True
        except PermissionError:
            log.error("Permissão negada. O aplicativo não foi executado como Administrador.")
            return False
        except Exception as e:
            log.error(f"Falha ao gravar no registro: {e}")
            return False

    @classmethod
    def set_extension_force_policy(cls, ext_id: str, ext_url: str) -> bool:
        """
        Atualiza ou remove a entrada da extensão específica nas políticas do Chrome e Edge,
        preservando quaisquer outras extensões já registradas na máquina.
        """
        if not ext_id:
            return False

        for pol_path in [cls.CHROME_FORCELIST_PATH, cls.EDGE_FORCELIST_PATH]:
            try:
                existing_slot, _ = cls._find_extension_policy_entry(pol_path, ext_id)

                if ext_url:
                    entry_value = f"{ext_id};{ext_url}"
                    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, pol_path, 0, winreg.KEY_ALL_ACCESS) as pol_key:
                        target_slot = existing_slot
                        if not target_slot:
                            # Verifica se o slot padrão está livre; caso ocupado por outra extensão, escolhe próximo livre
                            used_slots = set()
                            i = 0
                            while True:
                                try:
                                    name, _, _ = winreg.EnumValue(pol_key, i)
                                    used_slots.add(name)
                                    i += 1
                                except OSError:
                                    break
                            if cls.EXTENSION_FORCELIST_SLOT not in used_slots:
                                target_slot = cls.EXTENSION_FORCELIST_SLOT
                            else:
                                idx = 1
                                while str(idx) in used_slots:
                                    idx += 1
                                target_slot = str(idx)

                        winreg.SetValueEx(pol_key, target_slot, 0, winreg.REG_SZ, entry_value)
                elif existing_slot:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pol_path, 0, winreg.KEY_ALL_ACCESS) as pol_key:
                        try:
                            winreg.DeleteValue(pol_key, existing_slot)
                        except FileNotFoundError:
                            pass
            except Exception as pol_err:
                log.warning(f"Não foi possível atualizar a política corporativa em '{pol_path}': {pol_err}")
        return True

    @classmethod
    def get_template_path(cls, filename: str) -> str:
        """
        Obtém o caminho absoluto para um arquivo de template (busca local -> fallback core).
        """
        base_path = cls._ui_base_path()
        if cls.is_compiled():
            return os.path.join(base_path, "templates", filename)

        local_path = os.path.join(base_path, "ui", "templates", filename)
        if os.path.exists(local_path):
            return local_path
        core_path = os.path.abspath(os.path.join(cls._project_root(), "core", "src", "ui", "templates", filename))
        if os.path.exists(core_path):
            return core_path
        return local_path

    @classmethod
    def get_static_path(cls, filename: str) -> str:
        """
        Obtém o caminho absoluto para um arquivo estático (busca local -> fallback core).
        """
        base_path = cls._ui_base_path()
        if cls.is_compiled():
            return os.path.join(base_path, "static", filename)

        local_path = os.path.join(base_path, "ui", "static", filename)
        if os.path.exists(local_path):
            return local_path
        core_path = os.path.abspath(os.path.join(cls._project_root(), "core", "src", "ui", "static", filename))
        if os.path.exists(core_path):
            return core_path
        return local_path

    @classmethod
    def get_storage_path(cls, app_folder_name: str | None = None) -> str:
        folder = app_folder_name or cls.APP_DATA_FOLDER_NAME
        if cls.is_compiled():
            base_dir = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), folder)
        else:
            base_dir = cls._project_root()

        credentials_dir = os.path.join(base_dir, "credentials")
        os.makedirs(credentials_dir, exist_ok=True)
        return os.path.join(credentials_dir, "credentials.json")

    @classmethod
    def get_legacy_storage_path(cls) -> str:
        return cls.get_legacy_storage_paths()[0]

    @classmethod
    def get_legacy_storage_paths(cls) -> list[str]:
        local_app_data = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
        project_root = cls._project_root()

        return [
            os.path.join(local_app_data, cls.APP_DATA_FOLDER_NAME, "credentials", "credentials.json"),
            os.path.join(local_app_data, cls.APP_DATA_FOLDER_NAME, "credentials.json"),
            os.path.join(program_data, cls.APP_DATA_FOLDER_NAME, "credentials.json"),
            os.path.join(project_root, "credentials.json"),
        ]

    @classmethod
    def get_browser_profile_path(cls, app_folder_name: str | None = None) -> str:
        folder = app_folder_name or cls.APP_DATA_FOLDER_NAME
        if cls.is_compiled():
            profile_dir = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), folder, "chrome_profile")
        else:
            project_root = cls._project_root()
            if cls.is_network_path(project_root):
                profile_dir = os.path.join(
                    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                    folder,
                    "dev_chrome_profile",
                )
            else:
                profile_dir = os.path.join(project_root, "chrome_profile")

        try:
            os.makedirs(profile_dir, exist_ok=True)
        except OSError:
            pass
        return profile_dir

    @classmethod
    def get_updates_dir(cls, app_folder_name: str | None = None) -> str:
        folder = app_folder_name or cls.APP_DATA_FOLDER_NAME
        if cls.is_compiled():
            base_dir = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), folder)
        else:
            base_dir = cls._project_root()

        updates_dir = os.path.join(base_dir, "updates")
        try:
            os.makedirs(updates_dir, exist_ok=True)
        except OSError:
            pass
        return updates_dir

    @classmethod
    def get_webview_data_dir(cls, app_folder_name: str | None = None, admin: bool = False) -> str:
        # Compatibilidade com chamada posicional ou nomeada Config.get_webview_data_dir(admin=True)
        if isinstance(app_folder_name, bool):
            admin = app_folder_name
            app_folder_name = None

        folder = app_folder_name or cls.APP_DATA_FOLDER_NAME
        subfolder = "webview2_admin" if admin else "webview2_user"

        if cls.is_compiled():
            primary_path = os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), folder, subfolder)
        else:
            project_root = cls._project_root()
            if cls.is_network_path(project_root):
                primary_path = os.path.join(
                    os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                    folder,
                    f"dev_{subfolder}",
                )
            else:
                primary_path = os.path.join(project_root, f".{subfolder}")

        try:
            os.makedirs(primary_path, exist_ok=True)
            test_file = os.path.join(primary_path, ".write_test")
            with open(test_file, "w") as f:
                f.write("ok")
            if os.path.exists(test_file):
                os.remove(test_file)
            return primary_path
        except Exception:
            fallback_path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), folder, subfolder)
            try:
                os.makedirs(fallback_path, exist_ok=True)
                return fallback_path
            except Exception:
                safe_name = folder.replace(" ", "_")
                system_temp = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "Temp", f"{safe_name}_{subfolder}")
                try:
                    os.makedirs(system_temp, exist_ok=True)
                    return system_temp
                except Exception:
                    return primary_path

    @staticmethod
    def get_adaptive_window_size(ideal_width: int, ideal_height: int) -> tuple[int, int]:
        try:
            rect = wintypes.RECT()
            # SPI_GETWORKAREA = 0x0030
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                work_w = max(400, rect.right - rect.left)
                work_h = max(400, rect.bottom - rect.top)
                width = min(ideal_width, int(work_w * 0.92))
                height = min(ideal_height, int(work_h * 0.88))
                return width, height
        except Exception:
            pass
        return ideal_width, ideal_height

    @staticmethod
    def get_browser_executable_path() -> str | None:
        candidate_paths = [
            os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"), "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", r"C:\Users\Default\AppData\Local"), "Microsoft", "Edge", "Application", "msedge.exe"),
        ]

        for path in candidate_paths:
            if path and os.path.exists(path):
                return path

        return shutil.which("chrome") or shutil.which("msedge")

    @staticmethod
    def get_cast_ignore_default_args() -> list[str]:
        return [
            "--no-sandbox",
            "--enable-automation",
            "--disable-background-networking",
            "--disable-component-extensions-with-background-pages",
            "--disable-default-apps",
            "--disable-extensions",
            "--mute-audio",
            "--disable-features=AvoidUnnecessaryBeforeUnloadCheckSync,DestroyProfileOnBrowserClose,DialMediaRouteProvider,GlobalMediaControls,HttpsUpgrades,LensOverlay,MediaRouter,PaintHolding,ThirdPartyStoragePartitioning,BlockOriginHeaderModificationOnRedirect,Translate,AutoDeElevate,OptimizationHints,msForceBrowserSignIn,msEdgeUpdateLaunchServicesPreferredVersion",
        ]

    @staticmethod
    def get_cast_browser_args(enable_autoplay: bool = True) -> list[str]:
        args = [
            "--enable-features=MediaRouter,DialMediaRouteProvider,CastMediaRouteProvider,CastAllowAllIPs",
            "--allow-running-insecure-content",
            "--lang=pt-BR",
        ]
        if enable_autoplay:
            args.append("--autoplay-policy=no-user-gesture-required")
        return args
