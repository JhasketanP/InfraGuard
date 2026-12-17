from pathlib import Path
from streamlit.testing.v1 import AppTest
from core import database
from agent import cycle, Monitor, Alerts, load


def test_pages(tmp_path, monkeypatch):
    path = tmp_path / "ui.db"
    real_connect = database.connect
    monkeypatch.setattr(database, "connect", lambda: real_connect(path))
    db = real_connect(path)
    cfg = dict(load(), services=[], automatic=False)
    monkeypatch.setattr("agent.DATA", tmp_path)
    cycle(db, Monitor(), Alerts(), cfg)
    db.close()
    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30
    ).run()
    assert not app.exception
    for page in app.radio[0].options:
        app.radio[0].set_value(page).run()
        assert not app.exception, page
