"""Propiedades de `calcular_semana` con semillas fijas (`random.Random(seed)`; `hypothesis` no esta instalado).

- P-32: permutar el orden de llegada (checadas, horarios, versiones, calendarios) no cambia el resultado.
- P-31 (parte pura): repetir checadas del mismo reloj e instante, con o sin el mismo id, no cambia los totales.
- Sin segundos duplicados ni totales negativos, y las categorias suman el tiempo confirmado.
Cada semilla arma una semana sintetica distinta (anio 2026-2030, dias, comidas y salidas faltantes)."""
import random
from dataclasses import replace
from datetime import timedelta

import pytest

from Dominio.checadas import Checada
from Dominio.invariantes import verificar_equivalencia
from Dominio.motor_jornada import calcular_semana
from _entradas_motor import BASE, H, M, checadas_de, entrada, horario
from _semanas_extra import (
    LUN_2026,
    LUN_2027,
    LUN_2028,
    LUN_2029,
    LUN_2030,
    PROGRAMA_40,
    PROGRAMA_42,
    PROGRAMA_44,
    PROGRAMA_46,
    PROGRAMA_48,
)

ANIOS = ((LUN_2026, PROGRAMA_48), (LUN_2027, PROGRAMA_46), (LUN_2028, PROGRAMA_44), (LUN_2029, PROGRAMA_42), (LUN_2030, PROGRAMA_40))


def semana_aleatoria(semilla):
    """Entrada sintetica: dias trabajados al azar con comida, jornadas largas y alguna salida faltante."""
    rng = random.Random(semilla)
    lunes, programa = rng.choice(ANIOS)
    trabajado = {}
    for dia in range(7):
        if rng.random() < (0.85 if dia < 6 else 0.1):
            inicio = rng.choice([6, 7, 8, 9])
            fin = inicio + rng.choice([4, 6, 8, 9, 10, 12]) + rng.choice([0, 0.5])
            if rng.random() < 0.3 and fin - inicio >= 6:  # comida de 45 a 90 min
                comida = inicio + 3 + rng.choice([0, 1])
                regreso = comida + rng.choice([0.75, 1, 1.5])
                partes = [(inicio, comida), (regreso, fin)]
            else:
                partes = [(inicio, fin)]
            trabajado[dia] = [(_hm(a), _hm(b)) for a, b in partes]
    checadas = checadas_de(lunes, trabajado)
    if checadas and rng.random() < 0.1:  # una salida que no se checo
        checadas.pop(rng.randrange(1, len(checadas), 2) if len(checadas) > 1 else 0)
    return entrada(lunes, {}, programa, checadas=checadas, tolerancia=rng.choice([0, 10, 15]))


def _hm(horas):
    return int(horas), int(round((horas - int(horas)) * 60))


def _totales(r):
    return (r.ordinario_s, r.extra_s, r.por_clasificar_s, r.confirmado_s, r.extra.total_s("extra_doble"),
            r.extra.total_s("extra_triple"), sum(s.intervalo.duracion for s in r.extra.no_confirmados))


SEMILLAS = range(120)


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_p32_el_orden_de_llegada_no_cambia_el_resultado(semilla):
    e = semana_aleatoria(semilla)
    base = calcular_semana(e)
    rng = random.Random(10_000 + semilla)
    resultados = [base]
    for _ in range(3):
        cs, hs, vs, cals = list(e.checadas), list(e.horarios), list(e.versiones), list(e.calendarios)
        for coleccion in (cs, hs, vs, cals):
            rng.shuffle(coleccion)
        resultados.append(calcular_semana(replace(e, checadas=tuple(cs), horarios=tuple(hs), versiones=tuple(vs),
                                                  calendarios=tuple(cals))))
    assert verificar_equivalencia(resultados) == ()
    assert all(r == base for r in resultados) and len({r.huella_entradas for r in resultados}) == 1


@pytest.mark.parametrize("semilla", range(80))
def test_p31_repetir_checadas_del_mismo_reloj_e_instante_no_cambia_los_totales(semilla):
    e = semana_aleatoria(semilla)
    rng = random.Random(20_000 + semilla)
    repetidas = []
    for c in rng.sample(list(e.checadas), k=min(len(e.checadas), 3)):
        repetidas.append(replace(c))  # lote importado dos veces: mismo id
        repetidas.append(replace(c, id=c.id + "-reimportada"))  # reimportacion con otro id
    con_repetidas = replace(e, checadas=e.checadas + tuple(repetidas))
    assert _totales(calcular_semana(con_repetidas)) == _totales(calcular_semana(e))
    assert calcular_semana(con_repetidas).huella_entradas != calcular_semana(e).huella_entradas


def _intervalos(r):
    resultados = [r.extra, *r.otras_semanas]
    return sorted(
        [c.segmento.intervalo for x in resultados for c in x.segmentos] + [s.intervalo for x in resultados for s in x.no_confirmados],
        key=lambda i: (i.inicio, i.fin),
    )


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_ningun_segundo_se_cuenta_dos_veces_ni_hay_totales_negativos(semilla):
    r = calcular_semana(semana_aleatoria(semilla))
    intervalos = _intervalos(r)
    assert all(i.duracion >= 0 for i in intervalos)
    assert all(a.fin <= b.inicio for a, b in zip(intervalos, intervalos[1:])), "segmentos encimados"
    segmentos = sorted((s.intervalo for s in r.segmentacion.segmentos), key=lambda i: (i.inicio, i.fin))
    assert all(a.fin <= b.inicio for a, b in zip(segmentos, segmentos[1:]))
    assert sum(i.duracion for i in intervalos) == sum(s.intervalo.duracion for s in r.segmentacion.segmentos)
    assert r.invariantes == ()
    for x in (r.extra, *r.otras_semanas):
        assert all(min(d.ordinario_s, d.doble_s, d.triple_s, d.pendiente_s, d.por_clasificar_s, d.exceso_legal_s) >= 0 for d in x.dias)
        assert x.confirmado_s == x.total_s("ordinario") + x.extra_s + x.por_clasificar_s


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_el_estado_es_provisional_si_y_solo_si_alguna_alerta_bloquea(semilla):
    r = calcular_semana(semana_aleatoria(semilla))
    assert (r.estado == "provisional") == r.bloquea_cierre == bool(r.motivos)
    assert all(a.codigo == "AL12" for a in r.alertas if a.bloquea_cierre)


def test_la_propiedad_detecta_un_segundo_duplicado_si_el_calculo_lo_produjera():
    r = calcular_semana(semana_aleatoria(1))
    intervalos = _intervalos(r)
    assert intervalos, "la semilla 1 debe producir tiempo"
    dos_veces = sorted(intervalos + [intervalos[0]], key=lambda i: (i.inicio, i.fin))
    assert not all(a.fin <= b.inicio for a, b in zip(dos_veces, dos_veces[1:]))
