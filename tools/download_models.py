"""Download the released native PLYs with resumable transfers and SHA256 checks.

Uses only Python's standard library. Model downloads are separate from Git.
Existing files with a different identity are never overwritten.
"""
from pathlib import Path, PurePosixPath
import argparse
import gzip
import hashlib
import json
import os
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'models/inpaint360_release.json'
CHUNK = 4 * 1024**2


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(CHUNK), b''):
            digest.update(block)
    return digest.hexdigest()


def safe_path(root, relative):
    parts = PurePosixPath(relative)
    if parts.is_absolute() or not parts.parts or any(p in ('..', '') for p in parts.parts) or '\\' in relative or ':' in relative:
        raise ValueError('Unsafe artifact path: ' + relative)
    root = Path(root).resolve()
    path = root.joinpath(*parts.parts)
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError('Artifact path escapes destination: ' + relative)
    return path


def valid_file(path, entry):
    return path.is_file() and path.stat().st_size == entry['bytes'] and file_sha(path) == entry['SHA256']


def fetch(url, target, expected):
    """Resume only the named partial; final files must have the expected hash."""
    target = Path(target)
    if target.exists():
        if not valid_file(target, expected):
            raise ValueError('Existing file differs; use a new output directory: ' + str(target))
        return
    partial = target.with_name(target.name + '.part')
    if partial.is_symlink():
        raise ValueError('Refusing linked partial file')
    target.parent.mkdir(parents=True, exist_ok=True)
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > expected['bytes']:
        raise ValueError('Partial file is larger than the registered asset')
    if offset < expected['bytes']:
        headers = {'User-Agent': 'GraftGS-Native-Model-Downloader', 'Accept-Encoding': 'identity'}
        if offset:
            headers['Range'] = f'bytes={offset}-'
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            status = response.status
            if status == 206:
                content_range = response.headers.get('Content-Range', '')
                if not content_range.startswith(f'bytes {offset}-') or not content_range.endswith('/' + str(expected['bytes'])):
                    raise ValueError('Server returned an unexpected byte range')
            elif status == 200:
                offset = 0
            else:
                raise ValueError('Unexpected HTTP status: ' + str(status))
            with partial.open('ab' if offset else 'wb') as output:
                for block in iter(lambda: response.read(CHUNK), b''):
                    offset += len(block)
                    if offset > expected['bytes']:
                        raise ValueError('Download exceeds the registered size')
                    output.write(block)
    if not valid_file(partial, expected):
        raise ValueError('Download SHA256/size mismatch; inspect or remove only this partial before retrying: ' + str(partial))
    partial.rename(target)


def unpack_model(archive, target, expected):
    target = Path(target)
    if target.exists():
        if not valid_file(target, expected):
            raise ValueError('Existing model differs; use a new output directory: ' + str(target))
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + '.part')
    if partial.is_symlink():
        raise ValueError('Refusing linked partial model')
    digest = hashlib.sha256()
    size = 0
    with gzip.open(archive, 'rb') as source, partial.open('wb') as output:
        for block in iter(lambda: source.read(CHUNK), b''):
            size += len(block)
            if size > expected['bytes']:
                raise ValueError('Decompressed model exceeds registered size')
            digest.update(block)
            output.write(block)
    if size != expected['bytes'] or digest.hexdigest() != expected['SHA256']:
        raise ValueError('Decompressed native PLY identity mismatch')
    partial.rename(target)


def unpack_references(archive, output, entries):
    expected = {entry['path']: entry for entry in entries}
    with zipfile.ZipFile(archive) as zipped:
        members = zipped.infolist()
        if len(members) != len(expected) or {m.filename for m in members} != set(expected):
            raise ValueError('Unexpected reference archive contents')
        for member in members:
            entry = expected[member.filename]
            target = safe_path(output, member.filename)
            if member.file_size != entry['bytes']:
                raise ValueError('Reference size mismatch')
            if target.exists():
                if not valid_file(target, entry):
                    raise ValueError('Existing reference differs: ' + str(target))
                continue
            data = zipped.read(member)
            if hashlib.sha256(data).hexdigest() != entry['SHA256']:
                raise ValueError('Reference hash mismatch')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)


def select_models(manifest, scene, variant):
    if scene != 'all' and scene not in manifest['scene_order']:
        raise ValueError('Unknown scene: ' + scene)
    if variant not in ('graftgs', 'removed', 'both'):
        raise ValueError('Unknown model variant')
    return [m for m in manifest['models'] if (scene == 'all' or m['scene'] == scene) and (variant == 'both' or m['variant'] == variant)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scene', default='cube', help='scene ID or all')
    p.add_argument('--variant', choices=['graftgs', 'removed', 'both'], default='graftgs')
    p.add_argument('--output', type=Path, default=Path('data/inpaint360_native'))
    p.add_argument('--references', action='store_true', help='also fetch all 66 native reference PNGs')
    p.add_argument('--verify-only', action='store_true', help='hash existing PLYs without network access')
    p.add_argument('--list', action='store_true')
    args = p.parse_args()
    manifest = json.loads(MANIFEST.read_text('utf-8'))
    models = select_models(manifest, args.scene, args.variant)
    if args.list:
        print(json.dumps([{'scene': m['scene'], 'variant': m['variant'], 'native_bytes': m['bytes'], 'download_bytes': m['archive']['bytes']} for m in models], indent=2))
        return
    args.output.mkdir(parents=True, exist_ok=True)
    cache = safe_path(args.output, '.downloads')
    for model in models:
        target = safe_path(args.output, model['destination'])
        if args.verify_only:
            if not valid_file(target, model):
                raise ValueError('Missing or changed model: ' + str(target))
        elif target.exists():
            if not valid_file(target, model):
                raise ValueError('Existing model differs: ' + str(target))
        else:
            artifact = model['archive']
            if shutil.disk_usage(args.output).free < model['bytes'] + artifact['bytes'] + 1024**3:
                raise RuntimeError('Not enough disk space for this model, compressed cache and 1 GiB reserve')
            archive = safe_path(cache, artifact['name'])
            print('Downloading ' + artifact['name'], flush=True)
            fetch(artifact['url'], archive, artifact)
            unpack_model(archive, target, model)
        print('Verified ' + model['scene'] + '/' + model['variant'], flush=True)
    if args.references:
        if args.verify_only:
            for entry in manifest['references']:
                if not valid_file(safe_path(args.output, entry['path']), entry):
                    raise ValueError('Missing or changed reference: ' + entry['path'])
        else:
            artifact = manifest['reference_archive']
            archive = safe_path(cache, artifact['name'])
            fetch(artifact['url'], archive, artifact)
            unpack_references(archive, args.output, manifest['references'])
    print('Complete. Native PLYs preserve all seven FP32 fields; no model conversion was applied.')


if __name__ == '__main__':
    main()
