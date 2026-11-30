# Registro de Alterações (Changelog)

Todas as modificações notáveis neste projeto são documentadas neste arquivo.

## [1.0.0] - 2026-11-30

### Adicionado
- Criação e desacoplamento do núcleo desktop compartilhado (`painel_automatizador_core`).
- Driver de monitor virtual auxiliar fixado em 1920x1080 (`MttVDD` / DevCon) e gerenciador `VirtualDisplayManager` em `src/drivers/virtual_display.py`.
- Serviço universal de transmissão para TVs Google Cast (`src/services/cast_service.py`) via pacotes UDP mDNS na porta 5353 (`_googlecast._tcp.local`) e Chrome DevTools Protocol (`Cast.startDesktopMirroring`).
- Serviço nativo de auto-atualização silenciosa (`src/services/updater.py`) integrado ao GitHub Releases e Inno Setup 6 (`/VERYSILENT`).
- Persistência e criptografia de credenciais no escopo da máquina (`C:\ProgramData`) via Windows DPAPI com a flag `CRYPTPROTECT_LOCAL_MACHINE` (`src/core/credentials_repo.py`).
- Configurações base e utilitários de sistema (`src/core/base_config.py`), incluindo suporte nativo à flag `--autoplay-policy=no-user-gesture-required`.
- Interface gráfica administrativa da TI (`--config`) com WebView2, templates desacoplados e motor de template (`src/ui/config_view.py`, `src/ui/templates/admin.html`).
- Script base de instalador Inno Setup (`installer/setup_base.iss`) parametrizado para sistemas municipais.
- Pipeline de integração contínua (CI) no GitHub Actions (`.github/workflows/ci.yml`).
