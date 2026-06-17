-- v1a output target: an internal stage that holds generated report PDFs.
-- (SharePoint upload comes in a later step; for now we inspect files here.)
-- Run this once, in the database/schema where the procedure will live.

CREATE STAGE IF NOT EXISTS REPORT_STAGE
  DIRECTORY = (ENABLE = TRUE)
  COMMENT = 'Generated PDF reports (pre-SharePoint)';

-- Handy checks after running the procedure:
--   CALL GENERATE_REPORT('@REPORT_STAGE/task_report.pdf');
--   LIST @REPORT_STAGE;
--   GET @REPORT_STAGE/task_report.pdf file:///tmp/;   -- download to inspect
