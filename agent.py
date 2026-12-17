"""Single writer and scheduler, independent of the dashboard."""

import json, logging, time, socket, os
from logging.handlers import RotatingFileHandler
from core.config_manager import ROOT, DATA, RESOURCES, load
from core.database import connect, prune
from core.system_monitor import Monitor
from core.process_monitor import top
from core.service_monitor import status
from core.alert_manager import Alerts
from core.recovery_engine import recover
from core.incident_manager import active


class JsonLog(logging.Formatter):
    def format(self, record):
        return json.dumps(
            dict(
                ts=record.created,
                level=record.levelname,
                message=super().format(record),
            )
        )


def cycle(db, monitor, alerts, c):
    sample = monitor.sample()
    processes = top()
    states = {name: status(name) for name in c["services"]}
    t = time.time()
    marker = DATA / "failure"
    try:
        start = float(marker.read_text())
    except (OSError, ValueError):
        start = None
    with db:
        db.execute(
            "insert into metrics values(" + ",".join("?" for _ in sample) + ")",
            tuple(sample.values()),
        )
        db.execute("delete from processes")
        db.executemany("insert into processes values(?,?,?,?,?)", processes)
        for key in RESOURCES:
            alerts.check(db, t, key, sample[key], c[key], c)
        alerts.armed.intersection_update(states)
        for name, state in states.items():
            db.execute(
                "insert into services values(?,?,?)", (sample["ts"], name, state)
            )
            alerts.service(db, t, name, state, c, start if name == "demo" else None)
        request = db.execute("select requested from control where id=1").fetchone()
        db.execute("delete from control")
        if states.get("demo") == "Stopped":
            row = active(db, "service/demo")
            recover(
                db,
                c,
                t,
                bool(
                    request
                    and row
                    and row["ts"] <= request[0] <= t
                    and t - request[0] < 300
                ),
            )
        elif states.get("demo") == "Running":
            marker.unlink(missing_ok=True)


def main():
    handler = RotatingFileHandler(
        ROOT / "logs" / "agent.log", maxBytes=1000000, backupCount=3
    )
    handler.setFormatter(JsonLog())
    logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()])
    with socket.socket() as lock, connect() as db:
        if os.name == "nt":
            lock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        lock.bind(("127.0.0.1", 18762))
        monitor = Monitor()
        alerts = Alerts()
        cleanup = 0
        logging.info("Agent started")
        while True:
            before = time.monotonic()
            interval = 5
            try:
                c = load()
                interval = c["interval"]
                cycle(db, monitor, alerts, c)
                if before >= cleanup:
                    with db:
                        prune(db, time.time() - 86400 * c["retention_days"])
                    cleanup = before + 3600
            except Exception:
                logging.exception("Sampling failed")
            time.sleep(max(0.2, interval - time.monotonic() + before))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
