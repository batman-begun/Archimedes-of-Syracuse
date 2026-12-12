"""Confined synthetic Git acceptance checks; no network or host imports."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('preserve_sources', ROOT / 'packaging/preserve_sources.py')
preserve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preserve)
spec = importlib.util.spec_from_file_location('restore_preservation', ROOT / 'packaging/restore_preservation.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class PreservationAcceptance(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='preservation-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'source'
        self.source.mkdir()
        self.git('init', '--quiet', '--template=')
        self.git('config', 'user.name', 'Synthetic fixture')
        self.git('config', 'user.email', 'fixture@example.test')
        (self.source / 'LICENSE').write_text('Synthetic notice\n')
        (self.source / 'old.txt').write_text('ancestor\n')
        self.git('add', '.')
        self.commit()
        self.parent = self.git('rev-parse', 'HEAD').decode().strip()
        (self.source / '.gitattributes').write_text('*.ps1 text eol=crlf\n')
        (self.source / 'script.ps1').write_bytes(b'canonical LF\n')
        (self.source / 'executable').write_text('synthetic executable\n')
        (self.source / 'executable').chmod(0o755)
        (self.source / 'link').symlink_to('old.txt')
        self.git('add', '.')
        self.commit()
        self.pin = self.git('rev-parse', 'HEAD').decode().strip()
        self.lock = self.root / 'lock.json'
        preserve.write_json(self.lock, {'schema_version': 1, 'dependencies': {'fixture': {
            'commit': self.pin, 'repository': 'https://example.test/unavailable.git',
            'license': 'fixture', 'files': {'LICENSE': hashlib.sha256(b'Synthetic notice\n').hexdigest()}}}})
        # State and local deltas must never be captured.
        (self.source / 'untracked-private.txt').write_text('DO NOT PRESERVE\n')
        (self.source / 'old.txt').write_text('dirty local content\n')
        self.artifact = self.root / 'artifact'

    def git(self, *args):
        return preserve.git(self.source, *args, stderr=subprocess.DEVNULL)

    def commit(self):
        self.git('-c', 'user.name=Synthetic fixture', '-c', 'user.email=fixture@example.test',
                 'commit', '--quiet', '-m', 'synthetic fixture')

    def capture(self):
        preserve.capture(self.lock, {'fixture': self.source}, self.artifact)

    def test_restore_exact_tree_modes_symlink_without_original_or_history(self):
        self.capture()
        # Lose the source store completely before restoration.
        self.source.rename(self.root / 'unavailable-source')
        restored = self.root / 'restored'
        preserve.restore(self.artifact, restored)
        tree = restored / 'fixture'
        self.assertEqual((tree / 'script.ps1').read_bytes(), b'canonical LF\n')
        self.assertEqual((tree / 'old.txt').read_text(), 'ancestor\n')
        self.assertTrue((tree / 'link').is_symlink())
        self.assertTrue((tree / 'executable').stat().st_mode & 0o111)
        self.assertFalse((tree / 'untracked-private.txt').exists())
        self.assertEqual(preserve.git(tree, 'remote'), b'')
        self.assertEqual(preserve.git(tree, 'rev-parse', '--is-shallow-repository').strip(), b'true')
        missing = subprocess.run(preserve.git_args(tree, 'cat-file', '-e', self.parent),
                                 env=preserve.git_env(), capture_output=True)
        self.assertNotEqual(missing.returncode, 0)

    def test_corrupt_pack_rejected_before_destination_write(self):
        self.capture()
        pack = self.artifact / 'fixture.pack'
        pack.write_bytes(pack.read_bytes() + b'corrupt')
        destination = self.root / 'restored'
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            preserve.restore(self.artifact, destination)
        self.assertFalse(destination.exists())

    def test_existing_destination_is_preserved(self):
        self.capture()
        destination = self.root / 'existing'
        destination.mkdir()
        (destination / 'user.txt').write_text('keep\n')
        with self.assertRaisesRegex(ValueError, 'must be new'):
            preserve.restore(self.artifact, destination)
        self.assertEqual((destination / 'user.txt').read_text(), 'keep\n')

    def test_lfs_pointer_refuses_incomplete_preservation(self):
        (self.source / 'asset').write_text('version https://git-lfs.github.com/spec/v1\noid sha256:' + '0' * 64 + '\nsize 123\n')
        self.git('add', 'asset')
        self.commit()
        data = json.loads(self.lock.read_text())
        data['dependencies']['fixture']['commit'] = self.git('rev-parse', 'HEAD').decode().strip()
        preserve.write_json(self.lock, data)
        with self.assertRaisesRegex(ValueError, 'LFS payload'):
            self.capture()
        self.assertFalse(self.artifact.exists())

    def test_submodule_refuses_incomplete_preservation(self):
        self.git('update-index', '--add', '--cacheinfo', '160000,' + self.pin + ',external')
        self.commit()
        data = json.loads(self.lock.read_text())
        data['dependencies']['fixture']['commit'] = self.git('rev-parse', 'HEAD').decode().strip()
        preserve.write_json(self.lock, data)
        with self.assertRaisesRegex(ValueError, 'submodules require separate retention'):
            self.capture()
        self.assertFalse(self.artifact.exists())

    def test_corrupt_helper_not_executed_during_build_verification(self):
        self.artifact.mkdir()
        (self.artifact / 'sources').mkdir()
        helper = self.artifact / 'sources/preserve_sources.py'
        marker = self.root / 'executed'
        helper.write_text(f'from pathlib import Path\nPath({str(marker)!r}).touch()\n')
        preserve.write_json(self.artifact / 'PRESERVATION.json', {'schema_version': 1, 'files': {
            'sources/preserve_sources.py': {'size': helper.stat().st_size, 'sha256': '0' * 64}}})
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            build.verify(self.artifact)
        self.assertFalse(marker.exists())


if __name__ == '__main__':
    unittest.main()
