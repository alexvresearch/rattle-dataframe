# Short writes during grouping and joining

Run these checks on Linux x86-64 with Rattle on `PATH`, `RATTLE_HOME`
set, a writable temporary directory, Python 3.8 or newer and libc with
inotify. No administrative privileges or network access are required.

From the repository root, compile the caller before setting any limits.

```sh
set -eu
out=$(mktemp -d)
trap 'rm -f "$out/spill_fault" && rmdir "$out"' EXIT
sh tests/spill_fault/build.sh "$out"
python3 -B tests/spill_fault/fault.py "$out/spill_fault"
```

The binary can run in a separate compatible Linux image with Python.
Require exit zero and `automatic spill faults passed (90 processes)`.
The runner gives each child a fresh private working directory, ignores
SIGXFSZ there, limits file growth in bytes and captures output in pipes.
Each public API must succeed at the exact required size and return its
own `Storage` error for every smaller limit. Grouped CSV has one resident
slot and two 32-byte spill rows. The join stores three 8-byte links.
The parent checks create, open, unlink and then modification events on
the detached file for positive limits, plus an empty directory at return.
A zero limit tests first-write failure. The test checks the file events and the public errors.
It makes no assumption about the system call count or errno. Missing
kernel events, signal death and timeouts fail the test.

The ordinary `./run test` loop runs callers without arguments. Run
this check separately to supply the limits and inspect the scratch files.
