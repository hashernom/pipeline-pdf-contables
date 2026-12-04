import copy
import json

import pytest

from fixtures import CITA, entorno_corpus, leer
from motor import catalogo, config, llm, muestras
from motor.catalogo import Bloque, Campo, Catalogo
from motor.cli import main
from motor.corrida import (COLUMNAS_EXTRACCION, correr, documentos_objetivo,
                           estimar_costo, estimar_detalle, estimar_segundo_intento)
from motor.oro import construir

BK = "tarifas.tarifas_actividades_economicas"
PK = BK + ".presencia_tarifa"
CK = BK + ".agricultura_minimo"
CAT = Catalogo(version="t", fuente="t", bloques=[Bloque(
    key=BK, nombre="Tarifas", hoja="Tarifas", columnas={"art": "G", "pag": "H", "cita": "I"},
    palabras_clave=["sujetos pasivos"], presencia_key=PK, criterio_presencia="si hay tarifa",
    campos=[Campo(key=CK, nombre="Agricultura mínimo", columna="K", tipo="numero",
                  unidad="por_mil", criterio="tarifa mínima")])])


@pytest.fixture
def entorno(entorno_corpus, monkeypatch):
    t = entorno_corpus
    construir(t / "oro", documentos_csv=t / "documentos.csv")
    catalogo.guardar_yaml(CAT, t / "variables.yaml")
    monkeypatch.setattr(config, "ORO", t / "oro")
    monkeypatch.setattr(config, "EXTRACCION", t / "extraccion")
    monkeypatch.setattr(config, "CATALOGO", t / "variables.yaml")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "clave-de-prueba")
    monkeypatch.delenv("OPENCODE_GO_API_KEY", raising=False)
    monkeypatch.delenv("MOTOR_PROVEEDOR", raising=False)
    return t


def cliente(tmp_path, pedidos=None):
    texto = json.dumps({"estado": "ENCONTRADO", "articulo": "39", "pagina": 2, "cita": CITA,
                        "campos": {PK: "si", CK: "4.5"}, "unidades": {CK: "por_mil"}})

    def t(req):
        if pedidos is not None:
            pedidos.append(req)
        return {"texto": texto, "finish_reason": "stop",
                "uso": {"entrada": 100, "cache": 20, "salida": 30}}
    return llm.Cliente(tmp_path / "cache", transporte=t)


def test_corrida_escribe_csv_ordenado_y_reproducible(entorno):
    a = correr("ajuste", "localizada", None, cliente(entorno), entorno / "a")
    b = correr("ajuste", "localizada", None, cliente(entorno), entorno / "b")
    assert a.name == "extracciones_ajuste_localizada.csv"
    assert a.read_bytes() == b.read_bytes()
    filas = leer(a)
    assert list(filas[0]) == COLUMNAS_EXTRACCION
    assert sorted(f["rol"] for f in filas) == ["campo", "presencia"]
    campo, pres = sorted(filas, key=lambda f: f["rol"])
    assert pres["estado"] == "ENCONTRADO" and pres["check_cita"] == "pasa" and pres["valor"] == "si" and pres["archivo"].endswith(".pdf")
    assert pres["grupo"] == "ajuste" and pres["pagina"] == "2" and pres["pagina_encontrada"] == "2"
    assert pres["paginas_contexto"] == "1;2" and campo["valor"] == "4.5"
    assert (pres["tokens_entrada"], pres["tokens_cache"], pres["tokens_salida"]) == ("100", "20", "30")
    assert (campo["tokens_entrada"], campo["tokens_salida"]) == ("", "")


def test_costo_real_no_cuenta_respuestas_de_cache(entorno, capsys):
    correr("ajuste", "localizada", None, cliente(entorno), entorno / "a")
    assert "costo real: 0.0000" not in capsys.readouterr().out
    correr("ajuste", "localizada", None, cliente(entorno), entorno / "b")
    assert "costo real: 0.0000" in capsys.readouterr().out


def test_ajuste_no_se_usa_a_si_mismo(entorno):
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    refs, _ = muestras.referencias(entorno / "oro" / "set_de_oro.csv")
    part = {sha: "ajuste"}
    assert muestras.ejemplos(refs, part, BK)  # sin excluir, sí saldría como ejemplo
    pedidos = []
    correr("ajuste", "localizada", None, cliente(entorno, pedidos), entorno / "a")
    assert pedidos and all("EJEMPLOS" not in m["content"] for p in pedidos for m in p["messages"])


def test_documentos_objetivo(entorno):
    part = {"b": "ajuste", "a": "prueba", "c": "ajuste"}
    assert documentos_objetivo("ajuste", part) == ["b", "c"]
    assert documentos_objetivo("prueba", part) == ["a"]
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    assert documentos_objetivo("todos", part) == sorted({"a", "b", "c", sha})


def test_estimar_costo_completa_cuenta_cache_desde_el_segundo_bloque(entorno):
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    uno = estimar_costo([sha], CAT, "completa")
    dos = Catalogo(version="t", fuente="t", bloques=CAT.bloques * 2)
    assert uno > 0 and uno < estimar_costo([sha], dos, "completa") < 2 * uno
    assert estimar_costo([sha], CAT, "localizada") > 0


@pytest.mark.parametrize("estrategia", ["localizada", "completa"])
def test_estimacion_de_corrida_repetida_es_cero(entorno, estrategia):
    cli = cliente(entorno)
    correr("ajuste", estrategia, None, cli, entorno / "a")
    part = muestras.leer_particion(entorno / "extraccion" / "particion.csv")
    shas = documentos_objetivo("ajuste", part)
    assert estimar_costo(shas, CAT, estrategia, llm.Cliente(entorno / "otra_cache")) > 0
    d = estimar_detalle(shas, CAT, estrategia, cli)
    assert d.costo_usd == 0.0
    assert d.bloques_cache == d.bloques == len(shas) * len(CAT.bloques)
    assert d.documentos_cache == d.documentos == len(shas)
    assert estimar_costo(shas, CAT, estrategia, cli) == 0.0


def test_estimacion_con_cache_parcial_es_menor(entorno):
    cli = cliente(entorno)
    correr("ajuste", "completa", None, cli, entorno / "a")  # solo el primer bloque queda en caché
    part = muestras.leer_particion(entorno / "extraccion" / "particion.csv")
    shas = documentos_objetivo("ajuste", part)
    otro = copy.copy(CAT.bloques[0])
    otro.key, otro.nombre = "tarifas.otro_bloque", "Otro bloque"
    dos = Catalogo(version="t", fuente="t", bloques=[CAT.bloques[0], otro])
    sin = estimar_detalle(shas, dos, "completa", llm.Cliente(entorno / "otra_cache"))
    con = estimar_detalle(shas, dos, "completa", cli)
    assert sin.bloques_cache == 0 and sin.costo_usd > 0
    assert 0 < con.bloques_cache < con.bloques == sin.bloques
    assert con.documentos_cache < con.documentos
    assert 0 < con.costo_usd < sin.costo_usd


def test_cli_muestra_lo_que_sale_de_cache(monkeypatch, entorno, capsys):
    falso = cliente(entorno)
    monkeypatch.setattr(llm, "Cliente", lambda cache_dir: falso)
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "completa", "--si"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda *_: "n")
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "completa"]) == 1
    out = capsys.readouterr().out
    assert "De caché" in out and "0.00 USD" in out


def test_tope_de_costo_detiene(monkeypatch, entorno, capsys):
    monkeypatch.setattr(config, "TOPE_USD_CORRIDA", 0.0)
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "completa", "--si"]) == 2
    assert "tope" in capsys.readouterr().err.lower()
    assert (entorno / "extraccion" / "particion.csv").exists()
    assert not list((entorno / "extraccion").glob("extracciones_*"))


def test_cli_corre_con_confirmacion(monkeypatch, entorno):
    falso = cliente(entorno)
    monkeypatch.setattr(llm, "Cliente", lambda cache_dir: falso)
    monkeypatch.setattr("builtins.input", lambda *_: "n")
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "localizada"]) == 1
    monkeypatch.setattr("builtins.input", lambda *_: "s")
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "localizada", "--limite", "1"]) == 0
    assert (entorno / "extraccion" / "extracciones_ajuste_localizada.csv").exists()


def test_corrida_escribe_resumen_de_costo(entorno):
    correr("ajuste", "localizada", None, cliente(entorno), entorno / "a")
    resumen = json.loads((entorno / "a" / "resumen_ajuste_localizada.json").read_text(encoding="utf-8"))
    assert set(resumen) == {"documentos", "documentos_fallidos", "costo_usd_real",
                            "costo_usd_piloto", "segundos_total", "segundos_piloto",
                            "segundo_intento_rojos"}
    assert resumen["segundo_intento_rojos"] is False
    assert resumen["documentos"] >= 1 and resumen["costo_usd_real"] > 0
    assert resumen["segundos_total"] >= 0 and resumen["segundos_piloto"] >= 0


def test_resumen_conserva_costo_del_piloto_si_sale_de_cache(entorno):
    cl = cliente(entorno)
    correr("ajuste", "localizada", None, cl, entorno / "a")
    correr("ajuste", "localizada", None, cl, entorno / "b")  # todo desde la caché
    a, b = (json.loads((entorno / d / "resumen_ajuste_localizada.json").read_text(encoding="utf-8"))
            for d in "ab")
    assert a["costo_usd_real"] > 0 and b["costo_usd_real"] == 0
    assert b["costo_usd_piloto"] == a["costo_usd_piloto"] > 0
    assert b["segundos_piloto"] == pytest.approx(a["segundos_piloto"], abs=1e-3)


def test_costo_de_documento_fallido_a_mitad_se_cuenta_en_lo_real(entorno, monkeypatch):
    from motor import corpus, corrida
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    malo = "f" * 64
    monkeypatch.setattr(corrida, "documentos_objetivo", lambda g, p: [sha, malo])
    real = corrida.extraer_bloque

    def extraer(b, paginas, cl, ej, citas, est, s):
        if s == malo:
            cl.completar([{"role": "user", "content": "otro JSON"}])  # paga y luego falla
            raise Error402("Insufficient Balance")
        return real(b, paginas, cl, ej, citas, est, s)
    monkeypatch.setattr(corrida, "extraer_bloque", extraer)
    paginas = corpus.paginas_con_texto(sha)
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda s: paginas)
    correr("ajuste", "localizada", None, cliente(entorno), entorno / "a")
    r = json.loads((entorno / "a" / "resumen_ajuste_localizada.json").read_text(encoding="utf-8"))
    uno = llm.Uso(100, 20, 30, 0).costo_usd()
    assert r["costo_usd_piloto"] == pytest.approx(uno, abs=1e-6)
    assert r["costo_usd_real"] == pytest.approx(2 * uno, abs=1e-6)


class Error402(Exception):
    pass


def _cliente_que_falla(tmp_path):
    def t(req):
        raise Error402("Insufficient Balance")
    return llm.Cliente(tmp_path / "cache", transporte=t)


def test_un_documento_fallido_no_detiene_la_corrida(entorno, monkeypatch, capsys):
    from motor import corpus, corrida
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    malo = "f" * 64
    monkeypatch.setattr(corrida, "documentos_objetivo", lambda g, p: [sha, malo])
    real = corrida.extraer_bloque

    def extraer(b, paginas, cl, ej, citas, est, s):
        if s == malo:
            raise Error402("Insufficient Balance")
        return real(b, paginas, cl, ej, citas, est, s)
    monkeypatch.setattr(corrida, "extraer_bloque", extraer)
    paginas = corpus.paginas_con_texto(sha)
    monkeypatch.setattr(corrida.corpus, "paginas_con_texto", lambda s: paginas)
    ruta = correr("ajuste", "localizada", None, cliente(entorno), entorno / "a")
    assert {f["sha256"] for f in leer(ruta)} == {sha}
    resumen = json.loads((entorno / "a" / "resumen_ajuste_localizada.json").read_text(encoding="utf-8"))
    assert resumen["documentos"] == 1
    assert resumen["documentos_fallidos"] == [{"sha256": malo, "error": "Error402: Insufficient Balance"}]
    assert "1 documento" in capsys.readouterr().out


def test_todos_fallan_sale_con_codigo_3_sin_csv(entorno, monkeypatch, capsys):
    falso = _cliente_que_falla(entorno)
    monkeypatch.setattr(llm, "Cliente", lambda cache_dir: falso)
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "localizada", "--si"]) == 3
    assert not list((entorno / "extraccion").glob("extracciones_*"))
    salida = capsys.readouterr()
    assert "Insufficient Balance" in salida.out + salida.err


def test_describir_error_quita_el_id_de_pedido_y_acorta():
    from motor.corrida import _describir_error
    e = Error402("Error code: 402 - Insufficient Balance (request_id: abc-123)")
    assert _describir_error(e) == "Error402: Error code: 402 - Insufficient Balance"
    assert len(_describir_error(Error402("x" * 1000))) <= 220


def test_describir_error_borra_la_clave(monkeypatch):
    from motor.corrida import _describir_error
    monkeypatch.setenv("DEEPSEEK_API_KEY", "secreto-123456")
    e = Error402("Bad key secreto-123456 y también sk-abcdef123456XYZ fin")
    d = _describir_error(e)
    assert "secreto-123456" not in d and "sk-abcdef" not in d and "[clave]" in d


def test_cli_sin_clave_sale_con_mensaje(monkeypatch, entorno, capsys):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "localizada", "--si"]) == 4
    err = capsys.readouterr().err
    assert "DEEPSEEK_API_KEY" in err
    assert not list((entorno / "extraccion").glob("extracciones_*"))


# --- segundo intento para rojos ---
def cliente_rojo_luego_encuentra(tmp_path, pedidos):
    """Primer pedido (3 mensajes): NO_ENCONTRADO. Re-pregunta (5 mensajes): ENCONTRADO."""
    bien = json.dumps({"estado": "ENCONTRADO", "articulo": "39", "pagina": 2, "cita": CITA,
                       "campos": {PK: "si", CK: "4.5"}, "unidades": {CK: "por_mil"}})
    nada = json.dumps({"estado": "NO_ENCONTRADO"})

    def t(req):
        pedidos.append(req)
        texto = bien if len(req["messages"]) > 3 else nada
        return {"texto": texto, "finish_reason": "stop",
                "uso": {"entrada": 100, "cache": 20, "salida": 30}}
    return llm.Cliente(tmp_path / "cache", transporte=t)


def test_correr_sin_la_opcion_deja_el_rojo(entorno):
    pedidos = []
    ruta = correr("ajuste", "completa", None, cliente_rojo_luego_encuentra(entorno, pedidos),
                  entorno / "a")
    filas = leer(ruta)
    assert {f["estado"] for f in filas} == {"NO_ENCONTRADO"} and len(pedidos) == 1
    assert {f["segundo_intento"] for f in filas} == {"0"}


def test_correr_con_segundo_intento_recupera_y_cuenta_el_costo(entorno):
    pedidos = []
    cl = cliente_rojo_luego_encuentra(entorno, pedidos)
    ruta = correr("ajuste", "completa", None, cl, entorno / "a", segundo_intento=True)
    filas = leer(ruta)
    assert {f["estado"] for f in filas} == {"ENCONTRADO"} and len(pedidos) == 2
    assert {f["segundo_intento"] for f in filas} == {"1"} and {f["intentos"] for f in filas} == {"2"}
    primera = next(f for f in filas if f["tokens_entrada"] != "")
    assert primera["tokens_salida"] == "60"  # las dos llamadas suman
    assert cl.gastado_usd == pytest.approx(2 * llm.Uso(100, 20, 30, 0).costo_usd())
    resumen = json.loads((entorno / "a" / "resumen_ajuste_completa.json").read_text(encoding="utf-8"))
    assert resumen["segundo_intento_rojos"] is True
    # la caché del primer intento sirve igual con la opción apagada
    otro = []
    correr("ajuste", "completa", None, cliente_rojo_luego_encuentra(entorno, otro), entorno / "b")
    assert otro == []


def test_estimar_segundo_intento_usa_los_rojos_de_la_corrida_previa(entorno):
    cat = catalogo.cargar_yaml(config.CATALOGO)
    sha = next(iter(leer(entorno / "corpus" / "corpus.csv")))["sha256"]
    assert estimar_segundo_intento([sha], cat, "completa", entorno / "no_existe.csv") == (0, 0.0)
    ruta = correr("ajuste", "completa", None,
                  cliente_rojo_luego_encuentra(entorno, []), entorno / "a")
    n, usd = estimar_segundo_intento([sha], cat, "completa", ruta)
    assert n == 2 and usd > 0  # 1 bloque rojo = hasta 2 llamadas (re-pregunta y reintento de cita)
    assert estimar_segundo_intento([sha], cat, "localizada", ruta) == (0, 0.0)


def test_cli_segundo_intento_muestra_llamadas_extra(monkeypatch, entorno, capsys):
    falso = cliente_rojo_luego_encuentra(entorno, [])
    monkeypatch.setattr(llm, "Cliente", lambda cache_dir: falso)
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "completa", "--si"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda *_: "n")
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "completa",
                 "--segundo-intento-rojos"]) == 1
    out = capsys.readouterr().out
    assert "Segundo intento para rojos: hasta 2 llamadas extra (2 por cada bloque" in out
    assert main(["extraer", "--grupo", "ajuste", "--estrategia", "localizada",
                 "--segundo-intento-rojos"]) == 1
    assert "solo aplica a la estrategia completa" in capsys.readouterr().out
