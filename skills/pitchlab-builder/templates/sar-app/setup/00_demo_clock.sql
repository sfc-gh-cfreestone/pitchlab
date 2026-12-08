-- Demo clock: current Europe/Dublin wall-clock time, pinned to the scenario date.
-- Replace __DEMO_DATE_ISO__ (YYYY-MM-DD) with the PRD's "today" and __TZ__ with the customer's timezone.
-- Rule: every procedure that stamps a time calls DEMO_NOW(). Functions are NOT allowed
-- inside INSERT ... VALUES lists, so assign first:  LET v_now TIMESTAMP_TZ := __COMPANY___DEMO_DB.APP.DEMO_NOW();
-- Fixed timestamp literals in seed data/views must carry an explicit offset ('2026-11-02 10:14:00 +00:00'),
-- because the account TIMEZONE parameter (often America/Los_Angeles) is applied to offset-less literals.
CREATE OR REPLACE FUNCTION __COMPANY___DEMO_DB.APP.DEMO_NOW()
RETURNS TIMESTAMP_TZ
AS $$
  TIMESTAMPADD(day, DATEDIFF(day, CONVERT_TIMEZONE('__TZ__', CURRENT_TIMESTAMP())::DATE, '__DEMO_DATE_ISO__'::DATE),
               CONVERT_TIMEZONE('__TZ__', CURRENT_TIMESTAMP()))
$$;

-- One-call reset of every use case. Add a CALL per RESET_UCn_DEMO procedure as each UC is built.
CREATE OR REPLACE PROCEDURE __COMPANY___DEMO_DB.APP.RESET_ALL_DEMO()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS OWNER
AS
$$
BEGIN
  -- CALL __COMPANY___DEMO_DB.APP.RESET_UC1_DEMO();
  RETURN 'All demo scenarios reset';
END;
$$;
