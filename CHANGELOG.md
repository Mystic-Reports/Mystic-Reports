# Changelog

## Release 18.0.1.8.0 (2026-Sep-03 21:32:17)

### Updated addons

- `mystic_gs` (18.0.0.0.11 -> 18.0.0.0.12)

### Notable changes

#### Addon `mystic_gs`

##### Version 0.0.12
Added retries to GS API read operations as well
Added separate log handler for GS API calls



## Release 18.0.1.7.0 (2026-Sep-02 14:18:26)

### Updated addons

- `mystic_reports_export_gs` (18.0.0.1.17 -> 18.0.0.1.18)
- `mystic_reports_utils` (18.0.0.1.18 -> 18.0.0.1.19)
- `mystic_reports_dashboard` (18.0.2.5.0 -> 18.0.2.5.1)

### Notable changes

#### Addon `mystic_reports_export_gs`

##### Version 0.1.18
[ADD] Many2one export lines can now pull extra columns from the related
model — pick related-model fields on the line and each becomes its own
column. Empty selection keeps exporting the display name.


#### Addon `mystic_reports_utils`

##### Version 0.1.19
- [FIX] Fixed timezone-aware normalization of custom and calendar period
  bounds for date and datetime domain filters.


#### Addon `mystic_reports_dashboard`

##### Version 2.5.1
- [FIX] Fixed timezone handling for custom dashboard periods so date filters
  use the user's local calendar boundaries before building UTC domains.



## Release 18.0.1.5.0 (2026-Jul-28 15:57:20)

### Updated addons

- `mystic_reports_locale_fixes` (18.0.0.0.2 -> 18.0.0.0.3)

