import sqlite3
from core.config_manager import DATA


def connect(path=DATA / "monitor.db") -> sqlite3.Connection:
    """One connection per agent or dashboard refresh."""
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("pragma journal_mode=WAL")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS metrics(ts REAL PRIMARY KEY,cpu REAL,memory REAL,disk REAL,cores INTEGER,mhz REAL,total_gib REAL,available_gib REAL,used_gib REAL,free_disk_gib REAL,read_bytes INTEGER,write_bytes INTEGER,sent INTEGER,received INTEGER,up_kib_s REAL,down_kib_s REAL,uptime_s INTEGER,hostname TEXT,os TEXT,boot_utc TEXT,processes INTEGER);
    CREATE TABLE IF NOT EXISTS processes(pid INTEGER,name TEXT,cpu REAL,memory REAL,status TEXT);
    CREATE TABLE IF NOT EXISTS services(ts REAL,name TEXT,status TEXT,PRIMARY KEY(ts,name));
    CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY AUTOINCREMENT,ts REAL,resource TEXT,severity TEXT,description TEXT,value REAL,threshold REAL,status TEXT,action TEXT DEFAULT '',attempts INTEGER DEFAULT 0,resolved REAL,duration REAL,detection_s REAL,last_try REAL,success INTEGER);
    CREATE UNIQUE INDEX IF NOT EXISTS active ON incidents(resource) WHERE status!='RESOLVED';
    CREATE TABLE IF NOT EXISTS events(ts REAL,resource TEXT,level TEXT,message TEXT,incident INTEGER);
    CREATE TABLE IF NOT EXISTS recovery(ts REAL,incident INTEGER,attempt INTEGER,outcome TEXT);
    CREATE TABLE IF NOT EXISTS control(id INTEGER PRIMARY KEY,requested REAL);
    """)
    return db


def prune(db, cutoff: float):
    for table in ("metrics", "services", "events", "recovery"):
        db.execute(f"DELETE FROM {table} WHERE ts<?", (cutoff,))
    db.execute("DELETE FROM incidents WHERE resolved<?", (cutoff,))
