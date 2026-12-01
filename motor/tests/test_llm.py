import os

import pytest

from motor.llm import Cliente, Uso, estimar_tokens

MSG = [{"role": "user", "content": "x JSON"}]


def _t(llamadas, finish="stop"):
    def t(req):
        llamadas.append(req)
        return {"texto": '{"a":1}', "finish_reason": finish,
                "uso": {"entrada": 10, "cache": 0, "salida": 5}}
    return t


def test_segunda_llamada_sale_de_cache(tmp_path):
    llamadas = []
    c = Cliente(tmp_path, transporte=_t(llamadas))
    r1 = c.completar(MSG)
    r2 = c.completar(MSG)
    assert len(llamadas) == 1 and not r1.desde_cache and r2.desde_cache
    assert r2.texto == '{"a":1}' and r2.uso.entrada == 10


def test_respuesta_cortada_no_se_guarda(tmp_path):
    llamadas = []
    c = Cliente(tmp_path, transporte=_t(llamadas, "length"))
    c.completar(MSG)
    c.completar(MSG)
    assert len(llamadas) == 2


def test_pedido_lleva_parametros_fijos(tmp_path):
    llamadas = []
    Cliente(tmp_path, transporte=_t(llamadas)).completar(MSG)
    req = llamadas[0]
    assert req["model"] == "deepseek-flash" and req["temperature"] == 0
    assert req["response_format"] == {"type": "json_object"}
    assert req["extra_body"] == {"thinking": {"type": "disabled"}}


def test_costo():
    assert Uso(1_000_000, 0, 0, 0).costo_usd() == pytest.approx(0.30)
    assert Uso(0, 1_000_000, 1_000_000, 0).costo_usd() == pytest.approx(1.214)


def test_estimar_tokens():
    assert estimar_tokens("abcd") == 2 and estimar_tokens("") == 0


@pytest.mark.datos
@pytest.mark.skipif("DEEPSEEK_API_KEY" not in os.environ, reason="falta DEEPSEEK_API_KEY")
def test_deepseek_responde(tmp_path):
    r = Cliente(tmp_path).completar(
        [{"role": "user", "content": 'Responde en JSON: {"ok": true}'}], max_tokens=50)
    assert r.uso.salida > 0 and r.texto.strip().startswith("{")


def test_cache_corrupta_se_ignora_y_se_sobrescribe(tmp_path):
    llamadas = []
    c = Cliente(tmp_path, transporte=_t(llamadas))
    ruta = c._ruta(c._pedido(MSG, 4000))
    ruta.parent.mkdir(parents=True)
    ruta.write_text("esto no es json {{{", encoding="utf-8")
    assert c.en_cache(MSG) is False
    r = c.completar(MSG)
    assert len(llamadas) == 1 and not r.desde_cache
    assert c.en_cache(MSG) is True and c.completar(MSG).desde_cache


@pytest.mark.parametrize("contenido", ['{"texto": "x"}', '[1, 2]', '{"texto": "x", "finish_reason": "stop", "uso": 5}'])
def test_cache_incompleta_se_ignora(tmp_path, contenido):
    llamadas = []
    c = Cliente(tmp_path, transporte=_t(llamadas))
    ruta = c._ruta(c._pedido(MSG, 4000))
    ruta.parent.mkdir(parents=True)
    ruta.write_text(contenido, encoding="utf-8")
    assert c.en_cache(MSG) is False
    c.completar(MSG)
    assert len(llamadas) == 1


def test_escritura_concurrente_no_deja_temporales(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    c = Cliente(tmp_path, transporte=_t([]))
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: c.completar(MSG), range(16)))
    assert not list(tmp_path.rglob("*.tmp")) and not list(tmp_path.rglob("tmp*"))
    assert c.completar(MSG).desde_cache


def test_proveedor_por_defecto_y_override(monkeypatch):
    from motor import config
    monkeypatch.delenv("MOTOR_PROVEEDOR", raising=False)
    monkeypatch.delenv("OPENCODE_GO_API_KEY", raising=False)
    assert config.proveedor() == "deepseek"
    monkeypatch.setenv("OPENCODE_GO_API_KEY", "x")
    assert config.proveedor() == "opencode_go"
    monkeypatch.setenv("MOTOR_PROVEEDOR", "deepseek")
    assert config.proveedor() == "deepseek"
    monkeypatch.setenv("MOTOR_PROVEEDOR", "otro")
    with pytest.raises(ValueError):
        config.proveedor()


def test_pedido_igual_en_ambos_proveedores_comparte_cache(tmp_path, monkeypatch):
    llamadas = []
    monkeypatch.setenv("MOTOR_PROVEEDOR", "opencode_go")
    Cliente(tmp_path, transporte=_t(llamadas)).completar(MSG)
    monkeypatch.setenv("MOTOR_PROVEEDOR", "deepseek")
    r = Cliente(tmp_path, transporte=_t(llamadas)).completar(MSG)
    assert len(llamadas) == 1 and r.desde_cache


def test_sesion_estable_por_prefijo():
    from motor.llm import sesion
    a = {"messages": [{"content": "sistema"}, {"content": "doc A"}, {"content": "bloque 1"}]}
    b = {"messages": [{"content": "sistema"}, {"content": "doc A"}, {"content": "bloque 2"}]}
    c = {"messages": [{"content": "sistema"}, {"content": "doc B"}]}
    assert sesion(a) == sesion(b) != sesion(c)


def test_uso_formato_openai_con_cached_tokens():
    from types import SimpleNamespace as NS

    from motor.llm import _uso_de
    u = NS(prompt_tokens=100, completion_tokens=7, model_extra={},
           prompt_tokens_details=NS(cached_tokens=60))
    assert _uso_de(u) == {"entrada": 40, "cache": 60, "salida": 7}


def test_error_no_filtra_clave_go(monkeypatch):
    from motor.corrida import _describir_error
    monkeypatch.setenv("OPENCODE_GO_API_KEY", "oc_sk_abc123_secretoLargo99")
    msg = _describir_error(RuntimeError("fallo con oc_sk_abc123_secretoLargo99 y oc_sk_otra_clave1234"))
    assert "secreto" not in msg and "otra_clave" not in msg


@pytest.mark.datos
@pytest.mark.skipif("OPENCODE_GO_API_KEY" not in os.environ, reason="falta OPENCODE_GO_API_KEY")
def test_opencode_go_responde(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTOR_PROVEEDOR", "opencode_go")
    r = Cliente(tmp_path).completar(
        [{"role": "user", "content": 'Responde en JSON: {"ok": true}'}], max_tokens=50)
    assert r.uso.salida > 0 and r.texto.strip().startswith("{")
