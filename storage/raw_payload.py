import gzip
import json


def pack(payload) -> bytes:
    compact_json = json.dumps(payload, separators=(",", ":"))
    return gzip.compress(compact_json.encode("utf-8"), mtime=0)


def unpack(blob: bytes):
    return json.loads(gzip.decompress(blob).decode("utf-8"))
