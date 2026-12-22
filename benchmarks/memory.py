"""Measure process high-water marks after identical Rattle queries."""
from pathlib import Path
import json
import os
import signal
import subprocess

os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})


def sample(binary, name):
    with subprocess.Popen([binary, name], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        signal.alarm(60)
        try:
            groups, _ = map(int, p.stdout.readline(128).split())
            rows = [json.loads(p.stdout.readline(4096)) for _ in range(groups)]
            status = Path(f"/proc/{p.pid}/status").read_text().splitlines()
            peak = int(next(line.split()[1] for line in status if line.startswith("VmHWM:")))
            p.stdin.close()
            if p.stdout.read() or p.wait():
                raise ValueError("unexpected output or process exit")
            return peak, rows
        finally:
            signal.alarm(0)
            if p.poll() is None:
                p.kill()


def timeout(*_):
    raise TimeoutError("report did not finish")


signal.signal(signal.SIGALRM, timeout)
print("case,pass,table_mib,peak_rss_kib")
for name in ("penguins", "trips"):
    expected = None
    for i in range(6):
        for cap in ((16, 256) if i % 2 else (256, 16)):
            rss, rows = sample(f"/reports/{cap}", name)
            if not rows or (expected is not None and rows != expected):
                raise ValueError("the two builds disagree")
            expected = rows
            print(f"{name},{i},{cap},{rss}")
