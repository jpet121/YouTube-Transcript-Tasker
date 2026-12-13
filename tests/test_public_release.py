"""Release boundaries tested against temporary private sentinels, not a user's real data."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from check_public import scan
from package_release import build_release,verify_archive


class PublicReleaseTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(prefix='tasker-public-test-')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'public';self.root.mkdir()
        self.output=Path(temp.name)/'release'
        (self.root/'README.md').write_text('A fictional public fixture.\n',encoding='utf-8')
        (self.root/'VERSION').write_text('1.0.0\n',encoding='utf-8')
        self.names=['README.md','VERSION','PUBLIC_FILES.json']
        self.manifest(self.names)

    def manifest(self,names):
        (self.root/'PUBLIC_FILES.json').write_text(json.dumps({'files':names}),encoding='utf-8')

    def test_runtime_data_is_excluded_and_the_archive_verifies(self):
        (self.root/'runs').mkdir()
        (self.root/'runs/private.txt').write_text('PRIVATE SENTINEL',encoding='utf-8')
        (self.root/'DECISIONS.md').write_text('PRIVATE CHOICE SENTINEL',encoding='utf-8')
        result=build_release(self.root,self.output)
        self.assertTrue(verify_archive(result['zip'])['ok'])
        with ZipFile(result['zip']) as z:
            self.assertFalse(any('PRIVATE' in z.read(name).decode('utf-8') for name in z.namelist()))
            self.assertFalse(any('/runs/' in name or name.endswith('/DECISIONS.md') for name in z.namelist()))
            restored=self.root.parent/'extracted'
            z.extractall(restored)
        self.assertTrue(scan(restored/'YouTube-Transcript-Tasker',strict_tree=True)['ok'])

    def test_a_secret_in_an_allowlisted_file_blocks_packaging(self):
        (self.root/'README.md').write_text('ghp_'+'A'*36,encoding='utf-8')
        self.assertFalse(scan(self.root)['ok'])
        with self.assertRaisesRegex(ValueError,'check failed'):build_release(self.root,self.output)
        self.assertFalse(self.output.exists())

    def test_private_or_escaping_manifest_paths_are_rejected(self):
        for bad in ['runs/private.txt','DECISIONS.md','../outside.txt','debug.log','DBG-one.json']:
            with self.subTest(path=bad):
                self.manifest(self.names+[bad])
                with self.assertRaisesRegex(ValueError,'Not a public'):build_release(self.root,self.output)

    def test_an_extra_archive_member_invalidates_verification(self):
        result=build_release(self.root,self.output)
        with ZipFile(result['zip'],'a') as z:z.writestr('YouTube-Transcript-Tasker/extra.txt','UNREVIEWED')
        with self.assertRaisesRegex(ValueError,'inventory differs'):verify_archive(result['zip'])

    def test_archive_path_traversal_is_refused_before_manifest_read(self):
        self.output.mkdir()
        path=self.output/'unsafe.zip'
        with ZipFile(path,'w') as z:z.writestr('../README.md','OUTSIDE')
        with self.assertRaisesRegex(ValueError,'Unsafe archive path'):verify_archive(path)
