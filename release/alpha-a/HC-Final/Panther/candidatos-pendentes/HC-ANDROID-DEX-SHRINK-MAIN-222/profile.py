"""Rebind a single-dex AndroidX 010 baseline profile without changing its indices."""
import struct
import zlib


def dex_index_tables(data):
    u16 = lambda p: struct.unpack_from("<H", data, p)[0]
    u32 = lambda p: struct.unpack_from("<I", data, p)[0]
    def string(i):
        p = u32(u32(60) + 4 * i)
        while data[p] & 128:
            p += 1
        p += 1
        return data[p:data.index(0, p)]
    strings = [string(i) for i in range(u32(56))]
    types = [strings[u32(u32(68) + 4 * i)] for i in range(u32(64))]
    protos = []
    for i in range(u32(72)):
        p = u32(76) + 12 * i
        off = u32(p + 8)
        params = () if not off else tuple(types[u16(off + 4 + 2 * j)] for j in range(u32(off)))
        protos.append((types[u32(p + 4)], params))
    fields = []
    for i in range(u32(80)):
        p = u32(84) + 8 * i
        fields.append((types[u16(p)], strings[u32(p + 4)], types[u16(p + 2)]))
    methods = []
    for i in range(u32(88)):
        p = u32(92) + 8 * i
        methods.append((types[u16(p)], strings[u32(p + 4)], protos[u16(p + 2)]))
    classes = [types[u32(u32(100) + 32 * i)] for i in range(u32(96))]
    return types, protos, fields, methods, classes


def rebind(profile, metadata, original, candidate):
    old_tables, new_tables = dex_index_tables(original), dex_index_tables(candidate)
    if old_tables[:4] != new_tables[:4] or set(old_tables[4]) != set(new_tables[4]):
        raise ValueError("DEX index tables changed; baseline profile cannot be safely rebound")
    if len(profile) < 17 or profile[:8] != b"pro\0" + b"010\0" or profile[8] != 1:
        raise ValueError("Only a single-dex AndroidX 010 profile is supported")
    raw_size, zipped_size = struct.unpack_from("<II", profile, 9)
    if zipped_size != len(profile) - 17:
        raise ValueError("Profile compressed length")
    raw = bytearray(zlib.decompress(profile[17:]))
    if len(raw) != raw_size or len(raw) < 16:
        raise ValueError("Profile uncompressed length")
    key_size, _, _, checksum, method_count = struct.unpack_from("<HHIII", raw)
    if raw[16:16 + key_size] != b"classes.dex":
        raise ValueError("Unexpected profile dex key")
    old_crc = zlib.crc32(original) & 0xffffffff
    new_crc = zlib.crc32(candidate) & 0xffffffff
    if checksum != old_crc or method_count != struct.unpack_from("<I", original, 88)[0]:
        raise ValueError("Profile does not match the original DEX")
    # Profile 010 uses type and method indices, which were checked above.
    # Metadata 002 also stores class-definition indices, whose order may differ.
    if len(metadata) < 18 or metadata[:8] != b"prm\0" + b"002\0":
        raise ValueError("Only AndroidX metadata 002 is supported")
    count, meta_size, meta_zip = struct.unpack_from("<HII", metadata, 8)
    if count != 1 or meta_zip != len(metadata) - 18:
        raise ValueError("Metadata header")
    meta = bytearray(zlib.decompress(metadata[18:]))
    if len(meta) != meta_size or len(meta) < 10:
        raise ValueError("Metadata size")
    index, key_len = struct.unpack_from("<HH", meta)
    pos = 4 + key_len
    if index != 0 or meta[4:pos] != b"classes.dex" or pos + 6 > len(meta):
        raise ValueError("Metadata key")
    type_count, class_count = struct.unpack_from("<IH", meta, pos)
    if type_count != len(old_tables[0]) or class_count != struct.unpack_from("<H", raw, 2)[0]:
        raise ValueError("Metadata counts")
    if pos + 6 + 2 * class_count != len(meta):
        raise ValueError("Metadata class region")
    def deltas(buf, start, n):
        result, value = [], 0
        for i in range(n):
            value += struct.unpack_from("<H", buf, start + 2 * i)[0]
            result.append(value)
        return result
    old_indices = deltas(meta, pos + 6, class_count)
    if len(set(old_indices)) != class_count or max(old_indices, default=0) >= len(old_tables[4]):
        raise ValueError("Metadata class indices")
    types = deltas(raw, 16 + key_size + struct.unpack_from("<I", raw, 4)[0], class_count)
    type_to_index = {name: i for i, name in enumerate(old_tables[0])}
    if set(types) != {type_to_index[old_tables[4][i]] for i in old_indices}:
        raise ValueError("Profile and metadata class sets disagree")
    new_index = {name: i for i, name in enumerate(new_tables[4])}
    mapped = sorted(new_index[old_tables[4][i]] for i in old_indices)
    previous = 0
    for i, value in enumerate(mapped):
        struct.pack_into("<H", meta, pos + 6 + 2 * i, value - previous)
        previous = value
    meta_compressed = zlib.compress(meta, 9)
    meta_output = metadata[:10] + struct.pack("<II", len(meta), len(meta_compressed)) + meta_compressed
    struct.pack_into("<I", raw, 8, new_crc)
    compressed = zlib.compress(raw, 9)
    output = profile[:9] + struct.pack("<II", len(raw), len(compressed)) + compressed
    return output, meta_output, {"format": "010/002", "original_crc32": f"{old_crc:08x}",
                    "candidate_crc32": f"{new_crc:08x}", "type_method_field_proto_indices_identical": True,
                    "class_definition_indices_remapped": class_count, "method_ids": method_count}


def main():
    import argparse
    import json
    from pathlib import Path
    parser = argparse.ArgumentParser()
    for name in ("original-dex", "candidate-dex", "profile", "metadata", "output-profile", "output-metadata"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output_profile.exists() or args.output_metadata.exists() or args.output_profile == args.output_metadata:
        parser.error("Output paths must be distinct and new")
    profile, metadata, proof = rebind(args.profile.read_bytes(), args.metadata.read_bytes(),
                                     args.original_dex.read_bytes(), args.candidate_dex.read_bytes())
    with args.output_profile.open("xb") as f:
        f.write(profile)
    with args.output_metadata.open("xb") as f:
        f.write(metadata)
    print(json.dumps(proof))


if __name__ == "__main__":
    main()
