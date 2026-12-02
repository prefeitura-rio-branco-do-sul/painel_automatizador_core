import ctypes
import os
import shutil
import subprocess
import sys
import tempfile


def _needs_local_ascii_staging(path: str) -> bool:
    """
    Retorna True se o caminho contiver caracteres não-ASCII (como 'ç', 'ã' ou travessão '–',
    que corrompem response files .lnk do MSVC link.exe causando LNK1104) ou estiver em unidade
    de rede SMB/UNC.
    """
    abs_path = os.path.abspath(path)
    if not abs_path.isascii():
        return True
    if abs_path.startswith("\\\\"):
        return True
    drive = os.path.splitdrive(abs_path)[0]
    if drive:
        try:
            # DRIVE_REMOTE = 4
            if ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == 4:
                return True
        except Exception:
            pass
    return False


def build_nuitka_standalone(
    project_root: str,
    output_filename: str,
    icon_rel_path: str = "src/ui/static/images/icone.ico",
    extra_nuitka_args: list[str] | None = None,
):
    """
    Compila a aplicação Python com Nuitka standalone + cópia do pacote Playwright.
    Quando o projeto reside em caminho com acentos/Unicode (ex: 'Informação – DETEC') ou
    unidade de rede (R:\\), executa automaticamente o build em diretório temporário ASCII
    no disco local para evitar o erro LNK1104 do MSVC link.exe e copia o 'dist/main.dist'
    final de volta para o projeto.
    """
    project_root = os.path.abspath(project_root)
    use_staging = _needs_local_ascii_staging(project_root)
    staging_dir = None

    if use_staging:
        # Prefere C:\Temp ou %LOCALAPPDATA%\Temp garantindo caminho 100% ASCII
        temp_base = tempfile.gettempdir()
        if not temp_base.isascii():
            temp_base = r"C:\Windows\Temp"
        staging_dir = tempfile.mkdtemp(prefix="rbs_nuitka_", dir=temp_base)
        print(
            f"[Build] Caminho com caracteres Unicode/rede detectado:\n"
            f"        '{project_root}'\n"
            f"[Build] Usando staging local ASCII em '{staging_dir}' para evitar LNK1104 no MSVC..."
        )
        shutil.copytree(
            project_root,
            staging_dir,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(
                ".git",
                "__pycache__",
                "*.pyc",
                "dist",
                "build",
                "releases",
                "logs",
                "credentials",
                "chrome_profile",
                ".webview2*",
                "updates",
                "snapshots",
            ),
        )
        work_dir = staging_dir
    else:
        work_dir = project_root

    try:
        os.chdir(work_dir)
        script_alvo = os.path.join("src", "main.py")
        pasta_saida = "dist"

        print(f"Iniciando compilação com Nuitka em: {work_dir}...\n")

        comando = [
            sys.executable, "-m", "nuitka",
            "--standalone",
            "--windows-console-mode=disable",
            f"--output-dir={pasta_saida}",
            f"--output-filename={output_filename}",
            f"--windows-icon-from-ico={icon_rel_path}",

            # Arquivos estáticos e templates (core + específicos do sistema)
            "--include-data-dir=core/src/ui/static=static",
            "--include-data-dir=src/ui/static=static",
            "--include-data-dir=core/src/ui/templates=templates",
            "--include-data-dir=src/ui/templates=templates",

            # Otimizações de Build
            "--remove-output",
            "--assume-yes-for-downloads",
            "--lto=no",

            # Playwright Configs
            "--nofollow-import-to=playwright",
            "--no-deployment-flag=excluded-module-usage",
            "--include-module=greenlet",
            "--include-package=pyee",
            "--include-package=typing_extensions",
            "--plugin-enable=playwright",
            "--playwright-include-browser=all",

            # Correções de pacotes (Pythonnet/WebView2)
            "--plugin-enable=pywebview",
            "--include-module=clr",
            "--include-package=pythonnet",
        ]

        if extra_nuitka_args:
            comando.extend(extra_nuitka_args)

        comando.append(script_alvo)

        print("Comando gerado:")
        print(" ".join(comando))
        print("\nIsso pode demorar alguns minutos. Aguarde...")

        subprocess.run(comando, check=True)
        print("\nCompilação concluída pelo Nuitka. Aplicando correção do Playwright...")

        pasta_dist_interna = os.path.join(work_dir, pasta_saida, "main.dist")
        if os.path.exists(pasta_dist_interna):
            print("-> A compilação da pasta interna dist ocorreu com sucesso.")

            import playwright
            playwright_dir = os.path.dirname(playwright.__file__)
            print(f"Copiando o diretório do playwright de {playwright_dir} para a dist...")
            destino_pw = os.path.join(pasta_dist_interna, "playwright")
            if os.path.exists(destino_pw):
                shutil.rmtree(destino_pw)
            shutil.copytree(
                playwright_dir,
                destino_pw,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
            print("-> playwright copiado com sucesso!")

            if use_staging:
                final_dist = os.path.join(project_root, pasta_saida, "main.dist")
                print(f"\n[Build] Copiando resultado final para '{final_dist}'...")
                if os.path.exists(final_dist):
                    shutil.rmtree(final_dist)
                os.makedirs(os.path.dirname(final_dist), exist_ok=True)
                shutil.copytree(pasta_dist_interna, final_dist)
                print("-> dist/main.dist sincronizado com sucesso!")

        print(f"\nProcesso finalizado! Verifique a pasta '{os.path.join(project_root, pasta_saida)}'.")
    except subprocess.CalledProcessError as e:
        print(f"\nErro durante a compilação: {e}")
        sys.exit(e.returncode)
    finally:
        os.chdir(project_root)
        if staging_dir and os.path.exists(staging_dir):
            shutil.rmtree(staging_dir, ignore_errors=True)
