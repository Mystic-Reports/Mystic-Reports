- [FIX] Field value serialization (Google Sheets export, charts) no longer
  drops values of custom field types that read back as value objects (e.g.
  MGRS coordinate fields): such values are exported via their string form
  instead of an empty cell.
