from pathlib import Path
from urllib.request import urlopen

with urlopen("http://127.0.0.1:18761/health", timeout=2) as response:
    if response.read(32) != b"infraguard-ok":
        raise SystemExit("Unexpected listener")
(Path(__file__).resolve().parents[1] / "data" / "stop").touch()
print("Requested demo shutdown")
