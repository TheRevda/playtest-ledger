import argparse
import json
from pathlib import Path
import sqlite3
from .database import connect, import_snapshots, summary, compare
from .report import html_report
from .validation import read_snapshots


def main(argv=None):
    parser = argparse.ArgumentParser(description='Import complete encounter snapshots and summarize playtest cohorts locally.')
    commands = parser.add_subparsers(dest='command', required=True)
    load = commands.add_parser('import')
    load.add_argument('jsonl'); load.add_argument('--db', required=True)
    report = commands.add_parser('report')
    report.add_argument('--db', required=True); report.add_argument('--build')
    report.add_argument('--minimum-sessions', type=int, default=1)
    report.add_argument('--html', help='Write a self-contained HTML report instead of JSON')
    comparison = commands.add_parser('compare')
    comparison.add_argument('before'); comparison.add_argument('after')
    comparison.add_argument('--db', required=True)
    comparison.add_argument('--minimum-sessions', type=int, default=1)
    args = parser.parse_args(argv)
    db = None
    try:
        if args.command == 'import':
            snapshots = read_snapshots(args.jsonl)
            Path(args.db).parent.mkdir(parents=True, exist_ok=True)
            db = connect(args.db)
            print(json.dumps({'inserted':import_snapshots(db, snapshots)}))
        else:
            if not Path(args.db).is_file():
                raise ValueError('Database does not exist; import snapshots first')
            if getattr(args, 'html', None) and Path(args.html).resolve() == Path(args.db).resolve():
                raise ValueError('Report must not overwrite its database')
            db = connect(args.db)
            if args.command == 'compare':
                print(json.dumps(compare(db, args.before, args.after, args.minimum_sessions), indent=2))
                return 0
            rows = summary(db, args.build, args.minimum_sessions)
            if args.html:
                Path(args.html).parent.mkdir(parents=True, exist_ok=True)
                Path(args.html).write_text(html_report(rows), encoding='utf-8')
                print(f'Wrote {len(rows)} cohorts to {args.html}')
            else:
                print(json.dumps(rows, indent=2))
        return 0
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f'error: {error}\n')
    finally:
        if db is not None:
            db.close()
