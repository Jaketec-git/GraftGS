"""SHA-addressed dependencies; no implicit paths or automatic downloads."""
from pathlib import Path
import hashlib
import json
import re

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf8"))

def file_sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()

def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")

class AssetStore:
    def __init__(self, lock, directory=None, path_map=None):
        self.lock = lock
        self.directory = Path(directory or "assets").resolve()
        if isinstance(path_map, (str, Path)):
            source = Path(path_map).resolve()
            mapping = read_json(source)
            base = source.parent
        else:
            mapping, base = path_map or {}, Path.cwd()
        self.mapping = {}
        for digest, value in mapping.items():
            if not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("Invalid SHA256 in path map")
            p = Path(value)
            self.mapping[digest] = (base / p if not p.is_absolute() else p).resolve()

    def __getitem__(self, digest):
        if digest not in self.lock:
            raise ValueError("Unregistered dependency: " + digest)
        path = self.mapping.get(digest, self.directory / digest)
        if not path.is_file():
            raise FileNotFoundError("Missing SHA256 asset " + digest + "; supply --asset-dir or --path-map")
        st = path.stat()
        expected_size = self.lock[digest].get("bytes")
        if expected_size is not None and st.st_size != expected_size:
            raise ValueError("Asset size mismatch: " + digest)
        # Filesystem timestamps can be coarser than rapid same-size writes.
        # Rehash every open instead of treating stat metadata as content identity.
        if file_sha(path) != digest:
            raise ValueError("Asset SHA256 mismatch: " + digest)
        after = path.stat()
        if (after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (st.st_size, st.st_mtime_ns, st.st_ctime_ns):
            raise ValueError("Asset changed while being verified: " + digest)
        return path

    def resolve_tree(self, value):
        if isinstance(value, dict):
            if set(value) == {"asset_SHA256"}:
                return str(self[value["asset_SHA256"]])
            return {k: self.resolve_tree(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.resolve_tree(v) for v in value]
        return value
