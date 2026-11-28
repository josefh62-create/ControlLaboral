"""Matriz minima de aceptacion del plan (cap. 9, P-01 a P-50) en su parte PURA, ejecutada de punta a punta con
`calcular_semana`. Datos sinteticos; sin reloj ni fecha del equipo.

Cada caso lleva su identificador `P-xx` en el nombre de la prueba. Los casos que ya cubren con mas detalle los
modulos de T1-T6 se citan en `COBERTURA_EN_OTROS_MODULOS`; los de nivel servicio (importacion, permisos, versiones
de resultado, respaldo, exportacion y persistencia de alertas) quedan diferidos a E3/E4 con su razon en
`DIFERIDOS_A_SERVICIOS`. La prueba final verifica que los 50 identificadores estan acotados en alguno de los tres grupos."""
import re
from datetime import date, timedelta
from pathlib import Path

from Dominio import normatividad as n
from Dominio.alertas import consolidar
from Dominio.calendario import CalendarioAnual
from Dominio.horarios import Confirmacion, DescansoHorario, DiaHorario, Horario
from Dominio.modelos import ORIGEN_PATRONAL, VersionParametro, Vigencia
from Dominio.motor_jornada import ESTADO_CALCULADO, ESTADO_PROVISIONAL, calcular_semana
from Dominio.tiempo import Intervalo
from Dominio.tolerancias import CLAVES_TOLERANCIA, version_de_tolerancia
from Dominio.tramos_extra import (
    AUT_NO_AUTORIZADA,
    AVISO_INFO_TOPE_ART61_COMPENSADO,
    CAT_DOBLE,
    CAT_PENDIENTE,
    CAT_TRIPLE,
    Autorizacion,
)
from _entradas_motor import BASE, H, M, PROGRAMA_46, con_extras, entrada, horario, t
from _semanas_extra import (
    LUN_2026,
    LUN_2027,
    LUN_2028,
    LUN_2029,
    LUN_2030,
    PROGRAMA_40,
    PROGRAMA_42,
    PROGRAMA_44,
    PROGRAMA_48,
)


def exacto(programa):
    return {d: list(p) for d, p in programa.items()}


def calcular(lunes, trabajado, programa=PROGRAMA_46, **kw):
    return calcular_semana(entrada(lunes, trabajado, programa, **kw))


def horas(r):
    """(ordinario, doble, triple, extra pendiente de clasificacion art. 66) en horas."""
    x = r.extra
    return (x.total_s("ordinario") / H, x.total_s(CAT_DOBLE) / H, x.total_s(CAT_TRIPLE) / H, x.total_s(CAT_PENDIENTE) / H)


def avisos(r):
    return {a.sujeto for a in r.alertas if a.codigo in ("AL03", "AL04", "AL05", "AL06", "AL07")}


# --- P-01 a P-17: 2026-2030, topes, tramos doble/triple y limites -----------------------------------------------------

def test_p01_2026_48_h_ordinarias_acordadas_no_generan_extra():
    r = calcular(LUN_2026, exacto(PROGRAMA_48), PROGRAMA_48)
    assert horas(r) == (48, 0, 0, 0) and r.estado == ESTADO_CALCULADO


def test_p02_2027_horario_46_trabajo_48_con_2_h_fuera_de_horario():
    assert horas(calcular(LUN_2027, con_extras(PROGRAMA_46, lun=2))) == (46, 2, 0, 0)


def test_p03_2028_horario_44_trabajo_48_con_4_extras_en_distribucion_valida():
    assert horas(calcular(LUN_2028, con_extras(PROGRAMA_44, lun=2, mar=2), PROGRAMA_44)) == (44, 4, 0, 0)


def test_p04_2029_horario_42_con_6_extras_en_distribucion_valida():
    assert horas(calcular(LUN_2029, con_extras(PROGRAMA_42, lun=2, mar=2, mie=2), PROGRAMA_42)) == (42, 6, 0, 0)


def test_p05_2030_horario_40_con_8_extras_en_distribucion_valida():
    assert horas(calcular(LUN_2030, con_extras(PROGRAMA_40, lun=2, mar=2, mie=2, jue=2), PROGRAMA_40)) == (40, 8, 0, 0)


def test_p06_contrato_de_40_h_en_2027_con_42_h_trabajadas_no_genera_extra():
    r = calcular(LUN_2027, con_extras(PROGRAMA_40, lun=2), PROGRAMA_40)
    assert horas(r) == (42, 0, 0, 0)  # la extra empieza despues del tope legal de 46 h (criterio temporal, Q-D)


def test_p07_lunes_de_10_h_y_martes_de_6_h_dentro_de_46_h_no_generan_extra():
    trabajado = {**exacto(PROGRAMA_46), 0: [(8, 18)], 1: [(8, 14)]}
    r = calcular(LUN_2027, trabajado)
    assert horas(r) == (46, 0, 0, 0)
    assert AVISO_INFO_TOPE_ART61_COMPENSADO in r.extra.avisos_informativos  # el lunes de 10 h es ordinario y se avisa


def test_p08_9_h_extra_distribuidas_validamente_son_9_dobles_con_aviso_de_tope_alcanzado():
    r = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=3, mar=3, mie=3))
    assert horas(r) == (46, 9, 0, 0) and "art66_alcanzado" in avisos(r)


def test_p09_9_h_1_min_extra_son_9_dobles_y_1_min_triple_con_aviso_de_excedente():
    r = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=3, mar=3, mie=(3, 1)))
    assert r.extra.total_s(CAT_DOBLE) == 9 * H and r.extra.total_s(CAT_TRIPLE) == M and "art66_superado" in avisos(r)


def test_p10_13_h_extra_alcanzan_el_limite_agregado_del_art_68():
    r = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=4, mie=4, jue=1))
    assert horas(r) == (46, 9, 4, 0) and "art68_alcanzado" in avisos(r)


def test_p11_13_h_1_min_extra_es_alerta_critica_y_el_minuto_excedente_se_conserva():
    r = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=4, mie=4, jue=(1, 1)))
    assert r.extra_s == 13 * H + M and "art68_superado" in avisos(r)
    (critica,) = [a for a in r.alertas if a.codigo == "AL06" and a.severidad == "critico"]
    assert critica.sujeto == "art68_superado"
    assert sum(c.segmento.intervalo.duracion for c in r.extra.segmentos if "exceso_legal" in c.etiquetas) == M


def test_p12_2028_el_cruce_doble_triple_es_a_las_10_h():
    r = calcular(LUN_2028, con_extras(PROGRAMA_44, lun=4, mar=4, mie=(2, 1)), PROGRAMA_44)
    assert r.extra.total_s(CAT_DOBLE) == 10 * H and r.extra.total_s(CAT_TRIPLE) == M


def test_p13_2029_el_cruce_doble_triple_es_a_las_11_h():
    r = calcular(LUN_2029, con_extras(PROGRAMA_42, lun=4, mar=4, mie=(3, 1)), PROGRAMA_42)
    assert r.extra.total_s(CAT_DOBLE) == 11 * H and r.extra.total_s(CAT_TRIPLE) == M


def test_p14_2030_el_cruce_doble_triple_es_a_las_12_h():
    r = calcular(LUN_2030, con_extras(PROGRAMA_40, lun=4, mar=4, mie=4, jue=(0, 1)), PROGRAMA_40)
    assert r.extra.total_s(CAT_DOBLE) == 12 * H and r.extra.total_s(CAT_TRIPLE) == M


def test_p15_extras_art_66_mayores_a_4_h_en_un_dia_y_total_diario_mayor_a_12_h_son_alertas_independientes():
    r = calcular(LUN_2027, {**exacto(PROGRAMA_46), 0: [(6, 22)]})  # 16 h el lunes
    assert {"distribucion_art66_diaria", "total_diario_superado"} <= avisos(r)
    assert r.confirmado_s == (16 + 8 * 4 + 6) * H  # tiempo integro


def test_p16_extras_art_66_en_cinco_dias_con_5_h_en_total_alertan_la_distribucion_aunque_no_pasen_de_9_h():
    r = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=1, mar=1, mie=1, jue=1, vie=1))
    assert "distribucion_art66_dias" in avisos(r) and r.extra_s == 5 * H and "art66_superado" not in avisos(r)
    assert r.extra.total_s(CAT_PENDIENTE) == H  # el 5.o dia queda pendiente de revision juridica, sin ocultarse


def test_p17_jornada_total_de_12_h_exactas_es_limite_alcanzado_y_12_h_1_min_es_superado():
    exactas = calcular(LUN_2027, {**exacto(PROGRAMA_46), 0: [(6, 18)]})
    superada = calcular(LUN_2027, {**exacto(PROGRAMA_46), 0: [(6, (18, 1))]})
    assert "total_diario_alcanzado" in avisos(exactas) and "total_diario_superado" not in avisos(exactas)
    assert "total_diario_superado" in avisos(superada)


# --- P-18 a P-25: tolerancias y descansos (el detalle esta en test_tolerancias y test_horarios_efectivos) -------------------

def test_p21_salida_16_10_con_10_min_de_tolerancia_y_trabajo_acreditado_son_10_min_extra_sin_eliminarlos():
    trabajado = {**exacto(PROGRAMA_46), 0: [(8, (16, 10))]}
    acreditado = Confirmacion(Intervalo(t(LUN_2027, 16), t(LUN_2027, (16, 10))), True)
    r = calcular(LUN_2027, trabajado, tolerancia=10, confirmaciones=(acreditado,))
    assert r.extra_s == 10 * M and r.confirmado_s == 46 * H + 10 * M


def test_p22_salida_16_10_sin_certeza_de_trabajo_son_10_min_pendientes_con_el_original_intacto():
    trabajado = {**exacto(PROGRAMA_46), 0: [(8, (16, 10))]}
    r = calcular(LUN_2027, trabajado, tolerancia=10)
    assert r.extra_s == 0 and r.confirmado_s == 46 * H
    assert [s.intervalo.duracion for s in r.extra.no_confirmados if s.estado == "pendiente"] == [10 * M]
    assert any(m.checada.instante.hour == 16 and m.checada.instante.minute == 10 for m in r.marcadas)


def _horario_con_comida(computable):
    comida = Intervalo(12 * H, 12 * H + 30 * M) if computable else Intervalo(12 * H, 13 * H)
    dia = DiaHorario((Intervalo(8 * H, 16 * H),), (DescansoHorario(comida, computable),))
    return Horario("C", Vigencia(date(2026, 1, 1)), "diurna", "America/Mexico_City", {0: dia}, frozenset(), "AEI")


def test_p24_comida_no_computable_acreditada_de_60_min_se_excluye():
    r = calcular(LUN_2027, {0: [(8, 12), (13, 16)]}, horarios=[_horario_con_comida(False)])
    assert r.confirmado_s == 7 * H


def test_p25_comida_computable_de_30_min_se_incluye():
    r = calcular(LUN_2027, {0: [(8, 12), ((12, 30), 16)]}, horarios=[_horario_con_comida(True)])
    assert r.confirmado_s == 8 * H


# --- P-26 a P-30 ------------------------------------------------------------------------------------------------------

def test_p26_turno_22_a_05_son_7_h_nocturnas_sin_duplicacion_por_fecha():
    dia = DiaHorario((Intervalo(22 * H, 29 * H),))
    nocturno = Horario("N", Vigencia(date(2026, 1, 1)), "nocturna", "America/Mexico_City", {0: dia}, frozenset(), "AEI")
    r = calcular(LUN_2027, {0: [(22, 29)]}, horarios=[nocturno])
    assert r.confirmado_s == 7 * H and {c.segmento.banda for c in r.extra.segmentos} == {"nocturna"}
    assert {c.segmento.dia_logico for c in r.extra.segmentos} == {LUN_2027}  # la jornada pertenece al dia de inicio
    assert {c.segmento.fecha_real for c in r.extra.segmentos} == {LUN_2027, LUN_2027 + timedelta(days=1)}


def test_p28_siete_dias_seguidos_sin_descanso_acreditado_alertan_el_descanso():
    previos = tuple(LUN_2027 - timedelta(days=i) for i in range(1, 7))
    r = calcular(LUN_2027, exacto(PROGRAMA_46), dias_trabajados_previos=previos)
    assert [a.sujeto for a in r.alertas if a.codigo == "AL08"] == ["7_dias_seguidos"]


def test_p29_trabajo_en_domingo_o_festivo_solo_etiqueta_y_no_asume_extra():
    domingo = calcular(LUN_2027, {6: [(8, 16)]})
    assert domingo.extra_s == 0 and {"domingo", "domingo_trabajado"} <= set(next(iter(domingo.extra.segmentos)).segmento.etiquetas)
    festivo = tuple(CalendarioAnual(a, frozenset({LUN_2027}) if a == 2027 else frozenset(), confirmado=True) for a in range(2026, 2032))
    r = calcular(LUN_2027, {0: [(8, 16)]}, calendarios=festivo)
    assert r.extra_s == 0 and "descanso_obligatorio_trabajado" in next(iter(r.extra.segmentos)).segmento.etiquetas


def test_p30_falta_de_salida_es_incidencia_pendiente_sin_hora_ficticia():
    from _entradas_motor import checadas_de

    r = calcular(LUN_2027, {}, checadas=checadas_de(LUN_2027, {0: [(8, 16)]})[:1])
    assert r.confirmado_s == 0 and [i.tipo for i in r.emparejamiento.incidencias] == ["impar"]
    assert any(a.codigo == "AL10" for a in r.alertas)


# --- P-33 a P-36, P-38 a P-41 -----------------------------------------------------------------------------------------

def test_p33_trabajador_sin_horario_queda_pendiente_con_los_datos_conservados():
    r = calcular(LUN_2027, exacto(PROGRAMA_46), horarios=[])
    assert r.estado == ESTADO_PROVISIONAL and r.extra.confirmado_s == 46 * H


def test_p34_semana_que_cruza_de_anio_se_conserva_integra_con_politica_pendiente_o_aprobada():
    programa = {d: [(8, 16)] for d in range(6)}
    r = calcular(date(2026, 12, 28), {**exacto(programa), 0: [(8, 17)]}, programa)
    assert r.semana == Vigencia(date(2026, 12, 28), date(2027, 1, 4)) and r.estado == ESTADO_PROVISIONAL
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s) == (46 * H, 1 * H, 2 * H)


def test_p35_corregir_el_lunes_cambia_el_acumulado_del_viernes_y_el_cruce_doble_triple():
    antes = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=3, mar=3, vie=3))  # 9 h: todo doble
    despues = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=3, vie=3))  # el lunes suma 1 h: el viernes cruza
    assert antes.extra.total_s(CAT_TRIPLE) == 0 and despues.extra.total_s(CAT_TRIPLE) == H
    viernes = LUN_2027 + timedelta(days=4)
    assert {c.categoria for c in despues.extra.segmentos if c.segmento.dia_logico == viernes and c.categoria != "ordinario"} == {
        CAT_DOBLE, CAT_TRIPLE}


def test_p36_consultar_2026_despues_de_activar_2027_usa_la_norma_de_2026():
    solo_2026 = tuple(v for v in BASE if not (v.vigencia.desde.year >= 2027 and v.clave == n.ORDINARIA_SEMANAL_S))
    con_2027 = calcular(LUN_2026, con_extras(PROGRAMA_48, lun=2), PROGRAMA_48)
    sin_2027 = calcular(LUN_2026, con_extras(PROGRAMA_48, lun=2), PROGRAMA_48, versiones=solo_2026)
    assert horas(con_2027) == horas(sin_2027) == (48, 2, 0, 0)
    assert [v.valor for v in con_2027.versiones_usadas if v.clave == n.ORDINARIA_SEMANAL_S] == [48 * H]


def test_p38_extra_no_autorizada_pero_trabajada_conserva_el_tiempo_y_la_etiqueta():
    trabajado = con_extras(PROGRAMA_46, lun=2)
    no_autorizada = Autorizacion(Intervalo(t(LUN_2027, 16), t(LUN_2027, 18)), False)
    r = calcular(LUN_2027, trabajado, autorizaciones=(no_autorizada,))
    assert r.extra_s == 2 * H
    assert {c.autorizacion for c in r.extra.segmentos if c.categoria == CAT_DOBLE} == {AUT_NO_AUTORIZADA}


def test_p39_siete_horas_40_minutos_durante_6_dias_son_46_h_exactas_sin_error_decimal():
    programa = {d: [(7, (14, 40))] for d in range(6)}
    r = calcular(LUN_2027, exacto(programa), programa)
    assert r.confirmado_s == 46 * H and horas(r) == (46, 0, 0, 0) and r.estado == ESTADO_CALCULADO


def test_p40_enero_a_abril_2026_usa_la_norma_anterior_sin_los_limites_de_distribucion_nuevos():
    r = calcular(date(2026, 2, 2), con_extras(PROGRAMA_48, lun=4), PROGRAMA_48)
    assert r.extra.total_s(CAT_DOBLE) == 3 * H and r.extra.total_s(CAT_PENDIENTE) == H  # tope diario de 3 h, no 4 h
    assert "distribucion_art66_diaria" in avisos(r)
    # Hueco legal conocido (T1): sin valor del art. 68 / 12 h previo al 01/05/2026 nada se inventa: provisional + AL12.
    assert r.estado == ESTADO_PROVISIONAL and {f"falta:{n.ART68_SEMANAL_S}", f"falta:{n.TOTAL_DIARIO_MAX_S}"} <= set(r.motivos)


def test_p41_horario_de_48_h_con_vigencia_2027_advierte_incompatibilidad_sin_aprobarla_en_silencio():
    r = calcular(LUN_2027, exacto(PROGRAMA_48), PROGRAMA_48)
    assert [a.codigo for a in r.alertas if a.codigo == "AL15"] == ["AL15"] and r.extra_s == 2 * H


def test_p43_parte_pura_mismos_datos_y_versiones_dan_el_mismo_resultado_y_la_misma_huella():
    e = entrada(LUN_2027, con_extras(PROGRAMA_46, lun=3, mar=3, mie=(3, 1)))
    a, b = calcular_semana(e), calcular_semana(e)
    assert a == b and a.huella_entradas == b.huella_entradas and a.alertas == b.alertas


def test_p46_semana_partida_por_cierre_de_mes_acumula_sin_reinicio_indebido():
    lunes = date(2027, 3, 29)  # la semana cruza de marzo a abril
    r = calcular(lunes, con_extras(PROGRAMA_46, lun=1, vie=1))
    assert r.semana == Vigencia(lunes, date(2027, 4, 5)) and horas(r) == (46, 2, 0, 0)
    assert {c.segmento.fecha_real.month for c in r.extra.segmentos} == {3, 4}


def test_p47_umbral_preventivo_de_8_h_con_acumulado_de_7_59_y_8_00():
    sin_aviso = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=3, mie=(0, 59)))
    con_aviso = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=4))
    assert "art66_preventivo" not in avisos(sin_aviso) and "art66_preventivo" in avisos(con_aviso)


def test_p48_reimportar_datos_con_la_misma_alerta_no_genera_avisos_identicos():
    e = entrada(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=4, mie=1))
    a, b = calcular_semana(e), calcular_semana(e)
    assert consolidar(a.alertas + b.alertas) == a.alertas


def test_p49_un_horario_futuro_ya_configurado_no_afecta_el_calculo_actual():
    futuro = horario(PROGRAMA_44)
    futuro = type(futuro)("H-2028", Vigencia(date(2028, 1, 1)), futuro.regimen, futuro.zona, futuro.dias, empresa="AEI")
    actual = horario(PROGRAMA_46)
    actual = type(actual)("H1", Vigencia(date(2026, 1, 1), date(2028, 1, 1)), actual.regimen, actual.zona, actual.dias, empresa="AEI")
    con_futuro = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=2), horarios=[actual, futuro])
    sin_futuro = calcular(LUN_2027, con_extras(PROGRAMA_46, lun=2), horarios=[actual])
    assert horas(con_futuro) == horas(sin_futuro) == (46, 2, 0, 0) and con_futuro.horarios_usados == ("H1",)


def test_p50_un_cambio_de_tolerancia_a_mitad_de_semana_aplica_a_cada_checada_la_version_de_su_fecha():
    versiones = BASE + tuple(
        version_de_tolerancia(k, minutos, vig, "prueba", "AEI")
        for k in CLAVES_TOLERANCIA
        for minutos, vig in ((10, Vigencia(date(2026, 1, 1), date(2027, 1, 6))), (5, Vigencia(date(2027, 1, 6))))
    )
    trabajado = {**exacto(PROGRAMA_46), 1: [((7, 50), 16)], 3: [((7, 50), 16)]}  # martes (10 min) y jueves (5 min)
    r = calcular_semana(entrada(LUN_2027, trabajado, versiones=versiones, tolerancia=None))
    pendiente = {s.dia_logico: s.intervalo.duracion for s in r.extra.no_confirmados if s.estado == "pendiente"}
    # martes: los 10 min caen en la tolerancia de 10 min vigente; jueves: la de 5 min solo cubre los ultimos 5 min
    assert pendiente == {LUN_2027 + timedelta(days=1): 10 * M, LUN_2027 + timedelta(days=3): 5 * M}
    assert r.extra_s == 5 * M  # los primeros 5 min del jueves ya exceden la tolerancia: exceso confirmado


# --- Cobertura de los casos que ya prueban con detalle los modulos de T1-T6 ------------------------------------------------

COBERTURA_EN_OTROS_MODULOS = {
    "P-18": "test_tolerancias", "P-19": "test_tolerancias", "P-20": "test_tolerancias", "P-23": "test_horarios_efectivos",
    "P-27": "test_segmentacion / test_regimenes", "P-31": "test_motor_propiedades (parte pura) / test_checadas",
    "P-32": "test_motor_propiedades / test_checadas / test_emparejamiento", "P-45": "test_motor_casos_reales / test_emparejamiento",
}
DIFERIDOS_A_SERVICIOS = {
    "P-37": "permisos y auditoria (E4: usuarios y roles)",
    "P-42": "versionado de resultado de revision cerrada (E4: servicio de calculo y persistencia)",
    "P-44": "exportacion de revision con pendientes y alertas (E4/E5: reportes)",
}
PARCIALMENTE_PURA = {"P-43": "la parte pura (mismos datos y versiones, misma huella) esta aqui; restaurar respaldo es E4/E6",
                     "P-48": "la parte pura (clave y consolidacion) esta aqui; la persistencia de alertas es E4"}


def test_los_50_identificadores_de_la_matriz_estan_acotados():
    fuente = Path(__file__).read_text(encoding="utf-8")
    probados = {f"P-{m}" for m in re.findall(r"def test_p(\d{2})_", fuente)}
    grupos = probados | set(COBERTURA_EN_OTROS_MODULOS) | set(DIFERIDOS_A_SERVICIOS)
    esperados = {f"P-{i:02d}" for i in range(1, 51)}
    assert esperados - grupos == set(), f"sin acotar: {sorted(esperados - grupos)}"
    assert not (set(DIFERIDOS_A_SERVICIOS) & probados)
