# -*- coding: utf-8 -*-
"""Exportacion del consolidado al Generico (xlsx, hoja unica 'Generico') y sugerencias.

Escritura atomica (temporal en la misma carpeta + os.replace); no sobrescribe sin bandera y
NUNCA sobrescribe un archivo de entrada. No altera el consolidado ni los originales.
"""
import os
import re
import tempfile
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

from Servicios.Relojes.errores import ErrorExportacion

ENCABEZADOS = ("Department", "Name", "No.", "Date/Time", "Location ID", "Reloj",
               "Archivo origen")
FORMATO_FECHA = "dd/mm/yyyy hh:mm:ss"
_PREFIJOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _sin_acentos(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto))
                   if not unicodedata.combining(c))


def sugerir_reloj(nombre_archivo):
    """OFICINA o PATIO si el NOMBRE del archivo lo dice (sin acentos ni mayusculas); si no,
    PLANTA. Solo es una sugerencia: el usuario la confirma."""
    nombre = re.split(r"[\\/]", str(nombre_archivo))[-1]
    palabras = set(re.findall(r"[A-Z]+", _sin_acentos(nombre).upper()))
    if "OFICINA" in palabras:
        return "OFICINA"
    if "PATIO" in palabras:
        return "PATIO"
    return "PLANTA"


def nombre_sugerido(empresa, periodo):
    """RELOJ_<EMPRESA>_CONSOLIDADO_<aaaammdd>_A_<aaaammdd>.xlsx"""
    emp = re.sub(r"[^A-Z0-9]+", "_", _sin_acentos(empresa).upper()).strip("_") or "EMPRESA"
    return f"RELOJ_{emp}_CONSOLIDADO_{periodo[0]:%Y%m%d}_A_{periodo[1]:%Y%m%d}.xlsx"


def _clave(ruta):
    return os.path.normcase(str(Path(ruta).resolve())).casefold()


def _es_original(destino, consolidado):
    for inf in consolidado.informes:
        if _clave(destino) == _clave(inf.ruta):
            return True
        try:
            if os.path.samefile(destino, inf.ruta):
                return True
        except OSError:
            pass
    return False


def _escribir(ws, fila, col, valor):
    celda = ws.cell(fila, col, valor)
    if isinstance(valor, str) and valor.startswith(_PREFIJOS_FORMULA):
        celda.data_type = "s"          # texto, nunca formula
        celda.quotePrefix = True
    return celda


def exportar(consolidado, destino, empresa, location_id="", sobrescribir=False):
    """Escribe el Generico y devuelve la ruta. Lanza ErrorExportacion si no procede."""
    if consolidado.bloqueos:
        raise ErrorExportacion(
            f"No se puede exportar: hay {len(consolidado.bloqueos)} problema(s) que "
            "bloquean la generación.")
    destino = Path(destino)
    if _es_original(destino, consolidado):
        raise ErrorExportacion("El destino es uno de los archivos originales; nunca se "
                               "sobrescriben.")
    if not destino.parent.is_dir():
        raise ErrorExportacion(f"La carpeta de destino no existe: {destino.parent}")
    if destino.exists() and not sobrescribir:
        raise ErrorExportacion(f"El archivo ya existe y no se sobrescribe sin confirmación: "
                               f"{destino.name}")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Generico"
    for col, titulo in enumerate(ENCABEZADOS, 1):
        ws.cell(1, col, titulo).font = Font(bold=True)
    for fila, f in enumerate(consolidado.filas, 2):
        _escribir(ws, fila, 1, empresa)
        _escribir(ws, fila, 2, f.nombre)
        ws.cell(fila, 3, int(f.numero))
        ws.cell(fila, 4, f.fecha_hora).number_format = FORMATO_FECHA
        _escribir(ws, fila, 5, location_id)
        _escribir(ws, fila, 6, f.reloj)
        _escribir(ws, fila, 7, f.archivo)
    for col, ancho in zip("ABCDEFG", (14, 34, 8, 20, 12, 12, 40)):
        ws.column_dimensions[col].width = ancho
    fd, temporal = tempfile.mkstemp(dir=destino.parent, suffix=".tmp")
    os.close(fd)
    try:
        wb.save(temporal)
        os.replace(temporal, destino)
    except Exception as e:
        try:
            os.remove(temporal)
        except OSError:
            pass
        raise ErrorExportacion(f"No se pudo escribir el archivo: {e}") from e
    finally:
        wb.close()
    return destino
