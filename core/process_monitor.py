import psutil


def top() -> list:
    """psutil caches process objects between scans for CPU deltas."""
    rows = []
    for p in psutil.process_iter():
        try:
            rows.append(
                (p.pid, p.name(), p.cpu_percent(), p.memory_percent(), p.status())
            )
        except psutil.Error:
            continue
    return sorted(rows, key=lambda r: r[2:4], reverse=True)[:10]
