# -*- coding: utf-8 -*-
"""Los mensajes al usuario de Servicios/Relojes llevan acentos correctos."""
import pytest

from _archivos_reloj import bloque_tarjeta, escribir_xlsx, tarjeta
from Servicios.Relojes import exportador, lector
from Servicios.Relojes.consolidacion import EntradaArchivo, consolidar
from Servicios.Relojes.errores import ErrorExportacion, ErrorLectura, FormatoAmbiguo
from Servicios.Relojes.modelos import Candidato

def test_sin_archivos_con_acentos(tmp_path):
    c = consolidar([])
    assert c.bloqueos[0].mensaje == "No se seleccionó ningún archivo."


def test_ambiguo_con_acento():
    msg = str(FormatoAmbiguo([Candidato("A", "h1"), Candidato("B", "h2")]))
    assert "más de un formato" in msg


def test_lector_con_acentos(tmp_path):
    p = tmp_path / "x.txt"
    p.write_text("a")
    with pytest.raises(ErrorLectura, match="extensión|soportado"):
        lector.leer_hojas(p)


def test_exportacion_con_acentos(tmp_path):
    c = consolidar([EntradaArchivo(tmp_path / "no.xlsx", "X")])
    with pytest.raises(ErrorExportacion, match="generación"):
        exportador.exportar(c, tmp_path / "g.xlsx", "B")


def test_periodos_distintos_con_acentos(tmp_path):
    a, b = tmp_path / "a.xlsx", tmp_path / "b.xlsx"
    for p, per, f in ((a, "2026-11-18-2026-11-24", "2026-11-18"),
                      (b, "2026-11-25-2026-12-01", "2026-11-25")):
        escribir_xlsx(p, {"Employee Timecard": tarjeta([bloque_tarjeta(
            per, "ANA (1)", [["X", f, "08:00", "16:00"]])])})
    c = consolidar([EntradaArchivo(a, "A"), EntradaArchivo(b, "B")])
    msgs = " ".join(x.mensaje for x in c.bloqueos)
    assert "períodos distintos" in msgs
