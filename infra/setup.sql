-- One-time Databricks setup for the complaints copilot.
-- After running this, create the landing folder:
--   databricks fs mkdir dbfs:/Volumes/dev/complaints/raw/zips

CREATE SCHEMA IF NOT EXISTS dev.complaints;
CREATE VOLUME IF NOT EXISTS dev.complaints.raw;