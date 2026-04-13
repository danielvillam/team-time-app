"""Utilidades de texto para normalizacion consistente."""

from __future__ import annotations

import unicodedata


__all__ = ("normalize_ascii_text", "normalize_ascii_key")

KEY_SEPARATORS = ("/", "-", "_")


def normalize_ascii_text(value: str) -> str:
    """Normaliza texto removiendo acentos y marcas de combinacion."""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_ascii_key(value: str) -> str:
    """Normaliza una clave textual para comparaciones flexibles."""
    text = normalize_ascii_text(value).lower().strip()
    for item in KEY_SEPARATORS:
        text = text.replace(item, " ")
    return " ".join(part for part in text.split(" ") if part)
