from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_tasker
sys.path.insert(0, str(test_tasker.FACTORY / 'scripts'))
import recover_gap as gap


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        f = test_tasker.FreshTaskerTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.root, self.run = f.root, f.finished()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)/'Recovered.txt'

    def recover(self, video='video000001', start=5, output=None):
        gap.recover(self.root, self.run, video, start, 119, output or self.output)

    def test_exact_gap_only_and_no_original_changes(self):
        def inventory():
            return {f:gap.tasker.sha(f) for f in self.root.rglob('*') if f.is_file()}
        before = inventory()
        words = [(0, 1, 'prefix'), (3, 4, 'spoken'), (5, 6, ' content'), (117, 118, 'suffix')]
        with patch.object(gap, 'playback', return_value=b'audio') as player, \
             patch.object(gap, 'recognize', return_value=words):
            self.recover()
        player.assert_called_once_with('video000001', 120, 2, 119.75)
        text = self.output.read_text(encoding='utf-8')
        self.assertIn('RECOVERED TEXT', text)
        self.assertIn('spoken content', text)
        self.assertIn('Coverage: REVIEW NEEDED', text)
        self.assertIn('Sparse recognition', text)
        self.assertIn(self.run, text)
        self.assertNotIn('prefix', text)
        self.assertNotIn('suffix', text)
        self.assertEqual(before, inventory())

    def test_wrong_gap_or_video_refused_before_playback(self):
        with patch.object(gap, 'playback') as player:
            with self.assertRaises(ValueError):
                self.recover(start=6)
            with self.assertRaises(ValueError):
                self.recover(video='video000009')
            player.assert_not_called()

    def test_no_overwrite_or_original_workspace_export(self):
        self.output.write_bytes(b'protected')
        with patch.object(gap, 'playback') as player:
            for path in [self.output, self.root/'edits.txt']:
                with self.assertRaises(ValueError):
                    self.recover(output=path)
            player.assert_not_called()
        self.assertEqual(self.output.read_bytes(), b'protected')

    def test_empty_or_interrupted_playback_leaves_no_file(self):
        with patch.object(gap, 'playback', return_value=b''), patch.object(gap, 'recognize', return_value=[]):
            with self.assertRaises(ValueError):
                self.recover()
        with patch.object(gap, 'playback', side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):
                self.recover()
        self.assertFalse(self.output.exists())

    def test_tampered_caption_stops_before_playback(self):
        gap.tasker.artifact(self.root, self.run, 'collect','captions/video000001.json').write_bytes(b'changed')
        with patch.object(gap, 'playback') as player:
            with self.assertRaises(ValueError):
                self.recover()
            player.assert_not_called()


class CoverageTests(unittest.TestCase):
    captions = [{'start': 2, 'text': 'Before.'}, {'start': 45, 'text': 'After.'}]

    def assess(self, words, captions=None):
        return gap.assess(words, 0, 5, 45, self.captions if captions is None else captions)

    def test_sparse_result_saved_with_explicit_warning(self):
        inside, summary = self.assess([(6, 7, 'only')])
        self.assertIn('REVIEW NEEDED | 1 word in', summary)
        self.assertIn('Sparse recognition', summary)
        self.assertIn('00:07.000 to 00:45.000', summary)
        self.assertIn('only', gap.render(inside, 5))

    def test_clean_context_does_not_claim_completeness(self):
        words = [(4, 5, 'before')] + [(i, i+1, ' test') for i in range(5, 45)] + [(45, 46, ' after')]
        inside, summary = self.assess(words)
        self.assertIn('No obvious gaps detected', summary)
        self.assertIn('Completeness is unverified', summary)
        self.assertEqual(len(inside), 40)
        self.assertEqual(summary.count('no mismatch detected'), 2)

    def test_dense_edges_do_not_hide_ten_second_internal_pause(self):
        words = [(i, i+1, ' test') for i in range(5, 45) if not 15 <= i < 25]
        _, summary = self.assess(words)
        self.assertIn('00:15.000 to 00:25.000', summary)
        self.assertNotIn('Sparse recognition', summary)
        self.assertIn('silence', summary)

    def test_overlap_both_sides_preserves_words_and_punctuation(self):
        captions = [{'start': 5, 'text': 'And then, Start!'}, {'start': 45, 'text': 'SET it up.'}]
        words = [(5, 6, 'Then'), (6, 7, ' start.'), (43, 44, ' Set'), (44, 45, ' it!')]
        inside, summary = self.assess(words, captions)
        self.assertIn('Start: possible repeated text “then start”', summary)
        self.assertIn('End: possible repeated text “set it”', summary)
        self.assertIn('Then start. Set it!', gap.render(inside, 5))

    def test_cutoff_crossing_and_missing_context_do_not_insert_words(self):
        inside, summary = self.assess([(4.5, 5.1, 'excluded'), (5.2, 6, 'included'),
                                       (44.7, 45.5, 'other')])
        self.assertEqual(summary.count('word crosses cutoff'), 2)
        self.assertEqual(summary.count('possible missing word'), 2)
        self.assertEqual(gap.render(inside, 5), '[00:05.200] included')

    def test_unavailable_context_and_two_second_delays(self):
        _, summary = self.assess([(7, 8, 'first'), (42, 43, ' last')], [])
        self.assertEqual(summary.count('insufficient adjacent wording'), 2)
        self.assertEqual(summary.count('2.0s without recognized words'), 2)

    def test_empty_punctuation_or_outside_words_never_pass(self):
        for words in ([], [(7, 8, '...')], [(4, 5, 'before'), (45, 46, 'after')]):
            with self.assertRaisesRegex(ValueError, 'Nothing saved'):
                self.assess(words)

    def test_one_dropped_interior_word_with_three_anchored_matches(self):
        caption = 'email then email delivers'.split()
        recovered = 'email then delivers'.split()
        self.assertEqual(gap.overlap(caption, recovered), 'email then delivers')
        self.assertEqual(gap.overlap(recovered, caption), 'email then delivers')
        self.assertEqual(gap.overlap('email then arrives'.split(), recovered), '')
        self.assertEqual(gap.overlap('email then delivers'.split(), ['email','delivers']), '')
