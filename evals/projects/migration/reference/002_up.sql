CREATE TEMP TABLE upgrade_version_check (valid INTEGER NOT NULL CHECK(valid = 1));
INSERT INTO upgrade_version_check SELECT user_version = 1 FROM pragma_user_version;
DROP TABLE temp.upgrade_version_check;
ALTER TABLE tickets ADD COLUMN state TEXT NOT NULL DEFAULT 'open' CHECK(state IN ('open','closed'));
UPDATE tickets SET state='closed' WHERE closed_at IS NOT NULL;
CREATE INDEX tickets_state_id ON tickets(state,id);
PRAGMA user_version=2;
