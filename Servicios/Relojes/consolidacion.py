# -*- coding: utf-8 -*-
"""Consolidacion de varios archivos de reloj en un solo conjunto de checadas (E3a-T2).

No deduplica (E3). Produce un informe por archivo, problemas que BLOQUEAN la generacion y
advertencias, y las filas ordenadas por (No., Date/Time, reloj, fila de origen).

Compatibilidad de periodos entre archivos (documentado en doc. 03, E3a):
- periodo efectivo de un archivo = el declarado en su encabezado (tarjetas horarias) o, si
  no tiene (Fichaje, canonico), el rango derivado de sus checadas (el ultimo dia puede venir
  vacio, por eso no se exige igualdad);
- los declarados deben ser iguales entre si;
- un archivo sin encabezado es compatible si su rango derivado esta CONTENIDO en el periodo
  declarado de los demas, o si solo lo rebasa en el dia SIGUIENTE al cierre (salida de madrugada;
  decision del propietario, 02/12/2026): se conserva con la advertencia DIA_SIGUIENTE; si ninguno declara periodo, cada rango derivado debe caber en el
  mas amplio. Conservador: ante la duda bloquea.
"""
import unicodedata
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from Servicios.Relojes import conversion, lector
from Servicios.Relojes.errores import ErrorLectura, ErrorReloj, FormatoAmbiguo, \
    FormatoNoReconocido


@dataclass(frozen=True)
class EntradaArchivo:
    ruta: Path
    reloj: str
    formato: str | None = None   # explicito (resuelve una ambiguedad)
    hoja: str | None = None      # explicita (mismo formato en dos hojas)

    def __post_init__(self):
        object.__setattr__(self, "ruta", Path(self.ruta))


@dataclass(frozen=True)
class Problema:
    codigo: str
    mensaje: str
    archivo: str | None = None


@dataclass
class InformeArchivo:
    ruta: Path
    archivo: str
    reloj: str
    formato: str = ""
    hoja: str = ""
    filas_leidas: int = 0
    checadas: int = 0
    rechazadas: list = field(default_factory=list)
    sin_checadas: int = 0
    periodo_declarado: tuple | None = None
    periodo_derivado: tuple | None = None
    fuera_periodo: int = 0
    empleados: int = 0
    sha256: str = ""
    error: str | None = None

    @property
    def periodo(self):
        return self.periodo_declarado or self.periodo_derivado


@dataclass(frozen=True)
class FilaConsolidada:
    numero: int
    nombre: str
    fecha_hora: object
    reloj: str
    archivo: str
    fila: int


@dataclass
class Consolidado:
    informes: list = field(default_factory=list)
    bloqueos: list = field(default_factory=list)
    advertencias: list = field(default_factory=list)
    filas: list = field(default_factory=list)
    periodo: tuple | None = None
    empleados: int = 0

    @property
    def puede_exportar(self):
        return not self.bloqueos


def normalizar(texto):
    """Compara sin mayusculas, acentos ni espacios repetidos."""
    sin = "".join(c for c in unicodedata.normalize("NFKD", str(texto))
                  if not unicodedata.combining(c))
    return " ".join(sin.casefold().split())


def _leer(entrada, informe, bloqueos, conversiones):
    try:
        informe.sha256 = lector.hash_archivo(entrada.ruta)
        res = conversion.convertir_archivo(entrada.ruta, entrada.formato, entrada.hoja)
    except FormatoAmbiguo as e:
        informe.error = str(e)
        bloqueos.append(Problema("AMBIGUO", str(e), informe.archivo))
        return
    except FormatoNoReconocido as e:
        informe.error = str(e)
        bloqueos.append(Problema("NO_RECONOCIDO", str(e), informe.archivo))
        return
    except ErrorLectura as e:
        informe.error = str(e)
        bloqueos.append(Problema("ILEGIBLE", str(e), informe.archivo))
        return
    informe.formato, informe.hoja = res.formato, res.hoja
    informe.filas_leidas, informe.checadas = res.filas_leidas, len(res.checadas)
    informe.rechazadas, informe.sin_checadas = list(res.rechazadas), res.sin_checadas
    informe.periodo_declarado, informe.periodo_derivado = res.periodo_declarado, \
        res.periodo_derivado
    informe.fuera_periodo = res.fuera_periodo
    informe.empleados = len({c.numero for c in res.checadas})
    conversiones.append((informe, res))


def _contenido(rango, periodo):
    return periodo[0] <= rango[0] and rango[1] <= periodo[1]


def _solo_dia_siguiente(rango, periodo):
    """Empieza dentro del periodo y solo lo rebasa en el dia siguiente a su cierre."""
    return (periodo[0] <= rango[0] <= periodo[1]
            and rango[1] == periodo[1] + timedelta(days=1))


def _aviso_dia_siguiente(informe, res, periodo):
    extra = [c for c in res.checadas if c.fecha_hora.date() > periodo[1]]
    horas = sorted(c.fecha_hora.time() for c in extra)
    numeros = ", ".join(str(n) for n in sorted({c.numero for c in extra}))
    return Problema(
        "DIA_SIGUIENTE", f"'{informe.archivo}': {len(extra)} checada(s) del "
        f"{extra[0].fecha_hora:%d/%m/%Y}, el día siguiente al cierre del período, entre las "
        f"{horas[0]:%H:%M} y las {horas[-1]:%H:%M} (No. {numeros}). Se conservan; verifique que "
        "sean salidas del último turno.", informe.archivo)


def _verificar_periodos(conversiones, bloqueos, advertencias):
    """Devuelve el periodo comun o None."""
    informes = [i for i, _ in conversiones]
    con = [i for i in informes if i.periodo_declarado]
    sin = [i for i in informes if not i.periodo_declarado and i.periodo_derivado]
    declarados = {i.periodo_declarado for i in con}
    if len(declarados) > 1:
        detalle = "; ".join(f"{i.archivo}: {i.periodo_declarado[0]:%d/%m/%Y} a "
                            f"{i.periodo_declarado[1]:%d/%m/%Y}" for i in con)
        bloqueos.append(Problema("PERIODOS_DISTINTOS",
                                 f"Los archivos declaran períodos distintos ({detalle}).", None))
        return None
    if declarados:
        comun = next(iter(declarados))
        resultados = {id(i): res for i, res in conversiones}
        for i in sin:
            if _solo_dia_siguiente(i.periodo_derivado, comun):
                advertencias.append(_aviso_dia_siguiente(i, resultados[id(i)], comun))
            elif not _contenido(i.periodo_derivado, comun):
                bloqueos.append(Problema(
                    "PERIODOS_DISTINTOS",
                    f"Las checadas de '{i.archivo}' ({i.periodo_derivado[0]:%d/%m/%Y} a "
                    f"{i.periodo_derivado[1]:%d/%m/%Y}) no caben en el período declarado "
                    f"({comun[0]:%d/%m/%Y} a {comun[1]:%d/%m/%Y}).", i.archivo))
        return comun
    if not sin:
        return None
    ancho = max(sin, key=lambda i: (i.periodo_derivado[1] - i.periodo_derivado[0]).days)
    for i in sin:
        if not _contenido(i.periodo_derivado, ancho.periodo_derivado):
            bloqueos.append(Problema(
                "PERIODOS_DISTINTOS",
                f"'{i.archivo}' cubre fechas fuera del período de '{ancho.archivo}'.",
                i.archivo))
    return ancho.periodo_derivado


def consolidar(entradas, aceptar_rechazos=False):
    """entradas: lista de EntradaArchivo. Nunca escribe ni lanza por archivos defectuosos:
    todo problema queda en `bloqueos`."""
    out = Consolidado()
    entradas = list(entradas)
    if not entradas:
        out.bloqueos.append(Problema("SIN_ARCHIVOS", "No se seleccionó ningún archivo."))
        return out
    conversiones = []
    for e in entradas:
        inf = InformeArchivo(ruta=e.ruta, archivo=e.ruta.name, reloj=e.reloj.strip())
        out.informes.append(inf)
        if not inf.reloj:
            out.bloqueos.append(Problema("RELOJ_VACIO", "Falta el nombre del reloj.",
                                         inf.archivo))
        _leer(e, inf, out.bloqueos, conversiones)

    vistos = {}
    for inf in out.informes:
        if inf.sha256 and inf.sha256 in vistos:
            out.bloqueos.append(Problema(
                "ARCHIVO_REPETIDO",
                f"'{inf.archivo}' tiene el mismo contenido que '{vistos[inf.sha256]}'.",
                inf.archivo))
        vistos.setdefault(inf.sha256, inf.archivo)
    relojes = {}
    for inf in out.informes:
        if inf.reloj:
            relojes.setdefault(normalizar(inf.reloj), []).append(inf.archivo)
    for archivos in relojes.values():
        if len(archivos) > 1:
            out.bloqueos.append(Problema(
                "RELOJ_DUPLICADO", "El mismo nombre de reloj se usó en varios archivos: "
                + ", ".join(archivos) + ".", None))

    leidos = [i for i, _ in conversiones]
    out.periodo = _verificar_periodos(conversiones, out.bloqueos, out.advertencias)

    nombres = {}
    for inf, res in conversiones:
        for c in res.checadas:
            nombres.setdefault(c.numero, {}).setdefault(normalizar(c.nombre), set()).add(
                (c.nombre, inf.archivo))
            out.filas.append(FilaConsolidada(c.numero, c.nombre, c.fecha_hora, inf.reloj,
                                             inf.archivo, c.fila))
    for numero in sorted(nombres):
        if len(nombres[numero]) > 1:
            detalle = "; ".join(sorted(f"'{n}' en {a}" for v in nombres[numero].values()
                                       for n, a in v))
            out.bloqueos.append(Problema(
                "NUMERO_NOMBRES", f"El No. {numero} aparece con nombres distintos "
                f"(posiblemente son dos personas): {detalle}.", None))

    for inf in leidos:
        if inf.rechazadas:
            msg = (f"'{inf.archivo}': {len(inf.rechazadas)} fila(s) rechazadas "
                   f"(primera: fila {inf.rechazadas[0].fila}, {inf.rechazadas[0].motivo}).")
            (out.advertencias if aceptar_rechazos else out.bloqueos).append(
                Problema("RECHAZADAS", msg, inf.archivo))
        if inf.fuera_periodo:
            out.advertencias.append(Problema(
                "FUERA_PERIODO", f"'{inf.archivo}': {inf.fuera_periodo} checada(s) fuera del "
                "período declarado (se conservan).", inf.archivo))
    if leidos and not out.filas:
        out.bloqueos.append(Problema("SIN_CHECADAS", "Los archivos no contienen checadas."))

    out.filas.sort(key=lambda f: (f.numero, f.fecha_hora, f.reloj, f.fila))
    out.empleados = len(nombres)
    return out


__all__ = ["EntradaArchivo", "Problema", "InformeArchivo", "FilaConsolidada", "Consolidado",
           "consolidar", "normalizar", "ErrorReloj"]
