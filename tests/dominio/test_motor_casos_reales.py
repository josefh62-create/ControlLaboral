"""Casos extremo a extremo de `calcular_semana` (T7): checadas de dos empresas en la misma semana y vigilantes.

Datos sinteticos. Vigilantes (propietario, 28/11/2026): turnos fijos de 12 h, 4 turnos y 3 dias de descanso por
semana (48 h), de dia y de noche; comida computable (art. 64) cuando no pueden salir del lugar. Extra semanal
esperada 2027-2030: 2/4/6/8 h, repartida hacia atras turno por turno sin pasar 4 h/dia (Q-O, 28/11/2026)."""
from dataclasses import replace
from datetime import date, datetime, timedelta

import pytest

from Dominio.checadas import Checada
from Dominio.horarios import DescansoHorario, DiaHorario, Horario
from Dominio.modelos import Vigencia
from Dominio.motor_jornada import ESTADO_CALCULADO, calcular_semana
from Dominio.tiempo import Intervalo
from Dominio.tramos_extra import CAT_DOBLE, CAT_PENDIENTE, CAT_TRIPLE
from _entradas_motor import BASE, CDMX, H, M, entrada, t
from _semanas_extra import LUN_2027, LUN_2028, LUN_2029, LUN_2030


def ck(lunes, d, x, reloj, empresa, sentido=None):
    s = t(lunes + timedelta(days=d), x)
    return Checada(f"{reloj}-{s}", datetime.fromtimestamp(s, tz=CDMX), reloj, empresa, sentido)


def con_codigo(r, codigo):
    return [a for a in r.alertas if a.codigo == codigo]


# --- Dos empresas en la misma semana (plan 5.1-4, RE03, P-45) -----------------------------------------------------

PROGRAMA_MULTI = {d: [(7, 16)] for d in range(4)}


def _semana_multiempresa():
    c = LUN_2027
    checadas = [
        # lunes: sale de CATAB y entra a AEI 30 min despues (traslado dentro del maximo de 60 min)
        ck(c, 0, 7, "R-CAT", "CATAB"), ck(c, 0, 11, "R-CAT", "CATAB"), ck(c, 0, (11, 30), "R-AEI", "AEI"), ck(c, 0, 16, "R-AEI", "AEI"),
        # martes: entra en el reloj de CATAB y sale en el de AEI (una sola jornada)
        ck(c, 1, 7, "R-CAT", "CATAB"), ck(c, 1, 16, "R-AEI", "AEI"),
        # miercoles: hueco de 90 min entre empresas (excede el maximo de traslado)
        ck(c, 2, 7, "R-CAT", "CATAB"), ck(c, 2, 11, "R-CAT", "CATAB"), ck(c, 2, (12, 30), "R-AEI", "AEI"), ck(c, 2, 16, "R-AEI", "AEI"),
        # jueves: dos relojes con sentido declarado cuyos intervalos se encimen (08-12 en AEI, 11-13 en CATAB)
        ck(c, 3, 8, "R-AEI", "AEI", "entrada"), ck(c, 3, 12, "R-AEI", "AEI", "salida"),
        ck(c, 3, 11, "R-CAT", "CATAB", "entrada"), ck(c, 3, 13, "R-CAT", "CATAB", "salida"),
    ]
    return calcular_semana(entrada(LUN_2027, {}, PROGRAMA_MULTI, checadas=checadas))


def _horas(r, dia, **filtros):
    return sum(
        p.intervalo.duracion for p in r.efectivo.piezas
        if p.dia_logico == LUN_2027 + timedelta(days=dia) and all(getattr(p, k) == v for k, v in filtros.items())
    ) / H


def test_traslado_entre_empresas_cuenta_como_tiempo_efectivo_atribuido_a_la_empresa_destino():
    r = _semana_multiempresa()
    assert _horas(r, 0, empresa="CATAB") == 4 and _horas(r, 0, empresa="AEI") == 5  # 4 h de reloj AEI + 30 min de traslado
    assert _horas(r, 0, origen="traslado", empresa="AEI") == 0.5 and _horas(r, 0) == 9


def test_una_jornada_que_empieza_en_el_reloj_de_una_empresa_y_termina_en_el_de_otra_es_un_solo_intervalo():
    r = _semana_multiempresa()
    assert _horas(r, 1) == 9 and _horas(r, 1, empresa="CATAB") == 9  # la empresa es la del reloj de entrada


def test_un_hueco_mayor_al_maximo_de_traslado_no_se_computa_y_queda_para_revision_con_al10():
    r = _semana_multiempresa()
    assert _horas(r, 2) == 7.5  # 4 h + 3 h 30 min; los 90 min del hueco no se cuentan ni se pierden de vista
    tipos = {i.tipo for i in r.emparejamiento.incidencias}
    assert "traslado_excedido" in tipos
    assert any(a.codigo == "AL10" and a.sujeto.startswith("traslado_excedido:") for a in r.alertas)


def test_intervalos_encimados_de_dos_relojes_no_cuentan_dos_veces_el_mismo_segundo():
    r = _semana_multiempresa()
    assert _horas(r, 3) == 5  # union 08:00-13:00, no 6 h
    assert _horas(r, 3, empresa="AEI") == 4 and _horas(r, 3, empresa="CATAB") == 1
    assert any(a.codigo == "AL10" and a.sujeto.startswith("traslape:") for a in r.alertas)


def test_la_semana_multiempresa_suma_contra_un_solo_tope_sin_violar_invariantes():
    r = _semana_multiempresa()
    assert r.estado == ESTADO_CALCULADO and r.invariantes == () and r.motivos == ()
    assert r.confirmado_s == int((9 + 9 + 7.5 + 5) * H) and r.extra_s == 0  # CATAB y AEI acumulan juntas
    assert {c.segmento.empresa for c in r.extra.segmentos} == {"AEI", "CATAB"}  # cada segmento conserva su empresa


def test_las_alertas_de_la_semana_multiempresa_quedan_dedupicadas_y_no_bloquean():
    r = _semana_multiempresa()
    assert not r.bloquea_cierre and len({(a.codigo, a.sujeto, a.dia_logico) for a in r.alertas}) == len(r.alertas)


# --- Vigilantes: turnos fijos de 12 h, 4 turnos + 3 descansos por semana (48 h) -------------------------------------------

def _horario_vigilante(noche, computable=True, empresa="AEI"):
    if noche:  # 19:00-07:00 del dia siguiente; comida 01:00-01:30
        intervalo, comida, regimen = Intervalo(19 * H, 31 * H), Intervalo(25 * H, 25 * H + 30 * M), "nocturna"
    else:  # 07:00-19:00; comida 13:00-13:30
        intervalo, comida, regimen = Intervalo(7 * H, 19 * H), Intervalo(13 * H, 13 * H + 30 * M), "diurna"
    dia = DiaHorario((intervalo,), (DescansoHorario(comida, computable, "art. 64" if computable else "art. 63"),))
    return Horario("VIG", Vigencia(date(2026, 1, 1)), regimen, "America/Mexico_City", {d: dia for d in range(4)},
                   frozenset({4, 5, 6}), empresa, "acuerdo art. 58")


def _turnos(noche, salir_a_comer=False):
    if noche:
        return {d: ([((19, 0), (25, 0)), ((25, 30), (31, 0))] if salir_a_comer else [((19, 0), (31, 0))]) for d in range(4)}
    return {d: ([(7, 13), ((13, 30), 19)] if salir_a_comer else [(7, 19)]) for d in range(4)}


def _vigilante(lunes, noche, **kw):
    kw.setdefault("salir_a_comer", False)
    salir = kw.pop("salir_a_comer")
    return calcular_semana(entrada(lunes, _turnos(noche, salir), horarios=[_horario_vigilante(noche, **kw)]))


LUNES = {2027: LUN_2027, 2028: LUN_2028, 2029: LUN_2029, 2030: LUN_2030}
EXTRA_ESPERADA = {2027: 2, 2028: 4, 2029: 6, 2030: 8}  # propietario 28/11/2026: 48 h menos el tope de cada anio


@pytest.mark.parametrize("noche", [False, True], ids=["dia", "noche"])
@pytest.mark.parametrize("anio", sorted(LUNES))
def test_vigilante_de_48_h_genera_la_extra_semanal_esperada_por_anio(anio, noche):
    r = _vigilante(LUNES[anio], noche)
    assert r.estado == ESTADO_CALCULADO and r.invariantes == () and r.motivos == ()
    assert r.confirmado_s == 48 * H and r.extra_s == EXTRA_ESPERADA[anio] * H
    assert r.ordinario_s == (48 - EXTRA_ESPERADA[anio]) * H and r.por_clasificar_s == 0


@pytest.mark.parametrize("anio", sorted(LUNES))
def test_vigilante_de_dia_la_comida_computable_art_64_cuenta_aunque_salga_a_checar(anio):
    r = _vigilante(LUNES[anio], False, salir_a_comer=True)
    assert r.confirmado_s == 48 * H and r.extra_s == EXTRA_ESPERADA[anio] * H  # los 30 min de comida son tiempo efectivo
    assert r.estado == ESTADO_CALCULADO and r.invariantes == ()
    # Q-P: la ventana de duplicados es de 10 min, asi que una comida de 30 min en el mismo reloj no genera AL10.
    assert [a for a in r.alertas if a.codigo == "AL10"] == []


@pytest.mark.parametrize("anio", sorted(LUNES))
def test_vigilante_de_noche_que_checa_la_comida_no_pierde_tiempo(anio):
    r = _vigilante(LUNES[anio], True, salir_a_comer=True)
    assert r.confirmado_s == 48 * H and r.extra_s == EXTRA_ESPERADA[anio] * H
    assert [a for a in r.alertas if a.codigo == "AL10"] == []


def test_vigilante_si_la_comida_no_fuera_computable_restaria_30_min_por_turno():
    r = _vigilante(LUN_2027, False, salir_a_comer=True, computable=False)
    assert r.confirmado_s == 46 * H and r.extra_s == 0  # 4 x 11 h 30 min: contraste con el art. 64


def test_vigilante_alertas_de_los_turnos_de_12_h():
    r = _vigilante(LUN_2027, False)
    codigos = {(a.codigo, a.sujeto) for a in r.alertas}
    assert ("AL15", "") in codigos and ("AL02", "") in codigos  # horario de 48 h sobre el tope de 46 h
    assert {s for c, s in codigos if c == "AL07"} == {"total_diario_alcanzado"}  # 12 h exactas por turno
    assert not r.bloquea_cierre


def test_vigilante_noche_cruza_la_medianoche_con_jornada_logica_y_sin_duplicar_minutos():
    r = _vigilante(LUN_2027, True)
    assert {c.segmento.dia_logico for c in r.extra.segmentos} == {LUN_2027 + timedelta(days=d) for d in range(4)}
    assert any(c.segmento.fecha_real != c.segmento.dia_logico for c in r.extra.segmentos)  # parte en fecha real siguiente
    assert r.confirmado_s == 48 * H and not r.otras_semanas  # el turno del jueves termina el viernes: misma semana


# --- Q-O (propietario, 28/11/2026): la extra se reparte hacia atras, turno por turno, sin pasar 4 h/dia ---------------

def _fuera_de_distribucion(r):
    return r.extra.total_s(CAT_PENDIENTE) / H


def _extra_por_dia(r):
    por_dia = {}
    for c in r.extra.segmentos:
        if c.categoria in (CAT_DOBLE, CAT_TRIPLE, CAT_PENDIENTE):
            d = c.segmento.dia_logico
            por_dia[d] = por_dia.get(d, 0) + c.segmento.intervalo.duracion
    return {d: v / H for d, v in por_dia.items()}


@pytest.mark.parametrize("noche", [False, True], ids=["dia", "noche"])
@pytest.mark.parametrize("anio", sorted(LUNES))
def test_q_o_ningun_minuto_de_los_turnos_fijos_queda_fuera_de_la_distribucion_art_66(anio, noche):
    r = _vigilante(LUNES[anio], noche)
    assert _fuera_de_distribucion(r) == 0 and r.extra.total_s(CAT_TRIPLE) == 0
    assert r.extra.total_s(CAT_DOBLE) / H == EXTRA_ESPERADA[anio]
    assert not [a for a in r.alertas if a.codigo == "AL05"]


@pytest.mark.parametrize("noche", [False, True], ids=["dia", "noche"])
def test_q_o_la_extra_se_coloca_del_ultimo_turno_hacia_atras_con_4_h_por_turno(noche):
    esperado = {2027: [2], 2028: [4], 2029: [4, 2], 2030: [4, 4]}  # del ultimo turno hacia el primero
    for anio, horas in esperado.items():
        lunes = LUNES[anio]
        r = _vigilante(lunes, noche)
        turnos_atras = [_extra_por_dia(r).get(lunes + timedelta(days=d), 0) for d in (3, 2, 1, 0)]
        assert turnos_atras == horas + [0] * (4 - len(horas)), anio


def test_t2_vigilante_de_noche_con_comida_de_8_min_en_el_mismo_reloj_no_pierde_tiempo():
    # 8 min < ventana de duplicados (10 min): antes la paridad por fecha local descartaba el regreso del ultimo turno
    turnos = {d: [((19, 0), (25, 0)), ((25, 8), (31, 0))] for d in range(4)}
    r = calcular_semana(entrada(LUN_2027, turnos, horarios=[_horario_vigilante(True)]))
    assert r.confirmado_s == 48 * H  # los 8 min del hueco entran por el descanso computable (art. 64)
    assert not [i for i in r.emparejamiento.incidencias if i.tipo == "impar"]
    assert not [m for m in r.marcadas if "posible_duplicado" in m.marcas]
