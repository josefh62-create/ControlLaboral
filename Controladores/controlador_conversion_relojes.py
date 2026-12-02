# -*- coding: utf-8 -*-
# Controladores/controlador_conversion_relojes.py
"""Controlador de 'Consolidar relojes' (E3a-T3).

No hay Modelo: la pantalla no persiste nada (sin BD, lotes ni historial; eso es E3). Solo
lee los reportes con `Servicios.Relojes`, muestra el resultado y escribe un archivo Generico
nuevo. Nunca modifica los originales (el servicio rechaza un destino igual a uno de ellos).

Cada cambio en la lista de archivos, en un reloj, en un formato o en la aceptacion de filas
rechazadas vuelve a consolidar; cambiar la empresa solo actualiza el boton Generar.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from Controladores.controlador_base import ControladorBase
from Servicios.Relojes import consolidacion, conversion, exportador, lector
from Servicios.Relojes.errores import ErrorReloj

TITULO = "Consolidar relojes"

# Accion recomendada por codigo de problema (se agrega al mensaje del servicio).
_ACCION = {
    "RELOJ_VACIO": "Escriba el nombre del reloj en la tabla.",
    "RELOJ_DUPLICADO": "Cambie el nombre del reloj de uno de ellos en la tabla.",
    "ARCHIVO_REPETIDO": "Quite uno de los dos archivos.",
    "NO_RECONOCIDO": "Quite el archivo o revise que sea un reporte de reloj.",
    "ILEGIBLE": "Cierre el archivo si está abierto en Excel, o quítelo de la lista.",
    "RECHAZADAS": "Corrija el archivo o marque «Aceptar filas rechazadas».",
    "PERIODOS_DISTINTOS": "Verifique que todos los archivos sean de la misma semana.",
}


@dataclass
class _Entrada:
    ruta: Path
    reloj: str
    formato: str | None = None
    hoja: str | None = None
    candidatos: list = field(default_factory=list)   # [(formato, hoja)] si es ambiguo
    candidato: int = -1                               # indice elegido en `candidatos`
    revisado: bool = False                            # ya se busco ambiguedad


def _fecha(d: date) -> str:
    return f"{d:%d/%m/%Y}"


def _periodo(p) -> str:
    return f"{_fecha(p[0])} al {_fecha(p[1])}" if p else "—"


def _periodo_corto(p) -> str:
    """Para la tabla: '18/11 al 24/11/2026' (mismo año) o el período completo."""
    if not p:
        return "—"
    if p[0].year == p[1].year:
        return f"{p[0]:%d/%m} al {_fecha(p[1])}"
    return _periodo(p)


def _clave(ruta: Path) -> str:
    return str(ruta.resolve()).casefold()


class ControladorConversionRelojes(ControladorBase):
    """Coordina VistaConversionRelojes y Servicios.Relojes."""

    def __init__(self, vista, modelo=None):
        super().__init__(vista=vista, modelo=modelo)
        self._entradas: list[_Entrada] = []
        self._consolidado = None
        self._aceptar_rechazos = False
        self._carpeta = ""
        v = vista
        v.agregar_solicitado.connect(self.agregar_archivos)
        v.quitar_solicitado.connect(self.quitar)
        v.limpiar_solicitado.connect(self.limpiar)
        v.reloj_editado.connect(self.cambiar_reloj)
        v.formato_elegido.connect(self.elegir_formato)
        v.empresa_cambiada.connect(lambda _texto: self._actualizar_generar())
        v.aceptar_rechazos_cambiado.connect(self.cambiar_aceptar_rechazos)
        v.generar_solicitado.connect(self.generar)
        self._mostrar()

    # ---------- acciones de la vista ----------
    def agregar_archivos(self, rutas=None) -> None:
        """Pide archivos (o usa `rutas`), los agrega sin repetir y vuelve a consolidar."""
        if rutas is None:
            rutas = self.vista.pedir_archivos(self._carpeta)
        rutas = [Path(r) for r in rutas]
        if not rutas:
            return
        self._carpeta = str(rutas[0].parent)
        existentes = {_clave(e.ruta) for e in self._entradas}
        for ruta in rutas:
            if _clave(ruta) not in existentes:
                existentes.add(_clave(ruta))
                self._entradas.append(_Entrada(ruta, exportador.sugerir_reloj(ruta.name)))
        self._lista_cambio()

    def quitar(self, filas) -> None:
        indices = {f for f in filas if 0 <= f < len(self._entradas)}
        if not indices:
            return
        self._entradas = [e for i, e in enumerate(self._entradas) if i not in indices]
        self._lista_cambio()

    def limpiar(self) -> None:
        self._entradas = []
        self._lista_cambio()

    def cambiar_reloj(self, fila: int, nombre: str) -> None:
        if 0 <= fila < len(self._entradas) and self._entradas[fila].reloj != nombre:
            self._entradas[fila].reloj = nombre
            self._recalcular()

    def elegir_formato(self, fila: int, indice: int) -> None:
        if not 0 <= fila < len(self._entradas):
            return
        e = self._entradas[fila]
        if indice < 0 or indice >= len(e.candidatos):
            e.formato = e.hoja = None
            e.candidato = -1
        else:
            e.formato, e.hoja = e.candidatos[indice]
            e.candidato = indice
        self._recalcular()

    def cambiar_aceptar_rechazos(self, marcado: bool) -> None:
        self._aceptar_rechazos = bool(marcado)
        self._recalcular()

    def generar(self) -> None:
        """Pide el destino y escribe el Generico; todo error se muestra, nada se traga."""
        motivo = self._motivo_bloqueo()
        if motivo:
            return
        c = self._consolidado
        empresa = self.vista.empresa().strip().upper()
        periodo = c.periodo or self._periodo_de_filas(c)
        sugerido = self._entradas[0].ruta.parent / exportador.nombre_sugerido(empresa, periodo)
        try:
            elegido = self.vista.pedir_destino(str(sugerido))
            if not elegido:
                return
            destino = Path(elegido)
            if destino.suffix.lower() != ".xlsx":
                # La ruta final no la vio el dialogo: si ya existe, se pregunta (No por defecto).
                destino = destino.with_name(destino.name + ".xlsx")
                if destino.exists() and not self.vista.confirmar_sobrescribir(destino.name):
                    return
            # Si el dialogo devolvio la ruta .xlsx completa, su propia confirmacion cuenta.
            # El servicio nunca sobrescribe un original aunque se pida.
            cambiados = self._archivos_cambiados()
            if cambiados:
                self._recalcular()
                self.vista.mostrar_mensaje(
                    "Los archivos cambiaron",
                    "Desde que se leyeron cambió o dejó de poder leerse: "
                    + ", ".join(cambiados) + ".\nSe volvieron a leer los archivos. Revise "
                    "los resultados y vuelva a generar.", "aviso")
                return
            ruta = exportador.exportar(c, destino, empresa, sobrescribir=destino.exists())
        except ErrorReloj as e:
            self.vista.mostrar_mensaje("No se generó el archivo", str(e), "error")
            return
        except Exception as e:  # noqa: BLE001 - se informa, no se traga
            self.vista.mostrar_mensaje(
                "No se generó el archivo",
                f"No se pudo guardar el archivo: {self._causa(e)}\n"
                "Si está abierto en Excel, ciérrelo e intente de nuevo.", "error")
            return
        self.vista.mostrar_mensaje(
            "Genérico generado",
            f"Se generó el archivo:\n{ruta}\n\nChecadas: {len(c.filas)}\n"
            f"Empleados: {c.empleados}\nPeríodo: {_periodo(periodo)}", "info")

    # ---------- hooks de ControladorBase ----------
    def refrescar_datos(self) -> None:
        self._mostrar()

    # ---------- internos ----------
    def _archivos_cambiados(self) -> list[str]:
        """Nombres de los originales cuyo contenido ya no coincide con lo consolidado."""
        cambiados = []
        for inf in self._consolidado.informes:
            try:
                igual = bool(inf.sha256) and lector.hash_archivo(inf.ruta) == inf.sha256
            except Exception:  # noqa: BLE001 - ilegible cuenta como cambiado
                igual = False
            if not igual:
                cambiados.append(inf.archivo)
        return cambiados

    def _lista_cambio(self) -> None:
        """La lista cambio: la aceptacion de filas rechazadas se reinicia."""
        self._aceptar_rechazos = False
        self._recalcular()

    def _recalcular(self) -> None:
        if not self._entradas:
            self._consolidado = None
            self._mostrar()
            return
        try:
            self._consolidado = consolidacion.consolidar(
                [consolidacion.EntradaArchivo(e.ruta, e.reloj, e.formato, e.hoja)
                 for e in self._entradas],
                aceptar_rechazos=self._aceptar_rechazos)
            self._buscar_ambiguos()
        except Exception as e:  # noqa: BLE001 - se informa con claridad
            self._consolidado = None
            self.vista.mostrar_mensaje(
                "Error inesperado",
                "Ocurrió un error inesperado al leer los archivos de reloj "
                f"({type(e).__name__}): {self._causa(e)}\n"
                "Los archivos originales no se modificaron.", "error")
        self._mostrar()

    def _buscar_ambiguos(self) -> None:
        """Para un archivo con formato ambiguo, ofrece solo sus candidatos."""
        for e, inf in zip(self._entradas, self._consolidado.informes):
            if e.revisado or e.formato is not None or inf.error is None:
                continue
            e.revisado = True
            try:
                candidatos = conversion.detectar(lector.leer_hojas(e.ruta))
            except ErrorReloj:
                continue
            if len(candidatos) > 1:
                e.candidatos = [(c.formato, c.hoja) for c in candidatos]

    @staticmethod
    def _causa(e: Exception) -> str:
        return str(e) or type(e).__name__

    @staticmethod
    def _periodo_de_filas(c):
        fechas = [f.fecha_hora.date() for f in c.filas]
        return (min(fechas), max(fechas))

    def _motivo_bloqueo(self) -> str:
        """Vacio si se puede generar; si no, la causa en palabras."""
        c = self._consolidado
        if not self._entradas or c is None:
            return "Agregue los archivos de reloj para comenzar."
        if c.bloqueos:
            n = len(c.bloqueos)
            return f"Resuelva {n} bloqueo" + ("" if n == 1 else "s") + \
                " de la lista de problemas para poder generar."
        if not self.vista.empresa().strip():
            return "Escriba la empresa (por ejemplo, BATAB) para poder generar."
        return ""

    def _actualizar_generar(self) -> None:
        motivo = self._motivo_bloqueo()
        self.vista.establecer_generar(
            not motivo, motivo or "Listo para generar el archivo Genérico.", listo=not motivo)

    def _mostrar(self) -> None:
        v, c = self.vista, self._consolidado
        v.mostrar_archivos([self._fila_tabla(e, c, i) for i, e in enumerate(self._entradas)])
        if c is None:
            v.mostrar_resumen("0", "0", "—")
            v.mostrar_problemas([], [])
            v.mostrar_rechazadas([])
            v.establecer_aceptar_rechazos(False, False)
        else:
            v.mostrar_resumen(str(len(c.filas)), str(c.empleados), _periodo(c.periodo))
            v.mostrar_problemas([self._texto(p) for p in c.bloqueos],
                                [self._texto(p) for p in c.advertencias])
            rechazadas = [(i.archivo, str(r.fila), r.motivo)
                          for i in c.informes for r in i.rechazadas]
            v.mostrar_rechazadas(rechazadas)
            v.establecer_aceptar_rechazos(bool(rechazadas), self._aceptar_rechazos
                                          and bool(rechazadas))
            if not rechazadas:
                self._aceptar_rechazos = False
        self._actualizar_generar()

    @staticmethod
    def _texto(p) -> str:
        texto = p.mensaje
        if p.archivo and p.archivo not in texto:
            texto = f"{p.archivo}: {texto}"
        accion = _ACCION.get(p.codigo)
        return f"{texto} {accion}" if accion else texto

    def _fila_tabla(self, e: _Entrada, c, indice: int) -> dict:
        inf = c.informes[indice] if c is not None and indice < len(c.informes) else None
        etiquetas = [f"{f} (hoja '{h}')" for f, h in e.candidatos]
        fila = {"archivo": e.ruta.name, "ruta": str(e.ruta), "reloj": e.reloj,
                "formato": "—", "candidatos": etiquetas, "candidato": e.candidato,
                "checadas": "", "empleados": "", "periodo": "", "rechazadas": "",
                "estado": "", "detalle": ""}
        if inf is None:
            return fila
        fila["formato"] = inf.formato or "—"
        if inf.error:
            codigos = {p.codigo for p in c.bloqueos if p.archivo == inf.archivo}
            fila["estado"] = ("Elegir formato" if "AMBIGUO" in codigos else
                              "No reconocido" if "NO_RECONOCIDO" in codigos else "Con error")
            fila["detalle"] = inf.error
            return fila
        fila.update(checadas=str(inf.checadas), empleados=str(inf.empleados),
                    periodo=_periodo_corto(inf.periodo),
                    rechazadas=str(len(inf.rechazadas)))
        fila["estado"] = "Con rechazos" if inf.rechazadas else "Correcto"
        return fila
