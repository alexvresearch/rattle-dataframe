"""Run one compiled spill_fault.rt on Linux. Only the test child is limited."""
import ctypes
import os
from pathlib import Path
import resource
import signal
import struct
import subprocess
import sys
import tempfile

CREATE, OPEN, DELETE, MODIFY = 0x100, 0x20, 0x200, 0x02
OVERFLOW = 0x4000
HEADER = struct.Struct("iIII")


def check(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def watch(folder):
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1")
    # Keep receiving notifications for the open file after it is unlinked.
    if libc.inotify_add_watch(fd, os.fsencode(folder), CREATE | OPEN | DELETE | MODIFY) < 0:
        err = ctypes.get_errno()
        os.close(fd)
        raise OSError(err, "inotify_add_watch")
    return fd


def history(fd):
    events = []
    while True:
        try:
            block = os.read(fd, 65536)
        except BlockingIOError:
            return events
        check(block, "inotify closed early")
        offset = 0
        while offset < len(block):
            _, mask, _, size = HEADER.unpack_from(block, offset)
            offset += HEADER.size
            name = block[offset:offset + size].rstrip(b"\0")
            offset += size
            check(not mask & OVERFLOW, "inotify overflow")
            check(name == b"scratch", f"unexpected event for {name!r}")
            events.append(mask)


def run(binary, kind, cap, full):
    def limit_child():
        signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))

    expected = "complete" if cap == full else "storage"
    label = f"{kind} cap={cap}"
    with tempfile.TemporaryDirectory(prefix="spill-fault-") as folder:
        fd = watch(folder)
        try:
            proc = subprocess.run(
                [binary, kind, expected], cwd=folder, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20,
                preexec_fn=limit_child, restore_signals=False,
            )
            events = history(fd)
        finally:
            os.close(fd)
        check(proc.returncode == 0 and proc.stdout == f"{kind} {expected}\n".encode(),
              f"{label}: exit {proc.returncode}, stdout {proc.stdout!r}, stderr {proc.stderr!r}")
        check(not os.listdir(folder), f"{label}: scratch directory was not empty")
        check(events[:3] == [CREATE, OPEN, DELETE], f"{label}: missing open/unlink: {events}")
        check(all(mask == MODIFY for mask in events[3:]), f"{label}: unexpected events: {events}")
        check(bool(events[3:]) == (cap > 0), f"{label}: unexpected write history: {events}")


def main():
    check(sys.platform == "linux" and len(sys.argv) == 2,
          "usage on Linux: python3 fault.py /path/to/spill_fault")
    binary = str(Path(sys.argv[1]).resolve(strict=True))
    for kind, full in (("group", 64), ("join", 24)):
        # Establish the no-error boundary first, then cut every byte prefix.
        run(binary, kind, full, full)
        for cap in range(full):
            run(binary, kind, cap, full)
        print(f"{kind}: {full} storage failures, exact-size success, scratch unlinked")
    print("automatic spill faults passed (90 processes)")


if __name__ == "__main__":
    main()
