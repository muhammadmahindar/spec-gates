CREATE TABLE tickets (id INTEGER PRIMARY KEY, title TEXT NOT NULL, closed_at TEXT);
CREATE UNIQUE INDEX tickets_title ON tickets(title);
CREATE TABLE notes (ticket_id INTEGER NOT NULL REFERENCES tickets(id), body TEXT NOT NULL);
CREATE TABLE additions (ticket_id INTEGER NOT NULL);
CREATE TRIGGER log_add AFTER INSERT ON tickets BEGIN INSERT INTO additions VALUES(NEW.id); END;
PRAGMA user_version=1;
