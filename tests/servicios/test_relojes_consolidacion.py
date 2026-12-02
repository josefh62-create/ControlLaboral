# -*- coding: utf-8 -*-
"""Consolidacion de varios archivos, bloqueos y exportacion al Generico."""
import os
from datetime import date, datetime

import openpyxl
import pytest

from _archivos_reloj import (bloque_tarjeta, escribir_csv, escribir_xlsx, filas_canonico,
                             filas_fichaje, tarjeta)
from Servicios.Relojes import consolidacion, exportador
from Servicios.Relojes.consolidacion import EntradaArchivo, consolidar
from Servicios.Relojes.errores import ErrorExportacion

PER = "2026-11-18-2026-11-24"


def _planta(tmp_path, nombre="planta.xlsx", registros=None):
    p = tmp_path / nombre
    registros = registros or [("016", "ANA PEREZ", "11/24/2026", "22:06:33"),
                              ("016", "ANA PEREZ", "11/18/2026", "05:00:00"),
                              ("2", "LUIS", "11/19/2026", "08:00:00")]
    escribir_xlsx(p, {"Ver Fichaje": filas_fichaje(registros)})
    return p


def _patio(tmp_path, nombre="patio.xlsx", periodo=PER, nombre_emp="NICO RUIZ\n(10)"):
    p = tmp_path / nombre
    b = bloque_tarjeta(periodo, nombre_emp, [["X", "2026-11-18", "05:55:26", "15:00:43"],
                                             ["J", "2026-11-19", "06:08", None]])
    escribir_xlsx(p, {"Employee Timecard": tarjeta([b])})
    return p


def _oficina(tmp_path, nombre="oficina.csv", periodo="20261118-20261124"):
    p = tmp_path / nombre
    b = bloque_tarjeta(periodo, "OLGA (1)", [["X", "20261118", "08:32", "16:45"]], ancho=7)
    escribir_csv(p, tarjeta([b]), encoding="utf-8-sig")
    return p


def _tres(tmp_path):
    return [EntradaArchivo(_planta(tmp_path), "PLANTA"),
            EntradaArchivo(_patio(tmp_path), "PATIO"),
            EntradaArchivo(_oficina(tmp_path), "OFICINA")]


def _codigos(c):
    return [b.codigo for b in c.bloqueos]


# ---------- caso feliz ----------
def test_tres_archivos_informe_orden_y_sin_bloqueos(tmp_path):
    c = consolidar(_tres(tmp_path))
    assert c.bloqueos == [] and c.puede_exportar
    assert [i.reloj for i in c.informes] == ["PLANTA", "PATIO", "OFICINA"]
    plan = c.informes[0]
    assert (plan.filas_leidas, plan.checadas, plan.rechazadas, plan.sin_checadas) == (3, 3, [], 0)
    assert plan.formato == "Ver Fichaje de Asistencia" and plan.empleados == 2
    assert plan.periodo_declarado is None
    assert c.informes[1].periodo_declarado == (date(2026, 11, 18), date(2026, 11, 24))
    assert len(c.filas) == 3 + 3 + 2 and c.empleados == 4
    assert c.periodo == (date(2026, 11, 18), date(2026, 11, 24))
    claves = [(f.numero, f.fecha_hora, f.reloj, f.fila) for f in c.filas]
    assert claves == sorted(claves)
    assert [f.numero for f in c.filas] == [1, 1, 2, 10, 10, 10, 16, 16]
    assert c.filas[0].archivo == "oficina.csv"


def test_no_deduplica_checadas_identicas_de_relojes_distintos(tmp_path):
    a = _planta(tmp_path, "a.xlsx", [("5", "ANA", "11/18/2026", "08:00:00")])
    b = _planta(tmp_path, "b.xlsx", [("5", "ANA", "11/18/2026", "08:00:00"),
                                     ("5", "ANA", "11/18/2026", "08:00:00")])
    c = consolidar([EntradaArchivo(a, "R1"), EntradaArchivo(b, "R2")])
    assert len(c.filas) == 3


def test_originales_quedan_byte_identicos(tmp_path):
    entradas = _tres(tmp_path)
    antes = [e.ruta.read_bytes() for e in entradas]
    consolidar(entradas)
    assert [e.ruta.read_bytes() for e in entradas] == antes


# ---------- bloqueos ----------
def test_archivo_ilegible_no_reconocido_y_ambiguo(tmp_path):
    malo = tmp_path / "malo.xlsx"
    malo.write_bytes(b"PK\x03\x04roto")
    raro = tmp_path / "raro.xlsx"
    escribir_xlsx(raro, {"H": [["algo"]]})
    amb = tmp_path / "amb.xlsx"
    escribir_xlsx(amb, {"U": filas_fichaje([("1", "A", "11/18/2026", "08:00")]),
                        "D": filas_canonico([("A", 1, datetime(2026, 11, 19, 8))])})
    c = consolidar([EntradaArchivo(malo, "A"), EntradaArchivo(raro, "B"),
                    EntradaArchivo(amb, "C")])
    assert _codigos(c) == ["ILEGIBLE", "NO_RECONOCIDO", "AMBIGUO"]
    assert not c.puede_exportar
    assert "Fichaje" in c.bloqueos[2].mensaje


def test_formato_explicito_resuelve_la_ambiguedad(tmp_path):
    amb = tmp_path / "amb.xlsx"
    escribir_xlsx(amb, {"U": filas_fichaje([("1", "A", "11/18/2026", "08:00")]),
                        "D": filas_canonico([("A", 1, datetime(2026, 11, 19, 8))])})
    c = consolidar([EntradaArchivo(amb, "A", "Generico (Name, No., Date/Time)")])
    assert c.bloqueos == [] and c.informes[0].formato.startswith("Generico")


def test_mismo_archivo_repetido_por_contenido(tmp_path):
    p = _planta(tmp_path)
    copia = tmp_path / "copia.xlsx"
    copia.write_bytes(p.read_bytes())
    c = consolidar([EntradaArchivo(p, "PLANTA"), EntradaArchivo(copia, "OTRO")])
    assert "ARCHIVO_REPETIDO" in _codigos(c)


def test_periodos_declarados_distintos_bloquean(tmp_path):
    c = consolidar([EntradaArchivo(_patio(tmp_path, "a.xlsx"), "PATIO"),
                    EntradaArchivo(_patio(tmp_path, "b.xlsx", "2026-11-25-2026-12-01",
                                          "OTRO (3)"), "OFICINA")])
    assert "PERIODOS_DISTINTOS" in _codigos(c)


def test_derivado_dentro_del_declarado_es_compatible(tmp_path):
    # PLANTA sin encabezado (19..19 y 18..24 caben en 18..24) con PATIO declarado
    c = consolidar([EntradaArchivo(_planta(tmp_path), "PLANTA"),
                    EntradaArchivo(_patio(tmp_path), "PATIO")])
    assert "PERIODOS_DISTINTOS" not in _codigos(c)
    assert c.periodo == (date(2026, 11, 18), date(2026, 11, 24))


def test_derivado_fuera_del_declarado_bloquea(tmp_path):
    p = _planta(tmp_path, registros=[("1", "A", "11/17/2026", "08:00:00")])
    c = consolidar([EntradaArchivo(p, "PLANTA"), EntradaArchivo(_patio(tmp_path), "PATIO")])
    assert "PERIODOS_DISTINTOS" in _codigos(c)


def test_salida_del_dia_siguiente_se_conserva_con_advertencia(tmp_path):
    p = _planta(tmp_path, registros=[("1", "A", "11/24/2026", "22:00:00"),
                                     ("1", "A", "11/25/2026", "06:00:00")])
    c = consolidar([EntradaArchivo(p, "PLANTA"), EntradaArchivo(_patio(tmp_path), "PATIO")])
    assert c.bloqueos == [] and c.puede_exportar
    (aviso,) = c.advertencias
    assert aviso.codigo == "DIA_SIGUIENTE" and aviso.archivo == "planta.xlsx"
    assert "1 checada(s) del 25/11/2026" in aviso.mensaje and "No. 1" in aviso.mensaje
    assert datetime(2026, 11, 25, 6) in [f.fecha_hora for f in c.filas]
    assert c.periodo == (date(2026, 11, 18), date(2026, 11, 24))


@pytest.mark.parametrize("fechas", [
    ("11/24/2026", "11/26/2026"),   # mas alla del dia siguiente
    ("11/17/2026", "11/24/2026"),   # antes del inicio
    ("11/17/2026", "11/25/2026"),   # antes del inicio y dia siguiente
    ("11/25/2026", "11/25/2026"),   # archivo completo de otra semana
])
def test_fuera_del_dia_siguiente_sigue_bloqueando(tmp_path, fechas):
    p = _planta(tmp_path, registros=[("1", "A", f, "06:00:00") for f in fechas])
    c = consolidar([EntradaArchivo(p, "PLANTA"), EntradaArchivo(_patio(tmp_path), "PATIO")])
    assert "PERIODOS_DISTINTOS" in _codigos(c)


def test_todos_derivados_deben_caber_en_el_mas_amplio(tmp_path):
    a = _planta(tmp_path, "a.xlsx", [("1", "A", "11/18/2026", "08:00:00"),
                                     ("1", "A", "11/24/2026", "08:00:00")])
    b = _planta(tmp_path, "b.xlsx", [("2", "B", "11/20/2026", "08:00:00")])
    c = consolidar([EntradaArchivo(a, "R1"), EntradaArchivo(b, "R2")])
    assert "PERIODOS_DISTINTOS" not in _codigos(c)
    d = _planta(tmp_path, "d.xlsx", [("2", "B", "11/25/2026", "08:00:00")])
    c = consolidar([EntradaArchivo(a, "R1"), EntradaArchivo(d, "R2")])
    assert "PERIODOS_DISTINTOS" in _codigos(c)


def test_mismo_numero_con_dos_nombres_distintos_bloquea(tmp_path):
    a = _planta(tmp_path, "a.xlsx", [("7", "Jose Perez", "11/18/2026", "08:00:00")])
    b = _planta(tmp_path, "b.xlsx", [("7", "MARIA LOPEZ", "11/18/2026", "09:00:00")])
    c = consolidar([EntradaArchivo(a, "R1"), EntradaArchivo(b, "R2")])
    assert _codigos(c) == ["NUMERO_NOMBRES"]
    assert "7" in c.bloqueos[0].mensaje


def test_mismo_numero_con_nombre_equivalente_no_bloquea(tmp_path):
    a = _planta(tmp_path, "a.xlsx", [("7", "Jos\u00e9  P\u00e9rez", "11/18/2026", "08:00:00")])
    b = _planta(tmp_path, "b.xlsx", [("7", "JOSE PEREZ", "11/18/2026", "09:00:00")])
    c = consolidar([EntradaArchivo(a, "R1"), EntradaArchivo(b, "R2")])
    assert "NUMERO_NOMBRES" not in _codigos(c)


def test_reloj_duplicado_y_vacio_bloquean(tmp_path):
    c = consolidar([EntradaArchivo(_planta(tmp_path), "Planta"),
                    EntradaArchivo(_patio(tmp_path), " PLANTA "),
                    EntradaArchivo(_oficina(tmp_path), "  ")])
    assert sorted(_codigos(c)) == ["RELOJ_DUPLICADO", "RELOJ_VACIO"]


def test_filas_rechazadas_bloquean_salvo_aceptacion_explicita(tmp_path):
    p = _planta(tmp_path, registros=[("1", "A", "13/05/2026", "08:00:00"),
                                     ("1", "A", "11/18/2026", "08:00:00")])
    c = consolidar([EntradaArchivo(p, "PLANTA")])
    assert _codigos(c) == ["RECHAZADAS"] and c.informes[0].rechazadas[0].fila == 3
    c = consolidar([EntradaArchivo(p, "PLANTA")], aceptar_rechazos=True)
    assert c.bloqueos == [] and c.puede_exportar
    assert any(a.codigo == "RECHAZADAS" for a in c.advertencias)
    assert len(c.filas) == 1


def test_fuera_de_periodo_es_advertencia_no_bloqueo(tmp_path):
    p = tmp_path / "patio.xlsx"
    b = bloque_tarjeta(PER, "NICO (10)", [["X", "2026-11-25", "05:55", "15:00"]])
    escribir_xlsx(p, {"Employee Timecard": tarjeta([b])})
    c = consolidar([EntradaArchivo(p, "PATIO")])
    assert c.bloqueos == [] and c.informes[0].fuera_periodo == 2
    assert any(a.codigo == "FUERA_PERIODO" for a in c.advertencias)


def test_sin_checadas_en_total_bloquea(tmp_path):
    p = _planta(tmp_path, registros=[("1", "A", "11/18/2026", None)])
    c = consolidar([EntradaArchivo(p, "PLANTA")])
    assert "SIN_CHECADAS" in _codigos(c)


def test_lista_vacia_bloquea():
    assert "SIN_ARCHIVOS" in _codigos(consolidar([]))


# ---------- reloj sugerido ----------
@pytest.mark.parametrize("nombre,esperado", [
    ("RELOJ_BATAB_CEDIS_OFICINA_SEM-47.csv", "OFICINA"),
    ("reloj batab cedis patio sem-47.xls", "PATIO"),
    ("RELOJ_BATAB_SEM-48.xlsx", "PLANTA"),
    ("Oficina.xlsx", "OFICINA"),
    ("D:/x/Pat\u00edo.xlsx", "PATIO"),
])
def test_sugerir_reloj(nombre, esperado):
    assert exportador.sugerir_reloj(nombre) == esperado


def test_sugerir_reloj_ignora_la_carpeta():
    assert exportador.sugerir_reloj("D:/OFICINA/reloj.xlsx") == "PLANTA"


def test_nombre_sugerido():
    assert exportador.nombre_sugerido("Bat ab", (date(2026, 11, 18), date(2026, 11, 24))) == \
        "RELOJ_BAT_AB_CONSOLIDADO_20261118_A_20261124.xlsx"


# ---------- exportacion ----------
def test_exporta_hoja_generico_legible_con_tipos_reales(tmp_path):
    c = consolidar(_tres(tmp_path))
    destino = tmp_path / "salida" / "g.xlsx"
    destino.parent.mkdir()
    exportador.exportar(c, destino, "BATAB", location_id="L1")
    wb = openpyxl.load_workbook(destino)
    assert wb.sheetnames == ["Generico"]
    ws = wb["Generico"]
    filas = list(ws.iter_rows(values_only=True))
    assert list(filas[0]) == ["Department", "Name", "No.", "Date/Time", "Location ID",
                              "Reloj", "Archivo origen"]
    assert len(filas) == 1 + len(c.filas)
    primera = filas[1]
    assert primera[0] == "BATAB" and primera[4] == "L1"
    assert isinstance(primera[2], int) and isinstance(primera[3], datetime)
    assert ws["D2"].number_format == "dd/mm/yyyy hh:mm:ss"
    assert primera[5] == "OFICINA" and primera[6] == "oficina.csv"
    # el Generico exportado lo reconoce el propio formato canonico (regla V1: B1/C1/D1)
    assert (ws["B1"].value, ws["C1"].value, ws["D1"].value) == ("Name", "No.", "Date/Time")
    wb.close()
    assert list(destino.parent.iterdir()) == [destino]  # sin temporales


def test_exportado_se_reconvierte_con_el_formato_canonico(tmp_path):
    from Servicios.Relojes import conversion
    c = consolidar(_tres(tmp_path))
    destino = tmp_path / "g.xlsx"
    exportador.exportar(c, destino, "BATAB")
    r = conversion.convertir_archivo(destino)
    assert r.formato.startswith("Generico") and len(r.checadas) == len(c.filas)


def test_texto_con_prefijo_de_formula_no_se_vuelve_formula(tmp_path):
    p = tmp_path / "formulas.csv"  # en csv el texto con '=' llega como texto
    escribir_csv(p, filas_canonico([(n, i, "2026-11-18 08:00:00")
                                    for i, n in enumerate(("=CMD()", "+A", "-A", "@A"), 1)]))
    c = consolidar([EntradaArchivo(p, "=R")])
    destino = tmp_path / "g.xlsx"
    exportador.exportar(c, destino, "=BATAB", location_id="@x")
    ws = openpyxl.load_workbook(destino)["Generico"]
    for fila in range(2, 6):
        for col in (1, 2, 5, 6):
            celda = ws.cell(fila, col)
            if isinstance(celda.value, str) and celda.value[:1] in "=+-@":
                assert celda.data_type == "s"
    assert ws["B2"].value == "=CMD()" and ws["B2"].data_type == "s"


def test_rechaza_exportar_con_bloqueos(tmp_path):
    c = consolidar([EntradaArchivo(tmp_path / "no.xlsx", "X")])
    with pytest.raises(ErrorExportacion, match="bloque"):
        exportador.exportar(c, tmp_path / "g.xlsx", "B")
    assert not (tmp_path / "g.xlsx").exists()


def test_no_sobrescribe_existente_salvo_bandera(tmp_path):
    c = consolidar(_tres(tmp_path))
    destino = tmp_path / "g.xlsx"
    destino.write_bytes(b"previo")
    with pytest.raises(ErrorExportacion, match="existe"):
        exportador.exportar(c, destino, "B")
    assert destino.read_bytes() == b"previo"
    exportador.exportar(c, destino, "B", sobrescribir=True)
    assert destino.read_bytes() != b"previo"


def test_nunca_sobrescribe_un_original_ni_con_bandera_ni_con_otra_caja(tmp_path):
    entradas = _tres(tmp_path)
    c = consolidar(entradas)
    original = entradas[0].ruta
    antes = original.read_bytes()
    with pytest.raises(ErrorExportacion, match="original"):
        exportador.exportar(c, original, "B", sobrescribir=True)
    otra_caja = original.with_name(original.name.upper())
    with pytest.raises(ErrorExportacion, match="original"):
        exportador.exportar(c, otra_caja, "B", sobrescribir=True)
    rel = os.path.relpath(original, os.getcwd()) if os.name != "nt" else str(original)
    with pytest.raises(ErrorExportacion, match="original"):
        exportador.exportar(c, os.path.join(os.path.dirname(rel), ".", original.name), "B",
                            sobrescribir=True)
    assert original.read_bytes() == antes


def test_destino_en_carpeta_inexistente(tmp_path):
    c = consolidar(_tres(tmp_path))
    with pytest.raises(ErrorExportacion, match="carpeta"):
        exportador.exportar(c, tmp_path / "no" / "g.xlsx", "B")


def test_falla_al_guardar_no_deja_temporales_ni_toca_destino(tmp_path, monkeypatch):
    c = consolidar(_tres(tmp_path))
    destino = tmp_path / "g.xlsx"
    destino.write_bytes(b"previo")

    def falla(self, *a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(openpyxl.Workbook, "save", falla)
    with pytest.raises(ErrorExportacion, match="disco lleno"):
        exportador.exportar(c, destino, "B", sobrescribir=True)
    assert destino.read_bytes() == b"previo"
    assert sorted(p.name for p in tmp_path.glob("*.tmp")) == []


def test_modulo_expone_dataclasses_publicas():
    assert hasattr(consolidacion, "Consolidado") and hasattr(consolidacion, "Problema")


def test_entrada_con_hoja_explicita_resuelve_mismo_formato_en_dos_hojas(tmp_path):
    p = tmp_path / "dos.xlsx"
    f = filas_fichaje([("1", "A", "11/18/2026", "08:00:00")])
    escribir_xlsx(p, {"Uno": f, "Dos": f})
    sin_hoja = consolidar([EntradaArchivo(p, "X")])
    assert [b.codigo for b in sin_hoja.bloqueos] == ["AMBIGUO"]
    con_hoja = consolidar([EntradaArchivo(p, "X", hoja="Dos")])
    assert con_hoja.bloqueos == [] and con_hoja.informes[0].hoja == "Dos"
