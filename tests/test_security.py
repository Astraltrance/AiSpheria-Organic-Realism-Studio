import json, shutil, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import update
from organic_realism import ai_skin, batch, image_io
from organic_realism.batch import Result

ROOT = Path(__file__).resolve().parents[1]


class ImageInputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def test_supported_formats_open(self):
        for name, fmt in (('a.png', 'PNG'), ('a.jpg', 'JPEG'), ('a.webp', 'WEBP'), ('a.tif', 'TIFF')):
            Image.new('RGB', (8, 6), 'red').save(self.dir/name, format=fmt)
            self.assertEqual(image_io.read_image(self.dir/name)[0].size, (8, 6))

    def test_phone_multi_picture_jpeg_opens(self):
        frames = [Image.new('RGB', (8, 6), c) for c in ('red', 'blue')]
        frames[0].save(self.dir/'phone.jpg', format='MPO', save_all=True, append_images=frames[1:])
        self.assertEqual(image_io.read_image(self.dir/'phone.jpg')[0].size, (8, 6))

    def test_other_formats_are_rejected_despite_their_extension(self):
        for fmt in ('EPS', 'BMP', 'GIF', 'PPM'):
            path = self.dir/f'{fmt}.png'
            Image.new('RGB', (8, 6)).save(path, format=fmt)
            with self.assertRaises(OSError, msg=fmt):
                image_io.read_image(path)
            with self.assertRaises(OSError, msg=fmt):
                image_io.read_mask(path)

    def test_oversized_image_is_rejected_before_decoding(self):
        path = self.dir/'big.png'
        Image.new('L', (100, 100)).save(path)
        with patch.object(image_io, 'MAX_PIXELS', 9_999), self.assertRaisesRegex(ValueError, 'megapixel'):
            image_io.read_image(path)
        with patch.object(image_io, 'MAX_PIXELS', 10_000):
            self.assertEqual(image_io.read_image(path)[0].size, (100, 100))


class RequirementTests(unittest.TestCase):
    def test_every_requirement_is_pinned_with_hashes(self):
        for text in ((ROOT/'requirements.txt').read_text(encoding='utf-8'), ai_skin.requirements()):
            entries = [e for e in text.replace('\\\n', ' ').splitlines() if e.strip() and not e.strip().startswith('#')]
            self.assertTrue(entries)
            for entry in entries:
                self.assertRegex(entry, r'^[A-Za-z0-9_.-]+(\[[a-z,]+\])?==\S+')
                self.assertIn('--hash=sha256:', entry)
            pillow = next(e for e in entries if e.lower().startswith('pillow=='))
            self.assertGreaterEqual(int(pillow.split('==')[1].split('.')[0]), 13)


class ModelTests(unittest.TestCase):
    def test_detect_rejects_a_modified_model(self):
        with tempfile.TemporaryDirectory() as folder:
            model = Path(folder)/'model.tflite'; model.write_bytes(b'changed')
            with patch.object(ai_skin, 'ready', return_value=True), patch.object(ai_skin, 'MODEL', model), \
                 patch.object(ai_skin, 'run_command') as run, self.assertRaisesRegex(RuntimeError, 'checksum'):
                ai_skin.detect(Image.new('RGB', (8, 8)))
            run.assert_not_called()


class ReportTests(unittest.TestCase):
    def test_report_has_file_names_but_no_folders(self):
        folder = Path(tempfile.gettempdir())/'private-user-folder'
        rows = [Result(str(folder/'in.png'), str(folder/'out.png'), 'saved', 'ok'),
                Result(str(folder/'bad.png'), status='failed', detail=f"OSError: cannot open '{folder/'bad.png'}'"),
                Result(str(folder/'bad.png'), status='failed', detail=f"OSError: cannot open {str(folder/'bad.png')!r}")]
        report = batch.report_rows(rows)
        self.assertNotIn('private-user-folder', json.dumps(report))
        self.assertEqual((report[0]['source'], report[0]['output']), ('in.png', 'out.png'))
        self.assertIn('bad.png', report[1]['detail'])


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def archive(self, version):
        path = self.dir/f'AiSpheria-Organic-Realism-Studio-v{version}.zip'
        with zipfile.ZipFile(path, 'w') as z:
            if version: z.writestr('OrganicRealismStudio/RELEASE_NOTES.md', f'# AiSpheria Organic Realism Studio {version}\n')
        return path

    def install_root(self, version):
        (self.dir/'RELEASE_NOTES.md').write_text(f'# AiSpheria Organic Realism Studio {version}\n', encoding='utf-8')
        return self.dir

    def test_older_or_unknown_version_is_a_downgrade(self):
        root = self.install_root('0.19.0')
        self.assertTrue(update.is_downgrade(self.archive('0.9.5'), root))
        self.assertTrue(update.is_downgrade(self.archive(''), root))

    def test_same_or_newer_version_is_not_a_downgrade(self):
        root = self.install_root('0.19.0')
        self.assertFalse(update.is_downgrade(self.archive('0.19.0'), root))
        self.assertFalse(update.is_downgrade(self.archive('0.20.0'), root))

    def test_repository_version_can_be_read(self):
        self.assertRegex('.'.join(map(str, update.installed_version(ROOT))), r'^\d+\.\d+\.\d+$')

    def test_signature_is_optional_until_a_key_is_configured(self):
        with patch.object(update, 'SIGNING_KEY', ''):
            update.verify_signature(self.archive('1.0.0'))

    def test_missing_signature_is_rejected_when_a_key_is_configured(self):
        with patch.object(update, 'SIGNING_KEY', 'ssh-ed25519 AAAA'), self.assertRaisesRegex(ValueError, r'\.sig'):
            update.verify_signature(self.archive('1.0.0'))

    @unittest.skipUnless(shutil.which('ssh-keygen'), 'ssh-keygen is not installed')
    def test_only_the_release_key_is_accepted(self):
        def key(name):
            subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(self.dir/name)], check=True)
            return (self.dir/(name+'.pub')).read_text().strip()
        def sign(name, path):
            Path(str(path)+'.sig').unlink(missing_ok=True)
            subprocess.run(['ssh-keygen', '-q', '-Y', 'sign', '-f', str(self.dir/name), '-n', update.SIGNING_NAMESPACE, str(path)], check=True, capture_output=True)
        path = self.archive('1.0.0')
        with patch.object(update, 'SIGNING_KEY', key('owner')):
            sign('owner', path); update.verify_signature(path)
            key('attacker'); sign('attacker', path)
            with self.assertRaisesRegex(ValueError, 'signature'): update.verify_signature(path)
            sign('owner', path)
            with open(path, 'ab') as handle: handle.write(b'x')
            with self.assertRaisesRegex(ValueError, 'signature'): update.verify_signature(path)


if __name__ == '__main__':
    unittest.main()
