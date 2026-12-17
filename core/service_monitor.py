import os, subprocess, http.client
from pathlib import Path
import psutil


def demo() -> str:
    conn = http.client.HTTPConnection("127.0.0.1", 18761, timeout=1)
    try:
        conn.request("GET", "/health")
        return (
            "Running" if conn.getresponse().read(32) == b"infraguard-ok" else "Unknown"
        )
    except ConnectionRefusedError:
        return "Stopped"
    except (OSError, http.client.HTTPException):
        return "Unknown"
    finally:
        conn.close()


def status(name: str) -> str:
    if name == "demo":
        return demo()
    try:
        if os.name == "nt":
            state = psutil.win_service_get(name).status()
            return {"running": "Running", "stopped": "Stopped"}.get(state, "Unknown")
        if not Path("/run/systemd/system").exists():
            return "Unknown"
        result = subprocess.run(
            ["systemctl", "show", "-p", "LoadState", "-p", "ActiveState", "--", name],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if "denied" in result.stderr.lower():
            return "Permission Denied"
        lines = result.stdout.splitlines()
        if "LoadState=not-found" in lines:
            return "Not Installed"
        if "ActiveState=active" in lines:
            return "Running"
        if "ActiveState=inactive" in lines or "ActiveState=failed" in lines:
            return "Stopped"
    except psutil.NoSuchProcess:
        return "Not Installed"
    except (PermissionError, psutil.AccessDenied):
        return "Permission Denied"
    except (OSError, psutil.Error, subprocess.TimeoutExpired):
        pass
    return "Unknown"
