"""Human-facing scope boundaries, exercised through the actual tasker dispatcher."""
import unittest
import sys
import types
from unittest.mock import patch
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

    def test_menu_shows_count_and_stops_before_captions_when_review_is_declined(self):
        catalog=self.fixture.catalog
        class MetadataFixture:
            def __init__(self,*args,**kwargs): pass
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def extract_info(self,*args,**kwargs): return {'entries':catalog['videos']}
        answers=['1',catalog['channel'],'1','https://youtu.be/video000002','', 'n', 'n']
        with patch.dict(sys.modules,{'yt_dlp':types.SimpleNamespace(YoutubeDL=MetadataFixture)}):
            code,_,raw=self.case.cli(answers=answers)
        self.assertEqual(code,0,raw)
        self.assertIn('Selected 1 video(s), in this order:',raw)
        self.assertIn('No captions requested',raw)
        run_id=fixtures.tasker.latest(self.root)
        self.assertEqual(fixtures.tasker.state(self.root,run_id)['stages']['collect']['status'],'pending')
        self.assertFalse(fixtures.tasker.stage_directory(self.root,run_id,'collect').exists())
