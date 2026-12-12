import copy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from playledger.database import connect, import_snapshots, summary, compare
from playledger.report import html_report
from playledger.validation import read_snapshots, validate, SnapshotError

ROOT = Path(__file__).parents[1]
SAMPLES = read_snapshots(ROOT / 'examples/sessions.jsonl')


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')

    def tearDown(self):
        self.db.close()

    def test_import_is_idempotent_even_if_event_order_changes(self):
        self.assertEqual(import_snapshots(self.db, SAMPLES), 4)
        reordered = copy.deepcopy(SAMPLES)
        reordered[0]['events'].reverse()
        self.assertEqual(import_snapshots(self.db, reordered), 0)

    def test_weighted_dps_and_abandoned_win_rate(self):
        import_snapshots(self.db, SAMPLES)
        rows = summary(self.db)
        self.assertEqual(rows[0]['weighted_dps'], 4.667)
        self.assertEqual(rows[0]['win_rate'], 50)
        self.assertEqual(rows[1]['weighted_dps'], 5.333)
        self.assertEqual(rows[1]['win_rate'], 100)
        self.assertEqual(rows[1]['abandoned'], 1)
        self.assertEqual(rows[0]['deaths'], 1)

    def test_zero_events_still_counts_session(self):
        data = copy.deepcopy(SAMPLES[0])
        data.update(session_id='empty',events=[],outcome='abandoned')
        import_snapshots(self.db, [data])
        row = summary(self.db)[0]
        self.assertEqual(row['weighted_dps'], 0)
        self.assertIsNone(row['win_rate'])

    def test_cohort_threshold_and_build_filters(self):
        import_snapshots(self.db, SAMPLES)
        self.assertEqual(len(summary(self.db, '1.0.0', 2)), 1)
        self.assertEqual(summary(self.db, minimum_sessions=3), [])
        self.assertEqual(summary(self.db, "1.0.0' OR 1=1 --"), [])
        with self.assertRaises(ValueError):
            summary(self.db, minimum_sessions=0)

    def test_build_comparison_uses_matched_cohorts(self):
        import_snapshots(self.db, SAMPLES)
        row = compare(self.db, '1.0.0', '1.1.0')[0]
        self.assertEqual(row['before_sessions'], 2)
        self.assertEqual(row['after_sessions'], 2)
        self.assertEqual(row['dps_delta'], .667)
        self.assertEqual(row['win_rate_delta_points'], 50)

    def test_changed_snapshot_is_rejected_without_overwrite(self):
        import_snapshots(self.db, SAMPLES)
        changed = copy.deepcopy(SAMPLES[0]); changed['duration'] = 99
        with self.assertRaisesRegex(ValueError, 'different data'):
            import_snapshots(self.db, [changed])
        self.assertEqual(self.db.execute('SELECT duration FROM sessions WHERE session_id=?', ('run_001',)).fetchone()[0], 30)

    def test_cross_session_duplicate_event_rolls_back_entire_batch(self):
        data = copy.deepcopy(SAMPLES[:2])
        data[1]['events'][0]['id'] = data[0]['events'][0]['id']
        with self.assertRaises(sqlite3.IntegrityError):
            import_snapshots(self.db, data)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM sessions').fetchone()[0], 0)

    def test_event_time_and_nonfinite_values(self):
        for field,value in (('at',31),('at',float('nan')),('amount',True),('amount',-1)):
            data = copy.deepcopy(SAMPLES[0]); data['events'][0][field] = value
            with self.subTest(field=field,value=value), self.assertRaises(SnapshotError):
                validate(data)

    def test_sql_foreign_keys_and_time_trigger(self):
        import_snapshots(self.db, SAMPLES)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO events VALUES ('bad','missing',0,'damage',1)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO events VALUES ('bad','run_001',31,'damage',1)")

    def test_html_escapes_labels(self):
        import_snapshots(self.db, SAMPLES)
        rows = summary(self.db)
        rows[0]['creature'] = '<script>alert(1)</script>'
        html = html_report(rows)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertIn('n=2', html)

    def test_invalid_jsonl_reports_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'broken.jsonl'; path.write_text('{}\n{broken')
            with self.assertRaisesRegex(SnapshotError, 'Line 1'):
                read_snapshots(path)

    def test_missing_database_cli_does_not_create_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'missing.db'
            result = subprocess.run([sys.executable,'-m','playledger','report','--db',str(path)],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(result.returncode,2)
            self.assertFalse(path.exists())

    def test_cli_import_report_and_database_overwrite_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder)/'nested/playtest.db'
            report = Path(folder)/'report.html'
            prefix = [sys.executable,'-m','playledger']
            imported = subprocess.run(prefix+['import','examples/sessions.jsonl','--db',str(db)],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(imported.returncode,0,imported.stderr)
            generated = subprocess.run(prefix+['report','--db',str(db),'--html',str(report)],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(generated.returncode,0,generated.stderr)
            self.assertIn('Playtest Ledger',report.read_text())
            before = db.read_bytes()
            refused = subprocess.run(prefix+['report','--db',str(db),'--html',str(db)],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(refused.returncode,2)
            self.assertEqual(db.read_bytes(),before)


if __name__ == '__main__':unittest.main()
