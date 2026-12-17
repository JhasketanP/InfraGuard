import json, re, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.json"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
RESOURCES = ("cpu", "memory", "disk")
LIMITS = dict(
    interval=(1, 300),
    breaches=(1, 30),
    alert_cooldown=(0, 86400),
    retry_seconds=(1, 3600),
    max_attempts=(1, 3),
    retention_days=(1, 365),
)


def validate(c: dict) -> dict:
    """Reject unsafe names and ambiguous numeric types."""
    for key, (low, high) in LIMITS.items():
        if type(c.get(key)) is not int or not low <= c[key] <= high:
            raise ValueError(key)
    for key in RESOURCES:
        pair = c.get(key)
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not all(type(x) is int for x in pair)
            or not 0 < pair[0] < pair[1] <= 100
        ):
            raise ValueError(key)
    names = c.get("services")
    if (
        not isinstance(names, list)
        or len(names) > 24
        or any(
            not isinstance(s, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.@-]{0,79}", s)
            for s in names
        )
        or len(set(names)) != len(names)
    ):
        raise ValueError("services")
    if c.get("allowlist") not in ([], ["demo"]):
        raise ValueError("allowlist")
    for key in ("automatic", "dry_run"):
        if type(c.get(key)) is not bool:
            raise ValueError(key)
    return c


def load() -> dict:
    return validate(json.loads(CONFIG.read_text()))


def save(c: dict):
    validate(c)
    with tempfile.NamedTemporaryFile("w", dir=ROOT, delete=False) as f:
        json.dump(c, f, indent=2)
    Path(f.name).replace(CONFIG)
