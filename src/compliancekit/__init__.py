"""compliance-kit: fairness auditing and governance documentation for AI decision systems."""
from .fairaudit import audit, render_markdown
from .modelcard import build, check, template

__version__ = "0.1.0"
__all__ = ["audit", "render_markdown", "build", "check", "template"]
