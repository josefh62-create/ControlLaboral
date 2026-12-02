# -*- coding: utf-8 -*-
"""Constructores de archivos de reloj SINTETICOS para las pruebas (sin datos reales)."""
import csv
from datetime import datetime, time

import openpyxl

ENCABEZADO_FICHAJE = ["ID de Persona", "Nombre de la Persona", "Fecha de Fichaje",
                      "Registro de Asistencia", "Verificar tipo", "Zona horaria", "Fuente"]


def escribir_xlsx(ruta, hojas):
    """hojas: dict nombre -> lista de filas."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for nombre, filas in hojas.items():
        ws = wb.create_sheet(nombre)
        for f in filas:
            ws.append(f)
    wb.save(ruta)
    wb.close()


def escribir_csv(ruta, filas, encoding="utf-8", delimitador=","):
    with open(ruta, "w", encoding=encoding, newline="") as f:
        csv.writer(f, delimiter=delimitador).writerows(filas)


def filas_fichaje(registros):
    """registros: (id, nombre, fecha MM/DD/AAAA, hora)."""
    filas = [["Ver Fichaje de Asistencia"], list(ENCABEZADO_FICHAJE)]
    for i, n, f, h in registros:
        if i is None and n is None and f is None and h is None:
            filas.append([None] * 7)
            continue
        filas.append([i, n, f, h, "Fingerprint", "-06:00", "X1"])
    return filas


def bloque_tarjeta(periodo, nombre_num, dias, ancho=8):
    """dias: filas ya armadas [dia, fecha, entrada, salida, ...]."""
    def r(*v):
        return list(v) + [None] * (ancho - len(v))
    filas = [r("Per�odo de pago", None, None, periodo),
             r("Empleado", None, None, nombre_num),
             r("Fecha", None, "ENTRADA", "SALIDA", "Tiempo de trabajo", "Total diario", "Nota")]
    for d in dias:
        filas.append(r(*d))
    filas.append(r("Horas totales", None, None, None, None, "33:36"))
    return filas


def tarjeta(bloques, titulo="Informe de tarjetas horarias"):
    filas = [[titulo] + [None] * 7, [None] * 8]
    for b in bloques:
        filas.extend(b)
    return filas


def filas_canonico(registros):
    filas = [["Department", "Name", "No.", "Date/Time", "Location ID"]]
    for n, no, dt in registros:
        filas.append(["EMP", n, no, dt, ""])
    return filas


T = time
D = datetime
