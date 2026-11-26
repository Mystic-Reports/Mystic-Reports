# Changelog

## Release 18.0.3.0.0 (2026-Nov-26 10:30:38)

### Removed addons

- `mystic_reports`

### Updated addons

- `mystic_reports_export_gs` (translations)
- `mystic_chrome_headless` (18.0.1.0.4 -> 18.0.1.0.5)
- `mystic_reports_utils_gs` (18.0.0.0.6 -> 18.0.0.0.7)
- `mystic_reports_utils` (translations)
- `mystic_reports_dashboard` (18.0.3.12.0 -> 18.0.3.13.4)
- `mystic_reports_dataviz` (18.0.1.10.3 -> 18.0.1.10.5)
- `mystic_gs` (translations)

### Notable changes

#### Addon `mystic_reports_dashboard`

##### Version 3.13.4
- [FIX] A table or a pivot table wider than its widget shows its horizontal
  scrollbar at the foot of the widget. It was under the table's last row,
  out of sight until the widget was scrolled all the way down.

##### Version 3.13.0
- [ADD] A source of a multi-source widget can leave out the dates it has no
  records for instead of showing zero (*Dates Without Records* on the
  source): a weekly report on a chart by day is then drawn as a line from one
  figure to the next, not one falling to zero between them.


#### Addon `mystic_reports_dataviz`

##### Version 1.10.4
- [FIX] The records opened by a drill-down or by *View dataset* stay the
  same after the page is reloaded or come back to: for a model whose own
  action has an address of its own, all the model's records were shown
  instead.


