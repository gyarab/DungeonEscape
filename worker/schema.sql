-- D1 schema for The Dungeon Remembers Everyone (EVR-001)
CREATE TABLE IF NOT EXISTS weeks (week TEXT PRIMARY KEY, runs INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL, updated INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS hits (k TEXT NOT NULL, t INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS hits_k_t ON hits (k, t);

-- Leaderboards (LB-001): the best verified time per player (a random id kept in the browser) per board
CREATE TABLE IF NOT EXISTS scores (board TEXT NOT NULL, player TEXT NOT NULL, name TEXT NOT NULL, time REAL NOT NULL, at INTEGER NOT NULL, PRIMARY KEY (board, player));
CREATE INDEX IF NOT EXISTS scores_board_time ON scores (board, time);
