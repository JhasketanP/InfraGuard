import sys, subprocess, time
from core.config_manager import ROOT
from core.service_monitor import demo
from core.incident_manager import active, event, resolve

children = []


def launch() -> bool:
    """Only launch the repository's fixed demo entry point."""
    children[:] = [p for p in children if p.poll() is None]
    with (ROOT / "logs" / "demo.log").open("ab") as log:
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / "demo_service.py")],
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
        )
    children.append(proc)
    for _ in range(20):
        time.sleep(0.1)
        if proc.poll() is not None:
            return False
        if demo() == "Running":
            return True
    return False


def recover(db, c, t, manual=False):
    row = active(db, "service/demo")
    if not row:
        return
    i = row["id"]
    n = row["attempts"]

    def audit(message, level="INFO"):
        db.execute("insert into recovery values(?,?,?,?)", (time.time(), i, n, message))
        db.execute("update incidents set action=? where id=?", (message, i))
        event(db, time.time(), "service/demo", level, message, i)

    if row["status"] == "FAILED":
        return
    if "demo" not in c["allowlist"] or not (manual or c["automatic"]) or c["dry_run"]:
        reason = (
            "Blocked by allowlist"
            if "demo" not in c["allowlist"]
            else (
                "Manual approval required"
                if not (manual or c["automatic"])
                else "Dry run"
            )
        )
        if manual or row["action"] != reason:
            audit(reason)
        return
    if n >= c["max_attempts"]:
        db.execute("update incidents set status='FAILED',success=0 where id=?", (i,))
        audit("Retry limit reached. Operator required", "CRITICAL")
        return
    if row["last_try"] and t - row["last_try"] < c["retry_seconds"]:
        if manual:
            audit("Cooldown active")
        return
    if demo() != "Stopped":
        return
    n += 1
    db.execute(
        "update incidents set attempts=?,last_try=?,status='RECOVERING' where id=?",
        (n, t, i),
    )
    audit("Manual restart" if manual else "Automatic restart")
    db.commit()
    try:
        ok = launch()
    except OSError:
        ok = False
    if ok:
        audit("HTTP health verified")
        resolve(db, row, time.time(), 1)
    else:
        failed = n >= c["max_attempts"]
        db.execute(
            "update incidents set status=?,success=? where id=?",
            ("FAILED" if failed else "INVESTIGATING", 0 if failed else None, i),
        )
        audit("Operator required" if failed else "Verification failed", "CRITICAL")
