# Guia de Contribuição - Painel Automatizador Core

Obrigado pelo interesse em contribuir com o **Painel Automatizador Core** da Prefeitura Municipal de Rio Branco do Sul.

## Diretrizes de Desenvolvimento

1. **Separação Modular de Responsabilidades**:
   - `src/core/`: Configurações base (`BaseConfig`), persistência DPAPI global (`CredentialsRepository`) e logging rotativo (`Logger`).
   - `src/drivers/`: Controle de hardware e monitores auxiliares virtuais (`VirtualDisplayManager`).
   - `src/services/`: Descoberta de TVs mDNS UDP 5353, espelhamento Google Cast via CDP (`CastService`) e atualização automática silenciosa (`UpdaterService`).
   - `src/ui/`: Telas e APIs de interface com WebView2 (`base_api.py`, `config_view.py`), templates HTML base (`admin.html`) e arquivos estáticos.
   - `bin/vdd/`: Binários e drivers do monitor virtual (DevCon, MttVDD, mttvdd.cat).

2. **Independência de Sistema (Neutro)**:
   - Este core é estritamente compartilhado entre diferentes sistemas municipais (ex: IDS Saúde, Gesuas).
   - **Não insira regras de scraping de telas específicas, URLs de sistemas fixas ou fluxos de login proprietários dentro deste core**.
   - As especificidades de login e URLs devem residir no repositório do sistema consumidor (ex: `painel_automatizador_ids`, `painel_automatizador_gesuas`).

3. **Driver do Monitor Virtual (VDD)**:
   - Os arquivos de driver residem em `bin/vdd/` (`MttVDD.inf`, `MttVDD.dll`, `mttvdd.cat`, `devcon.exe`).
   - O instalador base Inno Setup (`setup_base.iss`) aprova os certificados via `certutil` e verifica via PowerShell para prevenir dispositivos virtuais duplicados.

4. **Compilação e Testes**:
   - Para verificar sintaxe e compilação Python:
     ```bash
     python -m compileall src
     ```
