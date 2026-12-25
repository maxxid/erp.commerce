"""POS 1 y POS 2 comparten la barra inferior del celular, y no se pisa con la navegación."""
import pathlib
import re

SRC = pathlib.Path(__file__).resolve().parent.parent / "frontend" / "src"


def _leer(ruta):
    return (SRC / ruta).read_text(encoding="utf-8")


def test_los_dos_pos_usan_la_misma_barra():
    for vista in ("views/POSView.vue", "views/POS2View.vue"):
        texto = _leer(vista)
        assert "import BarraCarrito from '@/components/pos/BarraCarrito.vue'" in texto
        assert "<BarraCarrito" in texto


def test_la_navegacion_inferior_se_oculta_en_los_pos():
    rutas = _leer("router/index.js")
    for ruta in ("/pos", "/pos2"):
        linea = re.search(rf"path: '{ruta}',.*", rutas).group(0)
        assert "barraPropia: true" in linea
    assert "!$route.meta.barraPropia" in _leer("App.vue")


def test_en_el_celular_el_pos_no_abre_el_teclado_solo():
    texto = _leer("views/POSView.vue")
    cuerpo = re.search(r"function enfocarBuscador\(\) \{(.*?)\n\}", texto, re.S).group(1)
    assert "!celular.value" in cuerpo
