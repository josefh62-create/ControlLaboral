"""E1-T10: descanso semanal / descanso obligatorio trabajado como categoria aparte de extra.

Decision del propietario (02/12/2026; LFT arts. 73 y 75; por validar con el asesor laboral): TODO el tiempo
confirmado en descanso semanal o en descanso obligatorio es extra de una categoria propia
(`extra_descanso_festivo`): no consume los limites del art. 66, no se parte en doble/triple, no cuenta para el
tope ordinario semanal y no compensa faltantes. El dia de empresa, el domingo comun y los dias no programados
quedan como antes. Extremo a extremo con `calcular_semana`; datos sinteticos."""
import random
from dataclasses import replace
from datetime import date, timedelta

import pytest

from Dominio import normatividad as n
from Dominio.alimentos import clave_extra_min
from Dominio.invariantes import verificar_equivalencia
from Dominio.modelos import ORIGEN_PATRONAL, VersionParametro, Vigencia
from Dominio.motor_jornada import ESTADO_CALCULADO, ESTADO_PROVISIONAL, calcular_semana
from Dominio.tiempo import Intervalo
from Dominio.tramos_extra import (
    AUT_AUTORIZADA,
    AUT_SIN_REGISTRO,
    AVISO_DISTRIBUCION_DIAS,
    CAT_DESCANSO_TRABAJADO,
    CAT_DOBLE,
    CAT_ORDINARIO,
    CAT_PENDIENTE,
    CAT_POR_CLASIFICAR,
    CAT_TRIPLE,
    ETQ_EXCESO_LEGAL,
    Autorizacion,
)
from _entradas_motor import BASE, H, entrada, horario, t
from _semanas_extra import CALENDARIOS, LUN_2027, PROGRAMA_40, PROGRAMA_46, PROGRAMA_48

TRANSICION = date(2026, 12, 28)
DOMINGO = 6
MIERCOLES = LUN_2027 + timedelta(days=2)  # 06/01/2027: festivo sintetico de estas pruebas


def exacto(programa):
    return {d: list(p) for d, p in programa.items()}


def con_codigo(r, codigo):
    return [a for a in r.alertas if a.codigo == codigo]


def sin(clave):
    return tuple(v for v in BASE if v.clave != clave)


def patronal(clave, valor, empresa="AEI"):
    return VersionParametro(clave, valor, Vigencia(date(2026, 1, 1)), "prueba", ORIGEN_PATRONAL, empresa)


def con_festivo(*fechas, empresa=False):
    """Calendarios sinteticos de 2026-2031 con `fechas` como descanso obligatorio (o dia de empresa)."""
    resultado = []
    for c in CALENDARIOS:
        propias = frozenset(f for f in fechas if f.year == c.anio)
        resultado.append(
            replace(c, dias_empresa=propias) if empresa else replace(c, descansos_obligatorios=propias)
        )
    return tuple(resultado)


def semana(lunes, trabajado, programa, *, descansos=(DOMINGO,), regimen="diurna", **kw):
    """Semana de `lunes` con el horario `programa`; `descansos` son los dias de descanso semanal del horario."""
    horarios = [horario(programa, regimen, descansos_semanales=frozenset(descansos))]
    return calcular_semana(entrada(lunes, trabajado, programa, horarios=horarios, **kw))


def horas(r, categoria):
    return r.extra.total_s(categoria) / H


def domingo_8h(programa):
    return {**exacto(programa), DOMINGO: [(8, 16)]}


# --- Ejemplos del propietario (2027, tope 46 h) --------------------------------------------------------------------

def test_lunes_a_viernes_40_h_mas_8_h_en_descanso_semanal_no_generan_extra_art_66():
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40)
    assert (horas(r, CAT_ORDINARIO), horas(r, CAT_DOBLE), horas(r, CAT_TRIPLE)) == (40, 0, 0)
    assert (horas(r, CAT_PENDIENTE), horas(r, CAT_POR_CLASIFICAR)) == (0, 0)
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 8 and r.descanso_trabajado_s == 8 * H
    assert r.extra_s == 0 and r.confirmado_s == 48 * H
    assert r.estado == ESTADO_CALCULADO and r.invariantes == ()
    assert len(con_codigo(r, "AL02")) == 1  # es tiempo extra: se detecta aunque no consuma el art. 66
    assert not con_codigo(r, "AL15") and not con_codigo(r, "AL05")


def test_48_h_de_lunes_a_sabado_mas_8_h_en_descanso_conservan_las_2_h_del_art_66_y_suman_8_h_aparte():
    r = semana(LUN_2027, domingo_8h(PROGRAMA_48), PROGRAMA_48)
    assert horas(r, CAT_ORDINARIO) == 46 and r.extra_s == 2 * H and horas(r, CAT_DOBLE) == 2
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 8 and r.confirmado_s == 56 * H and r.invariantes == ()
    assert con_codigo(r, "AL15")  # el horario de 48 h sigue rebasando el tope: como antes


# --- Descanso obligatorio (festivo) ----------------------------------------------------------------------------------

def test_festivo_dentro_del_horario_es_extra_de_la_categoria_aparte_y_no_cuenta_como_ordinario():
    r = semana(LUN_2027, exacto(PROGRAMA_40), PROGRAMA_40, calendarios=con_festivo(MIERCOLES))
    assert (horas(r, CAT_ORDINARIO), horas(r, CAT_DESCANSO_TRABAJADO), r.extra_s) == (32, 8, 0)
    assert {c.segmento.dia_logico for c in r.extra.segmentos if c.categoria == CAT_DESCANSO_TRABAJADO} == {MIERCOLES}
    assert r.invariantes == ()


def test_el_festivo_se_separa_en_la_medianoche_real_cuando_el_turno_nocturno_cruza_a_el():
    # Martes 22:00 -> miercoles 05:00 (turno de 7 h); el miercoles es festivo. Dia logico: martes.
    programa = {1: [(22, 29)]}
    r = semana(LUN_2027, {1: [(22, 29)]}, programa, regimen="nocturna", calendarios=con_festivo(MIERCOLES))
    assert (horas(r, CAT_ORDINARIO), horas(r, CAT_DESCANSO_TRABAJADO)) == (2, 5)
    festivas = [c for c in r.extra.segmentos if c.categoria == CAT_DESCANSO_TRABAJADO]
    assert all(c.segmento.fecha_real == MIERCOLES and c.segmento.dia_logico == MIERCOLES - timedelta(days=1) for c in festivas)
    assert r.invariantes == ()


def test_dia_de_empresa_no_es_descanso_trabajado_y_sigue_contando_contra_el_tope():
    trabajado = {**exacto(PROGRAMA_46), 5: [(8, 16)]}  # sabado con 2 h de mas: 48 h
    r = semana(LUN_2027, trabajado, PROGRAMA_46, calendarios=con_festivo(MIERCOLES, empresa=True))
    assert (horas(r, CAT_ORDINARIO), horas(r, CAT_DESCANSO_TRABAJADO), r.extra_s) == (46, 0, 2 * H)


def test_domingo_comun_o_dia_no_programado_trabajado_no_es_descanso_y_sigue_igual():
    # Sin `descansos_semanales` el domingo es solo un dia no programado: exceso diario, extra art. 66 como antes.
    r = semana(LUN_2027, domingo_8h(PROGRAMA_46), PROGRAMA_46, descansos=())
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 0 and horas(r, CAT_ORDINARIO) == 46
    assert r.extra_s == 8 * H and horas(r, CAT_DOBLE) + horas(r, CAT_TRIPLE) + horas(r, CAT_PENDIENTE) == 8


# --- No consume el art. 66 ni compensa --------------------------------------------------------------------------------

def test_trabajar_el_descanso_mas_de_4_h_no_levanta_al05_ni_consume_dias_de_extra():
    # Extra art. 66 en 4 dias (lun-jue, 2 h cada uno) y el descanso del domingo con 8 h: la 5.a fecha con
    # tiempo extra y las 8 h (> 4 h por dia) habrian sido AL05 si el descanso entrara al art. 66.
    trabajado = {**{d: list(p) for d, p in PROGRAMA_46.items()}, DOMINGO: [(8, 16)]}
    for d in range(4):
        ini, fin = trabajado[d][-1]
        trabajado[d][-1] = (ini, fin + 2)
    r = semana(LUN_2027, trabajado, PROGRAMA_46)
    assert r.extra_s == 8 * H and horas(r, CAT_PENDIENTE) == 0 and horas(r, CAT_DESCANSO_TRABAJADO) == 8
    assert not con_codigo(r, "AL05") and AVISO_DISTRIBUCION_DIAS not in r.extra.avisos
    assert {d.dia_logico for d in r.extra.dias if d.doble_s} == {LUN_2027 + timedelta(days=d) for d in range(4)}
    assert r.invariantes == ()


def test_el_descanso_trabajado_no_cuenta_para_el_tope_ordinario_ni_compensa_faltantes():
    # Lunes a jueves 32 h + domingo 8 h: la semana ordinaria no llega al tope y el domingo no completa faltantes.
    trabajado = {**{d: [(8, 16)] for d in range(4)}, DOMINGO: [(8, 16)]}
    r = semana(LUN_2027, trabajado, PROGRAMA_46)
    assert (horas(r, CAT_ORDINARIO), horas(r, CAT_DESCANSO_TRABAJADO), r.extra_s) == (32, 8, 0)


# --- Semana de transicion y tope faltante -----------------------------------------------------------------------------

PROGRAMA_TRANSICION = {d: [(8, 16)] for d in range(6)}  # 6 x 8 = 48 h


def test_en_la_semana_de_transicion_el_descanso_sigue_resuelto_y_el_resto_conserva_su_politica():
    r = semana(TRANSICION, domingo_8h(PROGRAMA_TRANSICION), PROGRAMA_TRANSICION)
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 8  # 03/01/2027: domingo de descanso
    assert (r.ordinario_s, r.extra_s, r.por_clasificar_s) == (46 * H, 0, 2 * H)  # banda dudosa de 2 h
    assert r.estado == ESTADO_PROVISIONAL and r.invariantes == ()


def test_con_la_politica_de_transicion_pendiente_total_el_descanso_sigue_resuelto():
    versiones = sin(n.POLITICA_SEMANA_TRANSICION) + (
        patronal(n.POLITICA_SEMANA_TRANSICION, n.TRANSICION_PENDIENTE_TOTAL, None),
    )
    r = semana(TRANSICION, domingo_8h(PROGRAMA_TRANSICION), PROGRAMA_TRANSICION, versiones=versiones)
    assert (r.por_clasificar_s, horas(r, CAT_ORDINARIO)) == (48 * H, 0) and horas(r, CAT_DESCANSO_TRABAJADO) == 8


def test_sin_tope_semanal_el_descanso_trabajado_se_resuelve_y_lo_demas_queda_pendiente_con_al12():
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40, versiones=sin(n.ORDINARIA_SEMANAL_S))
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 8 and r.por_clasificar_s == 40 * H and r.ordinario_s == 0
    assert r.estado == ESTADO_PROVISIONAL and con_codigo(r, "AL12") and r.invariantes == ()


def test_sin_calendario_el_descanso_semanal_se_detecta_y_el_festivo_queda_provisional_con_al12():
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40, calendarios=())
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 8 and r.estado == ESTADO_PROVISIONAL
    assert any(a.codigo == "AL12" and a.sujeto == "calendario_faltante" for a in r.alertas)


# --- Autorizacion (RE03) y limite diario de 12 h --------------------------------------------------------------------

def test_la_autorizacion_se_etiqueta_tambien_en_el_descanso_trabajado_sin_quitar_tiempo():
    inicio = t(LUN_2027 + timedelta(days=DOMINGO), 8)
    autorizada = (Autorizacion(Intervalo(inicio, inicio + 8 * H), True),)
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40, autorizaciones=autorizada)
    assert {c.autorizacion for c in r.extra.segmentos if c.categoria == CAT_DESCANSO_TRABAJADO} == {AUT_AUTORIZADA}
    sin_registro = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40)
    assert {c.autorizacion for c in sin_registro.extra.segmentos if c.categoria == CAT_DESCANSO_TRABAJADO} == {AUT_SIN_REGISTRO}
    assert sin_registro.descanso_trabajado_s == 8 * H


def test_el_total_diario_de_12_h_sigue_midiendo_todo_el_tiempo_fisico_sin_cambiar_de_categoria():
    trabajado = {**exacto(PROGRAMA_40), DOMINGO: [(7, 20)]}  # 13 h en el descanso
    r = semana(LUN_2027, trabajado, PROGRAMA_40)
    assert horas(r, CAT_DESCANSO_TRABAJADO) == 13 and horas(r, CAT_TRIPLE) == 0
    legal = [c for c in r.extra.segmentos if ETQ_EXCESO_LEGAL in c.etiquetas]
    assert sum(c.segmento.intervalo.duracion for c in legal) == 1 * H
    assert {c.categoria for c in legal} == {CAT_DESCANSO_TRABAJADO}
    assert any(a.codigo == "AL07" and a.sujeto == "total_diario_superado" for a in r.alertas)


# --- Consumidores: alimentos, AL11 y AL01 ----------------------------------------------------------------------------

def test_el_descanso_trabajado_cuenta_como_extra_para_el_derecho_a_alimentos_del_dia():
    versiones = BASE + (patronal(clave_extra_min("cena"), 4 * H),)
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40, versiones=versiones)
    assert [(d.dia_logico, d.comida, d.extra_s) for d in r.alimentos.derechos] == [
        (LUN_2027 + timedelta(days=DOMINGO), "cena", 8 * H)
    ]
    sin_descanso = semana(LUN_2027, exacto(PROGRAMA_40), PROGRAMA_40, versiones=versiones)
    assert sin_descanso.alimentos.derechos == ()


def test_al11_incluye_el_descanso_trabajado_en_la_extra_semanal_contra_el_umbral_interno():
    umbral = patronal(n.UMBRAL_EXTRA_SEMANAL_S, 4 * H)
    r = semana(LUN_2027, domingo_8h(PROGRAMA_40), PROGRAMA_40, versiones=BASE + (umbral,))
    assert [a.sujeto for a in con_codigo(r, "AL11")] == ["extra_semanal"]
    exacta = semana(LUN_2027, exacto(PROGRAMA_40), PROGRAMA_40, versiones=BASE + (umbral,))
    assert con_codigo(exacta, "AL11") == []


def test_al01_semanal_no_suma_el_descanso_trabajado_contra_el_tope_ordinario():
    programa_45 = {d: [(8, 17)] for d in range(5)}  # 45 h: dentro de la anticipacion de 60 min del tope de 46 h
    r = semana(LUN_2027, {**exacto(programa_45), DOMINGO: [(8, 16)]}, programa_45)
    assert [a.sujeto for a in con_codigo(r, "AL01")] == ["semanal"]  # con 53 h confirmadas ya no habria aviso
    assert r.ordinario_s == 45 * H and r.extra_s == 0


# --- Orden de llegada ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(5))
def test_permutar_la_entrada_no_cambia_el_resultado_con_descanso_y_festivo(semilla):
    base = entrada(
        LUN_2027, domingo_8h(PROGRAMA_46), PROGRAMA_46, calendarios=con_festivo(MIERCOLES),
        horarios=[horario(PROGRAMA_46, "diurna", descansos_semanales=frozenset({DOMINGO}))],
    )
    rng = random.Random(semilla)
    resultados = [calcular_semana(base)]
    for _ in range(3):
        campos = {k: tuple(rng.sample(list(getattr(base, k)), len(getattr(base, k)))) for k in ("checadas", "versiones", "calendarios")}
        resultados.append(calcular_semana(replace(base, **campos)))
    assert verificar_equivalencia(resultados) == ()
    assert all(r.invariantes == () and r.descanso_trabajado_s == 16 * H for r in resultados)


def test_al13_un_menor_que_trabaja_su_descanso_semanal_sigue_teniendo_tiempo_extra_prohibido():
    sabado = 5
    r = semana(
        LUN_2027, {**exacto(PROGRAMA_40), sabado: [(8, 16)]}, PROGRAMA_40,
        descansos=(sabado, DOMINGO), fecha_nacimiento=date(2009, 6, 1),
    )
    dia = LUN_2027 + timedelta(days=sabado)
    assert any(a.dia_logico == dia and "extra" in a.sujeto for a in con_codigo(r, "AL13"))
