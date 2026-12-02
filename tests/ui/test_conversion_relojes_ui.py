# -*- coding: utf-8 -*-
"""Pantalla 'Consolidar relojes' (E3a-T3): vista y controlador con archivos sinteticos.

Sin dialogos modales: la vista expone `pedir_archivos`, `pedir_destino` y `mostrar_mensaje`,
que aqui se reemplazan.
"""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "servicios"))

import openpyxl  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox  # noqa: E402

from _archivos_reloj import (bloque_tarjeta, escribir_csv, escribir_xlsx,  # noqa: E402
                             filas_canonico, filas_fichaje, tarjeta)
from Controladores.controlador_conversion_relojes import ControladorConversionRelojes  # noqa: E402
from Controladores.controlador_principal import ControladorPrincipal  # noqa: E402
from Servicios.Relojes import consolidacion, exportador  # noqa: E402
from Vistas.vista_conversion_relojes import VistaConversionRelojes  # noqa: E402
from Vistas.vista_principal import VistaPrincipal  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
PER = "2026-11-18-2026-11-24"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class Dialogos:
    """Dobles de los dialogos de la vista."""

    def __init__(self, vista):
        self.archivos = []
        self.destino = ""
        self.carpetas = []
        self.sugeridos = []
        self.mensajes = []
        vista.pedir_archivos = self.pedir_archivos
        vista.pedir_destino = self.pedir_destino
        vista.mostrar_mensaje = lambda titulo, texto, nivel="info": self.mensajes.append(
            (nivel, titulo, texto))

    def pedir_archivos(self, carpeta):
        self.carpetas.append(carpeta)
        return [str(a) for a in self.archivos]

    def pedir_destino(self, sugerido):
        self.sugeridos.append(sugerido)
        return str(self.destino) if self.destino else ""


@pytest.fixture
def pantalla(app):
    vista = VistaConversionRelojes()
    controlador = ControladorConversionRelojes(vista)
    dlg = Dialogos(vista)
    yield vista, controlador, dlg
    vista.close()


def _planta(tmp_path, nombre="SEM-48.xlsx"):
    p = tmp_path / nombre
    escribir_xlsx(p, {"Ver Fichaje": filas_fichaje([
        ("016", "ANA PEREZ", "11/24/2026", "22:06:33"),
        ("016", "ANA PEREZ", "11/18/2026", "05:00:00"),
        ("2", "LUIS", "11/19/2026", "08:00:00")])})
    return p


def _oficina(tmp_path, nombre="OFICINA_47.csv"):
    p = tmp_path / nombre
    b = bloque_tarjeta("20261118-20261124", "OLGA (1)",
                       [["X", "20261118", "08:32", "16:45"]], ancho=7)
    escribir_csv(p, tarjeta([b]), encoding="utf-8-sig")
    return p


def _patio(tmp_path, nombre="PATIO_47.xlsx"):
    p = tmp_path / nombre
    b = bloque_tarjeta(PER, "NICO RUIZ\n(10)", [["X", "2026-11-18", "05:55:26", "15:00:43"]])
    escribir_xlsx(p, {"Employee Timecard": tarjeta([b])})
    return p


def _agregar(pantalla, *rutas):
    vista, _, dlg = pantalla
    dlg.archivos = list(rutas)
    vista.ui.qbtnAgregar.click()


def _tabla(vista, col):
    t = vista.ui.qtblArchivos
    return [t.item(f, col).text() for f in range(t.rowCount())]


def _estado(vista, fila):
    return vista.ui.qtblArchivos.item(fila, 7).text()


def _bloqueos(vista):
    lst = vista.ui.qlstBloqueos
    return [lst.item(i).text() for i in range(lst.count())]


# ---------- flujo basico ----------
def test_estado_inicial(pantalla):
    vista, _, _ = pantalla
    ui = vista.ui
    assert ui.qtblArchivos.rowCount() == 0
    assert not ui.qbtnGenerar.isEnabled() and not ui.qbtnQuitar.isEnabled()
    assert not ui.qbtnLimpiar.isEnabled() and not ui.chkAceptarRechazadas.isEnabled()
    assert ui.qtblArchivos.columnCount() == 8
    assert ui.qlblChecadasValor.text() == "0"


def test_agregar_varios_archivos_rellena_tabla_reloj_y_resumen(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path), _oficina(tmp_path))
    ui = vista.ui
    assert ui.qtblArchivos.rowCount() == 2
    assert _tabla(vista, 0) == ["SEM-48.xlsx", "OFICINA_47.csv"]
    assert _tabla(vista, 1) == ["PLANTA", "OFICINA"]
    assert _tabla(vista, 2) == ["Ver Fichaje de Asistencia", "Informe de tarjetas horarias"]
    assert _tabla(vista, 3) == ["3", "2"]
    assert _tabla(vista, 4) == ["2", "1"]
    assert _tabla(vista, 5) == ["18/11 al 24/11/2026", "18/11 al 24/11/2026"]
    assert ui.qlblChecadasValor.text() == "5"
    assert ui.qlblEmpleadosValor.text() == "3"
    assert ui.qlblPeriodoValor.text() == "18/11/2026 al 24/11/2026"
    assert _tabla(vista, 7) == ["Correcto", "Correcto"]
    assert dlg.mensajes == []


def test_mismo_archivo_no_se_agrega_dos_veces_y_recuerda_carpeta(pantalla, tmp_path):
    vista, _, dlg = pantalla
    p = _planta(tmp_path)
    _agregar(pantalla, p)
    _agregar(pantalla, p, _oficina(tmp_path))
    assert _tabla(vista, 0) == ["SEM-48.xlsx", "OFICINA_47.csv"]
    assert dlg.carpetas[0] == "" and dlg.carpetas[1] == str(tmp_path)


def test_agregar_cancelado_no_cambia_nada(pantalla):
    vista, _, _ = pantalla
    _agregar(pantalla)
    assert vista.ui.qtblArchivos.rowCount() == 0


def test_quitar_y_limpiar_no_tocan_los_originales(pantalla, tmp_path):
    vista, _, _ = pantalla
    a, b, c = _planta(tmp_path), _oficina(tmp_path), _patio(tmp_path)
    antes = {p: p.read_bytes() for p in (a, b, c)}
    _agregar(pantalla, a, b, c)
    assert not vista.ui.qbtnQuitar.isEnabled()
    vista.ui.qtblArchivos.selectRow(1)
    assert vista.ui.qbtnQuitar.isEnabled()
    vista.ui.qbtnQuitar.click()
    assert _tabla(vista, 0) == ["SEM-48.xlsx", "PATIO_47.xlsx"]
    vista.ui.qbtnLimpiar.click()
    assert vista.ui.qtblArchivos.rowCount() == 0
    assert not vista.ui.qbtnLimpiar.isEnabled()
    assert vista.ui.qlblChecadasValor.text() == "0"
    assert {p: p.read_bytes() for p in (a, b, c)} == antes


def test_reloj_editado_se_refleja_en_el_generico(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path), _oficina(tmp_path))
    vista.ui.qtblArchivos.item(0, 1).setText("PLANTA NORTE")
    vista.ui.qledEmpresa.setText("batab")
    dlg.destino = tmp_path / "g.xlsx"
    vista.ui.qbtnGenerar.click()
    ws = openpyxl.load_workbook(dlg.destino)["Generico"]
    assert {ws.cell(f, 6).value for f in range(2, ws.max_row + 1)} == {"PLANTA NORTE",
                                                                       "OFICINA"}


# ---------- empresa y boton Generar ----------
def test_generar_requiere_empresa_y_la_pone_en_mayusculas(pantalla, tmp_path):
    vista, _, _ = pantalla
    _agregar(pantalla, _planta(tmp_path))
    assert not vista.ui.qbtnGenerar.isEnabled()
    assert "empresa" in vista.ui.qlblEstadoGenerar.text().lower()
    vista.ui.qledEmpresa.setText("batab")
    assert vista.ui.qledEmpresa.text() == "BATAB"
    assert vista.ui.qbtnGenerar.isEnabled()
    vista.ui.qledEmpresa.setText("   ")
    assert not vista.ui.qbtnGenerar.isEnabled()


def test_exporta_con_argumentos_correctos_y_resultado_legible(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path), _oficina(tmp_path))
    vista.ui.qledEmpresa.setText("BATAB")
    dlg.destino = tmp_path / "salida.xlsx"
    vista.ui.qbtnGenerar.click()
    # el dialogo se abre con la carpeta del primer archivo y el nombre sugerido
    assert dlg.sugeridos == [str(tmp_path / "RELOJ_BATAB_CONSOLIDADO_20261118_A_20261124.xlsx")]
    ws = openpyxl.load_workbook(dlg.destino)["Generico"]
    assert [c.value for c in ws[1]] == list(exportador.ENCABEZADOS)
    filas = [[c.value for c in f] for f in ws.iter_rows(min_row=2)]
    assert len(filas) == 5
    assert [f[2] for f in filas] == [1, 1, 2, 16, 16]          # orden por No.
    assert {f[0] for f in filas} == {"BATAB"}
    assert filas[3][3] == datetime(2026, 11, 18, 5, 0)
    nivel, _, texto = dlg.mensajes[-1]
    assert nivel == "info" and str(dlg.destino) in texto
    assert "Checadas: 5" in texto and "Empleados: 3" in texto and "18/11/2026" in texto


def test_cancelar_el_dialogo_de_guardar_no_escribe(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    vista.ui.qbtnGenerar.click()
    assert dlg.mensajes == []
    assert sorted(p.name for p in tmp_path.iterdir()) == ["SEM-48.xlsx"]


def test_destino_existente_confirmado_por_el_dialogo_se_sobrescribe(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    destino = tmp_path / "g.xlsx"
    destino.write_bytes(b"previo")
    dlg.destino = destino
    vista.ui.qbtnGenerar.click()
    assert dlg.mensajes[-1][0] == "info"
    assert openpyxl.load_workbook(destino)["Generico"].max_row == 4


def test_destino_sin_extension_recibe_xlsx(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    dlg.destino = tmp_path / "salida"
    vista.ui.qbtnGenerar.click()
    assert (tmp_path / "salida.xlsx").is_file()


def test_destino_igual_a_un_original_se_rechaza_con_mensaje(pantalla, tmp_path):
    vista, _, dlg = pantalla
    original = _planta(tmp_path)
    antes = original.read_bytes()
    _agregar(pantalla, original)
    vista.ui.qledEmpresa.setText("B")
    dlg.destino = original
    vista.ui.qbtnGenerar.click()
    assert dlg.mensajes[-1][0] == "error" and "original" in dlg.mensajes[-1][2]
    assert original.read_bytes() == antes


def test_error_al_escribir_se_muestra_sin_romper(pantalla, tmp_path, monkeypatch):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    dlg.destino = tmp_path / "g.xlsx"

    def falla(*a, **k):
        raise PermissionError("el archivo esta abierto en Excel")
    monkeypatch.setattr(exportador, "exportar", falla)
    vista.ui.qbtnGenerar.click()
    nivel, _, texto = dlg.mensajes[-1]
    assert nivel == "error" and "abierto en Excel" in texto
    assert vista.ui.qbtnGenerar.isEnabled()


def test_carpeta_destino_inexistente_muestra_error_del_servicio(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    dlg.destino = tmp_path / "noexiste" / "g.xlsx"
    vista.ui.qbtnGenerar.click()
    assert dlg.mensajes[-1][0] == "error" and "carpeta" in dlg.mensajes[-1][2]


def test_excepcion_inesperada_al_consolidar_se_muestra(pantalla, tmp_path, monkeypatch):
    def revienta(*a, **k):
        raise RuntimeError("fallo raro")
    monkeypatch.setattr(consolidacion, "consolidar", revienta)
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    nivel, _, texto = dlg.mensajes[-1]
    assert nivel == "error" and "fallo raro" in texto and "inesperado" in texto.lower()


# ---------- bloqueos y advertencias ----------
def test_reloj_repetido_bloquea_y_se_explica(pantalla, tmp_path):
    vista, _, _ = pantalla
    _agregar(pantalla, _planta(tmp_path), _oficina(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    assert vista.ui.qbtnGenerar.isEnabled()
    vista.ui.qtblArchivos.item(1, 1).setText("planta")
    assert not vista.ui.qbtnGenerar.isEnabled()
    textos = _bloqueos(vista)
    assert any("reloj" in t.lower() for t in textos)
    assert all(t.startswith("Bloquea: ") for t in textos)
    assert vista.ui.qlblBloqueosTitulo.text() == f"Bloquean la generación ({len(textos)})"
    assert vista.ui.qlblSinProblemas.isHidden()
    assert "bloqueo" in vista.ui.qlblEstadoGenerar.text().lower()


def test_archivo_no_reconocido_bloquea(pantalla, tmp_path):
    vista, _, _ = pantalla
    raro = tmp_path / "raro.xlsx"
    escribir_xlsx(raro, {"H": [["algo", "raro"]]})
    _agregar(pantalla, raro)
    vista.ui.qledEmpresa.setText("B")
    assert not vista.ui.qbtnGenerar.isEnabled()
    assert vista.ui.qlstBloqueos.count() >= 1
    assert "No reconocido" in _estado(vista, 0)


def test_advertencia_no_bloquea_y_se_etiqueta(pantalla, tmp_path):
    vista, _, _ = pantalla
    p = tmp_path / "PATIO.xlsx"
    b = bloque_tarjeta(PER, "NICO (10)", [["X", "2026-11-30", "05:55", "15:00"]])
    escribir_xlsx(p, {"Employee Timecard": tarjeta([b])})
    _agregar(pantalla, p)
    vista.ui.qledEmpresa.setText("B")
    assert vista.ui.qbtnGenerar.isEnabled()
    assert vista.ui.qlstAdvertencias.count() == 1
    assert vista.ui.qlstAdvertencias.item(0).text().startswith("Aviso: ")
    assert vista.ui.qlblAdvertenciasTitulo.text() == "Advertencias (1)"


def _con_rechazadas(tmp_path):
    p = tmp_path / "SEM.xlsx"
    escribir_xlsx(p, {"Ver Fichaje": filas_fichaje([
        ("1", "ANA", "11/18/2026", "08:00:00"),
        ("1", "ANA", "13/18/2026", "09:00:00")])})
    return p


def test_filas_rechazadas_bloquean_hasta_aceptarlas_y_se_detallan(pantalla, tmp_path):
    vista, _, _ = pantalla
    ui = vista.ui
    _agregar(pantalla, _con_rechazadas(tmp_path))
    ui.qledEmpresa.setText("B")
    assert ui.chkAceptarRechazadas.isEnabled() and not ui.chkAceptarRechazadas.isChecked()
    assert not ui.qbtnGenerar.isEnabled()
    assert ui.qtblRechazadas.rowCount() == 1
    assert ui.qtblRechazadas.item(0, 0).text() == "SEM.xlsx"
    assert ui.qtblRechazadas.item(0, 1).text() == "4"
    assert "MM/DD/AAAA" in ui.qtblRechazadas.item(0, 2).text()
    assert _tabla(vista, 6) == ["1"]
    ui.chkAceptarRechazadas.setChecked(True)
    assert ui.qbtnGenerar.isEnabled()
    assert ui.qlstAdvertencias.count() == 1


def test_aceptar_rechazadas_se_reinicia_al_cambiar_la_lista(pantalla, tmp_path):
    vista, _, _ = pantalla
    ui = vista.ui
    _agregar(pantalla, _con_rechazadas(tmp_path))
    ui.chkAceptarRechazadas.setChecked(True)
    _agregar(pantalla, _oficina(tmp_path))
    assert not ui.chkAceptarRechazadas.isChecked() and ui.chkAceptarRechazadas.isEnabled()
    ui.chkAceptarRechazadas.setChecked(True)
    ui.qtblArchivos.selectRow(1)
    ui.qbtnQuitar.click()
    assert not ui.chkAceptarRechazadas.isChecked()
    ui.qbtnLimpiar.click()
    assert not ui.chkAceptarRechazadas.isEnabled() and ui.qtblRechazadas.rowCount() == 0


def test_ambiguedad_se_resuelve_con_el_combo_de_formato(pantalla, tmp_path):
    vista, _, _ = pantalla
    ui = vista.ui
    amb = tmp_path / "ambiguo PATIO.xlsx"
    escribir_xlsx(amb, {"Uno": filas_fichaje([("1", "A", "11/18/2026", "08:00:00")]),
                        "Dos": filas_canonico([("A", 1, datetime(2026, 11, 19, 8))])})
    _agregar(pantalla, amb, _planta(tmp_path))
    ui.qledEmpresa.setText("B")
    combo = ui.qtblArchivos.cellWidget(0, 2)
    assert isinstance(combo, QComboBox) and ui.qtblArchivos.cellWidget(1, 2) is None
    assert combo.count() == 3                    # marcador + 2 candidatos
    assert not ui.qbtnGenerar.isEnabled() and "Elegir formato" in _estado(vista, 0)
    assert any("formato" in t.lower() for t in _bloqueos(vista))
    combo.setCurrentIndex(2)
    assert ui.qtblArchivos.cellWidget(0, 2) is combo       # sigue ahi para poder cambiar
    assert _estado(vista, 0) == "Correcto"
    assert ui.qbtnGenerar.isEnabled()


def test_mismo_formato_en_dos_hojas_se_resuelve_eligiendo_hoja(pantalla, tmp_path):
    vista, _, _ = pantalla
    p = tmp_path / "dos.xlsx"
    f = filas_fichaje([("1", "A", "11/18/2026", "08:00:00")])
    escribir_xlsx(p, {"Uno": f, "Dos": f})
    _agregar(pantalla, p)
    combo = vista.ui.qtblArchivos.cellWidget(0, 2)
    assert combo.count() == 3 and "Dos" in combo.itemText(2)
    combo.setCurrentIndex(2)
    assert _estado(vista, 0) == "Correcto"
    combo.setCurrentIndex(0)
    assert "Elegir formato" in _estado(vista, 0)


# ---------- ventana principal ----------
@pytest.fixture
def ventana(app):
    vista = VistaPrincipal()
    controlador = ControladorPrincipal(vista, app)
    yield vista, controlador
    vista.close()


def test_modulo_registrado_y_creado_solo_al_abrirlo(ventana):
    vista, controlador = ventana
    assert list(controlador.modulos_disponibles) == ["conversion_relojes"]
    assert controlador.modulos_disponibles["conversion_relojes"]["titulo"] == "Consolidar relojes"
    assert vista.ui.qstwPaginas.count() == 1           # nada se crea al arrancar
    boton = vista.ui.qbtnConversionRelojes
    assert boton.isCheckable() and not boton.isChecked()
    boton.click()
    assert vista.ui.qstwPaginas.count() == 2
    pagina = vista.ui.qstwPaginas.currentWidget()
    assert isinstance(pagina, VistaConversionRelojes) and boton.isChecked()
    vista.ui.qstwPaginas.setCurrentIndex(0)
    boton.click()
    assert vista.ui.qstwPaginas.count() == 2           # no se vuelve a crear
    assert vista.ui.qstwPaginas.currentWidget() is pagina and boton.isChecked()


def test_cambio_de_tema_con_la_pagina_abierta(ventana, app):
    vista, controlador = ventana
    vista.resize(1100, 760)
    vista.ui.qbtnConversionRelojes.click()
    pagina = vista.ui.qstwPaginas.currentWidget()
    inicial = controlador.tema_actual
    hoja = app.styleSheet()
    vista.ui.qbtnTema.click()
    assert controlador.tema_actual != inicial and app.styleSheet() != hoja
    assert not vista.grab().isNull()
    vista.ui.qbtnTema.click()
    assert controlador.tema_actual == inicial
    assert vista.ui.qstwPaginas.currentWidget() is pagina


# ---------- .ui y archivo generado ----------
def test_ui_compila_y_el_py_generado_esta_al_dia(tmp_path):
    uic = RAIZ.parent / "PyPortable314" / "Lib" / "site-packages" / "PySide6" / "uic.exe"
    if not uic.is_file():
        pytest.skip("uic.exe del runtime portatil no disponible")
    for modulo in ("conversion_relojes", "principal"):
        salida = tmp_path / f"frm_{modulo}.py"
        subprocess.run([str(uic), "-g", "python", "-o", str(salida),
                        str(RAIZ / "Vistas" / f"frm_{modulo}.ui")], check=True)
        generado = (RAIZ / "Vistas" / f"frm_{modulo}.py").read_text(encoding="utf-8")
        assert generado.splitlines() == salida.read_text(encoding="utf-8").splitlines(), \
            f"frm_{modulo}.py esta desactualizado: ejecute compilar_ui.bat"


# ---------- correcciones: confirmacion del .xlsx agregado y archivos que cambian ----------
def test_xlsx_agregado_que_ya_existe_pide_confirmacion_y_por_defecto_no(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    existente = tmp_path / "salida.xlsx"
    existente.write_bytes(b"previo")
    dlg.destino = tmp_path / "salida"
    preguntas = []
    vista.confirmar_sobrescribir = lambda nombre: preguntas.append(nombre) or False
    vista.ui.qbtnGenerar.click()
    assert preguntas == ["salida.xlsx"] and existente.read_bytes() == b"previo"
    vista.confirmar_sobrescribir = lambda nombre: True
    vista.ui.qbtnGenerar.click()
    assert existente.read_bytes() != b"previo" and dlg.mensajes[-1][0] == "info"


def test_ruta_completa_xlsx_no_vuelve_a_preguntar(pantalla, tmp_path):
    vista, _, dlg = pantalla
    _agregar(pantalla, _planta(tmp_path))
    vista.ui.qledEmpresa.setText("B")
    existente = tmp_path / "g.xlsx"
    existente.write_bytes(b"previo")
    dlg.destino = existente
    vista.confirmar_sobrescribir = lambda nombre: pytest.fail("no debe preguntar")
    vista.ui.qbtnGenerar.click()
    assert dlg.mensajes[-1][0] == "info"


def test_archivo_que_cambia_antes_de_exportar_no_se_exporta(pantalla, tmp_path):
    vista, _, dlg = pantalla
    p = _planta(tmp_path)
    _agregar(pantalla, p)
    vista.ui.qledEmpresa.setText("B")
    escribir_xlsx(p, {"Ver Fichaje": filas_fichaje([("9", "NUEVO", "11/19/2026", "07:00:00")])})
    dlg.destino = tmp_path / "g.xlsx"
    vista.ui.qbtnGenerar.click()
    assert not dlg.destino.exists()
    nivel, _, texto = dlg.mensajes[-1]
    assert nivel == "aviso" and "SEM-48.xlsx" in texto and "generar" in texto.lower()
    assert vista.ui.qlblChecadasValor.text() == "1"          # pantalla refrescada
    dlg.mensajes.clear()
    vista.ui.qbtnGenerar.click()                              # ahora si coincide
    assert dlg.destino.is_file() and dlg.mensajes[-1][0] == "info"


def test_archivo_que_desaparece_antes_de_exportar_no_se_exporta(pantalla, tmp_path):
    vista, _, dlg = pantalla
    p = _planta(tmp_path)
    _agregar(pantalla, p)
    vista.ui.qledEmpresa.setText("B")
    p.unlink()
    dlg.destino = tmp_path / "g.xlsx"
    vista.ui.qbtnGenerar.click()
    assert not dlg.destino.exists() and dlg.mensajes[-1][0] == "aviso"
