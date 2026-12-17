from unittest.mock import Mock
import pytest
from core import recovery_engine as engine
from core.config_manager import load, validate
from core.alert_manager import Alerts
from core.database import connect, prune
from core.system_monitor import Monitor
from core.incident_manager import active
from core.service_monitor import status


@pytest.fixture
def db(tmp_path):
    conn = connect(tmp_path / "test.sqlite")
    yield conn
    conn.close()


@pytest.fixture
def config():
    return dict(load(), automatic=True, dry_run=False, breaches=2)


def test_metrics():
    monitor = Monitor()
    assert monitor.sample()["up_kib_s"] is None
    m = monitor.sample()
    assert 0 <= m["cpu"] <= 100 and m["total_gib"] > 0 and m["down_kib_s"] >= 0


@pytest.mark.parametrize(
    "key,value,level",
    [("cpu", 70, "WARNING"), ("memory", 95, "CRITICAL"), ("disk", 85, "WARNING")],
)
def test_breach_dedup_resolution(db, config, key, value, level):
    alerts = Alerts()
    for t in range(5):
        alerts.check(db, t, key, value, config[key], config)
        if t == 0:
            assert not active(db, key)
    assert active(db, key)["severity"] == level
    assert db.execute("select count(*) from events").fetchone()[0] == 1
    alerts.check(db, 6, key, 0, config[key], config)
    assert not active(db, key)
    assert db.execute("select duration from incidents").fetchone()[0] == 5
    prune(db, 7)
    assert not db.execute("select * from incidents").fetchone()


@pytest.mark.parametrize(
    "changes",
    [
        {"allowlist": ["ssh"]},
        {"max_attempts": 4},
        {"cpu": [90, 70]},
        {"interval": False},
        {"services": ["-bad"]},
    ],
)
def test_invalid(config, changes):
    with pytest.raises(ValueError):
        validate({**config, **changes})


@pytest.fixture
def outage(db, config, monkeypatch):
    a = Alerts()
    for t, state in enumerate(["Stopped", "Stopped", "Running", "Stopped", "Stopped"]):
        a.service(db, t, "demo", state, config, 2.5)
        if t < 4:
            assert not active(db, "service/demo")
    assert active(db, "service/demo")["detection_s"] == 1.5
    monkeypatch.setattr(engine, "demo", lambda: "Stopped")
    mock = Mock(return_value=False)
    monkeypatch.setattr(engine, "launch", mock)
    return mock


def test_success(db, config, outage):
    outage.return_value = True
    engine.recover(db, config, 10)
    assert db.execute("select success from incidents").fetchone()[0] == 1
    assert not active(db, "service/demo")


def test_retry(db, config, outage):
    for t in [10, 11, 30, 50, 70]:
        engine.recover(db, config, t)
    assert outage.call_count == 3
    assert active(db, "service/demo")["status"] == "FAILED"


@pytest.mark.parametrize(
    "changes", [{"allowlist": []}, {"automatic": False}, {"dry_run": True}]
)
def test_guard(db, config, outage, changes):
    engine.recover(db, {**config, **changes}, 10)
    outage.assert_not_called()


def test_manual(db, config, outage):
    engine.recover(db, dict(config, automatic=False), 10, True)
    outage.assert_called_once()


def test_unknown(monkeypatch):
    import core.service_monitor as sm

    monkeypatch.setattr(sm, "demo", lambda: "Unknown")
    assert status("demo") == "Unknown"
