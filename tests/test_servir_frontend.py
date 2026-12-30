"""Cómo se entrega la app: nada fuera de dist y sin versiones viejas trabadas."""
from pathlib import Path

import pytest
from fastapi import HTTPException, Request

from app.main import app

RAIZ = Path(__file__).resolve().parents[1]
DIST = (RAIZ / "frontend" / "dist").resolve()


def _endpoint(ruta):
    return next(r.endpoint for r in app.routes if getattr(r, "path", "") == ruta)


SERVIR = _endpoint("/app/{full_path:path}")
RAIZ_APP = _endpoint("/app")


def _pedido():
    """Request mínima con el nonce que siembra el middleware de seguridad."""
    return Request({"type": "http", "headers": [], "state": {"csp_nonce": "nonce-test"}})


def _correr(corrutina):
    """La función no espera nada: se corre sin event loop (la suite bloquea la red)."""
    try:
        corrutina.send(None)
    except StopIteration as fin:
        return fin.value
    raise AssertionError("la ruta quedó esperando algo")


def _servir(ruta):
    return _correr(SERVIR(_pedido(), ruta))


def _es_la_pagina(respuesta):
    return b'<div id="app"' in respuesta.body and b'nonce="nonce-test"' in respuesta.body


# Todos existen de verdad (salvo los dos últimos): si la ruta los entregara,
# el test fallaría en vez de pasar porque el archivo no está.
@pytest.mark.parametrize("ruta", [
    "../package.json",
    "../../app/config.py",
    "assets/../../../app/config.py",
    (RAIZ / "app" / "config.py").as_posix(),
    "/etc/passwd",
    "assets/x\0.js",
])
def test_no_entrega_archivos_fuera_de_la_app(ruta):
    with pytest.raises(HTTPException) as error:
        _servir(ruta)
    assert error.value.status_code == 404


def test_una_carpeta_vecina_con_nombre_parecido_no_es_dist():
    with pytest.raises(HTTPException) as error:
        _servir("../dist-otra/x.js")
    assert error.value.status_code == 404


def test_barra_invertida_no_sale_de_la_app():
    # En Windows es separador (404); en Linux es un nombre que no existe.
    try:
        respuesta = _servir("..\\..\\app\\config.py")
    except HTTPException as error:
        assert error.status_code == 404
    else:
        assert _es_la_pagina(respuesta)


@pytest.mark.parametrize("ruta", ["", "pos", "productos/12", "index.html", "assets/../index.html"])
def test_la_pagina_principal_no_se_guarda_y_lleva_nonce(ruta):
    respuesta = _servir(ruta)
    assert _es_la_pagina(respuesta)
    # Más estricto que no-cache: la página lleva un nonce distinto por pedido.
    assert respuesta.headers["cache-control"] == "no-store"


def test_app_sin_barra_entrega_la_misma_pagina():
    respuesta = _correr(RAIZ_APP(_pedido()))
    assert _es_la_pagina(respuesta)
    assert respuesta.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("ruta", ["sw.js", "manifest.json", "assets/../sw.js"])
def test_los_archivos_sin_hash_se_revisan_siempre(ruta):
    respuesta = _servir(ruta)
    assert Path(respuesta.path) == DIST / Path(ruta).name
    assert respuesta.headers["cache-control"] == "no-cache"


def test_un_asset_que_ya_no_existe_da_404():
    with pytest.raises(HTTPException) as error:
        _servir("assets/NoExiste-abc123.js")
    assert error.value.status_code == 404


def test_los_assets_con_hash_se_guardan():
    archivo = next((DIST / "assets").glob("*.js"))
    respuesta = _servir(f"assets/{archivo.name}")
    assert Path(respuesta.path) == archivo
    assert "immutable" in respuesta.headers["cache-control"]
