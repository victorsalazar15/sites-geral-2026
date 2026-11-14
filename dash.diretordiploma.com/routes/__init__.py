# routes/__init__.py
from .geo import bp as geo_bp
from .painel import painel_bp, init_painel, ensure_painel_tables

__all__ = ["geo_bp", "painel_bp", "init_painel", "ensure_painel_tables"]
