"""E1-T11: acumuladores independientes de tiempo (solicitud del propietario, 02/12/2026).

Cuatro acumuladores, cada uno con su propio total para poder cambiar una regla sin rediseñar los demas:
(1) extra por pago art. 66 (`extra_s`), (2) horas de festivo trabajadas (`festivo_trabajado_s`), (3) horas de
descanso semanal trabajadas (`descanso_semanal_trabajado_s`) y (4) tiempo efectivo total (`confirmado_s`).
(2) y (3) son VISTAS por etiqueta de la categoria T10 `extra_descanso_festivo`: si un festivo cae en el descanso
semanal del trabajador (`festivo_en_descanso_s`), esos segundos aparecen en ambas vistas y una sola vez en la
categoria y en el total. Invariante: festivo + descanso - traslape == `descanso_trabajado_s`, por dia y semana.
Sin regla legal nueva; datos sinteticos."""
import random
from dataclasses import replace
from datetime import date, timedelta

import pytest

from Dominio.invariantes import INV_ACUMULADORES_INDEPENDIENTES, verificar_equivalencia, verificar_invariantes
from Dominio.motor_jornada import calcular_semana
from Dominio.tramos_extra import CAT_DESCANSO_TRABAJADO, CAT_ORDINARIO
from _entradas_motor import H, entrada, horario
from _semanas_extra import CALENDARIOS, LUN_2027, PROGRAMA_40, PROGRAMA_46

DOMINGO = 6
MIERCOLES = LUN_2027 + timedelta(days=2)
FECHA_DOMINGO = LUN_2027 + timedelta(days=DOMINGO)


def con_festivo(*fechas):
    return tuple(
        replace(c, descansos_obligatorios=frozenset(f for f in fechas if f.year == c.anio)) for c in CALENDARIOS
    )


def semana(trabajado, programa, *, descansos=(DOMINGO,), regimen="diurna", **kw):
    horarios = [horario(programa, regimen, descansos_semanales=frozenset(descansos))]
    return calcular_semana(entrada(LUN_2027, trabajado, programa, horarios=horarios, **kw))


def exacto(programa):
    return {d: list(p) for d, p in programa.items()}


def vistas(r):
    return (r.festivo_trabajado_s, r.descanso_semanal_trabajado_s, r.festivo_en_descanso_s, r.descanso_trabajado_s)


def test_solo_festivo_trabajado_llena_la_vista_de_festivo():
    r = semana(exacto(PROGRAMA_40), PROGRAMA_40, calendarios=con_festivo(MIERCOLES))
    assert vistas(r) == (8 * H, 0, 0, 8 * H)
    dia = next(d for d in r.extra.dias if d.dia_logico == MIERCOLES)
    assert (dia.festivo_trabajado_s, dia.descanso_semanal_trabajado_s, dia.festivo_en_descanso_s) == (8 * H, 0, 0)
    assert r.invariantes == ()


def test_solo_descanso_semanal_trabajado_llena_la_vista_de_descanso():
    r = semana({**exacto(PROGRAMA_40), DOMINGO: [(8, 16)]}, PROGRAMA_40)
    assert vistas(r) == (0, 8 * H, 0, 8 * H)
    dia = next(d for d in r.extra.dias if d.dia_logico == FECHA_DOMINGO)
    assert (dia.festivo_trabajado_s, dia.descanso_semanal_trabajado_s, dia.festivo_en_descanso_s) == (0, 8 * H, 0)
    assert r.invariantes == ()


def test_festivo_en_descanso_semanal_aparece_en_ambas_vistas_y_una_vez_en_la_categoria_y_el_total():
    r = semana(
        {**exacto(PROGRAMA_40), DOMINGO: [(8, 16)]}, PROGRAMA_40, calendarios=con_festivo(FECHA_DOMINGO),
    )
    assert vistas(r) == (8 * H, 8 * H, 8 * H, 8 * H)
    assert r.extra.total_s(CAT_DESCANSO_TRABAJADO) == 8 * H and r.confirmado_s == 48 * H
    assert r.extra_s == 0 and r.extra.extra_total_s == 8 * H  # las vistas no se suman otra vez
    dia = next(d for d in r.extra.dias if d.dia_logico == FECHA_DOMINGO)
    assert dia.descanso_trabajado_s == 8 * H and dia.total_s == 8 * H
    assert r.invariantes == ()


def test_festivo_y_descanso_en_dias_distintos_suman_en_la_categoria_sin_traslape():
    r = semana(
        {**exacto(PROGRAMA_40), DOMINGO: [(8, 16)]}, PROGRAMA_40, calendarios=con_festivo(MIERCOLES),
    )
    assert vistas(r) == (8 * H, 8 * H, 0, 16 * H)
    assert r.invariantes == ()


def test_turno_nocturno_que_cruza_la_medianoche_hacia_un_festivo_solo_cuenta_lo_festivo_en_su_vista():
    # Martes 22:00 -> miercoles 05:00; el miercoles (fecha real) es festivo: 5 h festivas, 2 h ordinarias.
    r = semana({1: [(22, 29)]}, {1: [(22, 29)]}, regimen="nocturna", calendarios=con_festivo(MIERCOLES))
    assert r.extra.total_s(CAT_ORDINARIO) == 2 * H
    assert vistas(r) == (5 * H, 0, 0, 5 * H)
    dia = next(d for d in r.extra.dias if d.dia_logico == MIERCOLES - timedelta(days=1))
    assert (dia.festivo_trabajado_s, dia.descanso_trabajado_s) == (5 * H, 5 * H)
    assert r.invariantes == ()


def test_festivo_en_descanso_con_turno_nocturno_que_cruza_a_un_festivo_en_descanso_cuenta_el_traslape_exacto():
    # Sabado 22:00 -> domingo 05:00, el domingo es descanso semanal Y festivo: dia logico sabado.
    sabado = LUN_2027 + timedelta(days=5)
    r = semana(
        {5: [(22, 29)]}, {5: [(22, 29)]}, descansos=(DOMINGO,), regimen="nocturna", calendarios=con_festivo(FECHA_DOMINGO),
    )
    assert r.festivo_trabajado_s == 5 * H and r.festivo_en_descanso_s == r.descanso_semanal_trabajado_s
    assert r.festivo_trabajado_s + r.descanso_semanal_trabajado_s - r.festivo_en_descanso_s == r.descanso_trabajado_s
    assert sabado in {d.dia_logico for d in r.extra.dias} and r.invariantes == ()


@pytest.mark.parametrize("semilla", range(5))
def test_permutar_la_entrada_no_cambia_las_vistas(semilla):
    base = entrada(
        LUN_2027, {**exacto(PROGRAMA_46), DOMINGO: [(8, 16)]}, PROGRAMA_46,
        calendarios=con_festivo(MIERCOLES, FECHA_DOMINGO),
        horarios=[horario(PROGRAMA_46, "diurna", descansos_semanales=frozenset({DOMINGO}))],
    )
    rng = random.Random(semilla)
    resultados = [calcular_semana(base)]
    for _ in range(3):
        campos = {k: tuple(rng.sample(list(getattr(base, k)), len(getattr(base, k)))) for k in ("checadas", "versiones", "calendarios")}
        resultados.append(calcular_semana(replace(base, **campos)))
    assert verificar_equivalencia(resultados) == ()
    assert all(vistas(r) == (16 * H, 8 * H, 8 * H, 16 * H) and r.invariantes == () for r in resultados)


def test_los_numeros_de_t10_no_cambian_con_las_vistas():
    r = semana({**exacto(PROGRAMA_40), DOMINGO: [(8, 16)]}, PROGRAMA_40)
    assert (r.ordinario_s, r.extra_s, r.descanso_trabajado_s, r.extra.extra_total_s, r.confirmado_s) == (
        40 * H, 0, 8 * H, 8 * H, 48 * H,
    )
    assert r.extra.total_s(CAT_ORDINARIO) == 40 * H


def test_el_invariante_detecta_vistas_que_no_cuadran_con_la_categoria():
    r = semana({**exacto(PROGRAMA_40), DOMINGO: [(8, 16)]}, PROGRAMA_40)
    dias = tuple(replace(d, festivo_trabajado_s=H) if d.descanso_trabajado_s else d for d in r.extra.dias)
    malo = replace(r.extra, dias=dias)
    assert [v.codigo for v in verificar_invariantes(malo)].count(INV_ACUMULADORES_INDEPENDIENTES) == 1
    assert verificar_invariantes(r.extra) == ()
