# -*- coding: utf-8 -*-
"""Registro de formatos de reloj: un modulo por formato, descubierto automaticamente.

Contrato de cada modulo (sin guion bajo inicial):
    NOMBRE: str
    reconoce(hoja) -> bool
    convertir(hoja) -> Conversion

Agregar un formato = agregar un modulo aqui; ninguno de los existentes se toca.
"""
import importlib
import pkgutil

_CACHE = []


def todos():
    """Modulos de formato, en orden alfabetico de modulo."""
    if not _CACHE:
        for info in sorted(pkgutil.iter_modules(__path__), key=lambda i: i.name):
            if info.name.startswith("_"):
                continue
            mod = importlib.import_module(f"{__name__}.{info.name}")
            if all(hasattr(mod, a) for a in ("NOMBRE", "reconoce", "convertir")):
                _CACHE.append(mod)
    return list(_CACHE)


def por_nombre(nombre):
    for mod in todos():
        if mod.NOMBRE == nombre:
            return mod
    raise KeyError(nombre)
