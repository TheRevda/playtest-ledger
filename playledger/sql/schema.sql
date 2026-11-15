PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    build TEXT NOT NULL,
    map TEXT NOT NULL,
    creature TEXT NOT NULL,
    duration REAL NOT NULL CHECK (duration > 0 AND duration <= 86400),
    outcome TEXT NOT NULL CHECK (outcome IN ('win','loss','abandoned')),
    content_hash TEXT NOT NULL,
    imported_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    at REAL NOT NULL CHECK (at >= 0),
    kind TEXT NOT NULL CHECK (kind IN ('damage','heal','death')),
    amount REAL NOT NULL CHECK (amount >= 0),
    CHECK (kind != 'death' OR amount = 0)
);

CREATE INDEX IF NOT EXISTS idx_sessions_cohort ON sessions(build,map,creature);
CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id);

CREATE TRIGGER IF NOT EXISTS events_within_session
BEFORE INSERT ON events
WHEN NEW.at > (SELECT duration FROM sessions WHERE session_id=NEW.session_id)
BEGIN
    SELECT RAISE(ABORT, 'Event falls outside its session');
END;

CREATE VIEW IF NOT EXISTS session_metrics AS
SELECT s.session_id, s.build, s.map, s.creature, s.duration, s.outcome,
       COALESCE(SUM(CASE WHEN e.kind='damage' THEN e.amount ELSE 0 END),0) AS damage,
       COALESCE(SUM(CASE WHEN e.kind='heal' THEN e.amount ELSE 0 END),0) AS healing,
       COALESCE(SUM(CASE WHEN e.kind='death' THEN 1 ELSE 0 END),0) AS deaths
FROM sessions s LEFT JOIN events e USING(session_id)
GROUP BY s.session_id;
