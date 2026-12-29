"""Cross-read flat nullable records with the independent PyArrow implementation."""
import io
from itertools import product
import struct
import sys

import pyarrow as pa
import pyarrow.parquet as pq


def tables():
    schema = pa.schema([("id", pa.int64()), ("value", pa.float64()),
                        ("ok", pa.bool_()), ("地名", pa.string())])
    samples = [[-(2**63), 2**63 - 1, None, -7, 0],
               [None, -0.0, -2.25, 0.125, 1e16],
               [True, False, None, False, True],
               ["", "X\0Y", "Å", None, "東京"]]
    for n in (0, 1, 7, 8, 9, 65, 10001):
        columns = [pa.array((values * (n // 5 + 1))[:n], type=field.type)
                   for values, field in zip(samples, schema)]
        yield pa.table(columns, schema=schema)
    yield pa.table([pa.nulls(31, type=f.type) for f in schema], schema=schema)
    payload, = struct.unpack("<d", struct.pack("<Q", 0x7ff80000000000ad))
    yield pa.table([[1, 2, 3, 4, 5, 6],
                    [payload, float("inf"), -float("inf"), -0.0, 5e-324, None],
                    [True] * 6, ["station"] * 6], schema=schema)
    required = pa.schema([pa.field(f.name, f.type, nullable=False) for f in schema])
    yield pa.table([[v for v in column if v is not None] for column in samples],
                   schema=required)

    narrow = pa.schema([("count", pa.int32()), ("temp", pa.float32()), ("raw", pa.binary())])
    floats = pa.Array.from_buffers(pa.float32(), 6, [
        None, pa.py_buffer(struct.pack("<6I", 0x80000000, 0x7fc12345, 1, 0x7f800000, 0, 0xffc12345))
    ])
    values = [pa.array([-(2**31), 2**31 - 1, -1, 0, 1, 777], type=pa.int32()), floats,
              pa.array([b"", b"\xfe\xff\x00", b"abc", b"\x00\x00", b"\x80", b"\xc0\x81"])]
    for n in (0, 1, 1033):
        indices = pa.array([i % 6 if i % 9 != 8 else None for i in range(n)], type=pa.int16())
        yield pa.table([column.take(indices) for column in values], schema=narrow)
    yield pa.table([pa.nulls(31, type=f.type) for f in narrow], schema=narrow)

    for unit in ("ms", "us", "ns"):
        dates = pa.schema([("day", pa.date32()), ("local", pa.timestamp(unit)),
                           ("time", pa.timestamp(unit, tz="UTC"))])
        values = [[-1, None, 0, 11016, 19782, -25508],
                  [-1, 0, None, 1, 86400001, -86400001],
                  [None, -1, 0, 1, -86400001, 86400001]]
        yield pa.table([pa.nulls(0, type=f.type) for f in dates], schema=dates)
        yield pa.table([pa.nulls(9, type=f.type) for f in dates], schema=dates)
        yield pa.table([v * 7 for v in values], schema=dates)
        zones = pa.schema([("day", pa.date32()), ("local", pa.timestamp(unit, tz="Asia/Tokyo")),
                           ("there", pa.timestamp(unit, tz="+01:00")), ("time", pa.timestamp(unit, tz="America/New_York"))])
        yield pa.table([v * 7 for v in values + values[1:2]], schema=zones)
        required = pa.schema([pa.field(f.name, f.type, nullable=False) for f in dates])
        yield pa.table([[n for n in v if n is not None] for v in values], schema=required)


def temporal_cases():
    for unit, zone in product(("s", "ms", "us", "ns"), (None, "UTC", "Europe/Berlin")):
        table = pa.table({"day": pa.array([-1, None, 0, 11016, 0], type=pa.date32()),
                          "time": pa.array([1, 1, -1, 0, None], type=pa.timestamp(unit, zone))})
        # IPC can carry seconds. Parquet cannot express seconds natively.
        for encoded in (table, pa.table([c.dictionary_encode() for c in table.columns],
                                        names=table.column_names)):
            buf = io.BytesIO()
            with pa.ipc.new_file(buf, encoded.schema) as writer:
                writer.write_table(encoded, max_chunksize=3)
            yield table, 2, buf.getvalue()
        buf = io.BytesIO()
        # Only the stored Arrow schema has the name of a zone.
        pq.write_table(table, buf, row_group_size=3, store_schema=unit == "s" or zone == "Europe/Berlin")
        if unit == "s":
            yield None, 0, b"TYPE" + buf.getvalue()
        else:
            yield table, 2, buf.getvalue()


    # Writers can coerce a finer original Arrow unit to the physical ticks
    # on disk. Check negative and null values in both local and UTC columns.
    for source, target, scale in [("ns", "us", 1000), ("ns", "ms", 1000000), ("us", "ms", 1000)]:
        for zone in (None, "UTC", "Australia/Lord_Howe"):
            ticks = [-120, None, 0, 7]
            original = pa.table({"time": pa.array(
                [v * scale if v is not None else None for v in ticks], pa.timestamp(source, zone))})
            buf = io.BytesIO()
            pq.write_table(original, buf, coerce_timestamps=target, row_group_size=2, compression="snappy")
            expected = pa.table({"time": pa.array(ticks, pa.timestamp(target, zone))})
            assert pq.read_table(io.BytesIO(buf.getvalue())).equals(expected)
            yield expected, 2, buf.getvalue()


def dictionary_cases():
    for index in (pa.int8(), pa.int16(), pa.int32(), pa.int64(),
                  pa.uint8(), pa.uint16(), pa.uint32(), pa.uint64()):
        for new, codec in product((pa.ipc.new_stream, pa.ipc.new_file), (None, "lz4", "zstd")):
            batches = []
            # The second batch extends the dictionary. Streams also allow replacement.
            labels = [["Kyoto", None, "Bern"], ["Kyoto", None, "Bern", "Oslo"]]
            if new is pa.ipc.new_stream:
                # Reorder old labels, assign two codes to Kyoto, then replace both.
                labels.extend([["Bern", "Kyoto", "Kyoto"], ["東京", "Lima"]])
            for values in labels:
                keys = pa.array([len(values) - 1, None, 1, 0], type=index)
                cities = pa.DictionaryArray.from_arrays(keys, pa.array(values))
                numbers = pa.DictionaryArray.from_arrays(
                    pa.array([0, 1, None, 1], type=pa.int16()), pa.array([0.125, -0.0]))
                batches.append(pa.record_batch([cities, numbers], names=["city", "value"]))
            buf = io.BytesIO()
            options = pa.ipc.IpcWriteOptions(emit_dictionary_deltas=True, compression=codec)
            with new(buf, batches[0].schema, options=options) as writer:
                for batch in batches:
                    writer.write_batch(batch)
            schema = pa.schema([("city", pa.string()), ("value", pa.float64())])
            expected = pa.Table.from_batches(batches).cast(schema)
            yield expected, len(batches), buf.getvalue()


def unsupported_types():
    # These have similar physical layouts to supported fields but different semantics.
    for ty in (pa.uint32(), pa.uint64(), pa.date64(), pa.int16(),
               pa.timestamp("us", tz="Mars/Olympus Mons"), pa.timestamp("ms", tz="x" * 41)):
        table = pa.table({"x": pa.array([1, 2, None], type=ty)})
        buf = io.BytesIO()
        pq.write_table(table, buf)
        yield buf.getvalue()
        buf = io.BytesIO()
        with pa.ipc.new_file(buf, table.schema) as writer:
            writer.write_table(table)
        yield buf.getvalue()


def invalid_dictionaries():
    # Locate the dictionary and index buffer through IPC message boundaries.
    column = pa.DictionaryArray.from_arrays(pa.array([1, 0], type=pa.int8()),
                                            pa.array(["A", "B"]))
    batch = pa.record_batch([column], names=["label"])
    buf = io.BytesIO()
    with pa.ipc.new_stream(buf, batch.schema) as writer:
        writer.write_batch(batch)
    data = buf.getvalue()
    buf = pa.BufferReader(data)
    pa.ipc.read_message(buf)
    start = buf.tell()
    pa.ipc.read_message(buf)
    end = buf.tell()
    yield data[:start] + data[end:]  # missing dictionary
    record = pa.ipc.read_message(buf)
    indices = buf.tell() - len(record.body)
    assert data[indices:indices + 2] == b"\x01\x00"
    for invalid in (2, 255):  # one past the end, negative
        yield data[:indices] + bytes([invalid]) + data[indices + 1:]


def cases():
    yield from dictionary_cases()
    yield from temporal_cases()
    for stream in invalid_dictionaries():
        yield None, 0, b"REJECT" + stream
    for data in unsupported_types():
        yield None, 0, b"TYPE" + data
    for table in tables():
        batches = table.to_batches(max_chunksize=4000)
        if not batches:
            batches = [pa.record_batch([pa.array([], type=f.type) for f in table.schema],
                                       schema=table.schema)]
        if len(table) == 1033:
            encoded = pa.table([c.combine_chunks().dictionary_encode() for c in table.columns],
                               names=table.column_names)
            for new in (pa.ipc.new_file, pa.ipc.new_stream):
                buf = io.BytesIO()
                with new(buf, encoded.schema, options=pa.ipc.IpcWriteOptions(compression="lz4")) as writer:
                    writer.write_table(encoded)
                yield table, 1, buf.getvalue()
        for new, codec in product((pa.ipc.new_file, pa.ipc.new_stream), (None, "lz4", "zstd")):
            buf = io.BytesIO()
            options = pa.ipc.IpcWriteOptions(compression=codec)
            with new(buf, table.schema, options=options) as writer:
                for batch in batches:
                    writer.write_batch(batch)
            yield table, len(batches), buf.getvalue()
            if new is pa.ipc.new_stream and codec == "lz4":
                yield table, len(batches), b"LZ4!" + buf.getvalue()
            if codec == "zstd":
                yield table, len(batches), b"ZSTD" + buf.getvalue()
        for codec, dictionary, version, checksum in product(
            ("NONE", "SNAPPY", "GZIP", "LZ4", "ZSTD"), (False, True), ("1.0", "2.0"), (False, True)
        ):
            buf = io.BytesIO()
            pq.write_table(table, buf, row_group_size=4000, data_page_size=1024,
                           compression=codec, use_dictionary=dictionary,
                           data_page_version=version, write_page_checksum=checksum)
            data = buf.getvalue()
            yield table, len(batches), data
            if codec == "ZSTD" and not dictionary and not checksum and version == "1.0":
                yield table, len(batches), b"ZSTD" + data
            # Decode a reordered subset, leaving at least one physical column unread.
            tag = b"P32!" if "raw" in table.column_names else b"P64!"
            if "day" in table.column_names:
                tag = b"PTM!"
            yield table.select([table.num_columns - 1, 0]), len(batches), tag + data


def check(data, expected, groups, codec="GZIP"):
    if data.startswith(b"ARROW1"):
        reader = pa.ipc.open_file(data)
        assert reader.num_record_batches == groups
        actual = reader.read_all()
    elif data.startswith(b"PAR1"):
        reader = pq.ParquetFile(io.BytesIO(data), page_checksum_verification=True)
        assert reader.num_row_groups == groups
        assert reader.metadata.row_group(0).column(0).compression == codec
        if len(expected) == 10001:
            assert "RLE_DICTIONARY" in reader.metadata.row_group(0).column(3).encodings
        if len(expected) == 1033:
            assert all(reader.metadata.row_group(0).column(i).has_dictionary_page for i in range(3))
        start = 0
        for group in range(groups):
            meta = reader.metadata.row_group(group)
            for index, field in enumerate(expected.schema):
                values = expected.column(index).slice(start, meta.num_rows)
                if pa.types.is_date32(field.type):
                    values = values.cast(pa.int32())
                elif pa.types.is_timestamp(field.type):
                    values = values.cast(pa.int64())
                elif field.type not in (pa.int32(), pa.int64()):
                    continue
                present = [value for value in values.to_pylist() if value is not None]
                stats = meta.column(index).statistics
                assert stats.null_count == values.null_count
                if present:
                    assert (stats.min_raw, stats.max_raw) == (min(present), max(present))
                else:
                    assert not stats.has_min_max
            start += meta.num_rows
        actual = reader.read()
    else:
        batches = list(pa.ipc.open_stream(data))
        assert len(batches) == groups
        actual = pa.Table.from_batches(batches)
    actual.validate(full=True)
    # RecordBatch represents every field as nullable, including required inputs.
    nullable = pa.schema([pa.field(f.name, f.type) for f in expected.schema])
    assert actual.schema.equals(nullable), (actual.schema, nullable)
    assert actual.num_rows == expected.num_rows
    # Compare the bit patterns of valid floats, including signed zeros and NaN payloads.
    for field, a, b in zip(nullable, actual.columns, expected.columns):
        if pa.types.is_floating(field.type):
            bits = pa.int32() if field.type.bit_width == 32 else pa.int64()
            a, b = a.combine_chunks().view(bits), b.combine_chunks().view(bits)
        assert a.equals(b), field


if __name__ == "__main__":
    if sys.argv[1] in ("example", "verify"):
        sample = list(tables())[5]
        if sys.argv[1] == "example":
            with pa.ipc.new_file(sys.stdout.buffer, sample.schema) as writer:
                writer.write_table(sample)
        else:
            check(sys.stdin.buffer.read(), sample, 1, "SNAPPY")
        sys.exit(0)
    for count, (expected, groups, data) in enumerate(cases(), 1):
        if sys.argv[1] == "write":
            sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
        else:
            size, = struct.unpack("<I", sys.stdin.buffer.read(4))
            result = sys.stdin.buffer.read(size)
            assert len(result) == size
            if expected is None:
                assert result == b"rejected"
            else:
                codec = {b"LZ4!": "LZ4", b"ZSTD": "ZSTD"}.get(data[:4], "GZIP")
                check(result, expected, groups, codec)
    if sys.argv[1] == "check":
        assert not sys.stdin.buffer.read(1)
        print(f"ok {count} cross-format cases with PyArrow {pa.__version__}")
