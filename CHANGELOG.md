# Registro de Alterações (Changelog)

Todas as modificações notáveis neste projeto são documentadas neste arquivo.

## [1.2.0] - 2026-12-02

### Adicionado
- Arquitetura de estilos em 2 camadas: `base.css` parametrizado com tokens CSS (`:root`) no core + injeção automática de `theme.css` específico de cada sistema pelo `TemplateEngine.render()`, aplicada tanto na tela de login quanto na tela de administração (`admin.html`).
- Detecção automática de compartilhamentos de rede SMB/UNC (`BaseConfig.is_network_path`) redirecionando `chrome_profile` e `webview2` para disco local NTFS em ambiente de desenvolvimento.

### Corrigido
- Adicionado `chromium_sandbox=True` em `BrowserSessionRunner` e `--no-sandbox`/`--enable-automation` em `get_cast_ignore_default_args()`, eliminando definitivamente a barra de aviso de flag não suportada no Google Chrome.

## [1.1.0] - 2026-12-01

### Adicionado
- Novo serviço compartilhado `BrowserSessionRunner` (`src/services/browser_runner.py`) consolidando abertura do Chromium persistente, posicionamento em monitor virtual, tela cheia via CDP e espelhamento Google Cast (`CastService`), delegando apenas o fluxo específico de login/navegação via callback.
- Métodos compartilhados em `BaseWebviewAPI` (`ask_admin_config`, `load_initial_data`, `fetch_cast_devices`).
- Suporte multi-extensão seguro em `ExtensionInstallForcelist` (localização dinâmica de slot por ID da extensão em `BaseConfig.set_extension_force_policy` e `#define ExtensionForcelistSlot` em `installer/setup_base.iss`), permitindo convivência de IDS e Gesuas na mesma máquina sem conflito.
- Suporte opcional ao campo `unidade_label` no `CredentialsRepository` (para sistemas com par valor/rótulo de atribuição, como o Gesuas), mantendo retrocompatibilidade total com o IDS.
- Helper `configure_logger_app()` em `src/core/logger.py`.

### Modificado
- `BaseConfig` promovido integralmente para `@classmethod` (leitura/gravação HKLM, diretórios de perfil, updates, WebView2, templates e estáticos), eliminando duplicação de centenas de linhas nas subclasses.
- Removidas todas as referências hardcoded ao IDS de `logger.py`, `updater.py`, `admin.html`, `base.css` e `setup_base.iss`.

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
