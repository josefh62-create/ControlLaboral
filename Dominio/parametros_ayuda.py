# -*- coding: utf-8 -*-
"""Textos de ayuda de cada parametro legal/patronal (requisito del propietario, 28/11/2026; doc. 03 13, E6).

Fuente unica del manual y de la ayuda en pantalla: cada clave de parametro lleva aqui un texto corto de
PROPOSITO (para que sirve) y de USO (cuando usarlo o que hacer; que pasa al rebasarlo). Los textos de las
alertas viven en el catalogo de `alertas.py` (`DefinicionAlerta.proposito` y `.uso`).

Una prueba (`tests/dominio/test_ayuda_catalogo.py`) falla si existe una clave de parametro sin texto o un
texto sin clave. Aqui no se decide ningun criterio legal: los textos describen lo que el sistema hace con
cada valor, con el fundamento que cita el plan maestro y el decreto (doc. 00).
"""

from dataclasses import dataclass

from Dominio import alimentos
from Dominio import normatividad as n


@dataclass(frozen=True)
class TextoAyuda:
    proposito: str
    uso: str


_LEGAL = (
    "Es un parámetro legal: los usuarios operativos no lo editan; un cambio exige perfil autorizado, "
    "fundamento y una versión nueva con vigencia."
)
_ART74 = (
    "Sirve para precargar el calendario anual como sugerencia; RH la revisa, agrega los días propios de la "
    "empresa y la confirma. Sin calendario confirmado, las semanas de ese año quedan provisionales (AL12). "
    + _LEGAL
)
_TOLERANCIA = (
    " Es un valor entero de 0 a 15 minutos por empresa (o por horario); nunca cambia el tiempo físico ni borra "
    "checadas. Sin valor configurado el sistema no asume cero."
)

TEXTOS_PARAMETROS: dict[str, TextoAyuda] = {}


def _t(clave: str, proposito: str, uso: str) -> None:
    if clave in TEXTOS_PARAMETROS:
        raise ValueError(f"texto de ayuda duplicado: {clave!r}")
    TEXTOS_PARAMETROS[clave] = TextoAyuda(proposito, uso)


# --- Limites legales de jornada -----------------------------------------------------------------------------
_t(n.ORDINARIA_SEMANAL_S, "Tope legal de tiempo ordinario por semana laboral, según el año (art. 59 y transitorios del decreto).",
   "El tiempo confirmado de la semana por encima de este tope es tiempo extra; cerca del tope se emite AL01 (solo semanal) y si el "
   "horario acordado ya lo rebasa, AL15. " + _LEGAL)
_t(n.ART66_SEMANAL_S, "Tope semanal de tiempo extra pagado doble (art. 66); lo que pasa de ese tope se paga triple.",
   "Se consulta al repartir la extra de la semana: cerca del tope se emite AL03 y al alcanzarlo o superarlo, AL04. " + _LEGAL)
_t(n.ART66_DIARIO_S, "Máximo de tiempo extra por día dentro de la distribución del art. 66.",
   "Lo que excede en un día queda pendiente de clasificación jurídica y emite AL05; no se oculta ni se recorta. " + _LEGAL)
_t(n.ART66_DIAS_SEMANA, "Máximo de días por semana con tiempo extra dentro de la distribución del art. 66.",
   "La extra de un día adicional queda pendiente de clasificación jurídica y emite AL05 para revisión legal. " + _LEGAL)
_t(n.ART68_SEMANAL_S, "Tramo adicional semanal de tiempo extra del art. 68, después del tope del art. 66.",
   "Al alcanzarlo se emite AL06 preventiva y al superarlo, AL06 crítica; el tiempo se conserva íntegro con la "
   "etiqueta de exceso legal. " + _LEGAL)
_t(n.TOTAL_DIARIO_MAX_S, "Máximo legal de tiempo total trabajado en un día (ordinario más extra; art. 68).",
   "Al alcanzarlo se emite AL07 preventiva y al superarlo, AL07 crítica; el excedente se marca como exceso legal sin "
   "perder minutos. " + _LEGAL)
_t(n.JORNADA_DIURNA_S, "Duración máxima de la jornada diurna (art. 61).",
   "Fija el tope diario del tipo de jornada diurna; un día ordinario que lo rebasa y se compensa dentro de la "
   "semana solo genera un aviso informativo. " + _LEGAL)
_t(n.JORNADA_NOCTURNA_S, "Duración máxima de la jornada nocturna (art. 61).",
   "Fija el tope diario del tipo de jornada nocturna; un día ordinario que lo rebasa y se compensa dentro de la "
   "semana solo genera un aviso informativo. " + _LEGAL)
_t(n.JORNADA_MIXTA_S, "Duración máxima de la jornada mixta (art. 61).",
   "Fija el tope diario del tipo de jornada mixta; un día ordinario que lo rebasa y se compensa dentro de la "
   "semana solo genera un aviso informativo. " + _LEGAL)
_t(n.NOCTURNO_INICIO_S, "Hora en que empieza el periodo nocturno (art. 60).",
   "Junto con el fin del periodo nocturno separa el tiempo diurno del nocturno; si falta, el cálculo queda "
   "provisional (AL12). " + _LEGAL)
_t(n.NOCTURNO_FIN_S, "Hora en que termina el periodo nocturno (art. 60).",
   "Junto con el inicio del periodo nocturno separa el tiempo diurno del nocturno; si falta, el cálculo queda "
   "provisional (AL12). " + _LEGAL)
_t(n.UMBRAL_NOCTURNA_S, "Tiempo nocturno a partir del cual una jornada mixta se considera nocturna (art. 60: tres horas y media).",
   "Se usa para verificar que el tipo de jornada declarado en el horario coincida con el art. 60; si no coincide "
   "se emite AL14. " + _LEGAL)
_t(n.DESCANSO_CONTINUA_MIN_S, "Descanso mínimo de media hora en jornada continua (art. 63).",
   "Referencia legal registrada para capturar los descansos del horario; el sistema todavía no emite una alerta "
   "con este valor. " + _LEGAL)
_t(n.DESCANSO_DIAS_TRABAJO_MAX, "Máximo de días de trabajo seguidos por cada día de descanso (art. 69).",
   "Al completar un múltiplo de ese número más uno de días seguidos sin descanso acreditado (7.º, 14.º, 21.º…) se "
   "emite AL08; revise el rol de descansos del trabajador. " + _LEGAL)

# --- Menores de edad (NL07) -----------------------------------------------------------------------------------
_t(n.MENOR16_JORNADA_S, "Jornada máxima diaria de quien tiene 15 años cumplidos y menos de 16 (art. 177).",
   "Solo aplica a menores de ese rango, que se identifican con la fecha de nacimiento; consulte al asesor laboral "
   "antes de programarlos. " + _LEGAL)
_t(n.MENOR16_PERIODO_MAX_S, "Duración máxima de cada periodo continuo de trabajo de quien tiene 15 años cumplidos y menos de 16 (art. 177).",
   "Solo aplica a menores de ese rango; el horario debe respetar el periodo máximo y el reposo entre periodos. " + _LEGAL)
_t(n.MENOR16_REPOSO_MIN_S, "Reposo mínimo entre periodos de trabajo de quien tiene 15 años cumplidos y menos de 16 (art. 177).",
   "Solo aplica a menores de ese rango; el horario debe respetar el reposo mínimo entre periodos. " + _LEGAL)
_t(n.MENOR_HORA_LIMITE_S, "Hora límite de trabajo para menores de 18 años (arts. 175 I y 176).",
   "Trabajar después de esa hora emite AL13 (crítica); corrija el horario del menor. " + _LEGAL)
_t(n.EDAD_MINIMA_TRABAJO, "Edad mínima para trabajar, en años cumplidos (arts. 22 y 22 Bis).",
   "Por debajo de esa edad el trabajo está prohibido y se emite AL13; verifique la fecha de nacimiento capturada. " + _LEGAL)
_t(n.EDAD_FIN_REGIMEN_15_16, "Edad en que termina el régimen especial de 15 a 16 años (arts. 22 y 177).",
   "Define desde qué edad el trabajador deja el régimen de 15 a 16 años y pasa al de menores de 18. " + _LEGAL)
_t(n.EDAD_MAYORIA, "Edad desde la cual el trabajador ya no es menor de edad (arts. 173 a 180).",
   "Desde esa edad dejan de aplicar las prohibiciones para menores (AL13); se calcula con la fecha de nacimiento. " + _LEGAL)

# --- Art. 74: descansos obligatorios ---------------------------------------------------------------------------
_t(n.ART74_I_ENERO, "Fecha del descanso obligatorio del 1 de enero (art. 74 I).", _ART74)
_t(n.ART74_II_FEBRERO, "Regla del descanso obligatorio del primer lunes de febrero (art. 74 II).", _ART74)
_t(n.ART74_III_MARZO, "Regla del descanso obligatorio del tercer lunes de marzo (art. 74 III).", _ART74)
_t(n.ART74_IV_MAYO, "Fecha del descanso obligatorio del 1 de mayo (art. 74 IV).", _ART74)
_t(n.ART74_V_SEPTIEMBRE, "Fecha del descanso obligatorio del 16 de septiembre (art. 74 V).", _ART74)
_t(n.ART74_VI_NOVIEMBRE, "Regla del descanso obligatorio del tercer lunes de noviembre (art. 74 VI).", _ART74)
_t(n.ART74_VII_OCTUBRE, "Fecha del descanso obligatorio del 1 de octubre en el año de transmisión del Ejecutivo Federal (art. 74 VII).", _ART74)
_t(n.ART74_VIII_DICIEMBRE, "Fecha del descanso obligatorio del 25 de diciembre (art. 74 VIII).", _ART74)
_t(n.ART74_ANIO_BASE_TRANSMISION, "Año de la última transmisión del Ejecutivo Federal, base para ubicar el descanso del 1 de octubre (art. 74 VII).",
   "Junto con el periodo de transmisión decide en qué años se sugiere el 1 de octubre; es un supuesto por validar con "
   "el asesor laboral. " + _LEGAL)
_t(n.ART74_PERIODO_TRANSMISION_ANIOS, "Cada cuántos años se repite la transmisión del Ejecutivo Federal (art. 74 VII).",
   "Junto con el año base decide en qué años se sugiere el 1 de octubre; es un supuesto por validar con el asesor "
   "laboral. " + _LEGAL)

# --- Politica patronal (configurable por empresa; no son limites legales) ------------------------------------------
_t(n.TRASLADO_MAX_S, "Hueco máximo entre una salida en una empresa y una entrada en otra, el mismo día, que cuenta como traslado.",
   "Hasta ese máximo el hueco cuenta como tiempo efectivo con la etiqueta de traslado entre empresas; si lo supera "
   "queda pendiente de revisión, no se computa y emite AL10. Se configura por empresa de destino; validar con el "
   "asesor laboral.")
_t(n.VENTANA_DUPLICADOS_S, "Ventana (inicialmente 10 minutos) en que dos checadas cercanas del mismo reloj se marcan como posible duplicado.",
   "Las checadas marcadas no se cuentan pero nunca se borran; si no se puede saber cuál sobra se pide revisión "
   "(AL10). Una comida checada en el mismo reloj fuera de la ventana no se marca. Ajústela por empresa y vigencia "
   "si su reloj registra dos veces el mismo movimiento.")
_t(n.INTERVALO_MAX_S, "Duración máxima de un intervalo entrada-salida que se cuenta automáticamente.",
   "Un intervalo mayor (por ejemplo, una salida que no se checó) no se cuenta y queda para revisión (AL10). Se "
   "configura por empresa.")
_t(n.SEMANA_INICIO_DIA, "Día en que inicia la semana laboral (0 = lunes … 6 = domingo).",
   "Define dónde se acumula la semana contra el tope; no es el corte de nómina y no se reinicia por mes ni por año "
   "(RE01). Se configura por empresa.")
_t(n.ANTICIPACION_PREVENTIVA_S, "Anticipación con que avisan las alertas preventivas antes de llegar a un tope.",
   "Controla AL01 (semanal) y AL03: avisa cuando el acumulado está a ese tiempo o menos del tope. Sin valor no hay avisos "
   "preventivos. Se configura por empresa.")
_t(n.UMBRAL_EXTRA_SEMANAL_S, "Umbral interno de tiempo extra semanal que la empresa fija por debajo de los límites legales.",
   "Si la extra confirmada de la semana lo rebasa se emite AL11 (advertencia administrativa); sin valor no se "
   "evalúa. Es independiente de la anticipación de AL03 y no sustituye ningún límite legal. Se configura por "
   "empresa y vigencia.")
_t(n.POLITICA_SEMANA_TRANSICION, "Cómo se trata la semana en que cambia el tope semanal (28/12/2026 al 03/01/2027) mientras no haya criterio jurídico aprobado.",
   "Valor 1 (acotada, decisión del propietario): con el tope menor la extra es posible, sobre el tope mayor es segura y "
   "la franja intermedia queda pendiente de clasificar con AL12. Valor 0: todo el tiempo de la semana queda "
   "pendiente. Sin valor o con otro valor, la semana queda provisional (AL12).")
_t(n.TOL_ENTRADA_ANTICIPADA_S, "Margen administrativo de entrada anticipada (0 a 15 minutos).",
   "El tiempo trabajado fuera de horario dentro de este margen, pegado al inicio del día, queda pendiente hasta que "
   "RH confirme si fue trabajo (TO06)." + _TOLERANCIA)
_t(n.TOL_ENTRADA_TARDIA_S, "Margen administrativo de entrada tardía (0 a 15 minutos).",
   "Sirve para clasificar la puntualidad; se conservan por separado la diferencia real y la administrativa (TO05)."
   + _TOLERANCIA)
_t(n.TOL_SALIDA_ANTICIPADA_S, "Margen administrativo de salida anticipada (0 a 15 minutos).",
   "Sirve para clasificar la salida antes del horario; se conservan por separado la diferencia real y la "
   "administrativa (TO05)." + _TOLERANCIA)
_t(n.TOL_SALIDA_POSTERIOR_S, "Margen administrativo de salida posterior (0 a 15 minutos).",
   "El tiempo fuera de horario dentro de este margen, pegado al cierre del día, queda pendiente hasta que RH "
   "confirme si fue trabajo o solo espera para checar (TO06)." + _TOLERANCIA)
_t(n.TOL_REGRESO_COMIDA_S, "Margen administrativo para el regreso de la comida (0 a 15 minutos).",
   "Sirve para clasificar el regreso tardío de la comida, si el reloj registra esa checada (TO05)." + _TOLERANCIA)

# --- Alimentos por tiempo extra (reglas por empresa y vigencia; sin valor sembrado) ---------------------------------
_ALIMENTO = (
    " Es una regla patronal por empresa y vigencia; si la comida tiene varias condiciones configuradas deben "
    "cumplirse todas, y sin ninguna no se marca el derecho. Solo cuenta si ese día hubo tiempo extra confirmado; el "
    "sistema registra el derecho, no calcula importes."
)
for _comida in alimentos.COMIDAS:
    _t(alimentos.clave_extra_min(_comida), f"Tiempo extra mínimo del día para tener derecho a {_comida}.",
       "Compara el total de extra confirmada del día con este valor." + _ALIMENTO)
    _t(alimentos.clave_inicio_desde(_comida), f"Hora (desde la medianoche del día lógico) en que debe empezar la extra para tener derecho a {_comida}.",
       "La extra del día debe empezar a esa hora o después." + _ALIMENTO)
    _t(alimentos.clave_fin_desde(_comida), f"Hora (desde la medianoche del día lógico) en que debe terminar la extra para tener derecho a {_comida}.",
       "La extra del día debe terminar a esa hora o después; un fin a las 02:00 del día siguiente equivale a 26 horas."
       + _ALIMENTO)


def texto_de_parametro(clave: str) -> TextoAyuda:
    """Texto de la clave; `KeyError` si no existe (no se inventan descripciones)."""
    return TEXTOS_PARAMETROS[clave]
