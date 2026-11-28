"""Requisito del propietario (28/11/2026, doc. 03 13 fila E6): cada alerta del catalogo y cada clave de
parametro legal/patronal lleva en el codigo su texto de proposito y de uso (cuando usarlo o que hacer al
recibirla). Es la fuente unica del manual y de la ayuda en pantalla: esta prueba impide agregar una alerta o
un parametro sin descripcion y detecta entradas huerfanas en el catalogo de textos."""
import pytest

from Dominio import alimentos, normatividad as n
from Dominio import tolerancias
from Dominio.alertas import CATALOGO
from Dominio.parametros_ayuda import TEXTOS_PARAMETROS, TextoAyuda, texto_de_parametro


def claves_de_parametro_en_el_codigo() -> set[str]:
    """Toda clave de parametro conocida: constantes de normatividad, tolerancias, alimentos y semillas."""
    claves = {
        valor for nombre, valor in vars(n).items()
        if nombre.isupper() and not nombre.startswith(("_", "ORIGEN_")) and isinstance(valor, str)
    }
    claves |= set(tolerancias.CLAVES_TOLERANCIA)
    for comida in alimentos.COMIDAS:
        claves |= {alimentos.clave_extra_min(comida), alimentos.clave_inicio_desde(comida), alimentos.clave_fin_desde(comida)}
    claves |= {v.clave for v in (*n.SEMILLA_LEGAL, *n.SEMILLA_PATRONAL)}
    return claves


def _texto_valido(texto: str) -> bool:
    return isinstance(texto, str) and len(texto.strip()) >= 20 and "TODO" not in texto


@pytest.mark.parametrize("codigo", list(CATALOGO))
def test_cada_alerta_del_catalogo_tiene_proposito_y_uso(codigo):
    d = CATALOGO[codigo]
    assert _texto_valido(d.proposito), f"{codigo} sin texto de proposito"
    assert _texto_valido(d.uso), f"{codigo} sin texto de uso"


def test_el_catalogo_de_alertas_cubre_al01_a_al15():
    assert tuple(CATALOGO) == tuple(f"AL{i:02d}" for i in range(1, 16))


def test_cada_clave_de_parametro_tiene_proposito_y_uso():
    sin_texto = sorted(c for c in claves_de_parametro_en_el_codigo() if c not in TEXTOS_PARAMETROS)
    assert sin_texto == [], f"parametros sin texto de ayuda: {sin_texto}"
    for clave in claves_de_parametro_en_el_codigo():
        texto = texto_de_parametro(clave)
        assert isinstance(texto, TextoAyuda)
        assert _texto_valido(texto.proposito), f"{clave} sin proposito"
        assert _texto_valido(texto.uso), f"{clave} sin uso"


def test_el_catalogo_de_textos_no_tiene_claves_huerfanas():
    assert sorted(set(TEXTOS_PARAMETROS) - claves_de_parametro_en_el_codigo()) == []


def test_una_clave_desconocida_no_inventa_texto():
    with pytest.raises(KeyError):
        texto_de_parametro("clave_que_no_existe")


def test_la_prueba_detecta_una_clave_nueva_sin_descripcion(monkeypatch):
    monkeypatch.setattr(n, "CLAVE_NUEVA_SIN_TEXTO", "clave_nueva_sin_texto", raising=False)
    assert "clave_nueva_sin_texto" in claves_de_parametro_en_el_codigo()
    assert "clave_nueva_sin_texto" not in TEXTOS_PARAMETROS
