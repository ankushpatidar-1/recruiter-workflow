# Verification

- Skill frontmatter and structure validated with Codex skill validator.
- Regression suite passed twice (9 tests each), including the CLI on a temporary copy of the provided Recruitment_Workbench_v1.xlsx. The original workbook hash did not change. The integration checked matching sheet names and headers, formulas retained, Jobs filter preserved, application import, global task transitions and Activity Log.
- Final refinements independently passed targeted tests: masked/missing phone with stable source ID can be recorded without a contactable number; date-only source values round-trip as dates and sort before/after the expected records.
- Fixture data is synthetic; no real candidates, account credentials or live access were used. Formula values need recalculation in Excel after writing. Google Sheets conversion, multi-user cloud synchronization, real external message/portal operations, actual background scheduling and PostgreSQL deployment have not been tested or implemented.

Run the tests yourself using the README commands. For the actual workbook integration, set RECRUITING_WORKBOOK to the private starter workbook; the test uses a temporary copy.
