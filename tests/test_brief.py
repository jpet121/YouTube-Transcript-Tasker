import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.tasker' / 'scripts'))
from brief import brief, DecisionRecords, summarize


class BriefTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        def write(path, data):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.records = DecisionRecords(self.root, write)
        self.first = self.records.add('Keep A', after='A | B')['decision_id']

    def test_append_and_supersession(self):
        self.records.add('Use B', supersedes=self.first, status='proposed')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            brief(self.root)
        self.assertIn('Use B', out.getvalue())
        self.assertIn('[proposed] supersedes '+self.first, out.getvalue())
        self.assertNotIn('File changes', out.getvalue())

    def test_discrepancy(self):
        (self.root/'DECISIONS.md').write_text('altered')
        with self.assertRaises(ValueError):
            brief(self.root)

    def test_malformed_row(self):
        with self.assertRaises(ValueError):
            summarize((self.root/'DECISIONS.md').read_text()+'broken')

    def test_clean_public_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                brief(root)
            self.assertIn('no recorded decisions', out.getvalue())
            self.assertEqual(list(root.iterdir()), [])
            (root/'DECISIONS.md').write_text('untracked')
            with self.assertRaises(ValueError):
                brief(root)
