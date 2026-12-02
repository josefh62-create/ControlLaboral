# -*- coding: utf-8 -*-
"""Huella SHA-256 de una serializacion CANONICA (doc. 03 8.4, `huella_entradas`; P-43).

La misma entrada produce siempre la misma huella: claves ordenadas, sin espacios, conjuntos y mapas
ordenados, instantes como (segundos de epoch, microsegundos, zona) y fechas ISO. Las colecciones que
representan un conjunto de datos y no una secuencia (checadas, versiones, horarios...) se indican en
`sin_orden` y se ordenan por su serializacion, de modo que el orden de llegada no cambia la huella (P-32).
Un tipo que no se sabe serializar levanta `TypeError`: un campo nuevo nunca queda fuera de la huella en
silencio. Solo biblioteca estandar; sin E/S.
"""

import hashlib
import json
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from collections.abc import Mapping
from typing import Any

from Dominio.tiempo import a_segundos_epoch


def _dump(valor) -> str:
    return json.dumps(valor, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def canonico(valor: Any):
    """Estructura JSON canonica de `valor` (dataclasses, mapas, conjuntos, fechas, instantes y escalares)."""
    if valor is None or isinstance(valor, (bool, int, str)):
        return valor
    if isinstance(valor, float):
        raise TypeError("la huella no admite decimales: el motor opera en segundos enteros")
    if isinstance(valor, datetime):  # antes que `date`: un datetime tambien es un date
        return {"@datetime": [a_segundos_epoch(valor), valor.microsecond, str(valor.tzinfo)]}
    if isinstance(valor, date):
        return {"@date": valor.isoformat()}
    if is_dataclass(valor) and not isinstance(valor, type):
        return {"@": type(valor).__name__, **{f.name: canonico(getattr(valor, f.name)) for f in fields(valor)}}
    if isinstance(valor, Mapping):
        pares = sorted(([canonico(k), canonico(v)] for k, v in valor.items()), key=_dump)
        return {"@map": pares}
    if isinstance(valor, (set, frozenset)):
        return {"@set": sorted((canonico(x) for x in valor), key=_dump)}
    if isinstance(valor, (list, tuple)):
        return [canonico(x) for x in valor]
    raise TypeError(f"tipo no serializable en la huella: {type(valor).__name__}")


def huella_sha256(valor: Any) -> str:
    """SHA-256 hexadecimal (64 caracteres) de la serializacion canonica de `valor`."""
    return hashlib.sha256(_dump(canonico(valor)).encode("utf-8")).hexdigest()


def huella_de_dataclass(objeto, sin_orden=()) -> str:
    """Huella de un dataclass; los campos de `sin_orden` se ordenan por contenido (conjuntos de datos)."""
    partes = {}
    for f in fields(objeto):
        valor = getattr(objeto, f.name)
        if f.name in sin_orden:
            partes[f.name] = sorted((canonico(x) for x in valor), key=_dump)
        else:
            partes[f.name] = canonico(valor)
    return hashlib.sha256(_dump({"@": type(objeto).__name__, **partes}).encode("utf-8")).hexdigest()
