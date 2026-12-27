# Changelog

## Release 18.0.4.1.0 (2026-Dec-27 21:11:26)

### Updated addons

- `mystic_reports_dashboard` (18.0.3.19.0 -> 18.0.3.22.0)
- `example_mystic_dashboard_widget` (translations)

### Notable changes

#### Addon `mystic_reports_dashboard`

##### Version 3.22.0
- [ADD] A bar chart can draw its bars horizontally: choose *Orientation* on
  the widget's *Display* tab. It suits rankings and long category names; a
  name too long for the chart is shortened beside its bar and shows in full in
  the tooltip.
- [ADD] Filters, periods and group sets can be tagged. Their lists have a side
  panel to narrow them by tag and by model (periods by their kind, group sets
  by their target type too). The tags
  are those of the *Generic Tag* addon, which is now required: its *Tag
  Manager* group makes them.
- [IMP] A widget's form warns when no date field is set: the widget then
  ignores the dashboard's period and shows the records of all time.

##### Version 3.21.1
- [FIX] The preview of a pivot table comparing with another period says what
  to correct when the widget has no date field, rather than "Preview failed",
  or when the table is grouped by that date.

##### Version 3.21.0
- [ADD] A pivot table can show its measures in rows: choose *Measures In* on
  the widget's *Display* tab. Each row then has a line per measure, and the
  table one column per column value, which suits many measures. The Excel
  export follows.
- [ADD] A pivot table no longer needs a row dimension: without one it shows a
  line per measure over all its records, for example the main figures by
  month. A pivot view with no row grouping can be added to a dashboard too.
- [IMP] Widget titles show as they are written, no longer in capitals, a
  little larger; a title too long for its widget shows in full on hover.
- [IMP] A table keeps its header row in view while it scrolls, in its widget
  or, when its widget grows with it, with the page; a pivot table keeps its
  row labels in view too, unless they would take more than half the widget's
  width.
- [FIX] The row under the pointer in a table is highlighted in the
  dashboard's own grey, and colour-scaled figures, group labels and totals
  keep their colour under it.
- [IMP] A colour scale leaves a figure plain when its row or column holds no
  other to compare it with, rather than in the colour of the smallest.

##### Version 3.20.0
- [ADD] A dashboard with a print layout can open on it: choose *Opens on* in
  the layout editor's *Layouts*. The dashboard's card then shows the outline
  of that layout.
- [ADD] A2 paper for print layouts.
- [FIX] A print layout on paper wider than the window, such as A3 or A2
  landscape, keeps its paper's width in the layout editor and on the
  dashboard: its tables show as they print, rather than narrowed, wrapped and
  set smaller. It scrolls sideways, with its scrollbar at the bottom of the
  window; on the dashboard it scrolls under the header, which stays in place.


