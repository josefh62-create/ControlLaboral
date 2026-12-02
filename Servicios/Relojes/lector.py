# -*- coding: utf-8 -*-
"""Lector de celdas: devuelve cada hoja como filas planas de valores. Nunca escribe.

El tipo se decide por la firma del contenido (un .xls puede ser xlsx o HTML por dentro);
la extension solo se usa para distinguir el CSV (texto).
"""
import csv
import hashlib
import io
import warnings
from datetime import timedelta
from pathlib import Path

import openpyxl
import xlrd

from Servicios.Relojes.errores import ErrorLectura
from Servicios.Relojes.modelos import Hoja

_FIRMA_ZIP = b"PK\x03\x04"
_FIRMA_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def hash_archivo(ruta):
    """SHA-256 del contenido."""
    h = hashlib.sha256()
    try:
        with open(ruta, "rb") as f:
            for bloque in iter(lambda: f.read(1 << 20), b""):
                h.update(bloque)
    except OSError as e:
        raise ErrorLectura(f"No se pudo leer el archivo: {e.strerror or e}") from e
    return h.hexdigest()


def leer_hojas(ruta):
    ruta = Path(ruta)
    try:
        with open(ruta, "rb") as f:
            cabecera = f.read(512)
    except OSError as e:
        raise ErrorLectura(f"No se pudo abrir el archivo: {e.strerror or e}") from e
    if cabecera.startswith(_FIRMA_ZIP):
        return _leer_xlsx(ruta)
    if cabecera.startswith(_FIRMA_OLE):
        return _leer_xls(ruta)
    if cabecera.lstrip().startswith(b"<"):
        raise ErrorLectura(
            "El archivo contiene HTML o XML y no es un libro de Excel real. Ábralo en Excel "
            "y guardelo como .xlsx o .csv.")
    ext = ruta.suffix.lower()
    if ext == ".csv":
        return [_leer_csv(ruta)]
    if ext in (".xlsx", ".xlsm", ".xls"):
        raise ErrorLectura("El archivo no es un libro de Excel válido (su contenido es texto "
                           "o está corrupto).")
    raise ErrorLectura(f"Tipo de archivo no soportado: '{ext or 'sin extensión'}'. "
                       "Use .xlsx, .xls o .csv.")


def _rellenar(filas):
    while filas and all(c is None for c in filas[-1]):
        filas.pop()
    ancho = max((len(f) for f in filas), default=0)
    return [list(f) + [None] * (ancho - len(f)) for f in filas]


def _leer_xlsx(ruta):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            libro = openpyxl.load_workbook(io.BytesIO(ruta.read_bytes()), data_only=True)
        try:
            hojas = []
            for ws in libro.worksheets:
                filas = [[None if (isinstance(c, str) and c == "") else c for c in f]
                         for f in ws.iter_rows(min_row=1, values_only=True)]
                hojas.append(Hoja(ws.title, _rellenar(filas)))
            return hojas
        finally:
            libro.close()
    except Exception as e:
        raise ErrorLectura("No se pudo leer el archivo como libro de Excel (.xlsx): "
                           f"{e}") from e


def _valor_xls(celda, datemode):
    t, v = celda.ctype, celda.value
    if t in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
        return None
    if t == xlrd.XL_CELL_TEXT:
        return v if v != "" else None
    if t == xlrd.XL_CELL_NUMBER:
        return int(v) if v == int(v) else v
    if t == xlrd.XL_CELL_BOOLEAN:
        return bool(v)
    if t == xlrd.XL_CELL_ERROR:
        return xlrd.error_text_from_code.get(v, "#ERR")
    if t == xlrd.XL_CELL_DATE:
        dias = int(v)
        seg = round((v - dias) * 86400)
        if seg == 86400:
            dias, seg = dias + 1, 0
        if dias == 0:  # solo hora
            return (xlrd.xldate_as_datetime(0, 0) + timedelta(seconds=seg)).time()
        return xlrd.xldate_as_datetime(dias, datemode) + timedelta(seconds=seg)
    return v


def _leer_xls(ruta):
    try:
        libro = xlrd.open_workbook(file_contents=ruta.read_bytes())
    except Exception as e:
        raise ErrorLectura("No se pudo leer el archivo como libro de Excel (.xls), está "
                           f"corrupto o ilegible: {e}") from e
    try:
        hojas = []
        for sh in libro.sheets():
            filas = [[_valor_xls(c, libro.datemode) for c in sh.row(i)]
                     for i in range(sh.nrows)]
            hojas.append(Hoja(sh.name, _rellenar(filas)))
        return hojas
    except Exception as e:
        raise ErrorLectura(f"No se pudo leer el archivo .xls (ilegible): {e}") from e
    finally:
        libro.release_resources()


def _leer_csv(ruta):
    datos = ruta.read_bytes()
    for codificacion in ("utf-8-sig", "cp1252"):
        try:
            texto = datos.decode(codificacion)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ErrorLectura("No se pudo leer el CSV: la codificación no es UTF-8 ni "
                           "Windows-1252.")
    lineas = [ln for ln in texto.splitlines() if ln.strip()][:20]
    delim = ";" if sum(ln.count(";") for ln in lineas) > sum(ln.count(",") for ln in lineas) \
        else ","
    try:
        filas = [[c if c != "" else None for c in f]
                 for f in csv.reader(io.StringIO(texto, newline=""), delimiter=delim)]
    except csv.Error as e:
        raise ErrorLectura(f"No se pudo leer el CSV: {e}") from e
    return Hoja(ruta.name, _rellenar(filas))
