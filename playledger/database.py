import hashlib
import json
from pathlib import Path
import sqlite3

from .validation import validate

SQL = Path(__file__).with_name('sql')


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript((SQL / 'schema.sql').read_text(encoding='utf-8'))
    return db


def import_snapshots(db, snapshots):
    snapshots = [validate(snapshot) for snapshot in snapshots]
    inserted = 0
    with db:
        for data in snapshots:
            canonical = json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False)
            digest = hashlib.sha256(canonical.encode()).hexdigest()
            previous = db.execute('SELECT content_hash FROM sessions WHERE session_id=?', (data['session_id'],)).fetchone()
            if previous:
                if previous['content_hash'] != digest:
                    raise ValueError(f"Session {data['session_id']} already exists with different data")
                continue
            db.execute('INSERT INTO sessions(session_id,build,map,creature,duration,outcome,content_hash) VALUES (?,?,?,?,?,?,?)',
                       (data['session_id'],data['build'],data['map'],data['creature'],data['duration'],data['outcome'],digest))
            db.executemany('INSERT INTO events(event_id,session_id,at,kind,amount) VALUES (?,?,?,?,?)',
                           [(event['id'],data['session_id'],event['at'],event['kind'],event['amount']) for event in data['events']])
            inserted += 1
    return inserted


def summary(db, build=None, minimum_sessions=1):
    if isinstance(minimum_sessions, bool) or not isinstance(minimum_sessions, int) or minimum_sessions < 1:
        raise ValueError('minimum_sessions must be a positive integer')
    query = (SQL / 'summary.sql').read_text(encoding='utf-8')
    return [dict(row) for row in db.execute(query, dict(build=build, minimum_sessions=minimum_sessions))]


def compare(db, before, after, minimum_sessions=1):
    if isinstance(minimum_sessions, bool) or not isinstance(minimum_sessions, int) or minimum_sessions < 1:
        raise ValueError('minimum_sessions must be a positive integer')
    for build in (before, after):
        if not db.execute('SELECT 1 FROM sessions WHERE build=?', (build,)).fetchone():
            raise ValueError(f'Build not found: {build}')
    query = (SQL / 'compare.sql').read_text(encoding='utf-8')
    return [dict(row) for row in db.execute(query, dict(before=before, after=after, minimum_sessions=minimum_sessions))]
