# -*- coding: utf-8 -*-
"""Errores de dominio de la conversion de relojes (mensajes en espanol para el usuario)."""


class ErrorReloj(Exception):
    """Base de los errores de lectura, deteccion y consolidacion."""


class ErrorLectura(ErrorReloj):
    """Archivo ilegible, corrupto o de tipo no soportado."""


class FormatoNoReconocido(ErrorReloj):
    """Ninguna hoja coincide con un formato (o el formato pedido no coincide)."""


class FormatoAmbiguo(ErrorReloj):
    """Dos o mas formatos/hojas coinciden: el usuario debe elegir."""

    def __init__(self, candidatos):
        self.candidatos = tuple(candidatos)
        lista = "; ".join(f"{c.formato} (hoja '{c.hoja}')" for c in self.candidatos)
        super().__init__(f"El archivo coincide con mas de un formato: {lista}. "
                         "Elija el formato que corresponde.")


class ErrorExportacion(ErrorReloj):
    """La exportacion se rechaza (bloqueos, sobrescritura, destino invalido)."""
