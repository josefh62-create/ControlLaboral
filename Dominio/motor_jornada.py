# -*- coding: utf-8 -*-
"""Motor de jornada: `calcular_semana(EntradaSemana) -> ResultadoSemana` (doc. 03 8.1-8.2; plan 5.1-5.4).

Compone, en una sola funcion pura, la tuberia de T1-T6: ordenar y marcar checadas, emparejar la secuencia
unificada de todos los relojes, jornada logica, intervalos efectivos, segmentacion, criterio de extra, tramos
doble/triple, alertas (consolidadas y deduplicadas), alimentos e invariantes (como datos). No lee la BD,
el sistema de archivos ni el reloj: todo entra en `EntradaSemana`.

- Estado: `calculado` o `provisional`. Es provisional si falta, es ambiguo o es invalido algun horario,
  norma, calendario o parametro (NL04, HO06, RE02): el calculo no lanza, conserva todos los datos y deja
  AL12 con el motivo. Solo AL12 bloquea el cierre de la semana (decision Q-J).
- Semana de transicion (P-34; el tope semanal cambia dentro de la semana): la trata `criterios_extra` segun la
  politica versionada `POLITICA_SEMANA_TRANSICION` (decision Q-F); aqui solo se conserva la semana integra.
- Cada resultado trae las versiones de parametros usadas (las vigentes en las fechas de la semana; las patronales
  solo de las empresas involucradas) y la huella SHA-256 canonica de la entrada (independiente del orden).
  La `version` de cada alerta es el digest de esas reglas: recalcular con las mismas reglas da las mismas claves.
- Descanso semanal / obligatorio trabajado (decision del propietario, 02/12/2026; arts. 73 y 75; por validar con el
  asesor laboral): categoria de extra aparte (`extra_descanso_festivo`). AL01 NO lo suma contra el tope ordinario y
  AL11 SI lo incluye en la extra semanal; `extra_s` conserva el sentido del art. 66.
- AL01 (solo semanal, decision del propietario 28/11/2026), AL11 (extra semanal contra el umbral patronal por empresa; sin umbral no se evalua),
  AL08 (racha de dias, incluida la de semanas previas que aporte quien llama) y AL13 (menores, si se entrega la
  fecha de nacimiento) se evaluan aqui con los evaluadores puros de `alertas.py`.
- El tiempo de otras semanas laborales que toque la jornada (turno que cruza el cierre de la semana) no se
  mezcla con la semana pedida: se conserva en `otras_semanas`, con sus propias alertas e invariantes.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from Dominio import normatividad as n
from Dominio.alertas import (
    Alerta,
    ContextoAlerta,
    alertas_de_emparejamiento,
    alertas_de_extra,
    alertas_de_infracciones,
    alertas_de_motivos,
    alertas_de_segmentacion,
    consolidar,
    evaluar_descanso_semanal,
    evaluar_proximidad_limite_ordinario,
    evaluar_umbral_interno,
)
from Dominio.alimentos import ResultadoAlimentos, derivar_alimentos
from Dominio.calendario import CalendarioAmbiguo, CalendarioAnual, calendario_del_anio
from Dominio.checadas import Checada, ChecadaMarcada, marcar_checadas, ordenar_checadas
from Dominio.criterios_extra import CODIGO_SEMANAL_CON_ACUERDO, _topes_semanales, asignar_extra, obtener_criterio
from Dominio.emparejamiento import ResultadoEmparejamiento, emparejar
from Dominio.horarios import _ERRORES_DE_CONFIGURACION, CONFIRMADO, PENDIENTE, Horario, ResultadoEfectivo, _motivo_de
from Dominio.horarios import construir_intervalos_efectivos, dia_logico_de_checada
from Dominio.huella import huella_de_dataclass, huella_sha256
from Dominio.invariantes import Violacion, verificar_invariantes
from Dominio.modelos import ORIGEN_LEGAL, ORIGEN_PATRONAL, VersionParametro, Vigencia
from Dominio.normatividad import FaltaParametro, ParametroAmbiguo, resolver_vigente
from Dominio.regimenes import MAX_FIN_DEL_DIA_S, Infraccion, TrabajoMenorProhibido, evaluar_prohibiciones, regimen_por_edad
from Dominio.segmentacion import ResultadoSegmentacion, segmentar
from Dominio.tiempo import instante_local
from Dominio.tramos_extra import (
    CAT_DESCANSO_TRABAJADO,
    CAT_DOBLE,
    CAT_PENDIENTE,
    CAT_TRIPLE,
    ResultadoExtra,
    _anticipacion_s,
    repartir_tramos,
)

VERSION_MOTOR = "1.0.0"
ESTADO_CALCULADO = "calculado"
ESTADO_PROVISIONAL = "provisional"

SUJETO_EXTRA_SEMANAL = "extra_semanal"
SUJETO_MENOR_DE_EDAD_MINIMA = "trabajo_menor_prohibido"
MOTIVO_SEMANA_INCONSISTENTE = "semana_inconsistente"

# Colecciones de la entrada que son conjuntos de datos (no secuencias): su orden no cambia la huella (P-32).
_SIN_ORDEN = frozenset({
    "checadas", "horarios", "calendarios", "versiones", "complementos", "confirmaciones", "autorizaciones",
    "dias_trabajados_previos",
})
_UN_DIA = timedelta(days=1)


@dataclass(frozen=True)
class EntradaSemana:
    """Todo lo que el calculo necesita, explicito (doc. 03 8.1).

    `semana` es la semana laboral [desde, hasta) de 7 dias; `zona` es la zona IANA del trabajador para la jornada
    logica. `checadas` son las de TODOS los relojes de la semana (con empresa y reloj de origen); `versiones`
    mezcla norma legal y politica patronal; `dias_trabajados_previos` son dias con trabajo o tiempo pendiente
    ANTERIORES a la semana (para que la racha de AL08 cruce semanas). `fecha_nacimiento` es opcional y solo se
    usa para las prohibiciones de menores (AL13).
    """

    trabajador: str
    empresa: str
    semana: Vigencia
    zona: str
    checadas: tuple[Checada, ...] = ()
    horarios: tuple[Horario, ...] = ()
    calendarios: tuple[CalendarioAnual, ...] = ()
    versiones: tuple[VersionParametro, ...] = ()
    complementos: tuple = ()
    confirmaciones: tuple = ()
    autorizaciones: tuple = ()
    dias_trabajados_previos: tuple[date, ...] = ()
    fecha_nacimiento: date | None = None
    criterio: str = CODIGO_SEMANAL_CON_ACUERDO
    instante_referencia: datetime | None = None
    umbral_desfase_s: int | None = None
    version_motor: str = VERSION_MOTOR

    def __post_init__(self):
        for campo in _SIN_ORDEN:
            object.__setattr__(self, campo, tuple(getattr(self, campo)))
        if self.semana.hasta is None or self.semana.hasta - self.semana.desde != 7 * _UN_DIA:
            raise ValueError("la semana laboral debe medir exactamente 7 dias")
        try:
            ZoneInfo(self.zona)
        except (ZoneInfoNotFoundError, ValueError, TypeError) as error:
            raise ValueError(f"zona horaria desconocida: {self.zona!r}") from error


def huella_de_entrada(entrada: EntradaSemana) -> str:
    """SHA-256 de la serializacion canonica de la entrada; no depende del orden de las colecciones."""
    return huella_de_dataclass(entrada, _SIN_ORDEN)


@dataclass(frozen=True)
class ResultadoSemana:
    trabajador: str
    empresa: str
    semana: Vigencia
    estado: str  # calculado | provisional
    extra: ResultadoExtra  # la semana pedida: segmentos clasificados, dias y pendientes
    otras_semanas: tuple[ResultadoExtra, ...]  # tiempo de la jornada que cae en otras semanas laborales
    marcadas: tuple[ChecadaMarcada, ...]  # todas las checadas, ordenadas y marcadas; ninguna se descarta
    emparejamiento: ResultadoEmparejamiento
    efectivo: ResultadoEfectivo
    segmentacion: ResultadoSegmentacion
    alimentos: ResultadoAlimentos
    alertas: tuple[Alerta, ...]  # consolidadas: una por clave de deduplicacion
    invariantes: tuple[Violacion, ...]  # violaciones del plan 5.4 como datos; vacio si cumple
    motivos: tuple[str, ...]
    versiones_usadas: tuple[VersionParametro, ...]
    horarios_usados: tuple[str, ...]
    calendarios_usados: tuple[tuple[int, bool], ...]  # (anio, confirmado)
    criterio: str
    version_motor: str
    huella_entradas: str
    huella_reglas: str

    @property
    def provisional(self) -> bool:
        return self.estado == ESTADO_PROVISIONAL

    @property
    def bloquea_cierre(self) -> bool:
        """Solo lo no resuelto (AL12) bloquea el cierre de la semana (decision Q-J, NL04)."""
        return any(a.bloquea_cierre for a in self.alertas)

    @property
    def ordinario_s(self) -> int:
        return self.extra.total_s("ordinario")

    @property
    def extra_s(self) -> int:
        return self.extra.extra_s

    @property
    def por_clasificar_s(self) -> int:
        return self.extra.por_clasificar_s

    @property
    def descanso_trabajado_s(self) -> int:
        """Extra por descanso semanal/obligatorio trabajado: categoria aparte, no incluida en `extra_s`."""
        return self.extra.descanso_trabajado_s

    @property
    def festivo_trabajado_s(self) -> int:
        """Vista: horas de descanso obligatorio trabajadas (no se suma otra vez a ningun total)."""
        return self.extra.festivo_trabajado_s

    @property
    def descanso_semanal_trabajado_s(self) -> int:
        """Vista: horas de descanso semanal trabajadas (no se suma otra vez a ningun total)."""
        return self.extra.descanso_semanal_trabajado_s

    @property
    def festivo_en_descanso_s(self) -> int:
        """Vista: festivo que coincide con el descanso semanal; esta en ambas vistas y una vez en la categoria."""
        return self.extra.festivo_en_descanso_s

    @property
    def confirmado_s(self) -> int:
        return self.extra.confirmado_s


# ---------------------------------------------------------------------------------------------------------------

def _o_pendiente(motivos: set[str], calcular, vacio):
    """Ejecuta una etapa que necesita politica versionada; si falta o es ambigua, motivo y resultado vacio."""
    try:
        return calcular()
    except (FaltaParametro, ParametroAmbiguo) as error:
        motivos.add(_motivo_de(error))
        return vacio()


def _rango_de_fechas(entrada: EntradaSemana, segmentacion: ResultadoSegmentacion) -> tuple[date, date]:
    fechas = {entrada.semana.desde, entrada.semana.hasta - _UN_DIA}
    fechas |= {c.fecha_local for c in entrada.checadas} | {s.fecha_real for s in segmentacion.segmentos}
    return min(fechas), max(fechas) + _UN_DIA


def _versiones_usadas(entrada: EntradaSemana, desde: date, hasta: date, empresas) -> tuple[VersionParametro, ...]:
    usadas = [
        v for v in entrada.versiones
        if v.vigencia.desde < hasta and (v.vigencia.hasta is None or v.vigencia.hasta > desde)
        and (v.origen == ORIGEN_LEGAL or v.empresa is None or v.empresa in empresas)
    ]
    return tuple(sorted(usadas, key=lambda v: (v.clave, v.origen, v.empresa or "", v.vigencia.desde, v.valor, v.fuente)))


def _separar_semanas(extras: tuple[ResultadoExtra, ...], entrada: EntradaSemana):
    principal = next((r for r in extras if r.semana == entrada.semana), None)
    return principal, tuple(r for r in extras if r is not principal)


def _alimentos(extras, versiones, zona, empresa) -> ResultadoAlimentos:
    derechos, motivos = [], set()
    for resultado in extras:
        r = derivar_alimentos(resultado, versiones, zona, empresa=empresa)
        derechos += r.derechos
        motivos |= set(r.motivos)
    derechos.sort(key=lambda d: (d.dia_logico, d.empresa or "", d.comida))
    return ResultadoAlimentos(tuple(derechos), tuple(sorted(motivos)))


def _edad(nacimiento: date, dia: date) -> int:
    return dia.year - nacimiento.year - ((dia.month, dia.day) < (nacimiento.month, nacimiento.day))


def _prohibiciones_de_menores(entrada: EntradaSemana, principal: ResultadoExtra, zona, ctx, motivos: set[str]):
    """AL13: prohibiciones del regimen por edad (art. 22 Bis, 175-178) de cada dia logico con tiempo confirmado."""
    por_dia = {}
    for c in principal.segmentos:
        por_dia.setdefault(c.segmento.dia_logico, []).append(c.segmento)
    resumen = {d.dia_logico: d for d in principal.dias}
    alertas = []
    for dia in sorted(por_dia):
        try:
            regimen = regimen_por_edad(_edad(entrada.fecha_nacimiento, dia), entrada.versiones, dia)
        except TrabajoMenorProhibido:
            infraccion = Infraccion(SUJETO_MENOR_DE_EDAD_MINIMA, "AL13", "LFT art. 22 Bis")
            alertas += alertas_de_infracciones((infraccion,), ctx, dia)
            continue
        except _ERRORES_DE_CONFIGURACION as error:
            motivos.add(_motivo_de(error))
            continue
        if regimen is None:
            continue
        try:
            calendario = calendario_del_anio(entrada.calendarios, dia.year)
        except CalendarioAmbiguo:
            calendario = None
        d = resumen[dia]
        fin = max(s.intervalo.fin for s in por_dia[dia]) - instante_local(dia, 0, zona)
        try:
            infracciones = evaluar_prohibiciones(
                regimen, entrada.versiones, dia,
                tiempo_extra_s=d.doble_s + d.triple_s + d.pendiente_s + d.descanso_trabajado_s,
                es_domingo=dia.weekday() == 6,
                es_descanso_obligatorio=calendario is not None and dia in calendario.descansos_obligatorios,
                fin_del_dia_s=min(fin, MAX_FIN_DEL_DIA_S),
            )
        except _ERRORES_DE_CONFIGURACION as error:
            motivos.add(_motivo_de(error))
            continue
        alertas += alertas_de_infracciones(infracciones, ctx, dia)
    return alertas


def _umbral_extra_semanal(versiones, fecha: date, empresa: str, motivos: set[str]) -> int | None:
    """Umbral interno patronal de extra semanal (Q-K): sin version no se evalua; ambiguo/invalido es motivo."""
    try:
        return resolver_vigente(versiones, n.UMBRAL_EXTRA_SEMANAL_S, fecha, ORIGEN_PATRONAL, empresa).valor
    except FaltaParametro:
        return None
    except _ERRORES_DE_CONFIGURACION as error:
        motivos.add(_motivo_de(error))
        return None


def _alertas_de_limites(entrada: EntradaSemana, principal: ResultadoExtra, ctx, motivos: set[str]) -> list[Alerta]:
    """AL01 (solo semanal, decision 28/11/2026) y AL11 (extra semanal contra el umbral patronal)."""
    alertas = []
    topes, _ = _topes_semanales(entrada.versiones, entrada.semana)
    if topes is not None and topes[0] == topes[1]:  # sin un solo tope (transicion) no hay limite que avisar
        anticipacion = _anticipacion_s(entrada.versiones, entrada.semana.hasta - _UN_DIA, entrada.empresa, motivos)
        ordinario_semanal = principal.confirmado_s - principal.descanso_trabajado_s  # el descanso trabajado no cuenta
        aviso = evaluar_proximidad_limite_ordinario(ordinario_semanal, topes[0], anticipacion, ctx)
        alertas += [aviso] if aviso else []
    categorias_extra = (CAT_DOBLE, CAT_TRIPLE, CAT_PENDIENTE, CAT_DESCANSO_TRABAJADO)  # AL11: toda la extra semanal
    extras = [c.segmento.fecha_real for c in principal.segmentos if c.categoria in categorias_extra]
    if extras:
        umbral = _umbral_extra_semanal(entrada.versiones, max(extras), entrada.empresa, motivos)
        aviso = evaluar_umbral_interno(principal.extra_total_s, umbral, ctx, sujeto=SUJETO_EXTRA_SEMANAL)
        alertas += [aviso] if aviso else []
    return alertas


def _alertas_de_descanso(entrada: EntradaSemana, segmentacion: ResultadoSegmentacion, ctx) -> list[Alerta]:
    """AL08 con la racha de dias seguidos; un dia con solo tiempo pendiente cuenta como trabajado (Q-M)."""
    dentro = entrada.semana.contiene
    trabajados = {s.dia_logico for s in segmentacion.segmentos if s.estado == CONFIRMADO and dentro(s.dia_logico)}
    pendientes = {s.dia_logico for s in segmentacion.segmentos if s.estado == PENDIENTE and dentro(s.dia_logico)}
    alertas = evaluar_descanso_semanal(
        trabajados | set(entrada.dias_trabajados_previos), entrada.versiones, ctx, dias_pendientes=pendientes - trabajados
    )
    # Lo ocurrido antes de la semana pertenece al calculo de su propia semana (misma clave, no se duplica).
    return [a for a in alertas if a.dia_logico is None or dentro(a.dia_logico)]


def calcular_semana(entrada: EntradaSemana) -> ResultadoSemana:
    """Calcula una semana laboral completa de un trabajador; pura y determinista (mismas entradas, mismo resultado).

    Nunca lanza por datos o parametros faltantes, ambiguos o invalidos: devuelve `provisional` con AL12. Solo un
    error de programacion (criterio no registrado) o una entrada mal formada (`EntradaSemana`) lanza.
    """
    zona = ZoneInfo(entrada.zona)
    versiones = entrada.versiones
    criterio = obtener_criterio(entrada.criterio)
    motivos: set[str] = set()

    dia_de = dia_logico_de_checada(entrada.horarios)
    marcadas = _o_pendiente(
        motivos,
        lambda: marcar_checadas(
            entrada.checadas, versiones, instante_referencia=entrada.instante_referencia,
            umbral_desfase_s=entrada.umbral_desfase_s, dia_logico=dia_de,
        ),
        lambda: tuple(ChecadaMarcada(c, frozenset()) for c in ordenar_checadas(entrada.checadas)),
    )
    emparejamiento = _o_pendiente(
        motivos, lambda: emparejar(marcadas, versiones, dia_logico=dia_de), ResultadoEmparejamiento
    )
    efectivo = construir_intervalos_efectivos(
        emparejamiento.intervalos, entrada.horarios, zona, versiones=versiones,
        complementos=entrada.complementos, confirmaciones=entrada.confirmaciones,
    )
    segmentacion = segmentar(efectivo, zona, entrada.horarios, entrada.calendarios, versiones, entrada.empresa)
    extras = tuple(
        repartir_tramos(a, versiones, entrada.autorizaciones, empresa=entrada.empresa)
        for a in asignar_extra(segmentacion, versiones, entrada.criterio)
    )
    principal, otras = _separar_semanas(extras, entrada)
    if principal is None:  # semana sin tiempo: se resuelve igual (topes y avisos) para que el resultado exista
        vacia = criterio.asignar((), (), versiones, entrada.semana)
        principal = repartir_tramos(vacia, versiones, entrada.autorizaciones, empresa=entrada.empresa)
    if any(  # la semana pedida debe ser la que la politica patronal calcula para sus fechas
        entrada.semana.contiene(s.fecha_real) and s.semana not in (None, entrada.semana) for s in segmentacion.segmentos
    ):
        motivos.add(MOTIVO_SEMANA_INCONSISTENTE)
    alimentos = _alimentos((principal, *otras), versiones, zona, entrada.empresa)

    desde, hasta = _rango_de_fechas(entrada, segmentacion)
    empresas = {entrada.empresa} | {c.empresa for c in entrada.checadas} | {h.empresa for h in entrada.horarios if h.empresa}
    empresas |= {c.empresa for c in entrada.complementos if c.empresa}
    usadas = _versiones_usadas(entrada, desde, hasta, empresas)
    horarios_usados = tuple(sorted({
        h.codigo for h in entrada.horarios
        if h.vigencia.desde < hasta and (h.vigencia.hasta is None or h.vigencia.hasta > desde)
    }))
    calendarios_usados = tuple(sorted((c.anio, c.confirmado) for c in entrada.calendarios if desde.year <= c.anio <= (hasta - _UN_DIA).year))
    huella_reglas = huella_sha256({"versiones": usadas, "horarios": horarios_usados, "calendarios": calendarios_usados})
    version = f"{entrada.criterio}:{huella_reglas[:16]}"
    ctx = ContextoAlerta(entrada.trabajador, entrada.empresa, entrada.semana, version)

    alertas = list(alertas_de_extra(principal, ctx))
    for r in otras:
        alertas += alertas_de_extra(r, ContextoAlerta(entrada.trabajador, entrada.empresa, r.semana, version))
    alertas += alertas_de_segmentacion(segmentacion, ctx)
    alertas += alertas_de_emparejamiento(emparejamiento, ctx, marcadas)
    alertas += _alertas_de_limites(entrada, principal, ctx, motivos)
    alertas += _alertas_de_descanso(entrada, segmentacion, ctx)
    if entrada.fecha_nacimiento is not None:
        alertas += _prohibiciones_de_menores(entrada, principal, zona, ctx, motivos)
    motivos |= set(alimentos.motivos) | set(segmentacion.motivos)
    for r in extras:
        motivos |= set(r.motivos)
    alertas += alertas_de_motivos(motivos, ctx)
    consolidadas = consolidar(alertas)

    invariantes = []
    for r in (principal, *otras):
        presencia = sum(s.intervalo.duracion for s in segmentacion.segmentos if s.semana == r.semana)
        invariantes += verificar_invariantes(r, presencia_s=presencia)

    provisional = bool(motivos) or any(a.bloquea_cierre for a in consolidadas)
    return ResultadoSemana(
        entrada.trabajador, entrada.empresa, entrada.semana,
        ESTADO_PROVISIONAL if provisional else ESTADO_CALCULADO,
        principal, otras, marcadas, emparejamiento, efectivo, segmentacion, alimentos, consolidadas,
        tuple(invariantes), tuple(sorted(motivos)), usadas, horarios_usados, calendarios_usados,
        entrada.criterio, entrada.version_motor, huella_de_entrada(entrada), huella_reglas,
    )
