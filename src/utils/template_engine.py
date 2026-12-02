from pathlib import Path
from src.core.config import Config


class TemplateEngine:
    @staticmethod
    def _load_theme_css(theme_css_name: str | None = None) -> str:
        """
        Carrega automaticamente o arquivo de tema específico do sistema hospedeiro (ex: css/theme.css),
        se presente, para sobrescrever variáveis CSS (:root) e estilos sobre o base.css do core.
        """
        target_name = theme_css_name or getattr(Config, "THEME_CSS_NAME", "theme.css")
        if not target_name:
            return ""
        theme_path = Path(Config.get_static_path(f"css/{target_name}"))
        if theme_path.exists():
            return theme_path.read_text(encoding="utf-8")
        return ""

    @staticmethod
    def render(
        template_name: str,
        css_name: str,
        js_name: str,
        context: dict = None,
        theme_css_name: str | None = None,
    ) -> str:
        """
        Lê um arquivo HTML e substitui tags genéricas pelas variáveis fornecidas.
        Automaticamente injeta o CSS base do core concatenado com o theme.css do sistema (se existir)
        e o arquivo JS correspondente.
        """
        if context is None:
            context = {}

        template_path = Config.get_template_path(template_name)
        html_content = Path(template_path).read_text(encoding="utf-8")

        base_css = Path(Config.get_static_path(f"css/{css_name}")).read_text(encoding="utf-8")
        theme_css = TemplateEngine._load_theme_css(theme_css_name)
        css_content = f"{base_css}\n\n/* === Theme Override === */\n{theme_css}" if theme_css else base_css

        js_content = Path(Config.get_static_path(f"js/{js_name}")).read_text(encoding="utf-8")

        html_content = html_content.replace("{{CSS_CONTENT}}", css_content)
        html_content = html_content.replace("{{JS_CONTENT}}", js_content)

        for key, value in context.items():
            html_content = html_content.replace(f"{{{{{key}}}}}", str(value))

        return html_content
