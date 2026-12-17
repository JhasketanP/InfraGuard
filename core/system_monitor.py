import platform, socket, time, os
from datetime import datetime, timezone
import psutil as p


class Monitor:
    """First sample and reset counters have no meaningful rate."""

    previous = None

    def sample(self) -> dict:
        m = p.virtual_memory()
        d = p.disk_usage(os.path.abspath(os.sep))
        io = p.disk_io_counters()
        n = p.net_io_counters()
        now = time.time()
        tick = time.monotonic()

        def rate(key):
            if self.previous and n:
                t, old = self.previous
                delta = getattr(n, key) - getattr(old, key)
                if delta >= 0 and tick > t:
                    return delta / (tick - t) / 1024

        try:
            freq = p.cpu_freq()
        except (OSError, NotImplementedError):
            freq = None
        boot = p.boot_time()
        result = dict(
            ts=now,
            cpu=p.cpu_percent(interval=0.15),
            memory=m.percent,
            disk=d.percent,
            cores=p.cpu_count(),
            mhz=freq.current if freq else None,
            total_gib=m.total / 2**30,
            available_gib=m.available / 2**30,
            used_gib=m.used / 2**30,
            free_disk_gib=d.free / 2**30,
            read_bytes=io.read_bytes if io else None,
            write_bytes=io.write_bytes if io else None,
            sent=n.bytes_sent if n else None,
            received=n.bytes_recv if n else None,
            up_kib_s=rate("bytes_sent"),
            down_kib_s=rate("bytes_recv"),
            uptime_s=int(now - boot),
            hostname=socket.gethostname(),
            os=platform.platform(),
            boot_utc=datetime.fromtimestamp(boot, timezone.utc).isoformat(),
            processes=len(p.pids()),
        )
        self.previous = (tick, n) if n else None
        return result
