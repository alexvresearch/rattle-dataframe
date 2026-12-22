"""Cross-check complete Zstandard frames independently of IPC and Parquet."""
import random
import struct
import sys

import pyarrow as pa


def cases():
    rng = random.Random(43)
    for level in (1, 3, 9, 17):
        codec = pa.Codec("zstd", compression_level=level)
        for data in (b"", b"xx", b"a" * 200000, b"abcdefgh" * 30000,
                     b"".join(struct.pack("<q", i) for i in range(70000)),
                     rng.randbytes(50000), bytes(rng.choices(range(12), k=173331)),
                     (b"station,score\n" * 1000 + b"abcdef" * 10) * 30,
                     b"".join(struct.pack("<d", round(rng.random() * 20, 2)) for _ in range(56000))):
            yield codec, data


if sys.argv[1] == "write":
    for codec, data in cases():
        frame = bytes(codec.compress(data))
        sys.stdout.buffer.write(struct.pack("<II", len(frame), len(data)) + frame)
elif sys.argv[1] == "check":
    stream = sys.stdin.buffer
    for count, (codec, data) in enumerate(cases(), 1):
        size, length = struct.unpack("<II", stream.read(8))
        assert len(data) == length
        assert stream.read(length) == data, f"frame {count} decoded incorrectly"
        frame = stream.read(size)
        assert len(frame) == size
        assert bytes(codec.decompress(frame, decompressed_size=length)) == data, count
    assert not stream.read()
    print(f"ok {count} Zstandard frames in both directions across four compression levels")
else:
    raise ValueError(sys.argv[1])
