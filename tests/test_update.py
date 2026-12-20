import unittest, tempfile, zipfile
from pathlib import Path
from update import install, REQUIRED
class UpdateTest(unittest.TestCase):
    def test_preserve(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'app.py').write_text('old'); (root/'user_presets.json').write_text('keep'); (root/'.venv').mkdir(); z=root/'release.zip'
            with zipfile.ZipFile(z,'w') as f:
                for name in sorted(REQUIRED): f.writestr('OrganicRealismStudio/'+name,'new')
            b=install(z,root); self.assertEqual((b/'app.py').read_text(),'old'); self.assertEqual((root/'app.py').read_text(),'new'); self.assertEqual((root/'user_presets.json').read_text(),'keep'); self.assertTrue((root/'.venv').exists())
    def test_unsafe(self):
        with tempfile.TemporaryDirectory() as d:
            z=Path(d)/'bad.zip'
            with zipfile.ZipFile(z,'w') as f:f.writestr('../app.py','bad')
            with self.assertRaisesRegex(ValueError, 'Unsafe ZIP path'):install(z,d)
            self.assertEqual(list(Path(d).iterdir()),[z])

    def test_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            z=Path(d)/'partial.zip'
            with zipfile.ZipFile(z,'w') as archive:
                archive.writestr('app.py','partial')
            with self.assertRaisesRegex(ValueError, 'complete Studio release'):
                install(z,d)
            self.assertEqual(list(Path(d).iterdir()),[z])

    def test_rollback_after_write_error(self):
        import shutil
        from unittest.mock import patch
        copy = shutil.copy2
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            z = root/'release.zip'
            (root/'app.py').write_text('previous')
            (root/'workspace.json').write_text('settings')
            with zipfile.ZipFile(z,'w') as archive:
                for name in ['app.py',*sorted(REQUIRED-{'app.py'})]:
                    archive.writestr(name,'replacement')
            def fail_once(src,dst):
                if dst == root/'INSTALL.bat':
                    raise OSError('simulated disk error')
                return copy(src,dst)
            with patch('update.shutil.copy2',side_effect=fail_once), self.assertRaises(OSError):
                install(z,root)
            self.assertEqual((root/'app.py').read_text(),'previous')
            self.assertEqual((root/'workspace.json').read_text(),'settings')
            self.assertFalse((root/'INSTALL.bat').exists())
