# -*- coding: utf-8 -*-
"""Interpretacion de valores de celda compartida por los formatos.

Las funciones `interpretar_*` lanzan ValueError con un motivo legible; el formato lo
convierte en una fila rechazada (nada se descarta en silencio).
"""
import re
from datetime import date, datetime, time

_RE_HORA = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?$")


def es_vacio(v):
    return v is None or (isinstance(v, str) and not v.strip())


def texto(v):
    return "" if v is None else str(v).strip()


def normalizar_nombre(v):
    """Colapsa espacios y saltos de linea."""
    return " ".join(texto(v).split())


def interpretar_hora(v):
    """HH:MM, HH:MM:SS (fracciones truncadas), time, datetime o fraccion de dia."""
    if isinstance(v, datetime):
        return v.time().replace(microsecond=0)
    if isinstance(v, time):
        return v.replace(microsecond=0)
    if isinstance(v, str):
        m = _RE_HORA.match(v.strip())
        if m:
            h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
            if h < 24 and mi < 60 and s < 60:
                return time(h, mi, s)
    elif isinstance(v, float) and 0 <= v < 1:
        seg = round(v * 86400)
        if seg < 86400:
            return time(seg // 3600, seg % 3600 // 60, seg % 60)
    raise ValueError(f"hora no interpretable: '{v}'")


def interpretar_numero(v):
    """Entero >= 0 desde int, float entero o texto de digitos ('016')."""
    if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
        return v
    if isinstance(v, float) and v >= 0 and v == int(v):
        return int(v)
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    raise ValueError(f"No. no interpretable: '{v}'")


def interpretar_fecha_compacta(v):
    """AAAAMMDD (int o texto), AAAA-MM-DD, date o datetime. Sin DD/MM ni MM/DD."""
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip() if v is not None else ""
    try:
        if re.fullmatch(r"\d{8}", s):
            return datetime.strptime(s, "%Y%m%d").date()
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(
            f"fecha no interpretable: '{s}' (se espera AAAAMMDD o AAAA-MM-DD)") from None
