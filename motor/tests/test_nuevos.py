import pytest

from motor import muestras


def _fila(sha, dane, anio, tipo="Acuerdo", mod="False", digital="10", corrupto="0"):
    return {"sha256": sha, "dane": dane, "anio": anio, "tipo_doc": tipo, "es_modificacion": mod,
            "digital": digital, "texto_corrupto": corrupto}


FILAS = [
    _fila("oro1", "100", "2020"),
    _fila("a_viejo", "200", "2015"), _fila("a_nuevo", "200", "2022"),
    _fila("a_mod", "200", "2022", mod="True"),
    _fila("b", "300", "2019"), _fila("c", "400", "2018", tipo="Decreto"),
    _fila("d", "500", "2021", digital="0"), _fila("e", "600", "2021", corrupto="3"),
    _fila("f", "100", "2023"),  # municipio del set de oro
    _fila("g", "700", "2017"),
]


def test_toma_el_acuerdo_vigente_y_excluye_el_oro():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=10)
    assert "oro1" not in sel and "a_nuevo" in sel
    assert not {"a_viejo", "a_mod", "c", "d", "e"} & set(sel)
    assert set(sel) == {"a_nuevo", "b", "f", "g"}


def test_prioriza_municipios_fuera_del_oro_y_es_reproducible():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=3, semilla=7)
    assert "f" not in sel and len(sel) == 3
    assert sel == muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=3, semilla=7)


def test_salta_documentos_que_no_tratan_el_ica():
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1"}, n=10, menciona_ica=lambda s: s != "b")
    assert "b" not in sel


def test_nuevos_se_elige_una_vez_y_queda_fijo(tmp_path, monkeypatch):
    from motor import corrida
    llamadas = []

    def sel(filas, excluir, **kw):
        llamadas.append(excluir)
        return ["x2", "x1"]

    monkeypatch.setattr(corrida.muestras, "seleccionar_nuevos", sel)
    monkeypatch.setattr(corrida, "_leer", lambda p: [{"sha256": "oro"}])
    monkeypatch.setattr(corrida, "particion", lambda: {"aj": "ajuste"})
    ruta = tmp_path / "nuevos.csv"
    assert corrida.nuevos(ruta) == ["x2", "x1"]
    assert corrida.nuevos(ruta) == ["x1", "x2"]  # leído del archivo
    assert len(llamadas) == 1 and llamadas[0] == {"oro", "aj"}


def test_documentos_objetivo_de_nuevos(monkeypatch):
    from motor import corrida
    monkeypatch.setattr(corrida, "nuevos", lambda grupo="nuevos": ["n1", "n2"])
    assert corrida.documentos_objetivo("nuevos", {"a": "ajuste"}) == ["n1", "n2"]


def test_menciona_ica_cuenta_el_nombre_del_impuesto(monkeypatch):
    from motor import corrida
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda sha: {
        1: "Impuesto de Industria y Comercio. " * 3, 2: None})
    assert corrida.menciona_ica("x")
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda sha: {
        1: "Impuesto predial; industria y comercio una vez"})
    assert not corrida.menciona_ica("x")


def test_regex_de_titulo_de_exclusion():
    from motor.verde_verificado import _TITULO_EXCLUSION
    assert _TITULO_EXCLUSION.search("actividades no sujetas")
    assert not _TITULO_EXCLUSION.search("sujetos pasivos")


# ---- holdouts sucesivos: nuevos2, nuevos3… sin repetir documentos ni municipios ----

def test_excluir_danes_saca_todo_el_municipio():
    # a_nuevo (DANE 200) ya se usó: no vale tomar a_viejo, otra versión del mismo acuerdo
    sel = muestras.seleccionar_nuevos(FILAS, {"oro1", "a_nuevo"}, n=10, excluir_danes={"200"})
    assert not {"a_nuevo", "a_viejo", "a_mod"} & set(sel)
    assert set(sel) == {"b", "f", "g"}


def test_es_holdout_y_numero():
    from motor import corrida
    assert corrida.es_holdout("nuevos") and corrida.es_holdout("nuevos2")
    assert not corrida.es_holdout("ajuste") and not corrida.es_holdout("nuevosx")
    assert corrida.numero_holdout("nuevos") == 0 and corrida.numero_holdout("nuevos3") == 3


def test_holdout_nuevo_excluye_los_anteriores_y_sus_municipios(tmp_path, monkeypatch):
    from motor import corrida
    llamadas = []

    def sel(filas, excluir, **kw):
        llamadas.append((excluir, kw))
        return ["y1"]

    muestras.escribir_particion({"n1": "nuevos", "n2": "nuevos"}, tmp_path / "nuevos.csv")
    monkeypatch.setattr(corrida.muestras, "seleccionar_nuevos", sel)
    corpus_filas = [{"sha256": "n1", "dane": "11"}, {"sha256": "n2", "dane": "22"},
                    {"sha256": "z", "dane": "33"}]
    monkeypatch.setattr(corrida, "_leer", lambda p: corpus_filas if p.name == "corpus.csv"
                        else [{"sha256": "oro"}])
    monkeypatch.setattr(corrida, "particion", lambda: {"aj": "ajuste"})
    assert corrida.nuevos(tmp_path / "nuevos2.csv", grupo="nuevos2") == ["y1"]
    excluir, kw = llamadas[0]
    assert excluir == {"oro", "aj", "n1", "n2"}
    assert kw["excluir_danes"] == {"11", "22"}
    assert kw["semilla"] != corrida.config.SEMILLA  # otra semilla que la de `nuevos`
    assert muestras.leer_particion(tmp_path / "nuevos2.csv") == {"y1": "nuevos2"}


def test_documentos_objetivo_de_un_holdout_numerado(monkeypatch):
    from motor import corrida
    monkeypatch.setattr(corrida, "nuevos", lambda grupo="nuevos": [grupo])
    assert corrida.documentos_objetivo("nuevos2", {}) == ["nuevos2"]


def test_cli_acepta_holdouts_numerados():
    from motor import cli
    assert cli._grupo("nuevos4") == "nuevos4" and cli._grupo("ajuste") == "ajuste"
    with pytest.raises(Exception):
        cli._grupo("cualquiera")
