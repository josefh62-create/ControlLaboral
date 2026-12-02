# -*- coding: utf-8 -*-
"""Formatos de reloj: reconocimiento, conversion, rechazos y deteccion por hoja."""
from datetime import date, datetime, time

import pytest

from _archivos_reloj import (bloque_tarjeta, escribir_csv, escribir_xlsx, filas_canonico,
                             filas_fichaje, tarjeta)
from Servicios.Relojes import conversion, formatos
from Servicios.Relojes.errores import FormatoAmbiguo, FormatoNoReconocido
from Servicios.Relojes.modelos import Hoja

FICHAJE = "Ver Fichaje de Asistencia"
TARJETAS = "Informe de tarjetas horarias"
CANONICO = "Generico (Name, No., Date/Time)"


def _convertir(filas, nombre_formato):
    f = formatos.por_nombre(nombre_formato)
    ancho = max(len(r) for r in filas)
    h = Hoja("H", [list(r) + [None] * (ancho - len(r)) for r in filas])
    assert f.reconoce(h)
    return f.convertir(h)


# ---------- registro ----------
def test_registro_expone_los_tres_formatos_con_contrato():
    nombres = {f.NOMBRE for f in formatos.todos()}
    assert nombres == {FICHAJE, TARJETAS, CANONICO}
    for f in formatos.todos():
        assert callable(f.reconoce) and callable(f.convertir)


def test_registro_por_nombre_desconocido():
    with pytest.raises(KeyError):
        formatos.por_nombre("inexistente")


# ---------- ficha de asistencia ----------
def test_fichaje_convierte_mm_dd_aaaa_con_segundos_y_ceros():
    r = _convertir(filas_fichaje([
        ("016", "  ANA   PEREZ ", "11/24/2026", "22:06:33"),
        ("121", "LUIS", "11/18/2026", "05:00:00")]), FICHAJE)
    assert [(c.numero, c.nombre, c.fecha_hora, c.fila) for c in r.checadas] == [
        (16, "ANA PEREZ", datetime(2026, 11, 24, 22, 6, 33), 3),
        (121, "LUIS", datetime(2026, 11, 18, 5, 0, 0), 4)]
    assert r.periodo_declarado is None
    assert r.periodo_derivado == (date(2026, 11, 18), date(2026, 11, 24))
    assert r.rechazadas == []


def test_fichaje_no_cae_a_dd_mm_y_rechaza_con_motivo():
    r = _convertir(filas_fichaje([("1", "A", "13/05/2026", "08:00:00"),
                                  ("1", "A", "05/13/2026", "08:00:00")]), FICHAJE)
    assert len(r.checadas) == 1 and r.checadas[0].fecha_hora.month == 5
    assert len(r.rechazadas) == 1
    assert r.rechazadas[0].fila == 3 and "MM/DD/AAAA" in r.rechazadas[0].motivo


def test_fichaje_hora_invalida_se_rechaza_nunca_se_descarta():
    r = _convertir(filas_fichaje([("1", "A", "11/18/2026", "25:00:00"),
                                  ("1", "A", "11/18/2026", "abc"),
                                  ("x", "A", "11/18/2026", "08:00:00"),
                                  ("1", "", "11/18/2026", "08:00:00")]), FICHAJE)
    assert r.checadas == []
    assert [x.fila for x in r.rechazadas] == [3, 4, 5, 6]


def test_fichaje_fila_sin_hora_cuenta_sin_checadas_y_vacias_se_ignoran():
    r = _convertir(filas_fichaje([("1", "A", "11/18/2026", None),
                                  (None, None, None, None),
                                  ("1", "A", "11/19/2026", "08:00")]), FICHAJE)
    assert len(r.checadas) == 1 and r.sin_checadas == 1 and r.rechazadas == []


def test_fichaje_trunca_fracciones_y_acepta_fecha_real():
    r = _convertir(filas_fichaje([("1", "A", datetime(2026, 11, 18), "08:00:07.9")]), FICHAJE)
    assert r.checadas[0].fecha_hora == datetime(2026, 11, 18, 8, 0, 7)


def test_fichaje_requiere_encabezado_en_fila_2():
    f = formatos.por_nombre(FICHAJE)
    assert not f.reconoce(Hoja("H", [["a", "b"], ["x", "y"]]))


# ---------- tarjetas horarias ----------
def test_tarjetas_patio_xlsx_bloques_y_continuacion():
    b1 = bloque_tarjeta("2026-11-18-2026-11-24", "ANA PEREZ\n(10)", [
        ["X", "2026-11-18", "05:55:26", "15:00:43"],
        ["J", "2026-11-19", "06:08:06", None],
        [None, None, "18:53:40", None, None, None, "Falta ENTRADA"],
        ["D", "2026-11-22", None, None],
        ["LU", "2026-11-23", "05:54", "14:54:35"]])
    b2 = bloque_tarjeta("2026-11-18-2026-11-24", "LUIS  RUIZ\n(11)", [
        [None, None, "07:00:00", None],   # continuacion SIN fecha previa en este bloque
        ["M", "2026-11-24", "05:54:28", "14:57:49"]])
    r = _convertir(tarjeta([b1, b2]), TARJETAS)
    por_emp = {}
    for c in r.checadas:
        por_emp.setdefault(c.numero, []).append(c.fecha_hora)
    assert por_emp[10] == [datetime(2026, 11, 18, 5, 55, 26), datetime(2026, 11, 18, 15, 0, 43),
                           datetime(2026, 11, 19, 6, 8, 6), datetime(2026, 11, 19, 18, 53, 40),
                           datetime(2026, 11, 23, 5, 54), datetime(2026, 11, 23, 14, 54, 35)]
    assert por_emp[11] == [datetime(2026, 11, 24, 5, 54, 28), datetime(2026, 11, 24, 14, 57, 49)]
    assert len(r.rechazadas) == 1 and "fecha" in r.rechazadas[0].motivo
    assert r.sin_checadas == 1  # la fila D vacia
    assert r.periodo_declarado == (date(2026, 11, 18), date(2026, 11, 24))
    assert {c.nombre for c in r.checadas} == {"ANA PEREZ", "LUIS RUIZ"}


def test_tarjetas_oficina_csv_ocho_digitos_y_nombre_con_numero():
    b = bloque_tarjeta("20261118-20261124", "ANA PEREZ (1)", [
        ["X", "20261118", "08:32", "16:45"], ["J", "20261119", "16:52", ""],
        ["D", "20261122", ""]], ancho=7)
    r = _convertir(tarjeta([b]), TARJETAS)
    assert [c.fecha_hora for c in r.checadas] == [
        datetime(2026, 11, 18, 8, 32), datetime(2026, 11, 18, 16, 45),
        datetime(2026, 11, 19, 16, 52)]
    assert r.checadas[0].numero == 1
    assert r.sin_checadas == 1


def test_tarjetas_excel_guardado_fecha_entera_y_time_objects():
    b = bloque_tarjeta("20261118-20261124", "ANA (1)", [
        ["X", 20261118, time(8, 32), time(16, 45, 9)],
        ["J", 20261119, time(16, 52), None]])
    r = _convertir(tarjeta([b]), TARJETAS)
    assert [c.fecha_hora for c in r.checadas] == [
        datetime(2026, 11, 18, 8, 32), datetime(2026, 11, 18, 16, 45, 9),
        datetime(2026, 11, 19, 16, 52)]


def test_tarjetas_etiquetas_en_ingles():
    filas = [["Timecard Report"] + [None] * 7, [None] * 8,
             ["Pay Period", None, None, "2026-11-18-2026-11-24", None, None, None, None],
             ["Employee", None, None, "ANA (7)", None, None, None, None],
             ["Date", None, "IN", "OUT", None, None, None, None],
             ["W", "2026-11-18", "08:00", "17:00", None, None, None, None],
             ["Total Hours"] + [None] * 7]
    r = _convertir(filas, TARJETAS)
    assert len(r.checadas) == 2 and r.checadas[0].numero == 7


def test_tarjetas_hora_ilegible_o_fecha_mala_se_rechaza():
    b = bloque_tarjeta("20261118-20261124", "ANA (1)", [
        ["X", "20261118", "08:xx", "16:45"], ["J", "mala", "08:00", None],
        ["V", "20261120", "08:00", "Falta"]], ancho=7)
    r = _convertir(tarjeta([b]), TARJETAS)
    assert r.checadas == []
    assert len(r.rechazadas) == 3
    assert all(x.motivo for x in r.rechazadas)


def test_tarjetas_bloque_sin_numero_rechaza_filas_con_checadas():
    b = bloque_tarjeta("20261118-20261124", "SIN NUMERO", [["X", "20261118", "08:00", "17:00"]])
    r = _convertir(tarjeta([b]), TARJETAS)
    assert r.checadas == [] and len(r.rechazadas) == 1


def test_tarjetas_limites_conservados_y_fuera_de_periodo_se_avisa():
    b = bloque_tarjeta("2026-11-18-2026-11-24", "ANA (1)", [
        ["X", "2026-11-18", "00:00:00", "23:59:59"],
        ["M", "2026-11-24", "00:00", "23:59:59"],
        ["J", "2026-11-25", "08:00", None]])
    r = _convertir(tarjeta([b]), TARJETAS)
    assert len(r.checadas) == 5 and r.fuera_periodo == 1


def test_tarjetas_no_reconoce_fichaje():
    f = formatos.por_nombre(TARJETAS)
    assert not f.reconoce(Hoja("H", filas_fichaje([("1", "A", "11/18/2026", "08:00")])))


# ---------- canonico ----------
def test_canonico_regla_v1_b1_name_c1_no_d1_datetime():
    f = formatos.por_nombre(CANONICO)
    assert f.reconoce(Hoja("H", [["x", "Name", "No.", "Date/Time"]]))
    assert f.reconoce(Hoja("H", [["", " name ", "NO", "date/time"]]))
    assert not f.reconoce(Hoja("H", [["Name", "No.", "Date/Time", "x"]]))


def test_canonico_convierte_datetime_y_texto_rechaza_lo_demas():
    r = _convertir(filas_canonico([
        ("ANA", 1, datetime(2026, 11, 18, 8, 0, 5, 700)),
        ("ANA", "02", "2026-11-18 09:00:00"),
        ("ANA", 3, "18/11/2026 10:00"),
        ("ANA", 4, "basura"),
        ("ANA", "x", datetime(2026, 11, 18)),
        ("ANA", 5, None)]), CANONICO)
    assert [c.fecha_hora for c in r.checadas] == [
        datetime(2026, 11, 18, 8, 0, 5), datetime(2026, 11, 18, 9),
        datetime(2026, 11, 18, 10)]
    assert [x.fila for x in r.rechazadas] == [5, 6]
    assert r.sin_checadas == 1
    assert r.periodo_derivado == (date(2026, 11, 18), date(2026, 11, 18))


# ---------- deteccion ----------
def test_deteccion_un_formato_convierte_e_informa_nombre(tmp_path):
    p = tmp_path / "a.xlsx"
    escribir_xlsx(p, {"Hoja": filas_fichaje([("1", "A", "11/18/2026", "08:00:00")])})
    r = conversion.convertir_archivo(p)
    assert r.formato == FICHAJE and r.hoja == "Hoja"
    assert len(r.checadas) == 1


def test_deteccion_ninguno_es_error(tmp_path):
    p = tmp_path / "a.xlsx"
    escribir_xlsx(p, {"Hoja": [["algo", "raro"]]})
    with pytest.raises(FormatoNoReconocido):
        conversion.convertir_archivo(p)


def test_deteccion_ambiguo_lleva_candidatos_y_permite_elegir(tmp_path):
    p = tmp_path / "a.xlsx"
    escribir_xlsx(p, {"Uno": filas_fichaje([("1", "A", "11/18/2026", "08:00:00")]),
                      "Dos": filas_canonico([("A", 1, datetime(2026, 11, 19, 8))])})
    with pytest.raises(FormatoAmbiguo) as e:
        conversion.convertir_archivo(p)
    assert {(c.formato, c.hoja) for c in e.value.candidatos} == {(FICHAJE, "Uno"),
                                                                  (CANONICO, "Dos")}
    r = conversion.convertir_archivo(p, formato=CANONICO)
    assert r.hoja == "Dos" and r.checadas[0].numero == 1


def test_formato_explicito_que_no_coincide_es_error(tmp_path):
    p = tmp_path / "a.xlsx"
    escribir_xlsx(p, {"Hoja": filas_fichaje([("1", "A", "11/18/2026", "08:00:00")])})
    with pytest.raises(FormatoNoReconocido):
        conversion.convertir_archivo(p, formato=CANONICO)


def test_mismo_formato_en_dos_hojas_es_ambiguo_hasta_elegir_hoja(tmp_path):
    p = tmp_path / "a.xlsx"
    f = filas_fichaje([("1", "A", "11/18/2026", "08:00:00")])
    escribir_xlsx(p, {"Uno": f, "Dos": f})
    with pytest.raises(FormatoAmbiguo):
        conversion.convertir_archivo(p)
    assert conversion.convertir_archivo(p, hoja="Dos").hoja == "Dos"


def test_csv_tarjetas_de_punta_a_punta_y_original_intacto(tmp_path):
    p = tmp_path / "a.csv"
    b = bloque_tarjeta("20261118-20261124", "ANA (1)", [["X", "20261118", "08:32", "16:45"]],
                       ancho=7)
    escribir_csv(p, tarjeta([b]), encoding="utf-8-sig")
    antes = p.read_bytes()
    r = conversion.convertir_archivo(p)
    assert r.formato == TARJETAS and len(r.checadas) == 2
    assert p.read_bytes() == antes


# ---------- tarjetas: salida anterior, fechas en celdas, filas tras 'Horas totales' ----------
def test_tarjetas_salida_anterior_a_la_entrada_se_rechaza_sin_adivinar():
    b = bloque_tarjeta("20261118-20261124", "ANA (1)", [
        ["X", "20261118", "22:00", "06:00"],
        ["J", "20261119", "08:00", "08:00"]])
    r = _convertir(tarjeta([b]), TARJETAS)
    assert len(r.rechazadas) == 1 and "salida anterior a la entrada" in r.rechazadas[0].motivo
    assert "medianoche" in r.rechazadas[0].motivo
    assert [c.fecha_hora for c in r.checadas] == [datetime(2026, 11, 19, 8), datetime(2026, 11, 19, 8)]


def test_tarjetas_datetime_con_otra_fecha_se_rechaza_y_hora_pura_se_acepta():
    b = bloque_tarjeta("20261118-20261124", "ANA (1)", [
        ["X", "20261118", datetime(2026, 11, 19, 8, 0), time(16, 0)],
        ["J", "20261119", datetime(1899, 12, 30, 8, 0), datetime(1899, 12, 31, 16, 0)],
        ["V", "20261120", datetime(2026, 11, 20, 8, 0), None]])
    r = _convertir(tarjeta([b]), TARJETAS)
    assert [x.fila for x in r.rechazadas] == [6]
    assert "fecha" in r.rechazadas[0].motivo
    assert [c.fecha_hora for c in r.checadas] == [
        datetime(2026, 11, 19, 8), datetime(2026, 11, 19, 16), datetime(2026, 11, 20, 8)]


def test_tarjetas_filas_con_checadas_tras_horas_totales_se_rechazan():
    b1 = bloque_tarjeta("20261118-20261124", "ANA (1)", [["X", "20261118", "08:00", "16:00"]])
    huerfana = ["X", "20261119", "09:00", "17:00", None, None, None, None]
    b2 = bloque_tarjeta("20261118-20261124", "LUIS (2)", [["X", "20261118", "08:00", "16:00"]])
    r = _convertir(tarjeta([b1, [huerfana], b2]), TARJETAS)
    assert len(r.rechazadas) == 1 and "Horas totales" in r.rechazadas[0].motivo
    assert len(r.checadas) == 4
    assert r.filas_leidas == 3
