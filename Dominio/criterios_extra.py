# -*- coding: utf-8 -*-
"""Criterio de inicio de extra (doc. 03 8.2 pasos 9 y 10; plan 5.2; decision del propietario Q05).

`CriterioExtra` es un Protocol; cada criterio se registra por codigo en `CRITERIOS`. Si el
reglamento STPS o el asesor laboral cambian el criterio, se agrega otra implementacion y una version
de parametro, sin tocar el resto (plan 5.2-4). Hoy existe `semanal_con_acuerdo`:

1. Cuanto: extra semanal = max(0, tiempo efectivo CONFIRMADO de la semana - tope ordinario semanal
   vigente). Los dias cortos compensan a los largos dentro de la misma semana.
2. Donde: solo en segmentos de exceso diario (trabajo confirmado fuera del horario del dia, incluido el
   de dias sin horario), los MAS RECIENTES primero: el exceso mas antiguo compensa faltantes. Un segmento
   se divide exactamente: la extra son sus ultimos segundos. Si la extra supera todo el exceso (solo ocurre
   cuando el horario acordado rebasa el tope), el remanente se asigna a los ultimos minutos programados de
   la semana, en orden cronologico inverso, con la alerta AL15. El tiempo nunca se pierde ni se bloquea.
   Q-O (28/11/2026): ese remanente se reparte turno por turno hacia atras sin pasar el tope diario del art. 66 ni
   sus dias por semana (`resolver_vigente`); lo que no cabe va al final y `tramos_extra` lo marca pendiente + AL05.
3. Descanso semanal y descanso obligatorio trabajados (decision del propietario, 02/12/2026; LFT arts. 73 y 75;
   por validar con el asesor laboral): TODO el tiempo confirmado con la etiqueta `descanso_semanal_trabajado`
   (por dia logico) o `descanso_obligatorio_trabajado` (por fecha real) se separa ANTES de sumar contra el tope
   semanal y de repartir la extra: es la pieza `DESCANSO_TRABAJADO` (categoria propia de extra). No cuenta para
   el tope ordinario, no compensa faltantes, no consume limites del art. 66 y no se parte en doble/triple.
   Queda resuelta tambien en la semana de transicion y cuando el tope semanal no se puede resolver. El dia de
   empresa, el domingo comun y los dias no programados NO entran: siguen como antes.
4. Lo que el criterio no puede decidir (tope semanal faltante, ambiguo, semana sin resolver) NO se inventa. La
   semana de transicion (el tope cambia dentro de la semana, P-34) se trata segun la politica versionada
   `POLITICA_SEMANA_TRANSICION` (Q-F): acotada (tope menor = extra posible, sobre el tope mayor = segura, franja
   intermedia pendiente) o pendiente total; sin politica o con un valor desconocido, pendiente total. Lo pendiente
   no se inventa: queda `pendiente` de clasificacion, la semana
   `provisional` con AL12 y la evidencia intacta (plan 8; doc. 03 8.2).

El tope sale siempre de `resolver_vigente` (nunca de una constante). Aqui no se reparten tramos
doble/triple: eso es de `tramos_extra`.
"""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Protocol, runtime_checkable

from Dominio import normatividad as n
from Dominio.calendario import AL12
from Dominio.horarios import _ERRORES_DE_CONFIGURACION, AL15, CONFIRMADO, _motivo_de
from Dominio.modelos import ORIGEN_PATRONAL, Vigencia
from Dominio.normatividad import resolver_vigente
from Dominio.segmentacion import CLASE_DENTRO, JornadaClasificada, ResultadoSegmentacion, Segmento
from Dominio.tiempo import Intervalo

CODIGO_SEMANAL_CON_ACUERDO = "semanal_con_acuerdo"

# Tipo de cada pieza confirmada tras aplicar el criterio.
ORDINARIO = "ordinario"
EXTRA = "extra"  # extra asignada: `tramos_extra` la reparte en doble/triple
PENDIENTE = "pendiente_clasificacion"  # el criterio no pudo decidirla: se conserva y se alerta
DESCANSO_TRABAJADO = "descanso_trabajado"  # descanso semanal / obligatorio trabajado: extra de categoria propia

# Etiquetas de `clasificar_dia` que lo vuelven DESCANSO_TRABAJADO (no incluye dia de empresa ni domingo comun).
ETIQUETAS_DESCANSO_TRABAJADO = frozenset({"descanso_semanal_trabajado", "descanso_obligatorio_trabajado"})

# De donde sale una pieza de extra.
ORIGEN_EXCESO = "exceso_diario"
ORIGEN_REMANENTE = "remanente_programado"

MOTIVO_SEMANA_SIN_RESOLVER = "semana_sin_resolver"
MOTIVO_TRANSICION = f"semana_transicion:{n.ORDINARIA_SEMANAL_S}"


class CriterioDesconocido(LookupError):
    """Codigo de criterio no registrado: no se sustituye por otro en silencio."""


@dataclass(frozen=True)
class PiezaAsignada:
    segmento: Segmento  # el segmento original, o la parte exacta de el que corresponde al tipo
    tipo: str
    origen: str | None = None  # solo para EXTRA
    motivo: str | None = None  # solo para PENDIENTE


@dataclass(frozen=True)
class AsignacionSemana:
    semana: Vigencia | None
    criterio: str
    piezas: tuple[PiezaAsignada, ...]  # solo tiempo confirmado, en orden cronologico
    no_confirmados: tuple[Segmento, ...]  # pendiente / no laborado / descanso no computable: intactos
    jornadas: tuple[JornadaClasificada, ...] = ()
    tope_semanal_s: int | None = None  # None si falta, es ambiguo o cambia dentro de la semana
    provisional: bool = False
    alertas: tuple[str, ...] = ()
    motivos: tuple[str, ...] = ()

    def total_s(self, tipo: str) -> int:
        return sum(p.segmento.intervalo.duracion for p in self.piezas if p.tipo == tipo)

    @property
    def confirmado_s(self) -> int:
        return sum(p.segmento.intervalo.duracion for p in self.piezas)

    @property
    def ordinario_s(self) -> int:
        return self.total_s(ORDINARIO)

    @property
    def extra_s(self) -> int:
        return self.total_s(EXTRA)

    @property
    def pendiente_s(self) -> int:
        return self.total_s(PENDIENTE)

    @property
    def descanso_trabajado_s(self) -> int:
        return self.total_s(DESCANSO_TRABAJADO)


@runtime_checkable
class CriterioExtra(Protocol):
    codigo: str

    def asignar(
        self, segmentos: tuple[Segmento, ...], jornadas: tuple[JornadaClasificada, ...], versiones, semana: Vigencia | None
    ) -> AsignacionSemana:
        """Reparte el tiempo confirmado de UNA semana en ordinario / extra / pendiente."""


CRITERIOS: dict[str, CriterioExtra] = {}


def registrar_criterio(criterio: CriterioExtra) -> CriterioExtra:
    CRITERIOS[criterio.codigo] = criterio
    return criterio


def obtener_criterio(codigo: str) -> CriterioExtra:
    try:
        return CRITERIOS[codigo]
    except KeyError:
        raise CriterioDesconocido(f"criterio de extra no registrado: {codigo!r}") from None


def _clave_segmento(s: Segmento):
    return (s.intervalo.inicio, s.intervalo.fin, s.origen, s.estado, s.reloj or "", s.referencia or "")


def _topes_semanales(versiones, semana: Vigencia | None):
    """((menor, mayor), None) del tope ordinario semanal en los dias de la semana, o (None, motivo).

    Distintos valores dentro de la misma semana = semana de transicion (28/12/2026-03/01/2027): no se
    prorratea ni se elige uno; el criterio trabaja con ambos extremos.
    """
    if semana is None:
        return None, MOTIVO_SEMANA_SIN_RESOLVER
    fin = semana.hasta or semana.desde + timedelta(days=7)
    valores = set()
    dia: date = semana.desde
    while dia < fin:
        try:
            valores.add(resolver_vigente(versiones, n.ORDINARIA_SEMANAL_S, dia).valor)
        except _ERRORES_DE_CONFIGURACION as error:
            return None, _motivo_de(error)
        dia += timedelta(days=1)
    return (min(valores), max(valores)), None


def _politica_de_transicion(versiones, semana: Vigencia):
    """(politica, None) vigente al inicio de la semana, o (None, motivo): sin politica no se decide nada."""
    try:
        valor = resolver_vigente(versiones, n.POLITICA_SEMANA_TRANSICION, semana.desde, ORIGEN_PATRONAL).valor
    except _ERRORES_DE_CONFIGURACION as error:
        return None, _motivo_de(error)
    if valor not in (n.TRANSICION_ACOTADA, n.TRANSICION_PENDIENTE_TOTAL):
        return None, f"politica_invalida:{n.POLITICA_SEMANA_TRANSICION}"
    return valor, None


def _asignar_de_atras(confirmados, indices, restante, tomado, origen) -> int:
    """Toma `restante` segundos de los segmentos `indices` empezando por el mas reciente; devuelve lo que sobra."""
    for i in reversed(indices):
        if restante <= 0:
            break
        tomo = min(restante, confirmados[i].intervalo.duracion)
        tomado[i] = (tomo, origen)
        restante -= tomo
    return restante


def _cupos_art66(versiones, segmento: Segmento):
    """(tope diario, dias por semana) del art. 66 en la fecha del segmento, o None si no se pueden resolver."""
    try:
        return (
            resolver_vigente(versiones, n.ART66_DIARIO_S, segmento.fecha_real).valor,
            resolver_vigente(versiones, n.ART66_DIAS_SEMANA, segmento.fecha_real).valor,
        )
    except _ERRORES_DE_CONFIGURACION:
        return None


def _remanente_hacia_atras(confirmados, programados, restante, tomado, uso_dia, versiones) -> int:
    """Reparte el remanente turno por turno, del ultimo al primero, sin pasar el tope diario del art. 66 (Q-O).

    Llena el ultimo dia programado hasta su tope, luego el anterior, y asi sucesivamente, sin abrir mas dias con
    extra que los permitidos por semana. El tope sale de la norma versionada (`resolver_vigente`). Un segmento sin
    tope resoluble se deja para la segunda pasada. Devuelve lo que no cupo.
    """
    for i in reversed(programados):
        if restante <= 0:
            break
        s = confirmados[i]
        cupos = _cupos_art66(versiones, s)
        if cupos is None:
            continue
        tope_dia, dias_max = cupos
        dia = s.dia_logico
        if uso_dia.get(dia, 0) == 0 and sum(1 for v in uso_dia.values() if v > 0) >= dias_max:
            continue
        propio = tomado.get(i, (0, ORIGEN_REMANENTE))[0]
        tomo = min(restante, s.intervalo.duracion - propio, tope_dia - uso_dia.get(dia, 0))
        if tomo <= 0:
            continue
        tomado[i] = (propio + tomo, ORIGEN_REMANENTE)
        uso_dia[dia] = uso_dia.get(dia, 0) + tomo
        restante -= tomo
    return restante


def _repartir(confirmados: list[Segmento], extra_s: int, versiones=()):
    """Piezas cronologicas: la extra va al exceso mas reciente y el remanente a lo programado, hacia atras.

    Remanente (Q-O, decision del propietario 28/11/2026; regla por validar con el asesor laboral): se reparte
    del ultimo turno hacia el primero sin pasar el tope diario del art. 66 ni sus dias por semana. Solo lo que
    todavia no cabe se asigna a los ultimos minutos programados (primero las horas finales) para que
    `tramos_extra` lo marque pendiente de clasificacion con AL05: el tiempo nunca se pierde.
    """
    excesos = [i for i, s in enumerate(confirmados) if s.clase != CLASE_DENTRO]
    programados = [i for i, s in enumerate(confirmados) if s.clase == CLASE_DENTRO]
    tomado: dict[int, tuple[int, str]] = {}
    sobrante = _asignar_de_atras(confirmados, excesos, extra_s, tomado, ORIGEN_EXCESO)
    uso_dia: dict = {}
    for i, (tomo, _) in tomado.items():
        uso_dia[confirmados[i].dia_logico] = uso_dia.get(confirmados[i].dia_logico, 0) + tomo
    sobrante = _remanente_hacia_atras(confirmados, programados, sobrante, tomado, uso_dia, versiones)
    for i in reversed(programados):  # lo que no cabe: a lo programado mas tardio que siga libre
        if sobrante <= 0:
            break
        propio = tomado.get(i, (0, ORIGEN_REMANENTE))[0]
        tomo = min(sobrante, confirmados[i].intervalo.duracion - propio)
        if tomo > 0:
            tomado[i] = (propio + tomo, ORIGEN_REMANENTE)
            sobrante -= tomo
    piezas = []
    for i, s in enumerate(confirmados):
        if i not in tomado:
            piezas.append(PiezaAsignada(s, ORDINARIO))
            continue
        tomo, origen = tomado[i]
        corte = s.intervalo.fin - tomo
        if corte > s.intervalo.inicio:
            piezas.append(PiezaAsignada(replace(s, intervalo=Intervalo(s.intervalo.inicio, corte)), ORDINARIO))
        piezas.append(PiezaAsignada(replace(s, intervalo=Intervalo(corte, s.intervalo.fin)), EXTRA, origen))
    return piezas, any(origen == ORIGEN_REMANENTE for _, origen in tomado.values())


def _pendiente_los_primeros(piezas: list[PiezaAsignada], segundos: int, motivo: str) -> list[PiezaAsignada]:
    """Las `segundos` mas antiguas de la extra pasan a pendiente (division exacta)."""
    resultado = []
    for p in piezas:
        if p.tipo != EXTRA or segundos <= 0:
            resultado.append(p)
            continue
        duracion = p.segmento.intervalo.duracion
        toma = min(segundos, duracion)
        segundos -= toma
        corte = p.segmento.intervalo.inicio + toma
        s = p.segmento
        resultado.append(PiezaAsignada(replace(s, intervalo=Intervalo(s.intervalo.inicio, corte)), PENDIENTE, None, motivo))
        if toma < duracion:
            resultado.append(replace(p, segmento=replace(s, intervalo=Intervalo(corte, s.intervalo.fin))))
    return resultado


class SemanalConAcuerdo:
    """Criterio por defecto desde 2027 (decision del propietario 24/11/2026; plan 5.2)."""

    codigo = CODIGO_SEMANAL_CON_ACUERDO

    def asignar(self, segmentos, jornadas, versiones, semana) -> AsignacionSemana:
        ordenados = sorted(segmentos, key=_clave_segmento)
        todos_confirmados = [s for s in ordenados if s.estado == CONFIRMADO]
        confirmados = [s for s in todos_confirmados if not s.etiquetas & ETIQUETAS_DESCANSO_TRABAJADO]
        descanso = [PiezaAsignada(s, DESCANSO_TRABAJADO) for s in todos_confirmados if s.etiquetas & ETIQUETAS_DESCANSO_TRABAJADO]
        no_confirmados = tuple(s for s in ordenados if s.estado != CONFIRMADO)
        motivos = {m for s in ordenados for m in s.motivos}
        topes, motivo = _topes_semanales(versiones, semana)
        alertas: set[str] = set()
        if topes is not None and topes[0] != topes[1]:  # transicion: la politica versionada decide como se trata
            politica, motivo_politica = _politica_de_transicion(versiones, semana)
            if politica != n.TRANSICION_ACOTADA:
                topes, motivo = None, MOTIVO_TRANSICION
                if motivo_politica:
                    motivos.add(motivo_politica)
        if topes is None:
            motivos.add(motivo)
            piezas = [PiezaAsignada(s, PENDIENTE, None, motivo) for s in confirmados]
            tope = None
        else:
            menor, mayor = topes
            total = sum(s.intervalo.duracion for s in confirmados)
            piezas, uso_remanente = _repartir(confirmados, max(0, total - menor), versiones)
            if uso_remanente:
                alertas.add(AL15)
            if menor != mayor:  # transicion: la extra segura es la mas reciente; el resto espera criterio
                motivos.add(MOTIVO_TRANSICION)
                banda = max(0, total - menor) - max(0, total - mayor)
                piezas = _pendiente_los_primeros(piezas, banda, MOTIVO_TRANSICION)
            tope = mayor if menor == mayor else None
        piezas = sorted([*piezas, *descanso], key=lambda p: (p.segmento.intervalo.inicio, p.segmento.intervalo.fin))
        if motivos:
            alertas.add(AL12)
        return AsignacionSemana(
            semana, self.codigo, tuple(piezas), no_confirmados, tuple(jornadas), tope, bool(motivos),
            tuple(sorted(alertas)), tuple(sorted(motivos)),
        )


registrar_criterio(SemanalConAcuerdo())


def asignar_extra(
    segmentacion: ResultadoSegmentacion, versiones, criterio: str = CODIGO_SEMANAL_CON_ACUERDO
) -> tuple[AsignacionSemana, ...]:
    """Aplica el criterio registrado a cada semana laboral de la segmentacion (una asignacion por semana).

    Los segmentos sin semana resuelta forman su propio grupo: el criterio los deja pendientes.
    """
    aplicar = obtener_criterio(criterio)
    grupos: dict[Vigencia | None, list[Segmento]] = {}
    for s in segmentacion.segmentos:
        grupos.setdefault(s.semana, []).append(s)
    resultados = []
    for semana in sorted(grupos, key=lambda w: (w is None, w.desde if w else date.min)):
        propios = tuple(grupos[semana])  # el criterio ordena por su cuenta
        dias = {s.dia_logico for s in propios}
        jornadas = tuple(j for j in segmentacion.jornadas if j.dia_logico in dias)
        resultados.append(aplicar.asignar(propios, jornadas, versiones, semana))
    return tuple(resultados)
