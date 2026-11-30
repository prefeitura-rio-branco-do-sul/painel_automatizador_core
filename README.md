# Painel Automatizador Core - Prefeitura de Rio Branco do Sul

Núcleo desktop compartilhado desenvolvido pelo **Departamento de Tecnologia da Informação (DETEC)** da **Prefeitura Municipal de Rio Branco do Sul - PR** para inicialização autônoma, gerenciamento de monitores virtuais e transmissão via Google Cast de painéis de atendimento institucional.

---

## Estrutura do Módulo

```text
painel_automatizador_core/
├── bin/
│   └── vdd/                   # Drivers e utilitários do monitor virtual 1080p (MttVDD, DevCon)
├── installer/
│   └── setup_base.iss         # Script base do Inno Setup 6 parametrizado
├── src/
│   ├── core/
│   │   ├── base_config.py     # Resoluções de caminhos, políticas corporativas e flags do navegador
│   │   ├── credentials_repo.py# Persistência de credenciais com criptografia DPAPI local da máquina
│   │   └── logger.py          # Logger temporal e rotativo
│   ├── drivers/
│   │   └── virtual_display.py # Instalação e verificação de hardware virtual VDD
│   ├── services/
│   │   ├── cast_service.py    # Varredura mDNS UDP 5353, relay mDNS e espelhamento CDP Cast
│   │   └── updater.py         # Atualizador automático silencioso integrado ao GitHub Releases
│   ├── ui/
│   │   ├── base_api.py        # API base para janelas Edge WebView2 (DPI e controles de tela)
│   │   ├── config_view.py     # Gerenciador da janela de administração da TI (--config)
│   │   ├── static/            # CSS corporativo (base.css), JS (admin.js) e ícones
│   │   └── templates/         # Templates base (admin.html)
│   └── utils/
│       └── template_engine.py # Motor de injeção de parâmetros em templates HTML
├── requirements.txt
└── README.md
```

---

## Integração em Sistemas Específicos (ex: IDS Saúde, Gesuas)

Cada projeto consumidor (ex: `painel_automatizador` para IDS ou `painel_automatizador_gesuas` para Gesuas) inclui este core como **Git Submodule** e apenas implementa:
1. Sua classe `Config` herdando de `BaseConfig` (com URL do painel, chaves de registro do sistema e IDs de extensão).
2. Sua rotina de automação Playwright (`run_panel`) adaptada ao fluxo de login do sistema.
3. Seus templates e lógica de tela de login específicos (`login.html`, `login.js`).
