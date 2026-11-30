import pytest

from motor.normalizar import (
    es_vacio,
    nombre_lugar,
    slug,
    texto_busqueda,
    valor_canonico,
)


def test_vacios():
    assert es_vacio(None)
    assert es_vacio("")
    assert es_vacio("\xa0")
    assert es_vacio("   ")
    assert not es_vacio("0")


def test_si_no():
    valores = ["Si", "SI", "si", "sí", "No", "NO", "no"]
    assert [valor_canonico(v) for v in valores] == ["si"] * 4 + ["no"] * 3


def test_no_aplica():
    assert {valor_canonico(v) for v in ["No aplica", "NA", "N/A", "NG", "n/a"]} == {
        "no_aplica"
    }


def test_numero():
    assert valor_canonico("4,5") == "4.5"
    assert valor_canonico(10) == "10"
    assert valor_canonico(4.5) == "4.5"


def test_guion_salto():
    assert texto_busqueda("presu-\npuesto Público") == "presupuesto publico"


def test_lugar():
    assert nombre_lugar("Bogotá D.C") == nombre_lugar("BOGOTÁ, D.C.")
    assert nombre_lugar("Departamento de Boyacá") == "boyaca"


def test_slug():
    assert slug("Tarifa ICA - Año 2024") == "tarifa_ica_ano_2024"


@pytest.mark.parametrize("a,b", [
    ("No aplique", "no_aplica"), ("N/A", ""), (None, "No aplica"), ("NG", "no aplica"),
    ("1UVT", "una (1) UVT"), ("tres (3,0) UVT", "3 UVT"), ("30 %", "treinta por ciento"),
    ("3 x 1000", "tres por mil"), ("Artículo 33", "articulo 33."),
])
def test_texto_libre_canonico_equivalentes(a, b):
    from motor.normalizar import texto_libre_canonico
    assert texto_libre_canonico(a) == texto_libre_canonico(b)


def test_texto_libre_canonico_distingue_lo_distinto():
    from motor.normalizar import texto_libre_canonico
    assert texto_libre_canonico("Presupuesto") != texto_libre_canonico("no_aplica")
    assert texto_libre_canonico("30 %") != texto_libre_canonico("40 %")
    assert texto_libre_canonico("no_aplica") == ""


def test_porcentaje_no_se_diluye():
    from motor.normalizar import texto_libre_canonico
    assert texto_libre_canonico("30 %") == "30 pct"
    assert texto_libre_canonico("Impuesto mínimo de 30 %") == "impuesto minimo de 30 pct"


def test_numeros_canonicos_y_no_aplica_explicito():
    from motor.normalizar import (numeros_canonicos, texto_libre_canonico,
                                  texto_libre_dice_no_aplica, texto_libre_es_no_aplica)
    assert numeros_canonicos(texto_libre_canonico("una (1) UVT y 1 UVT, 30 %")) == {"1": 2, "30": 1}
    assert numeros_canonicos("sin cifras") == {}
    assert texto_libre_es_no_aplica(None) and texto_libre_es_no_aplica("No aplique")
    assert texto_libre_dice_no_aplica("no_aplica") and not texto_libre_dice_no_aplica("")
    assert not texto_libre_dice_no_aplica(None) and not texto_libre_dice_no_aplica("Presupuesto")


def test_numeral_de_lista_no_es_cifra():
    from motor.normalizar import numeros_canonicos, texto_libre_canonico as c
    assert c("8. Los proyectos energéticos") == c("Los proyectos energéticos")
    assert c("6. Uno. 7. Dos. 10. Tres") == c("Uno. Dos. Tres")
    assert c("Artículo 33. Los proyectos") != c("Artículo Los proyectos")
    assert numeros_canonicos(c("2. Ley 56 de 1981")) == {"56": 1, "1981": 1}
    assert c("1.5 UVT") != c("UVT")
