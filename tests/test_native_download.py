from pathlib import Path
import gzip
import hashlib
import importlib.util
import io
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('download_models', ROOT/'tools/download_models.py')
download = importlib.util.module_from_spec(spec)
spec.loader.exec_module(download)


class Response(io.BytesIO):
    def __init__(self, data, status=200, headers=None):
        super().__init__(data)
        self.status = status
        self.headers = headers or {}


class NativeDownloadTests(unittest.TestCase):
    def setUp(self):
        scratch = ROOT/'.test_tmp'
        scratch.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=scratch)
        self.root = Path(self.temporary.name)
        self.payload = b'complete native fixture\x00\xff'*100
        self.entry = dict(bytes=len(self.payload), SHA256=hashlib.sha256(self.payload).hexdigest())
        self.target = self.root/'model.ply.gz'

    def tearDown(self):
        self.temporary.cleanup()

    def test_fresh_download_checks_identity(self):
        with patch.object(download.urllib.request, 'urlopen', return_value=Response(self.payload)):
            download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertEqual(self.target.read_bytes(), self.payload)
        self.assertFalse(self.target.with_suffix('.gz.part').exists())

    def test_resume_valid_range(self):
        self.target.with_suffix('.gz.part').write_bytes(self.payload[:31])
        response = Response(self.payload[31:], 206, {'Content-Range':f'bytes 31-{len(self.payload)-1}/{len(self.payload)}'})
        with patch.object(download.urllib.request, 'urlopen', return_value=response) as request:
            download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertEqual(request.call_args.args[0].get_header('Range'), 'bytes=31-')
        self.assertEqual(self.target.read_bytes(), self.payload)

    def test_server_ignores_range_restarts(self):
        self.target.with_suffix('.gz.part').write_bytes(self.payload[:31])
        with patch.object(download.urllib.request, 'urlopen', return_value=Response(self.payload)):
            download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertEqual(self.target.read_bytes(), self.payload)

    def test_wrong_range_is_rejected(self):
        self.target.with_suffix('.gz.part').write_bytes(self.payload[:31])
        with patch.object(download.urllib.request, 'urlopen', return_value=Response(self.payload,206,{'Content-Range':'bytes 0-1/2'})):
            with self.assertRaises(ValueError):
                download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertFalse(self.target.exists())

    def test_corrupt_transfer_never_becomes_final(self):
        with patch.object(download.urllib.request, 'urlopen', return_value=Response(b'x'*len(self.payload))):
            with self.assertRaises(ValueError):
                download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertFalse(self.target.exists())

    def test_existing_changed_file_is_preserved(self):
        self.target.write_bytes(b'keep existing bytes')
        with self.assertRaises(ValueError):
            download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertEqual(self.target.read_bytes(), b'keep existing bytes')

    def test_complete_partial_is_verified_without_network(self):
        self.target.with_suffix('.gz.part').write_bytes(self.payload)
        with patch.object(download.urllib.request, 'urlopen', side_effect=AssertionError('unexpected network')):
            download.fetch('https://example.invalid/model', self.target, self.entry)
        self.assertEqual(self.target.read_bytes(), self.payload)

    def test_gzip_roundtrip_and_sha(self):
        compressed = self.root/'fixture.gz'
        compressed.write_bytes(gzip.compress(self.payload))
        output = self.root/'scene/model.ply'
        download.unpack_model(compressed, output, self.entry)
        self.assertEqual(output.read_bytes(), self.payload)

    def test_wrong_uncompressed_sha_is_rejected(self):
        compressed = self.root/'fixture.gz'
        compressed.write_bytes(gzip.compress(b'x'*len(self.payload)))
        output = self.root/'scene/model.ply'
        with self.assertRaises(ValueError):
            download.unpack_model(compressed, output, self.entry)
        self.assertFalse(output.exists())

    def test_archive_paths_are_confined(self):
        for relative in ['../outside', '/absolute', 'C:/escape', 'scene\\escape']:
            with self.subTest(path=relative), self.assertRaises(ValueError):
                download.safe_path(self.root, relative)
        self.assertEqual(download.safe_path(self.root, 'scene/model.ply'), self.root/'scene/model.ply')


if __name__ == '__main__':
    unittest.main()
