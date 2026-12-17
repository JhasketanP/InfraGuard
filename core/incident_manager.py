import logging


def event(db, t, key, level, message, i):
    db.execute("insert into events values(?,?,?,?,?)", (t, key, level, message, i))
    logging.info("incident=%s resource=%s level=%s message=%s", i, key, level, message)


def active(db, key):
    return db.execute(
        "select * from incidents where resource=? and status!='RESOLVED'", (key,)
    ).fetchone()


def resolve(db, row, t, success=None):
    db.execute(
        "update incidents set status='RESOLVED',resolved=?,duration=?,success=coalesce(?,success) where id=?",
        (t, t - row["ts"], success, row["id"]),
    )
    event(db, t, row["resource"], "RESOLVED", "Healthy sample", row["id"])
