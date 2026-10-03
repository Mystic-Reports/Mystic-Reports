# Changelog

## Release 18.0.1.9.0 (2026-Oct-03 16:10:17)

### Added addons

- `mystic_chrome_headless` (18.0.1.0.1)

### Updated addons

- `mystic_reports_dataviz` (18.0.1.1.0 -> 18.0.1.3.1)
- `mystic_reports_design_system` (18.0.1.1.0 -> 18.0.1.1.1)
- `mystic_reports_dashboard` (18.0.2.5.3 -> 18.0.2.7.0)

### Notable changes

#### Addon `mystic_reports_dataviz`

##### Version 1.3.1
- [IMP] When a pivot table's column headers are turned on their side, the
  headers of the row dimensions now turn with them, as every header of a simple
  table already does.

##### Version 1.3.0
- [ADD] Bar charts have a new *Value Labels* option: each bar carries its own
  value, printed inside it. On a 100% stacked chart the label is the share, so
  a block reads e.g. `19,5 %` without hovering it.

##### Version 1.2.1
- [FIX] Table values are no longer cut short: a number is shown in full, and a
  table whose columns no longer fit its widget scrolls sideways instead of
  squeezing them. Printing still fits the whole table onto the page.
- [IMP] Turned column headers now pack their columns as tightly as the values
  allow, so a table with many columns fits on screen more often.
- [FIX] A turned column header that does not fit on one line now wraps onto a
  second instead of being cut short, and the *Total* column header is turned
  along with the others.


#### Addon `mystic_reports_dashboard`

##### Version 2.7.0
- [IMP] Fullscreen now hides the Odoo menu bar and breadcrumb, so the whole
  screen belongs to the dashboard. Its own header keeps the title, the period,
  auto-refresh, print and the button to leave fullscreen.
- [ADD] A dashboard can now set the page orientation used when printing:
  *Automatic* (as before: the page turns only for a wide table), *Portrait* or
  *Landscape*. Set it under *Configuration → Printing* on the dashboard.
- [ADD] Bar charts can print each bar's value inside it — switch on *Value
  Labels* under the chart's *Display Options*. On a 100% stacked chart the
  label is the share. A bar too small to hold its label is left blank rather
  than having the text spill over its neighbours.

##### Version 2.6.0
- [ADD] Pivot measures can now be shown as a percentage: as a share of their
  column, of their row, or of the whole table. Each measure is set separately,
  so a table can mix absolute and percentage columns, and column headers name
  the base a share is taken from. Hovering a percentage shows the value it was
  computed from. Percentages are available for Count and Sum measures.
- [ADD] Table columns can be given a title: pivot measures, pivot row
  dimensions and simple table columns each take an optional header of your own.
  Left empty, the header is built from the field as before.
- [ADD] Table column headers can be turned vertically, so a table with many
  narrow columns fits on screen. Headers spanning several columns stay
  horizontal. Set it per widget under *Column Headers*.
- [ADD] Pivot row labels can be set to wrap (as before), take the full width
  they need, or be cut to one line with the full text in the tooltip. Printing
  always wraps them, so the whole table reaches the page.
- [FIX] The dashboard's *Updated* timestamp is no longer printed.
- [FIX] Long table labels no longer break in the middle of a word; they wrap at
  spaces and only split a word that cannot fit on its own.
- [IMP] Rows, columns and chart series that group records with nothing set are
  now labelled *Not set* instead of being left blank.
- [ADD] Stacked bar charts have a new *100% Stacked* option: every bar fills the
  full height and each block shows that series' share of the category. The
  tooltip shows the value with its share, e.g. `100 500 (57,06%)`.

##### Version 2.5.5
- [ADD] Added realtime dashboard update

##### Version 2.5.4
- [UPD] Added the ability to export pivot and simple tables to Excel.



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

