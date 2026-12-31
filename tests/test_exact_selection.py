"""Human-facing scope boundaries, exercised through the actual tasker dispatcher."""
import unittest
import importlib.util
import json
import test_data_management as data_fixtures
import test_tasker as fixtures


class ExactSelectionTests(unittest.TestCase):
    def setUp(self):
        self.case=data_fixtures.DataManagementTests()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.root=self.case.root
        self.fixture=self.case.fixture

    def test_two_urls_select_only_those_videos_in_given_order(self):
        self.fixture.cache('video000001','video000002')
        code,result,raw=self.case.cli('new','--channel',self.fixture.catalog['channel'],
            '--video-url','https://youtu.be/video000002?t=12',
            '--video-url','https://www.youtube.com/watch?v=video000001&t=9',
            '--catalog',str(self.fixture.catalog_path),'--offline')
        self.assertEqual(code,0,raw)
        chosen=fixtures.tasker.selection(self.root,result['run_id'])['entries']
        self.assertEqual([row['id'] for row in chosen],['video000002','video000001'])
        text=fixtures.tasker.artifact(self.root,result['run_id'],'deliver','Combined transcripts.txt').read_text(encoding='utf-8')
        self.assertIn('exactly 2 named videos',text)
        self.assertTrue(fixtures.tasker.verification(self.root,result['run_id'])['ok'])

    def test_invalid_or_duplicate_urls_do_not_clear_an_existing_pull(self):
        run_id=self.fixture.finished()
        combined=fixtures.tasker.artifact(self.root,run_id,'deliver','Combined transcripts.txt').read_bytes()
        for urls in [('https://example.com/watch?v=video000001',),
                     ('https://youtu.be/video000001','https://www.youtube.com/watch?v=video000001')]:
            with self.subTest(urls=urls):
                args=['new','--channel',self.fixture.catalog['channel'],'--existing-data','delete-all']
                for url in urls:args+=['--video-url',url]
                code,_,raw=self.case.cli(*args)
                self.assertEqual(code,1,raw)
                self.assertEqual(fixtures.tasker.artifact(self.root,run_id,'deliver','Combined transcripts.txt').read_bytes(),combined)
                self.assertEqual(len(fixtures.tasker.pull_data(self.root).active()),1)

    def test_missing_id_is_not_silently_replaced_with_a_channel_range(self):
        code,_,raw=self.case.cli('new','--channel',self.fixture.catalog['channel'],
            '--video-url','https://youtu.be/notlisted01','--catalog',str(self.fixture.catalog_path),'--offline')
        self.assertEqual(code,1,raw)
        self.assertIn('not in the channel catalog',raw)
        self.assertFalse(list((self.root/'runs').glob('*/request.json')))

    def test_an_explicit_completed_replay_does_not_append_other_videos(self):
        self.fixture.cache('replay00001')
        code,result,raw=self.case.cli('new','--channel',self.fixture.catalog['channel'],
            '--video-url','https://youtu.be/replay00001','--include-live',
            '--catalog',str(self.fixture.catalog_path),'--offline')
        self.assertEqual(code,0,raw)
        chosen=fixtures.tasker.selection(self.root,result['run_id'])['entries']
        self.assertEqual([(r['id'],r['kind']) for r in chosen],[('replay00001','Live replay')])

    def test_named_ids_with_live_keep_only_requested_membership(self):
        self.fixture.cache('video000002','replay00001')
        code,result,raw=self.case.cli('new','--channel',self.fixture.catalog['channel'],
            '--video-id','replay00001','--video-id','video000002','--include-live',
            '--catalog',str(self.fixture.catalog_path),'--offline')
        self.assertEqual(code,0,raw)
        chosen=fixtures.tasker.selection(self.root,result['run_id'])['entries']
        self.assertEqual([(row['id'],row['kind']) for row in chosen],
                         [('replay00001','Live replay'),('video000002','Video')])
        self.assertTrue(fixtures.tasker.verification(self.root,result['run_id'])['ok'])

    def test_menu_shows_count_and_stops_before_captions_when_review_is_declined(self):
        catalog=self.fixture.catalog
        self.metadata_provider()
        answers=['1',catalog['channel'],'1','https://youtu.be/video000002','', 'n', 'n']
        code,_,raw=self.case.cli(answers=answers)
        self.assertEqual(code,0,raw)
        self.assertIn('Selected 1 video(s), in this order:',raw)
        self.assertIn('No captions requested',raw)
        run_id=fixtures.tasker.latest(self.root)
        self.assertEqual(fixtures.tasker.state(self.root,run_id)['stages']['collect']['status'],'pending')
        self.assertFalse(fixtures.tasker.stage_directory(self.root,run_id,'collect').exists())

    def metadata_provider(self):
        """Install an explicit file-backed provider only inside this temporary workspace."""
        folder=self.root/'.runtime'/fixtures.tasker.DEPENDENCY_FOLDER
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'metadata.json').write_text(json.dumps(self.fixture.catalog),encoding='utf-8')
        source='''from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace

def extract_info(url,download=False):
    catalog=json.loads((Path(__file__).parent.parent/'metadata.json').read_text(encoding='utf-8'))
    if download or url!=catalog['channel']+'/videos':
        raise AssertionError('Fixture supports only flat video metadata without downloads')
    return {'entries':catalog['videos']}

@contextmanager
def YoutubeDL(options):
    if options.get('extract_flat') is not True:
        raise AssertionError('Fixture requires the production flat-extraction contract')
    yield SimpleNamespace(extract_info=extract_info)
'''
        package = folder / 'yt_dlp'
        package.mkdir(exist_ok=True)
        (package/'utils.py').write_text('class DownloadError(Exception): pass')
        path=package/'__init__.py'
        path.write_text(source,encoding='utf-8')
        return path

    def test_metadata_provider_contract_uses_saved_entries_without_media_downloads(self):
        path=self.metadata_provider()
        spec=importlib.util.spec_from_file_location('saved_metadata_provider',path)
        provider=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(provider)
        channel=self.fixture.catalog['channel']
        with provider.YoutubeDL({'extract_flat':True}) as ydl:
            self.assertEqual(ydl.extract_info(channel+'/videos',download=False),{'entries':self.fixture.catalog['videos']})
            with self.assertRaises(AssertionError):
                ydl.extract_info(channel+'/videos',download=True)
            with self.assertRaises(AssertionError):
                ydl.extract_info(channel+'/streams',download=False)
