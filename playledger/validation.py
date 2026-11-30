import json
import math
from pathlib import Path
import re

KEY = re.compile(r'^[A-Za-z0-9_.-]{1,64}$')


class SnapshotError(ValueError):
    pass


def finite(value, label, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise SnapshotError(f'{label}: expected a finite number in [{minimum}, {maximum}]')
    return value


def validate(raw):
    if not isinstance(raw, dict):
        raise SnapshotError('Session snapshot must be an object')
    result = {}
    for field in ('session_id', 'build', 'map', 'creature'):
        value = raw.get(field)
        if not isinstance(value, str) or not KEY.fullmatch(value):
            raise SnapshotError(f'{field}: use 1–64 letters, digits, dots, underscores or hyphens')
        result[field] = value
    result['duration'] = finite(raw.get('duration'), 'duration', .001, 86400)
    if raw.get('outcome') not in ('win', 'loss', 'abandoned'):
        raise SnapshotError('outcome: expected win, loss or abandoned')
    result['outcome'] = raw['outcome']
    events = raw.get('events')
    if not isinstance(events, list) or len(events) > 10000:
        raise SnapshotError('events: expected a list of at most 10,000 events')
    result['events'] = []
    ids = set()
    for index, event in enumerate(events):
        label = f'events[{index}]'
        if not isinstance(event, dict):
            raise SnapshotError(f'{label}: expected an object')
        key = event.get('id')
        if not isinstance(key, str) or not KEY.fullmatch(key) or key in ids:
            raise SnapshotError(f'{label}.id: invalid or duplicate event identifier')
        ids.add(key)
        kind = event.get('kind')
        if kind not in ('damage', 'heal', 'death'):
            raise SnapshotError(f'{label}.kind: expected damage, heal or death')
        at = finite(event.get('at'), f'{label}.at', 0, result['duration'])
        amount = finite(event.get('amount', 0 if kind == 'death' else None), f'{label}.amount', 0, 1000000000)
        if kind == 'death' and amount != 0:
            raise SnapshotError(f'{label}: death events cannot carry a damage/healing amount')
        result['events'].append(dict(id=key, kind=kind, at=at, amount=amount))
    result['events'].sort(key=lambda event: event['id'])
    return result


def read_snapshots(path):
    path = Path(path)
    if path.stat().st_size > 16 * 1024 * 1024:
        raise SnapshotError('Input exceeds the 16 MiB limit')
    result = []
    try:
        with path.open(encoding='utf-8') as source:
            for line_number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    result.append(validate(json.loads(line)))
                except (ValueError, TypeError) as error:
                    raise SnapshotError(f'Line {line_number}: {error}') from error
                if len(result) > 5000:
                    raise SnapshotError('Input exceeds 5,000 sessions')
    except UnicodeError as error:
        raise SnapshotError('Input must be UTF-8 JSONL') from error
    if not result:
        raise SnapshotError('Input contains no session snapshots')
    return result
