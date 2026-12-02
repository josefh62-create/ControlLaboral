"""Ayudas de prueba para T7 (`calcular_semana`): arman una `EntradaSemana` completa a partir de checadas
sinteticas de un trabajador (nunca datos reales). Un dia trabajado es una lista de pares (entrada, salida) con
horas como enteros o (h, m); una salida mayor de 24 h cruza la medianoche."""
from datetime import date, datetime, timedelta

from Dominio.checadas import Checada
from Dominio.modelos import Vigencia
from Dominio.motor_jornada import EntradaSemana
from _semanas_extra import BASE, CALENDARIOS, CDMX, H, M, PROGRAMA_46, horario, t, tolerancias  # noqa: F401


def checadas_de(lunes, trabajado, reloj="R-AEI", empresa="AEI"):
    """Dos checadas (entrada y salida) por cada par de cada dia; ids unicos y deterministas."""
    resultado = []
    for d, partes in sorted(trabajado.items()):
        dia = lunes + timedelta(days=d)
        for a, b in partes:
            for sufijo, x in (("e", a), ("s", b)):
                s = t(dia, x)
                resultado.append(Checada(f"{reloj}-{s}-{sufijo}", datetime.fromtimestamp(s, tz=CDMX), reloj, empresa))
    return resultado


def entrada(lunes, trabajado, programa=None, *, regimen="diurna", tolerancia=0, versiones=BASE, checadas=None,
            horarios=None, calendarios=CALENDARIOS, empresa="AEI", **kw):
    """Entrada de la semana que empieza en `lunes` (tolerancia 0: todo lo trabajado se confirma).

    `tolerancia=None` no agrega ninguna tolerancia (para quien aporta las suyas en `versiones`)."""
    if horarios is None:
        horarios = [horario(PROGRAMA_46 if programa is None else programa, regimen)]
    return EntradaSemana(
        "T-1", empresa, Vigencia(lunes, lunes + timedelta(days=7)), "America/Mexico_City",
        tuple(checadas_de(lunes, trabajado) if checadas is None else checadas), tuple(horarios), tuple(calendarios),
        tuple(versiones) + (() if tolerancia is None else tolerancias(tolerancia)), **kw,
    )


def con_extras(programa, **horas_por_dia):
    """Trabajo exacto del programa mas horas extra al final de cada dia indicado (lun..sab)."""
    nombres = {"lun": 0, "mar": 1, "mie": 2, "jue": 3, "vie": 4, "sab": 5, "dom": 6}
    trabajado = {d: list(p) for d, p in programa.items()}
    for nombre, extra in horas_por_dia.items():
        d = nombres[nombre]
        ini, fin = trabajado[d][-1]
        h, m = (extra, 0) if not isinstance(extra, tuple) else extra
        fin_h, fin_m = (fin, 0) if isinstance(fin, int) else fin
        trabajado[d][-1] = (ini, (fin_h + h, fin_m + m))
    return trabajado
