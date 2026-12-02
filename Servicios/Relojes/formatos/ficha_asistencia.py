# -*- coding: utf-8 -*-
"""Formato 'Ver Fichaje de Asistencia' (PLANTA).

Fila 1 titulo, fila 2 encabezados (A 'ID de Persona', B nombre, C 'Fecha de Fichaje',
D 'Registro de Asistencia'); una fila por checada. La fecha es MM/DD/AAAA en texto: NO se
cae a DD/MM (V1 lo hacia en silencio); una fecha como 13/05/2026 se rechaza con motivo.
Sin encabezado de periodo: el periodo se deriva de las checadas.
"""
from datetime import date, datetime

from Servicios.Relojes.celdas import (es_vacio, interpretar_hora, interpretar_numero,
                                      normalizar_nombre, texto)
from Servicios.Relojes.modelos import ChecadaLeida, Conversion, FilaRechazada, fuera_de, rango_de

NOMBRE = "Ver Fichaje de Asistencia"


def reconoce(hoja):
    a, b, c, d = (texto(hoja.celda(2, i)).lower() for i in (1, 2, 3, 4))
    return ("id de persona" in a and "nombre" in b and "fecha" in c
            and ("asistencia" in d or "fichaje" in d))


def _fecha(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = texto(v)
    for patron in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, patron).date()
        except ValueError:
            continue
    raise ValueError(f"fecha no válida, se espera MM/DD/AAAA: '{s}'")


def convertir(hoja):
    res = Conversion()
    for n in range(3, len(hoja.filas) + 1):
        idp, nom, fec, hor = (hoja.celda(n, i) for i in (1, 2, 3, 4))
        if all(es_vacio(v) for v in hoja.filas[n - 1]):
            continue
        res.filas_leidas += 1
        if es_vacio(hor):
            res.sin_checadas += 1
            continue
        try:
            nombre = normalizar_nombre(nom)
            if not nombre:
                raise ValueError("sin nombre")
            numero = interpretar_numero(idp if not isinstance(idp, str) else idp.strip())
            dia = _fecha(fec)
            h = interpretar_hora(hor)
        except ValueError as e:
            res.rechazadas.append(FilaRechazada(n, str(e)))
            continue
        res.checadas.append(ChecadaLeida(numero, nombre, datetime.combine(dia, h), n))
    res.periodo_derivado = rango_de(c.fecha_hora.date() for c in res.checadas)
    res.fuera_periodo = fuera_de(res.checadas, res.periodo_declarado)
    return res
