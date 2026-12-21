CREATE TEMP TABLE downgrade_version_check (valid INTEGER NOT NULL CHECK(valid = 1));
INSERT INTO downgrade_version_check SELECT user_version = 2 FROM pragma_user_version;
DROP TABLE temp.downgrade_version_check;
DROP INDEX tickets_state_id;
ALTER TABLE tickets DROP COLUMN state;
PRAGMA user_version=1;
