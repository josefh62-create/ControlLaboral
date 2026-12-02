# -*- coding: utf-8 -*-
"""Lector de celdas: xlsx, xls (xlrd simulado) y csv; firmas de contenido y errores."""
import hashlib
from datetime import datetime, time
from types import SimpleNamespace

import pytest
import xlrd

from _archivos_reloj import escribir_csv, escribir_xlsx
from Servicios.Relojes import lector
from Servicios.Relojes.errores import ErrorLectura


def _bytes(p):
    return p.read_bytes()


def test_xlsx_devuelve_filas_con_valores_y_no_escribe(tmp_path):
    p = tmp_path / "a.xlsx"
    escribir_xlsx(p, {"H1": [["x", 1, datetime(2026, 11, 18, 8, 30, 5)], ["y"]],
                      "H2": [[time(8, 32)]]})
    antes = _bytes(p)
    hojas = lector.leer_hojas(p)
    assert [h.nombre for h in hojas] == ["H1", "H2"]
    assert hojas[0].filas[0] == ["x", 1, datetime(2026, 11, 18, 8, 30, 5)]
    assert hojas[0].filas[1] == ["y", None, None]  # rellena filas irregulares
    assert hojas[1].filas[0][0] == time(8, 32)
    assert _bytes(p) == antes


def test_csv_utf8_con_bom_y_delimitador_coma(tmp_path):
    p = tmp_path / "a.csv"
    escribir_csv(p, [["Nombre", "x"], ["Jose", "1"], ["a"]], encoding="utf-8-sig")
    h = lector.leer_hojas(p)[0]
    assert h.filas == [["Nombre", "x"], ["Jose", "1"], ["a", None]]


def test_csv_cp1252_y_punto_y_coma(tmp_path):
    p = tmp_path / "a.csv"
    escribir_csv(p, [["Periodo", "Peña"], ["1", "2"]], encoding="cp1252", delimitador=";")
    h = lector.leer_hojas(p)[0]
    assert h.filas[0] == ["Periodo", "Peña"]


def test_csv_celdas_vacias_son_none(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("a,,c\n", encoding="utf-8")
    assert lector.leer_hojas(p)[0].filas == [["a", None, "c"]]


def test_archivo_inexistente(tmp_path):
    with pytest.raises(ErrorLectura):
        lector.leer_hojas(tmp_path / "no.xlsx")


def test_xlsx_corrupto(tmp_path):
    p = tmp_path / "a.xlsx"
    p.write_bytes(b"PK\x03\x04basura")
    with pytest.raises(ErrorLectura, match="Excel"):
        lector.leer_hojas(p)


def test_texto_con_extension_xlsx_es_ilegible(tmp_path):
    p = tmp_path / "a.xlsx"
    p.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ErrorLectura):
        lector.leer_hojas(p)


def test_xls_que_es_html_da_mensaje_claro(tmp_path):
    p = tmp_path / "a.xls"
    p.write_text("<html><table><tr><td>1</td></tr></table></html>", encoding="utf-8")
    with pytest.raises(ErrorLectura, match="HTML"):
        lector.leer_hojas(p)


def test_xls_que_en_realidad_es_xlsx_se_lee_por_firma(tmp_path):
    real = tmp_path / "real.xlsx"
    escribir_xlsx(real, {"H": [["ok"]]})
    p = tmp_path / "a.xls"
    p.write_bytes(real.read_bytes())
    assert lector.leer_hojas(p)[0].filas == [["ok"]]


def test_extension_no_soportada(tmp_path):
    p = tmp_path / "a.pdf"
    p.write_bytes(b"%PDF-1.4")
    with pytest.raises(ErrorLectura, match="soportad"):
        lector.leer_hojas(p)


def test_csv_con_bytes_invalidos_en_ambas_codificaciones(tmp_path):
    p = tmp_path / "a.csv"
    p.write_bytes(b"a,\x81\x8d\x8f\n\xff\xfe\x00")
    with pytest.raises(ErrorLectura):
        lector.leer_hojas(p)


class _LibroFalso:
    datemode = 0

    def __init__(self, hojas):
        self._hojas = hojas
        self.liberado = False

    def sheets(self):
        return self._hojas

    def release_resources(self):
        self.liberado = True


def _hoja_falsa(nombre, filas):
    return SimpleNamespace(
        name=nombre, nrows=len(filas),
        row=lambda i, _f=filas: [xlrd.sheet.Cell(t, v) for t, v in _f[i]])


def test_xls_via_xlrd_convierte_fechas_horas_y_numeros(tmp_path, monkeypatch):
    p = tmp_path / "a.xls"
    p.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"x" * 20)
    fecha = xlrd.xldate.xldate_from_datetime_tuple((2026, 11, 18, 0, 0, 0), 0)
    hora = xlrd.xldate.xldate_from_time_tuple((8, 32, 15))
    ambos = fecha + hora
    filas = [[(xlrd.XL_CELL_TEXT, "t"), (xlrd.XL_CELL_NUMBER, 16.0),
              (xlrd.XL_CELL_NUMBER, 2.5), (xlrd.XL_CELL_EMPTY, ""),
              (xlrd.XL_CELL_DATE, fecha), (xlrd.XL_CELL_DATE, hora),
              (xlrd.XL_CELL_DATE, ambos), (xlrd.XL_CELL_ERROR, 7),
              (xlrd.XL_CELL_BOOLEAN, 1)]]
    libro = _LibroFalso([_hoja_falsa("Employee Timecard", filas)])
    monkeypatch.setattr(lector.xlrd, "open_workbook", lambda **kw: libro)
    h = lector.leer_hojas(p)[0]
    assert h.nombre == "Employee Timecard"
    f = h.filas[0]
    assert f[0] == "t" and f[1] == 16 and isinstance(f[1], int)
    assert f[2] == 2.5 and f[3] is None
    assert f[4] == datetime(2026, 11, 18)
    assert f[5] == time(8, 32, 15)
    assert f[6] == datetime(2026, 11, 18, 8, 32, 15)
    assert isinstance(f[7], str) and f[7].startswith("#")
    assert f[8] is True
    assert libro.liberado


def test_xls_corrupto_por_xlrd(tmp_path, monkeypatch):
    p = tmp_path / "a.xls"
    p.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")

    def falla(**kw):
        raise xlrd.XLRDError("roto")
    monkeypatch.setattr(lector.xlrd, "open_workbook", falla)
    with pytest.raises(ErrorLectura, match="roto|ilegible|corrupto"):
        lector.leer_hojas(p)


def test_hash_de_contenido(tmp_path):
    p = tmp_path / "a.csv"
    p.write_bytes(b"abc")
    assert lector.hash_archivo(p) == hashlib.sha256(b"abc").hexdigest()
