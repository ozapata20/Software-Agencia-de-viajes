"""Validaciones de entradas del sistema."""

import math
import re
from datetime import date


def email_valido(email: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email or ""))


def password_valida(password: str | None) -> bool:
    if not isinstance(password, str) or len(password) < 8:
        return False
    try:
        longitud_bytes = len(password.encode("utf-8"))
    except UnicodeEncodeError:
        return False
    return (
        longitud_bytes <= 72
        and any(caracter.isdigit() for caracter in password)
        and any(caracter.isalpha() for caracter in password)
    )


def texto_valido(texto: str | None) -> bool:
    return isinstance(texto, str) and bool(texto.strip())


def costo_valido(costo: int | float) -> bool:
    if not isinstance(costo, (int, float)) or isinstance(costo, bool):
        return False
    try:
        costo_numerico = float(costo)
    except (OverflowError, ValueError):
        return False
    return math.isfinite(costo_numerico) and costo_numerico >= 0


def fecha_valida(texto: str) -> date | None:
    try:
        texto_limpio = texto.strip()
        fecha = date.fromisoformat(texto_limpio)
        return fecha if fecha.isoformat() == texto_limpio else None
    except (AttributeError, ValueError):
        return None
