import os
import sys
import shutil
import ctypes
from ctypes import wintypes
import winreg
from core.src.core.logger import log

class BaseConfig:
    """
    Configurações base compartilhadas para aplicações desktop de painéis eletrônicos.
    """
    CHROME_FORCELIST_PATH = r"SOFTWARE\Policies\Google\Chrome\ExtensionInstallForcelist"
    EDGE_FORCELIST_PATH = r"SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist"

    @staticmethod
    def is_compiled() -> bool:
        return getattr(sys, 'frozen', False) or '__compiled__' in globals()

    @staticmethod
    def get_storage_path(app_folder_name: str) -> str:
        if BaseConfig.is_compiled():
            base_dir = os.path.join(
                os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                app_folder_name
            )
        else:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
        
        credentials_dir = os.path.join(base_dir, "credentials")
        os.makedirs(credentials_dir, exist_ok=True)
        return os.path.join(credentials_dir, "credentials.json")

    @staticmethod
    def get_browser_profile_path(app_folder_name: str) -> str:
        if BaseConfig.is_compiled():
            profile_dir = os.path.join(
                os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                app_folder_name,
                "chrome_profile"
            )
        else:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
            profile_dir = os.path.join(project_root, "chrome_profile")
        
        os.makedirs(profile_dir, exist_ok=True)
        return profile_dir

    @staticmethod
    def get_webview_data_dir(app_folder_name: str, admin: bool = False) -> str:
        subfolder = "webview2_admin" if admin else "webview2_user"
        if BaseConfig.is_compiled():
            primary_path = os.path.join(
                os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                app_folder_name,
                subfolder
            )
        else:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
            primary_path = os.path.join(project_root, subfolder)
        
        try:
            os.makedirs(primary_path, exist_ok=True)
            return primary_path
        except Exception:
            system_temp = os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), f"{app_folder_name}_{subfolder}")
            os.makedirs(system_temp, exist_ok=True)
            return system_temp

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

    @staticmethod
    def set_extension_force_policy(ext_id: str, ext_url: str) -> bool:
        for pol_path in [BaseConfig.CHROME_FORCELIST_PATH, BaseConfig.EDGE_FORCELIST_PATH]:
            try:
                if ext_url:
                    entry_value = f"{ext_id};{ext_url}"
                    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, pol_path, 0, winreg.KEY_ALL_ACCESS) as pol_key:
                        winreg.SetValueEx(pol_key, "1", 0, winreg.REG_SZ, entry_value)
                else:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pol_path, 0, winreg.KEY_ALL_ACCESS) as pol_key:
                        try:
                            winreg.DeleteValue(pol_key, "1")
                        except FileNotFoundError:
                            pass
            except Exception as pol_err:
                log.warning(f"Não foi possível atualizar a política corporativa em '{pol_path}': {pol_err}")
        return True
