"""Menú lateral: se guarda con las pantallas que existían, para sumar sólo las nuevas."""

import json

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.database import Base
from app.routers.configuracion import SidebarConfigRequest, get_sidebar_config, set_sidebar_config
from app.services.config_service import set_config


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(bind=engine)
    with sessionmaker(bind=engine)() as s:
        yield s


def test_guarda_y_devuelve_las_pantallas_conocidas(db):
    bloques = [{"type": "link", "to": "/pos"}, {"type": "separator"}]
    set_sidebar_config(SidebarConfigRequest(blocks=bloques, conocidos=["/pos", "/pos2"]), db, None)
    assert get_sidebar_config(db, None).data == {"blocks": bloques, "conocidos": ["/pos", "/pos2"]}


def test_lee_el_formato_anterior(db):
    bloques = [{"type": "link", "to": "/pos"}]
    set_config(db, "sidebar_config", json.dumps(bloques))
    assert get_sidebar_config(db, None).data == {"blocks": bloques, "conocidos": None}


def test_sin_configurar(db):
    assert get_sidebar_config(db, None).data["blocks"] is None
