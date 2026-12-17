from collections import Counter
from core.incident_manager import active, event, resolve


class Alerts:
    def __init__(self):
        self.count = Counter()
        self.armed = set()

    def service(self, db, t, name, state, c, start=None):
        """Only a previously healthy service can fail unexpectedly."""
        key = "service/" + name
        if state == "Running":
            self.armed.add(name)
        if state not in ("Running", "Stopped") or name not in self.armed:
            self.count[key] = 0
            return
        self.check(db, t, key, int(state == "Stopped"), [1, 1], c, start)

    def check(self, db, t, key, value, limits, c, start=None):
        row = active(db, key)
        warning, critical = limits
        if value < warning:
            self.count[key] = 0
            if row:
                resolve(db, row, t)
            return
        self.count[key] += 1
        if self.count[key] < c["breaches"]:
            return
        severity = "CRITICAL" if value >= critical else "WARNING"
        threshold = critical if severity == "CRITICAL" else warning
        if row:
            if severity == "CRITICAL" and row["severity"] == "WARNING":
                db.execute(
                    "update incidents set severity=?,value=?,threshold=? where id=?",
                    (severity, value, threshold, row["id"]),
                )
                event(db, t, key, severity, "Threshold escalated", row["id"])
            return
        service = key.startswith("service/")
        last = db.execute(
            "select max(resolved) from incidents where resource=?", (key,)
        ).fetchone()[0]
        repeated = last is not None and t - last < c["alert_cooldown"]
        message = (
            ("Repeated outage" if repeated else "Unexpected stop")
            if service
            else "Utilisation threshold reached"
        )
        delay = t - start if start and (last or 0) < start <= t else None
        i = db.execute(
            "insert into incidents(ts,resource,severity,description,value,threshold,status,detection_s) values(?,?,?,?,?,?,'OPEN',?)",
            (t, key, severity, message, value, threshold, delay),
        ).lastrowid
        if not repeated or service or severity == "CRITICAL":
            event(db, t, key, severity, message, i)
