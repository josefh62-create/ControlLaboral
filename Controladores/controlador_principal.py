# -*- coding: utf-8 -*-
# Controladores/controlador_principal.py
"""Controlador de la ventana principal: modulos, tema y salida."""

from ClasesComunes.temas import alternar_tema, aplicar_tema, tema_del_sistema
from Controladores.controlador_base import ControladorBase


def _crear_conversion_relojes():
    """Fabrica del modulo 'Consolidar relojes' (importa su trio solo al abrirlo)."""
    from Controladores.controlador_conversion_relojes import ControladorConversionRelojes
    from Vistas.vista_conversion_relojes import VistaConversionRelojes

    return ControladorConversionRelojes(VistaConversionRelojes())


class ControladorPrincipal(ControladorBase):
    """Coordina VistaPrincipal y los modulos registrados en `modulos_disponibles`.

    Estructura de cada entrada: clave -> {"titulo": str, "crear": callable() -> controlador}.
    El controlador creado expone su pagina en `.vista` (un QWidget). Un modulo se crea la
    primera vez que se abre (su pagina se agrega al QStackedWidget y se llama a
    `inicializar_modulo()`); al volver a el se llama a `refrescar_datos()`.
    Para agregar un modulo: su boton en el sidebar (frm_principal.ui + `_sidebar_botones`)
    y una entrada aqui.
    """

    def __init__(self, vista, app):
        super().__init__(vista=vista)
        self.app = app
        self.modulos_disponibles: dict[str, dict] = {
            "conversion_relojes": {"titulo": "Consolidar relojes",
                                   "crear": _crear_conversion_relojes},
        }
        self._controladores: dict[str, ControladorBase] = {}
        self.tema_actual = aplicar_tema(app, tema_del_sistema(app))
        vista.tema_solicitado.connect(self.alternar_tema)
        vista.salir_solicitado.connect(self.salir)
        vista.modulo_solicitado.connect(self.abrir_modulo)

    def abrir_modulo(self, clave: str) -> None:
        """Abre el modulo registrado (creandolo la primera vez) y marca su boton."""
        modulo = self.modulos_disponibles.get(clave)
        if modulo is None:
            return
        controlador = self._controladores.get(clave)
        if controlador is None and modulo.get("crear") is not None:
            controlador = modulo["crear"]()
            controlador.main = self
            self._controladores[clave] = controlador
            self.vista.agregar_pagina(controlador.vista)
            controlador.inicializar_modulo()
        elif controlador is not None:
            controlador.refrescar_datos()
        if controlador is not None:
            self.vista.mostrar_pagina(controlador.vista)
        self.vista.actualizar_sidebar(clave)

    def alternar_tema(self) -> None:
        self.tema_actual = alternar_tema(self.app, self.tema_actual)

    def salir(self) -> None:
        self.vista.close()
