# -*- coding: utf-8 -*-
# Vistas/vista_conversion_relojes.py
"""Pantalla 'Consolidar relojes': solo presentacion y senales.

No conoce Servicios ni modelos: el controlador le entrega datos ya preparados (diccionarios,
cadenas) y recibe senales con filas/indices. Los dialogos (`pedir_archivos`, `pedir_destino`,
`mostrar_mensaje`) son metodos de instancia para que las pruebas los reemplacen sin modales.
"""

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QListWidgetItem,
    QMessageBox,
    QTableWidgetItem,
    QWidget,
)

from Vistas.frm_conversion_relojes import Ui_frmConversionRelojes

FILTRO_ARCHIVOS = "Reportes de reloj (*.xlsx *.xls *.csv)"
FILTRO_DESTINO = "Libro de Excel (*.xlsx)"
COL_ARCHIVO, COL_RELOJ, COL_FORMATO, COL_CHECADAS, COL_EMPLEADOS, COL_PERIODO, \
    COL_RECHAZADAS, COL_ESTADO = range(8)
_NUMERICAS = (COL_CHECADAS, COL_EMPLEADOS, COL_RECHAZADAS)
MARCADOR_FORMATO = "Elegir formato..."
PREFIJO_BLOQUEO = "Bloquea: "
PREFIJO_AVISO = "Aviso: "


class VistaConversionRelojes(QWidget):
    """Solo presentacion: emite senales, no conoce datos ni servicios."""

    agregar_solicitado = Signal()
    quitar_solicitado = Signal(list)          # filas seleccionadas (indices base 0)
    limpiar_solicitado = Signal()
    reloj_editado = Signal(int, str)          # fila, nuevo nombre
    formato_elegido = Signal(int, int)        # fila, indice de candidato (-1 = ninguno)
    empresa_cambiada = Signal(str)
    aceptar_rechazos_cambiado = Signal(bool)
    generar_solicitado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_frmConversionRelojes()
        self.ui.setupUi(self)
        ui = self.ui
        cab = ui.qtblArchivos.horizontalHeader()
        modos = {COL_ARCHIVO: QHeaderView.ResizeMode.Stretch,
                 COL_FORMATO: QHeaderView.ResizeMode.Interactive,
                 COL_RELOJ: QHeaderView.ResizeMode.Interactive,
                 COL_ESTADO: QHeaderView.ResizeMode.ResizeToContents}
        for col in range(ui.qtblArchivos.columnCount()):
            cab.setSectionResizeMode(col, modos.get(col, QHeaderView.ResizeMode.ResizeToContents))
        cab.setStretchLastSection(False)
        ui.qtblArchivos.setColumnWidth(COL_RELOJ, 80)
        ui.qtblArchivos.setColumnWidth(COL_FORMATO, 196)
        cab.setMinimumSectionSize(60)
        ui.qtblRechazadas.setColumnWidth(0, 150)
        ui.qtblRechazadas.setColumnWidth(1, 50)
        ui.qtblRechazadas.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        ui.qbtnAgregar.clicked.connect(self.agregar_solicitado)
        ui.qbtnQuitar.clicked.connect(
            lambda: self.quitar_solicitado.emit(self.filas_seleccionadas()))
        ui.qbtnLimpiar.clicked.connect(self.limpiar_solicitado)
        ui.qbtnGenerar.clicked.connect(self.generar_solicitado)
        ui.qtblArchivos.itemSelectionChanged.connect(self._actualizar_quitar)
        ui.qtblArchivos.itemChanged.connect(self._item_cambiado)
        ui.qledEmpresa.textChanged.connect(self._empresa_cambiada)
        ui.chkAceptarRechazadas.toggled.connect(self.aceptar_rechazos_cambiado)

    # ---------- dialogos (reemplazables) ----------
    def pedir_archivos(self, carpeta: str) -> list[str]:
        rutas, _ = QFileDialog.getOpenFileNames(
            self, "Agregar archivos de reloj", carpeta, FILTRO_ARCHIVOS)
        return list(rutas)

    def pedir_destino(self, sugerido: str) -> str:
        """Devuelve la ruta elegida o '' si se cancela. El propio dialogo pide confirmar
        antes de sobrescribir un archivo existente."""
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar archivo Genérico", sugerido, FILTRO_DESTINO)
        return ruta

    def mostrar_mensaje(self, titulo: str, texto: str, nivel: str = "info") -> None:
        icono = {"error": QMessageBox.Icon.Critical,
                 "aviso": QMessageBox.Icon.Warning}.get(nivel, QMessageBox.Icon.Information)
        caja = QMessageBox(icono, titulo, texto, QMessageBox.StandardButton.Ok, self)
        caja.exec()

    def confirmar_sobrescribir(self, nombre: str) -> bool:
        """Pregunta si se reemplaza un archivo existente (No por defecto)."""
        r = QMessageBox.question(
            self, "El archivo ya existe", f"Ya existe «{nombre}». ¿Desea reemplazarlo?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        return r == QMessageBox.StandardButton.Yes

    # ---------- lectura ----------
    def filas_seleccionadas(self) -> list[int]:
        modelo = self.ui.qtblArchivos.selectionModel()
        return sorted({i.row() for i in modelo.selectedRows()})

    def empresa(self) -> str:
        return self.ui.qledEmpresa.text()

    # ---------- escritura ----------
    def mostrar_archivos(self, filas: list[dict]) -> None:
        """Una fila de la tabla por archivo. Claves: archivo, ruta, reloj, formato,
        candidatos (etiquetas), candidato (indice elegido o -1), checadas, empleados,
        periodo, rechazadas, estado, detalle."""
        tabla = self.ui.qtblArchivos
        bloqueo = QSignalBlocker(tabla)
        try:
            tabla.setRowCount(len(filas))
            for fila, d in enumerate(filas):
                self._celda(fila, COL_ARCHIVO, d["archivo"], d["ruta"])
                self._celda(fila, COL_RELOJ, d["reloj"], editable=True)
                self._celda(fila, COL_CHECADAS, d["checadas"])
                self._celda(fila, COL_EMPLEADOS, d["empleados"])
                self._celda(fila, COL_PERIODO, d["periodo"])
                self._celda(fila, COL_RECHAZADAS, d["rechazadas"])
                self._celda(fila, COL_ESTADO, d["estado"], d["detalle"])
                self._formato(fila, d)
        finally:
            del bloqueo
        self.ui.qbtnLimpiar.setEnabled(bool(filas))
        n = len(filas)
        self.ui.qlblContadorArchivos.setText(
            "Sin archivos" if n == 0 else f"{n} archivo" + ("" if n == 1 else "s"))
        self._actualizar_quitar()

    def _celda(self, fila, col, texto, tooltip="", editable=False):
        tabla = self.ui.qtblArchivos
        item = tabla.item(fila, col)
        if item is None:
            item = QTableWidgetItem()
            flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if editable:
                flags |= Qt.ItemFlag.ItemIsEditable
            item.setFlags(flags)
            if col in _NUMERICAS:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            tabla.setItem(fila, col, item)
        if item.text() != texto:
            item.setText(texto)
        item.setToolTip(tooltip)

    def _formato(self, fila, d):
        """Texto del formato, o combo de candidatos solo para el archivo ambiguo."""
        tabla = self.ui.qtblArchivos
        combo = tabla.cellWidget(fila, COL_FORMATO)
        candidatos = d["candidatos"]
        if not candidatos:
            if combo is not None:
                tabla.removeCellWidget(fila, COL_FORMATO)
            self._celda(fila, COL_FORMATO, d["formato"])
            return
        self._celda(fila, COL_FORMATO, "")
        if combo is None:
            combo = QComboBox()
            combo.setObjectName("qcmbFormato")
            combo.currentIndexChanged.connect(
                lambda indice, c=combo: self.formato_elegido.emit(c.property("fila"), indice - 1))
            tabla.setCellWidget(fila, COL_FORMATO, combo)
        bloqueo = QSignalBlocker(combo)
        try:
            etiquetas = [MARCADOR_FORMATO] + list(candidatos)
            if [combo.itemText(i) for i in range(combo.count())] != etiquetas:
                combo.clear()
                combo.addItems(etiquetas)
            combo.setCurrentIndex(d["candidato"] + 1)
            combo.setProperty("fila", fila)
        finally:
            del bloqueo

    def mostrar_resumen(self, checadas: str, empleados: str, periodo: str) -> None:
        self.ui.qlblChecadasValor.setText(checadas)
        self.ui.qlblEmpleadosValor.setText(empleados)
        self.ui.qlblPeriodoValor.setText(periodo)

    def mostrar_problemas(self, bloqueos: list[str], advertencias: list[str]) -> None:
        ui = self.ui
        self._llenar_lista(ui.qlstBloqueos, [PREFIJO_BLOQUEO + t for t in bloqueos])
        self._llenar_lista(ui.qlstAdvertencias, [PREFIJO_AVISO + t for t in advertencias])
        ui.qlblBloqueosTitulo.setText(f"Bloquean la generación ({len(bloqueos)})")
        ui.qlblAdvertenciasTitulo.setText(f"Advertencias ({len(advertencias)})")
        ui.qfrmBloqueos.setVisible(bool(bloqueos))
        ui.qfrmAdvertencias.setVisible(bool(advertencias))
        ui.qlblSinProblemas.setVisible(not bloqueos and not advertencias)

    @staticmethod
    def _llenar_lista(lista, textos):
        lista.clear()
        for t in textos:
            item = QListWidgetItem(t)
            item.setToolTip(t)
            lista.addItem(item)

    def mostrar_rechazadas(self, filas: list[tuple[str, str, str]]) -> None:
        """Detalle (archivo, fila, motivo) de las filas rechazadas."""
        tabla = self.ui.qtblRechazadas
        tabla.setRowCount(len(filas))
        for r, valores in enumerate(filas):
            for c, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                tabla.setItem(r, c, item)
        self.ui.grpRechazadas.setTitle(f"Filas rechazadas ({len(filas)})")

    def establecer_aceptar_rechazos(self, habilitado: bool, marcado: bool) -> None:
        chk = self.ui.chkAceptarRechazadas
        bloqueo = QSignalBlocker(chk)
        try:
            chk.setEnabled(habilitado)
            chk.setChecked(marcado)
        finally:
            del bloqueo

    def establecer_generar(self, habilitado: bool, motivo: str, listo: bool = False) -> None:
        """Habilita 'Generar Genérico' y explica en texto el estado (no solo por color)."""
        self.ui.qbtnGenerar.setEnabled(habilitado)
        self.ui.qlblEstadoGenerar.setText(motivo)
        self.ui.qlblEstadoGenerar.setProperty("estado", "correcto" if listo else "inactivo")
        self._refrescar_estilo(self.ui.qlblEstadoGenerar)

    # ---------- internos ----------
    @staticmethod
    def _refrescar_estilo(widget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    def _actualizar_quitar(self) -> None:
        self.ui.qbtnQuitar.setEnabled(bool(self.filas_seleccionadas()))

    def _item_cambiado(self, item) -> None:
        if item.column() == COL_RELOJ:
            self.reloj_editado.emit(item.row(), item.text())

    def _empresa_cambiada(self, texto: str) -> None:
        mayusculas = texto.upper()
        if mayusculas != texto:
            edit = self.ui.qledEmpresa
            posicion = edit.cursorPosition()
            bloqueo = QSignalBlocker(edit)
            try:
                edit.setText(mayusculas)
                edit.setCursorPosition(posicion)
            finally:
                del bloqueo
        self.empresa_cambiada.emit(mayusculas)
