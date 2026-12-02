# -*- coding: utf-8 -*-
"""Estructuras de datos de la conversion de relojes (sin logica de formato)."""
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Hoja:
    """Una hoja como filas planas de valores (fila 1 = indice 0)."""
    nombre: str
    filas: list

    def celda(self, fila, col):
        """Valor en (fila, col) base 1; None fuera de rango."""
        if 1 <= fila <= len(self.filas):
            f = self.filas[fila - 1]
            if 1 <= col <= len(f):
                return f[col - 1]
        return None


@dataclass(frozen=True)
class ChecadaLeida:
    numero: int
    nombre: str
    fecha_hora: datetime
    fila: int  # fila del archivo de origen (base 1)


@dataclass(frozen=True)
class FilaRechazada:
    fila: int
    motivo: str


@dataclass(frozen=True)
class Candidato:
    formato: str
    hoja: str


@dataclass
class Conversion:
    """Resultado de convertir una hoja con un formato."""
    checadas: list = field(default_factory=list)
    rechazadas: list = field(default_factory=list)
    sin_checadas: int = 0
    filas_leidas: int = 0
    periodo_declarado: tuple | None = None   # (date, date)
    periodo_derivado: tuple | None = None    # (date, date) de las checadas
    fuera_periodo: int = 0
    formato: str = ""
    hoja: str = ""

    @property
    def periodo(self):
        return self.periodo_declarado or self.periodo_derivado


def rango_de(fechas):
    fechas = list(fechas)
    return (min(fechas), max(fechas)) if fechas else None


def fuera_de(checadas, periodo):
    """Cuantas checadas caen fuera del periodo (ambos limites inclusive)."""
    if periodo is None:
        return 0
    ini, fin = periodo
    return sum(1 for c in checadas if not ini <= c.fecha_hora.date() <= fin)
