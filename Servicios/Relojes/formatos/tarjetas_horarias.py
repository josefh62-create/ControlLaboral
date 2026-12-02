# -*- coding: utf-8 -*-
"""Formato 'Informe de tarjetas horarias' por bloques de empleado (ES/EN).

Cubre PATIO (xlsx/xls: fecha AAAA-MM-DD, 'NOMBRE\\n(10)'), OFICINA (csv: fecha AAAAMMDD,
'NOMBRE (1)', filas de ancho irregular) y su reguardado en Excel (fecha entera, horas como
`time`, etiqueta 'Periodo' con mojibake: el periodo se busca por su valor, no por la
etiqueta). Bloque: 'Periodo de pago' / 'Empleado' / encabezados / dias / 'Horas totales'.

- La columna ENTRADA/SALIDA no es confiable: el sentido no se exporta.
- Una fila de continuacion (sin fecha) hereda la fecha anterior SOLO dentro del bloque del
  mismo empleado.
- Filas sin checadas (descanso, notas) no se convierten ni se rechazan: se cuentan.
- Cualquier fila con hora o fecha ilegible se rechaza completa, con motivo.
"""
import re
from datetime import date, datetime

from Servicios.Relojes.celdas import (es_vacio, interpretar_fecha_compacta, interpretar_hora,
                                      normalizar_nombre, texto)
from Servicios.Relojes.modelos import ChecadaLeida, Conversion, FilaRechazada, fuera_de, rango_de

NOMBRE = "Informe de tarjetas horarias"

_EMPLEADO = ("empleado", "employee")
_FECHA = ("fecha", "date")
_ENTRADA = ("entrada", "in")
_SALIDA = ("salida", "out")
_TOTAL = ("horas totales", "total hours")
_TITULO = ("tarjetas horarias", "timecard")
_RE_NOMBRE_NUM = re.compile(r"^(.+?)\s*\((\d+)\)\s*$", re.DOTALL)
_RE_PERIODO = re.compile(r"^(\d{8})-(\d{8})$|^(\d{4}-\d{2}-\d{2})-(\d{4}-\d{2}-\d{2})$")
_ANCHO_BUSQUEDA = 9
# Fechas base de Excel para una hora sin fecha (1900-01-00 no existe como datetime).
_BASES_HORA_PURA = (date(1899, 12, 30), date(1899, 12, 31))


def _a(hoja, n):
    return texto(hoja.celda(n, 1)).lower()


def _es_encabezado(hoja, n):
    return (_a(hoja, n) in _FECHA
            and any(x in texto(hoja.celda(n, 3)).lower() for x in _ENTRADA)
            and any(x in texto(hoja.celda(n, 4)).lower() for x in _SALIDA))


def reconoce(hoja):
    for col in range(1, _ANCHO_BUSQUEDA + 1):
        v = texto(hoja.celda(1, col)).lower()
        if any(m in v for m in _TITULO):
            return True
    return any(_a(hoja, n) in _EMPLEADO and _es_encabezado(hoja, n + 1)
               for n in range(2, min(len(hoja.filas), 30) + 1))


def _periodos(hoja):
    encontrados = []
    for fila in hoja.filas:
        for v in fila[:_ANCHO_BUSQUEDA]:
            m = _RE_PERIODO.match(v.strip()) if isinstance(v, str) else None
            if not m:
                continue
            try:
                if m.group(1):
                    ini = datetime.strptime(m.group(1), "%Y%m%d").date()
                    fin = datetime.strptime(m.group(2), "%Y%m%d").date()
                else:
                    ini = datetime.strptime(m.group(3), "%Y-%m-%d").date()
                    fin = datetime.strptime(m.group(4), "%Y-%m-%d").date()
            except ValueError:
                continue
            encontrados.append((ini, fin))
    if not encontrados:
        return None
    return (min(p[0] for p in encontrados), max(p[1] for p in encontrados))


def _nombre_numero(hoja, n):
    for col in range(1, _ANCHO_BUSQUEDA + 1):
        v = hoja.celda(n, col)
        m = _RE_NOMBRE_NUM.match(v.strip()) if isinstance(v, str) else None
        if m:
            return normalizar_nombre(m.group(1)), int(m.group(2))
    return None, None


def _es_fila_periodo(fila):
    return any(isinstance(v, str) and _RE_PERIODO.match(v.strip()) for v in fila[:_ANCHO_BUSQUEDA])


def _hora_de_celda(v, fecha):
    """Hora de la celda; un datetime con fecha propia distinta de la de la fila se rechaza."""
    if isinstance(v, datetime) and v.date() not in _BASES_HORA_PURA and v.date() != fecha:
        raise ValueError(f"la celda trae la fecha {v:%Y-%m-%d} y la fila es del "
                         f"{fecha:%Y-%m-%d}; revise el archivo")
    return interpretar_hora(v)


def convertir(hoja):
    res = Conversion(periodo_declarado=_periodos(hoja))
    en_bloque = False
    tras_total = False
    nombre = numero = fecha_actual = None
    for n in range(1, len(hoja.filas) + 1):
        a = _a(hoja, n)
        if a in _EMPLEADO:
            en_bloque, fecha_actual, tras_total = True, None, False
            nombre, numero = _nombre_numero(hoja, n)
            continue
        if not en_bloque:
            fila = hoja.filas[n - 1]
            if (tras_total and not _es_fila_periodo(fila) and not _es_encabezado(hoja, n)
                    and not (es_vacio(hoja.celda(n, 3)) and es_vacio(hoja.celda(n, 4)))):
                res.filas_leidas += 1
                res.rechazadas.append(FilaRechazada(
                    n, "la fila trae checadas después de 'Horas totales' y fuera del bloque "
                       "de un empleado; no se convierte, revise el archivo"))
            continue
        if any(a.startswith(t) for t in _TOTAL):
            en_bloque, tras_total = False, True
            continue
        if all(es_vacio(v) for v in hoja.filas[n - 1]) or _es_encabezado(hoja, n):
            continue
        res.filas_leidas += 1
        error_fecha = None
        if not es_vacio(hoja.celda(n, 2)):
            try:
                fecha_actual = interpretar_fecha_compacta(hoja.celda(n, 2))
            except ValueError as e:
                fecha_actual, error_fecha = None, str(e)
        entrada, salida = hoja.celda(n, 3), hoja.celda(n, 4)
        if es_vacio(entrada) and es_vacio(salida):
            res.sin_checadas += 1
            continue
        try:
            if nombre is None:
                raise ValueError("el bloque no tiene empleado con número reconocible "
                                 "('NOMBRE (n)')")
            if error_fecha:
                raise ValueError(error_fecha)
            if fecha_actual is None:
                raise ValueError("sin fecha: no hay fecha previa en el bloque del empleado")
            horas = [_hora_de_celda(v, fecha_actual) for v in (entrada, salida)
                     if not es_vacio(v)]
            if len(horas) == 2 and horas[1] < horas[0]:
                raise ValueError("salida anterior a la entrada: posible turno que cruza la "
                                 "medianoche; revise")
        except ValueError as e:
            res.rechazadas.append(FilaRechazada(n, str(e)))
            continue
        for h in horas:
            res.checadas.append(
                ChecadaLeida(numero, nombre, datetime.combine(fecha_actual, h), n))
    res.periodo_derivado = rango_de(c.fecha_hora.date() for c in res.checadas)
    res.fuera_periodo = fuera_de(res.checadas, res.periodo_declarado)
    return res
