# -*- coding: utf-8 -*-
"""Deteccion y conversion: cada formato se evalua por separado en cada hoja.

Exactamente un candidato -> se convierte; ninguno -> FormatoNoReconocido; dos o mas ->
FormatoAmbiguo (con los candidatos). La API acepta un formato (y hoja) explicitos.
"""
from dataclasses import replace

from Servicios.Relojes import formatos, lector
from Servicios.Relojes.errores import FormatoAmbiguo, FormatoNoReconocido
from Servicios.Relojes.modelos import Candidato


def detectar(hojas, formato=None, hoja=None):
    """Candidatos (formato, hoja) que reconocen alguna hoja."""
    if formato is not None:
        try:
            lista = [formatos.por_nombre(formato)]
        except KeyError:
            raise FormatoNoReconocido(f"Formato desconocido: '{formato}'.") from None
    else:
        lista = formatos.todos()
    if hoja is not None and hoja not in [h.nombre for h in hojas]:
        raise FormatoNoReconocido(f"El archivo no tiene la hoja '{hoja}'.")
    return [Candidato(f.NOMBRE, h.nombre)
            for h in hojas if hoja is None or h.nombre == hoja
            for f in lista if f.reconoce(h)]


def convertir_hojas(hojas, formato=None, hoja=None):
    candidatos = detectar(hojas, formato, hoja)
    if not candidatos:
        pedido = f" '{formato}'" if formato else ""
        raise FormatoNoReconocido(
            f"El archivo no coincide con ningún formato{pedido} conocido de reloj.")
    if len(candidatos) > 1:
        raise FormatoAmbiguo(candidatos)
    c = candidatos[0]
    h = next(x for x in hojas if x.nombre == c.hoja)
    resultado = formatos.por_nombre(c.formato).convertir(h)
    return replace(resultado, formato=c.formato, hoja=c.hoja)


def convertir_archivo(ruta, formato=None, hoja=None):
    """Lee (solo lectura) y convierte. Puede lanzar ErrorLectura, FormatoNoReconocido o
    FormatoAmbiguo."""
    return convertir_hojas(lector.leer_hojas(ruta), formato, hoja)
