"""`calcular_semana` (T7, doc. 03 8.2): composicion de T1-T6 en una funcion pura.

Estado calculado/provisional, versiones usadas, huella SHA-256 de la entrada, alertas consolidadas, alimentos,
invariantes como datos y semana de transicion (P-34). Datos sinteticos; ninguna constante legal en el calculo."""
import random
import re
from dataclasses import replace
from datetime import date, timedelta, timezone

import pytest

from Dominio import normatividad as n
from Dominio.alertas import clave_deduplicacion, consolidar
from Dominio.modelos import ORIGEN_PATRONAL, VersionParametro, Vigencia
from Dominio.motor_jornada import (
    ESTADO_CALCULADO,
    ESTADO_PROVISIONAL,
    VERSION_MOTOR,
    ResultadoSemana,
    calcular_semana,
    huella_de_entrada,
)
from _entradas_motor import BASE, H, M, PROGRAMA_46, con_extras, entrada, horario
from _semanas_extra import LUN_2027, PROGRAMA_48

TRANSICION = date(2026, 12, 28)


def exacto(programa=None):
    return {d: list(p) for d, p in (PROGRAMA_46 if programa is None else programa).items()}


def con_codigo(r, codigo):
    return [a for a in r.alertas if a.codigo == codigo]


def sin(clave):
    return tuple(v for v in BASE if v.clave != clave)


def patronal(clave, valor, empresa=None, vigencia=None):
    return VersionParametro(clave, valor, vigencia or Vigencia(date(2026, 1, 1)), "prueba", ORIGEN_PATRONAL, empresa)


# --- Composicion basica y estado ---------------------------------------------------------------------------

def test_semana_exacta_de_46_h_es_calculada_sin_extra_y_con_aviso_preventivo_semanal():
    r = calcular_semana(entrada(LUN_2027, exacto()))
    assert isinstance(r, ResultadoSemana) and r.estado == ESTADO_CALCULADO and r.provisional is False
    assert r.motivos == () and r.invariantes == () and not r.bloquea_cierre
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s, r.confirmado_s) == (46 * H, 0, 0, 46 * H)
    # AL01 (Q-I: 60 min de anticipacion; solo semanal, decision 28/11/2026): la semana llega al tope de 46 h;
    # los dias de 8 h que llegan a su tope diario NO generan aviso.
    assert {(a.codigo, a.sujeto) for a in r.alertas} == {("AL01", "semanal")}
    assert len(con_codigo(r, "AL01")) == 1


def test_el_resultado_es_inmutable_y_conserva_la_semana_integra():
    r = calcular_semana(entrada(LUN_2027, exacto()))
    assert r.semana == Vigencia(LUN_2027, LUN_2027 + timedelta(days=7)) and r.extra.semana == r.semana
    with pytest.raises(Exception):
        r.estado = "otra"


def test_trae_las_versiones_usadas_y_solo_las_vigentes_de_la_semana():
    r = calcular_semana(entrada(LUN_2027, exacto()))
    assert [v.valor for v in r.versiones_usadas if v.clave == n.ORDINARIA_SEMANAL_S] == [46 * H]  # solo la de 2027
    assert {n.ART66_SEMANAL_S, n.ANTICIPACION_PREVENTIVA_S, n.SEMANA_INICIO_DIA, n.INTERVALO_MAX_S} <= {
        v.clave for v in r.versiones_usadas
    }
    assert r.horarios_usados == ("H1",) and r.calendarios_usados == ((2027, True),)
    orden = sorted(r.versiones_usadas, key=lambda v: (v.clave, v.origen, v.empresa or "", v.vigencia.desde))
    assert list(r.versiones_usadas) == orden


def test_una_version_patronal_de_otra_empresa_no_se_reporta_como_usada():
    ajena = patronal(n.UMBRAL_EXTRA_SEMANAL_S, 3 * H, "CATAB")
    propia = replace(ajena, empresa="AEI")
    assert ajena not in calcular_semana(entrada(LUN_2027, exacto(), versiones=BASE + (ajena,))).versiones_usadas
    assert propia in calcular_semana(entrada(LUN_2027, exacto(), versiones=BASE + (propia,))).versiones_usadas


def test_el_calculo_es_puro_y_repetible():
    e = entrada(LUN_2027, con_extras(PROGRAMA_46, lun=3, mar=2))
    assert calcular_semana(e) == calcular_semana(e)
    assert calcular_semana(e).huella_entradas == huella_de_entrada(e)
    assert calcular_semana(e).version_motor == VERSION_MOTOR


def test_entrada_rechaza_una_semana_que_no_mide_siete_dias_y_una_zona_desconocida():
    base = entrada(LUN_2027, exacto())
    with pytest.raises(ValueError):
        replace(base, semana=Vigencia(LUN_2027, LUN_2027 + timedelta(days=6)))
    with pytest.raises(ValueError):
        replace(base, zona="Mars/Olympus")


# --- Parametros o datos faltantes: provisional + AL12, jamas excepcion -------------------------------------

@pytest.mark.parametrize("clave", [n.VENTANA_DUPLICADOS_S, n.INTERVALO_MAX_S])
def test_sin_politica_de_checadas_queda_provisional_con_al12_y_las_checadas_se_conservan(clave):
    e = entrada(LUN_2027, exacto(), versiones=sin(clave))
    r = calcular_semana(e)
    assert r.estado == ESTADO_PROVISIONAL and r.bloquea_cierre
    assert f"falta:{clave}" in r.motivos
    assert any(a.codigo == "AL12" and a.sujeto == f"falta:{clave}" for a in r.alertas)
    assert len(r.marcadas) == len(e.checadas)  # nada se descarta aunque no se pueda emparejar


def test_p33_sin_horario_el_calculo_queda_pendiente_y_los_datos_se_conservan():
    r = calcular_semana(entrada(LUN_2027, exacto(), horarios=[]))
    assert r.estado == ESTADO_PROVISIONAL and "horario_faltante" in r.motivos
    assert r.extra.confirmado_s == 46 * H  # no se inventan 8 h ni 48 h y no se pierde nada
    assert any(a.codigo == "AL12" and a.sujeto == "horario_faltante" for a in r.alertas)


def test_sin_calendario_del_anio_es_provisional_pero_conserva_el_tiempo():
    r = calcular_semana(entrada(LUN_2027, exacto(), calendarios=()))
    assert r.estado == ESTADO_PROVISIONAL and "calendario_faltante" in r.motivos and r.confirmado_s == 46 * H


def test_calendario_sin_confirmar_tambien_es_provisional():
    from Dominio.calendario import CalendarioAnual

    sin_confirmar = (CalendarioAnual(2027, frozenset(), confirmado=False),)
    r = calcular_semana(entrada(LUN_2027, exacto(), calendarios=sin_confirmar))
    assert r.estado == ESTADO_PROVISIONAL and "calendario_sin_confirmar" in r.motivos


def test_sin_tope_semanal_la_semana_queda_en_la_categoria_neutra():
    r = calcular_semana(entrada(LUN_2027, exacto(), versiones=sin(n.ORDINARIA_SEMANAL_S)))
    assert r.estado == ESTADO_PROVISIONAL and r.por_clasificar_s == 46 * H and r.extra_s == 0


def test_estado_provisional_si_y_solo_si_hay_alguna_alerta_que_bloquea():
    for versiones in (BASE, sin(n.SEMANA_INICIO_DIA), sin(n.VENTANA_DUPLICADOS_S)):
        r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=2), versiones=versiones))
        assert (r.estado == ESTADO_PROVISIONAL) == any(a.bloquea_cierre for a in r.alertas) == bool(r.motivos)


# --- Q-J: solo AL12 bloquea el cierre ------------------------------------------------------------------------

def _dias_previos(cuantos):
    return tuple(LUN_2027 - timedelta(days=i) for i in range(1, cuantos + 1))


def test_q_j_al08_no_bloquea_ni_hace_provisional_la_semana():
    r = calcular_semana(entrada(LUN_2027, exacto(), dias_trabajados_previos=_dias_previos(6)))
    (a,) = con_codigo(r, "AL08")
    assert a.dia_logico == LUN_2027 and a.sujeto == "7_dias_seguidos"
    assert not a.bloquea_cierre and r.estado == ESTADO_CALCULADO and not r.bloquea_cierre


def test_q_j_al13_no_bloquea_ni_hace_provisional_la_semana():
    nacimiento = date(2010, 6, 1)  # 16 anos en 2027: menor de 18, tiempo extra prohibido
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=2), fecha_nacimiento=nacimiento))
    al13 = con_codigo(r, "AL13")
    assert {a.sujeto for a in al13} == {"extra_prohibida"} and all(a.severidad == "critico" for a in al13)
    assert all(not a.bloquea_cierre for a in al13) and r.estado == ESTADO_CALCULADO


def test_q_j_al07_superado_no_bloquea_ni_hace_provisional_la_semana():
    r = calcular_semana(entrada(LUN_2027, {**exacto(), 0: [(6, 22)]}))  # 16 h el lunes
    al07 = [a for a in con_codigo(r, "AL07") if a.sujeto == "total_diario_superado"]
    assert al07 and all(a.severidad == "critico" and not a.bloquea_cierre for a in al07)
    assert r.estado == ESTADO_CALCULADO and not r.bloquea_cierre


def test_q_j_solo_al12_bloquea_y_lo_hace_con_cualquier_motivo():
    r = calcular_semana(entrada(LUN_2027, exacto(), calendarios=()))
    assert {a.codigo for a in r.alertas if a.bloquea_cierre} == {"AL12"}


def test_menor_de_15_anos_es_al13_critica_sin_excepcion():
    r = calcular_semana(entrada(LUN_2027, exacto(), fecha_nacimiento=date(2014, 1, 1)))
    assert {a.sujeto for a in con_codigo(r, "AL13")} == {"trabajo_menor_prohibido"}


def test_mayor_de_edad_no_genera_al13():
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=2), fecha_nacimiento=date(1990, 1, 1)))
    assert con_codigo(r, "AL13") == []


# --- Alertas consolidadas y deduplicadas --------------------------------------------------------------------

def test_las_alertas_no_repiten_clave_y_ya_estan_consolidadas():
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=4, mar=4, mie=1), calendarios=()))
    claves = [clave_deduplicacion(a) for a in r.alertas]
    assert len(claves) == len(set(claves)) and consolidar(r.alertas) == r.alertas
    assert {a.codigo for a in r.alertas} >= {"AL02", "AL12"}


def test_recalcular_con_las_mismas_versiones_da_las_mismas_claves_y_con_otra_version_otras():
    trabajado = con_extras(PROGRAMA_46, lun=4, mar=4, mie=1)
    a, b = calcular_semana(entrada(LUN_2027, trabajado)), calcular_semana(entrada(LUN_2027, trabajado))
    assert [clave_deduplicacion(x) for x in a.alertas] == [clave_deduplicacion(x) for x in b.alertas]
    otras_versiones = BASE + (patronal(n.TRASLADO_MAX_S, 30 * M, "AEI"),)
    otra = calcular_semana(entrada(LUN_2027, trabajado, versiones=otras_versiones))
    assert {x.version for x in a.alertas}.isdisjoint({x.version for x in otra.alertas})


def test_al15_aparece_cuando_el_horario_vigente_rebasa_el_tope_legal_y_no_bloquea():
    r = calcular_semana(entrada(LUN_2027, exacto(PROGRAMA_48), PROGRAMA_48))  # 6 x 8 = 48 h en 2027
    (a,) = con_codigo(r, "AL15")
    assert a.severidad == "configuracion" and not a.bloquea_cierre and r.estado == ESTADO_CALCULADO
    assert r.extra_s == 2 * H


# --- AL11: umbral patronal de extra semanal (Q-K) ------------------------------------------------------------

UMBRAL_2H = patronal(n.UMBRAL_EXTRA_SEMANAL_S, 2 * H, "AEI")


def _al11(umbral=None, extra=3):
    versiones = BASE + ((umbral,) if umbral is not None else ())
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=extra), versiones=versiones))
    return con_codigo(r, "AL11")


def test_al11_compara_la_extra_semanal_con_el_umbral_de_la_empresa():
    (a,) = _al11(UMBRAL_2H)
    assert a.severidad == "advertencia" and a.sujeto == "extra_semanal" and not a.bloquea_cierre


def test_al11_no_se_evalua_sin_umbral_y_no_alerta_al_igualarlo():
    assert _al11(None) == []  # no se siembra ningun umbral: sin configuracion no hay AL11
    assert _al11(patronal(n.UMBRAL_EXTRA_SEMANAL_S, 3 * H, "AEI")) == []  # solo rebasar alerta


@pytest.mark.parametrize("umbral", [
    patronal(n.UMBRAL_EXTRA_SEMANAL_S, 2 * H, "CATAB"),
    patronal(n.UMBRAL_EXTRA_SEMANAL_S, 2 * H, "AEI", Vigencia(date(2026, 1, 1), date(2027, 1, 1))),
    patronal(n.UMBRAL_EXTRA_SEMANAL_S, 2 * H, "AEI", Vigencia(date(2027, 2, 1))),
])
def test_al11_ignora_el_umbral_de_otra_empresa_o_fuera_de_vigencia(umbral):
    assert _al11(umbral) == []


def test_al11_el_umbral_de_la_empresa_prevalece_sobre_el_general_y_este_aplica_sin_el_de_empresa():
    general = patronal(n.UMBRAL_EXTRA_SEMANAL_S, 1 * H)
    assert len(_al11(general)) == 1
    versiones = BASE + (general, patronal(n.UMBRAL_EXTRA_SEMANAL_S, 5 * H, "AEI"))
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=3), versiones=versiones))
    assert con_codigo(r, "AL11") == []


def test_al11_es_independiente_de_la_anticipacion_preventiva_de_al03():
    trabajado = con_extras(PROGRAMA_46, lun=3)
    sin_anticipacion = sin(n.ANTICIPACION_PREVENTIVA_S) + (UMBRAL_2H,)
    assert len(con_codigo(calcular_semana(entrada(LUN_2027, trabajado, versiones=sin_anticipacion)), "AL11")) == 1
    otra_anticipacion = BASE + (patronal(n.ANTICIPACION_PREVENTIVA_S, 5 * M, "AEI"),)
    assert con_codigo(calcular_semana(entrada(LUN_2027, trabajado, versiones=otra_anticipacion)), "AL11") == []


def test_al11_con_umbral_ambiguo_es_configuracion_invalida_y_provisional():
    versiones = BASE + (UMBRAL_2H, patronal(n.UMBRAL_EXTRA_SEMANAL_S, 3 * H, "AEI"))
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, lun=3), versiones=versiones))
    assert r.estado == ESTADO_PROVISIONAL and f"parametro_ambiguo:{n.UMBRAL_EXTRA_SEMANAL_S}" in r.motivos


# --- AL01 cableada ---------------------------------------------------------------------------------------

def _semanal(sabado_fin):
    return calcular_semana(entrada(LUN_2027, {**exacto(), 5: [(8, sabado_fin)]}))


def test_al01_semanal_avisa_desde_una_hora_antes_del_tope_semanal():
    assert [a for a in con_codigo(_semanal((13, 30)), "AL01") if a.sujeto == "semanal"]  # 45 h 30
    assert [a for a in con_codigo(_semanal((12, 59)), "AL01") if a.sujeto == "semanal"] == []  # 44 h 59


def test_al01_no_tiene_aviso_diario_aunque_un_dia_llegue_a_su_tope():
    r = calcular_semana(entrada(LUN_2027, {**exacto(), 5: [(8, 9)]}))  # el sabado queda corto; lunes sigue en 8 h
    assert [a for a in con_codigo(r, "AL01") if a.sujeto != "semanal"] == []
    assert not [a for a in con_codigo(r, "AL01") if a.dia_logico is not None]


def test_al01_sin_anticipacion_configurada_no_avisa():
    r = calcular_semana(entrada(LUN_2027, exacto(), versiones=sin(n.ANTICIPACION_PREVENTIVA_S)))
    assert con_codigo(r, "AL01") == []


def test_al01_por_encima_del_tope_ya_es_extra_y_no_avisa_como_limite():
    r = calcular_semana(entrada(LUN_2027, con_extras(PROGRAMA_46, sab=1)))
    assert [a for a in con_codigo(r, "AL01") if a.sujeto == "semanal"] == []
    assert con_codigo(r, "AL02")


# --- Huella de entrada (SHA-256 canonica) --------------------------------------------------------------------

def _e():
    return entrada(LUN_2027, con_extras(PROGRAMA_46, lun=2))


def test_la_huella_es_sha256_hexadecimal_y_determinista():
    assert re.fullmatch(r"[0-9a-f]{64}", huella_de_entrada(_e()))
    assert huella_de_entrada(_e()) == huella_de_entrada(_e())


def test_la_huella_no_depende_del_orden_de_las_colecciones():
    e = _e()
    h0 = huella_de_entrada(e)
    rng = random.Random(2027)
    for _ in range(25):
        cs, vs, hs = list(e.checadas), list(e.versiones), list(e.horarios)
        rng.shuffle(cs), rng.shuffle(vs), rng.shuffle(hs)
        assert huella_de_entrada(replace(e, checadas=tuple(cs), versiones=tuple(vs), horarios=tuple(hs))) == h0


def _mas_un_segundo(e):
    c = e.checadas[0]
    return replace(e, checadas=(replace(c, instante=c.instante + timedelta(seconds=1)), *e.checadas[1:]))


def _mas_un_microsegundo(e):  # el instante se trunca a segundos para calcular, pero es un dato distinto de la entrada
    c = e.checadas[0]
    return replace(e, checadas=(replace(c, instante=c.instante + timedelta(microseconds=1)), *e.checadas[1:]))


def _otra_zona(e):  # el mismo instante en otra zona no es el mismo dato: la fecha local puede cambiar
    c = e.checadas[0]
    return replace(e, checadas=(replace(c, instante=c.instante.astimezone(timezone.utc)), *e.checadas[1:]))


def _valor_distinto(e):
    cambiadas = tuple(replace(v, valor=v.valor + 1) if v.clave == n.ART66_SEMANAL_S else v for v in e.versiones)
    return replace(e, versiones=cambiadas)


@pytest.mark.parametrize("cambio", [
    _mas_un_segundo,
    _mas_un_microsegundo,
    _otra_zona,
    _valor_distinto,
    lambda e: replace(e, checadas=e.checadas[:-1]),
    lambda e: replace(e, checadas=e.checadas + (replace(e.checadas[0]),)),  # un duplicado exacto es otro dato de entrada
    lambda e: replace(e, versiones=e.versiones[:-1]),
    lambda e: replace(e, trabajador="T-2"),
    lambda e: replace(e, empresa="CATAB"),
    lambda e: replace(e, criterio="otro_criterio"),
    lambda e: replace(e, version_motor="9.9.9"),
    lambda e: replace(e, fecha_nacimiento=date(1990, 1, 1)),
    lambda e: replace(e, dias_trabajados_previos=(date(2027, 1, 3),)),
    lambda e: replace(e, calendarios=()),
    lambda e: replace(e, horarios=(horario({0: [(8, 17)]}),)),
    lambda e: replace(e, umbral_desfase_s=60),
    lambda e: replace(e, zona="UTC"),
])
def test_cualquier_dato_distinto_cambia_la_huella(cambio):
    assert huella_de_entrada(cambio(_e())) != huella_de_entrada(_e())


# --- Semana de transicion 28/12/2026-03/01/2027 (P-34, Q-F) ----------------------------------------------------

PROGRAMA_TRANSICION = {d: [(8, 16)] for d in range(6)}  # 6 x 8 = 48 h


def _transicion(trabajado, **kw):
    return calcular_semana(entrada(TRANSICION, trabajado, PROGRAMA_TRANSICION, **kw))


def _trabajo_49h():
    return {**exacto(PROGRAMA_TRANSICION), 0: [(8, 17)]}


def test_p34_la_semana_se_conserva_integra_con_las_vigencias_de_cada_fecha():
    r = _transicion(_trabajo_49h())
    assert r.semana == Vigencia(TRANSICION, date(2027, 1, 4)) and r.extra.semana == r.semana and not r.otras_semanas
    topes = sorted(v.valor for v in r.versiones_usadas if v.clave == n.ORDINARIA_SEMANAL_S)
    assert topes == [46 * H, 48 * H]  # 2026 y 2027 conviven en la misma semana
    assert {c.segmento.fecha_real.year for c in r.extra.segmentos} == {2026, 2027}
    assert r.confirmado_s == 49 * H  # sin reiniciar acumulados ni perder tiempo


def test_p34_franja_dudosa_es_neutra_con_extra_segura_provisional_y_al12():
    r = _transicion(_trabajo_49h())  # con 48 h hay 1 h de extra segura; con 46 h serian 3 h
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s) == (46 * H, 1 * H, 2 * H)
    assert r.estado == ESTADO_PROVISIONAL
    assert any(a.codigo == "AL12" and a.sujeto == f"semana_transicion:{n.ORDINARIA_SEMANAL_S}" for a in r.alertas)


def test_p34_la_hora_sobre_el_tope_menor_es_dudosa_y_no_es_extra():
    trabajado = {**{d: [(8, 16)] for d in range(5)}, 5: [(8, 15)]}  # 47 h
    r = _transicion(trabajado)
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s) == (46 * H, 0, 1 * H) and r.estado == ESTADO_PROVISIONAL


def test_p34_hasta_46_h_no_hay_extra_ni_franja_dudosa_pero_la_semana_sigue_provisional():
    r = _transicion({d: [(8, 16)] for d in range(5)})  # 40 h
    assert (r.extra_s, r.por_clasificar_s) == (0, 0) and r.estado == ESTADO_PROVISIONAL


def test_p34_sobre_el_tope_mayor_la_extra_es_segura_y_la_franja_sigue_acotada_a_dos_horas():
    r = _transicion({**exacto(PROGRAMA_TRANSICION), 0: [(8, 19)]})  # 51 h
    assert (r.extra_s, r.por_clasificar_s, r.ordinario_s) == (3 * H, 2 * H, 46 * H)


def test_p34_la_politica_pendiente_total_deja_toda_la_semana_en_la_categoria_neutra():
    versiones = sin(n.POLITICA_SEMANA_TRANSICION) + (patronal(n.POLITICA_SEMANA_TRANSICION, n.TRANSICION_PENDIENTE_TOTAL),)
    r = _transicion(_trabajo_49h(), versiones=versiones)
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s) == (0, 0, 49 * H) and r.estado == ESTADO_PROVISIONAL


def test_p34_sin_politica_de_transicion_tampoco_se_decide_nada():
    r = _transicion(_trabajo_49h(), versiones=sin(n.POLITICA_SEMANA_TRANSICION))
    assert r.por_clasificar_s == 49 * H and f"falta:{n.POLITICA_SEMANA_TRANSICION}" in r.motivos


# --- AL08 cableada: racha de dias, pendientes y semanas previas (Q-M) ----------------------------------------

def test_q_m_un_dia_con_solo_tiempo_pendiente_cuenta_como_trabajado_en_la_racha():
    trabajado = exacto()
    trabajado[1] = [((7, 50), (7, 58))]  # martes: solo presencia dentro de la tolerancia, antes del horario
    e = entrada(LUN_2027, trabajado, tolerancia=15, dias_trabajados_previos=(LUN_2027 - timedelta(days=1),))
    r = calcular_semana(e)
    assert LUN_2027 + timedelta(days=1) not in {c.segmento.dia_logico for c in r.extra.segmentos}  # confirmado: nada
    (a,) = con_codigo(r, "AL08")  # domingo previo + lunes a sabado = 7 dias, aunque el martes solo tenga pendiente
    assert a.dia_logico == LUN_2027 + timedelta(days=5) and a.sujeto == "7_dias_seguidos"
    sin_martes = {d: p for d, p in exacto().items() if d != 1}
    assert con_codigo(calcular_semana(entrada(LUN_2027, sin_martes, dias_trabajados_previos=e.dias_trabajados_previos)), "AL08") == []


def test_q_m_solo_se_reportan_las_alertas_de_la_semana_calculada_aunque_la_racha_venga_de_antes():
    r = calcular_semana(entrada(LUN_2027, exacto(), dias_trabajados_previos=_dias_previos(13)))
    (a,) = con_codigo(r, "AL08")  # el 7.o dia cayo en la semana anterior; el 14.o es el lunes de esta semana
    assert a.dia_logico == LUN_2027 and a.sujeto == "14_dias_seguidos"


# --- Semana vacia, semana inconsistente y turno que cruza el cierre de la semana --------------------------------

def test_una_semana_sin_checadas_es_un_resultado_valido_y_vacio():
    r = calcular_semana(entrada(LUN_2027, {}))
    assert r.estado == ESTADO_CALCULADO and r.confirmado_s == 0 and r.alertas == () and r.invariantes == ()
    assert r.extra.semana == r.semana


def test_la_semana_pedida_debe_coincidir_con_la_que_calcula_la_politica_de_la_empresa():
    domingo = patronal(n.SEMANA_INICIO_DIA, 6, "AEI")  # la empresa inicia la semana el domingo, no el lunes
    r = calcular_semana(entrada(LUN_2027, exacto(), versiones=BASE + (domingo,)))
    assert r.estado == ESTADO_PROVISIONAL and "semana_inconsistente" in r.motivos
    assert any(a.codigo == "AL12" and a.sujeto == "semana_inconsistente" for a in r.alertas)


def test_un_turno_que_cruza_el_cierre_de_la_semana_conserva_su_tiempo_en_la_semana_siguiente():
    nocturno = Horario_nocturno_domingo()
    r = calcular_semana(entrada(LUN_2027, {6: [(22, 30)]}, horarios=[nocturno]))  # domingo 22:00 a lunes 06:00
    assert r.confirmado_s == 2 * H and len(r.otras_semanas) == 1 and r.otras_semanas[0].confirmado_s == 6 * H
    assert r.otras_semanas[0].semana == Vigencia(LUN_2027 + timedelta(days=7), LUN_2027 + timedelta(days=14))
    assert r.invariantes == () and r.estado == ESTADO_CALCULADO  # ningun segundo se pierde ni se mezcla con la otra semana


def Horario_nocturno_domingo():
    from Dominio.horarios import DiaHorario, Horario
    from Dominio.tiempo import Intervalo

    return Horario("DOM", Vigencia(date(2026, 1, 1)), "nocturna", "America/Mexico_City",
                   {6: DiaHorario((Intervalo(22 * H, 30 * H),))}, frozenset(), "AEI")


def test_en_la_semana_de_transicion_no_hay_un_tope_unico_y_por_tanto_no_hay_aviso_semanal_al01():
    r = _transicion({d: [(8, 16)] for d in range(5)} | {5: [(8, 14)]})  # 46 h: llegaria al tope menor
    assert [a for a in con_codigo(r, "AL01") if a.sujeto == "semanal"] == []


# --- AL13 de menores: cada prohibicion sale del regimen por edad -----------------------------------------------

NACIMIENTO_17 = date(2009, 6, 1)  # 17 anos en enero de 2027


def _sujetos_al13(trabajado, programa=None, **kw):
    r = calcular_semana(entrada(LUN_2027, trabajado, programa, fecha_nacimiento=NACIMIENTO_17, **kw))
    return {a.sujeto for a in con_codigo(r, "AL13")}


def test_al13_de_menores_trabajar_despues_de_las_22_h_domingo_o_descanso_obligatorio():
    tarde = {**exacto(), 0: [(14, 23)]}
    assert "nocturno_menor_prohibido" in _sujetos_al13(tarde, {**exacto(), 0: [(14, 23)]})
    assert "nocturno_menor_prohibido" not in _sujetos_al13({**exacto(), 0: [(14, 22)]}, {**exacto(), 0: [(14, 22)]})  # 22:00 exacto es valido
    assert "domingo_prohibido" in _sujetos_al13({**exacto(), 6: [(8, 12)]})
    from Dominio.calendario import CalendarioAnual

    festivo = tuple(CalendarioAnual(a, frozenset({LUN_2027}) if a == 2027 else frozenset(), confirmado=True) for a in range(2026, 2032))
    assert "descanso_obligatorio_prohibido" in _sujetos_al13(exacto(), calendarios=festivo)


# --- T9: una checada suelta a media semana es omision visible (decision 02/12/2026) -------------------------

def test_checada_suelta_a_media_semana_genera_impar_y_alerta_sin_perder_el_resto():
    from _entradas_motor import checadas_de

    martes = LUN_2027 + timedelta(days=1)
    checadas = [c for c in checadas_de(LUN_2027, exacto())
                if not (c.fecha_local == martes and c.id.endswith("-s"))]  # el martes solo checo entrada
    r = calcular_semana(entrada(LUN_2027, {}, checadas=checadas))
    assert [(i.tipo, i.checadas[0].fecha_local) for i in r.emparejamiento.incidencias] == [("impar", martes)]
    assert len(r.emparejamiento.intervalos) == 5  # el miercoles no se empareja con la entrada del martes
    al10 = con_codigo(r, "AL10")
    assert len(al10) == 1 and al10[0].dia_logico == martes
    assert r.ordinario_s == 38 * H  # 46 h menos las 8 h del martes omitidas
