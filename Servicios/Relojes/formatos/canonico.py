# -*- coding: utf-8 -*-
"""Formato canonico/Generico: fila 1 con B 'Name', C 'No.', D 'Date/Time' (regla de V1).

Fecha/hora real (datetime) o texto AAAA-MM-DD HH:MM[:SS] / DD/MM/AAAA HH:MM[:SS] (el
formato que escribe el exportador). Sin encabezado de periodo: se deriva de las checadas.
"""
from datetime import datetime

from Servicios.Relojes.celdas import es_vacio, interpretar_numero, normalizar_nombre, texto
from Servicios.Relojes.modelos import ChecadaLeida, Conversion, FilaRechazada, rango_de

NOMBRE = "Generico (Name, No., Date/Time)"

_PATRONES = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
             "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M")


def reconoce(hoja):
    return (texto(hoja.celda(1, 2)).lower() == "name"
            and texto(hoja.celda(1, 3)).lower().rstrip(".") == "no"
            and texto(hoja.celda(1, 4)).lower() == "date/time")


def _fecha_hora(v):
    if isinstance(v, datetime):
        return v.replace(microsecond=0)
    s = texto(v).split(".")[0] if isinstance(v, str) else ""
    for patron in _PATRONES:
        try:
            return datetime.strptime(s, patron)
        except ValueError:
            continue
    raise ValueError(f"fecha y hora no interpretables: '{texto(v)}'")


def convertir(hoja):
    res = Conversion()
    for n in range(2, len(hoja.filas) + 1):
        nom, no, dt = (hoja.celda(n, i) for i in (2, 3, 4))
        if all(es_vacio(v) for v in (nom, no, dt)):
            continue
        res.filas_leidas += 1
        if es_vacio(dt):
            res.sin_checadas += 1
            continue
        try:
            nombre = normalizar_nombre(nom)
            if not nombre:
                raise ValueError("sin nombre")
            numero = interpretar_numero(no.strip() if isinstance(no, str) else no)
            fh = _fecha_hora(dt)
        except ValueError as e:
            res.rechazadas.append(FilaRechazada(n, str(e)))
            continue
        res.checadas.append(ChecadaLeida(numero, nombre, fh, n))
    res.periodo_derivado = rango_de(c.fecha_hora.date() for c in res.checadas)
    return res
