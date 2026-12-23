# Changelog

## Release 18.0.4.0.0 (2026-Dec-23 15:37:52)

### Removed addons

- `mystic_reports_dataviz`
- `mystic_reports_design_system`

### Updated addons

- `mystic_reports_export_gs` (18.0.0.1.22 -> 18.0.0.1.26)
- `mystic_reports_utils` (18.0.0.2.3 -> 18.0.0.3.1)
- `mystic_reports_dashboard` (18.0.3.13.5 -> 18.0.3.19.0)
- `example_mystic_dashboard_widget` (18.0.1.0.0 -> 18.0.1.0.2)

### Notable changes

#### Addon `mystic_reports_export_gs`

##### Version 0.1.26
- [ADD] Setting for export translated values

##### Version 0.1.24
- [ADD] Timezone and formatting for exported datetime fields


#### Addon `mystic_reports_utils`

##### Version 0.3.1
- [ADD] The *options* parameter in helper._serialize_value

##### Version 0.3.0
- [ADD] A *Previous period* can count in calendar months: November comes before
  December, the quarter before a quarter. Without the option, the previous
  period is as long as the dashboard period, in days.


#### Addon `mystic_reports_dashboard`

##### Version 3.19.0
- [ADD] A measure of a pivot table can compare with another period: show that
  period's figure, the difference from it, or the % change. The other period
  is the one just before the period shown: the month before a month, the
  quarter before a quarter, otherwise a period as long. A Mystic period can
  name another, counted from the period shown, such as the same period a year
  earlier.
- [IMP] A pivot measure's dialog groups its settings: the measure, how it is
  shown, the period it compares with and its colour scale. The order of the
  measures is set by dragging them in their list.

##### Version 3.18.0
- [IMP] Each measure of a pivot table has a colour scale of its own (relative to
  the row, the column or the dataset, or none) and a palette of its own. A
  table keeps the scale it had, on each of its measures.

##### Version 3.17.0
- [ADD] A pivot table's measure can be a *Distinct Count* of a Many2one field:
  how many different records its records refer to, such as how many flights
  carried the deliveries of each month. Every subtotal and total counts such a
  record once, however many rows or columns its records fall in.
- [ADD] *Add to dashboard* from a pivot view counting a Many2one field keeps
  that measure, as a *Distinct Count*.
- [FIX] In a pivot table of several measures, the measures' labels under
  *Total* wrap within their columns instead of running over each other and
  making the table scroll sideways.

##### Version 3.16.1
- [FIX] A dashboard printed from an address naming no period, such as a saved
  link, shows the period the dashboard opens with. Its texts and titles showed
  no period, or this month, instead.

##### Version 3.16.0
- [ADD] A multi-source widget's sources each choose their Y axis: its side,
  left or right, and its label. Sources with the same side and label share one
  axis and its scale; a source with another label gets an axis of its own, so
  figures of very different sizes, as an amount and a count, can each be read.
  The Y-axis label moves from the widget's *Display* tab to its sources, which
  keep the label the widget had.
- [FIX] In a print layout, the label marking where a page ends no longer hides
  the buttons of the widget starting the next page: it stands above the line,
  at the end of the page it names.

##### Version 3.15.0
- [IMP] *Mystic Reports Data Visualization* and *Mystic Reports Design System*
  are part of the dashboard: they are no longer modules of their own in Apps.
  Updating the dashboard takes over their data, the group sets included; there
  is nothing to do by hand.
- [FIX] A pivot table with the same field on its rows and its column, one of
  them labelled by a field of the related record, labels each as it is set:
  the rows could show the column's labels.

##### Version 3.14.2
- [FIX] Clicking a chart's or a pivot table's *Not set* date, the records
  without a date, opens those records only, not all of the widget's.

##### Version 3.14.1
- [FIX] What a widget says in its place when it cannot be shown is in the
  user's language: over records the user may not read, Odoo's refusal
  instead of "read_group failed: …". An unexpected failure says only that
  the widget could not be loaded: the details are in the server log.
- [FIX] A multi-source chart with a source the user may not read says so,
  instead of drawing that source as zeros.
- [FIX] A table with no records shows its columns instead of an empty box.

##### Version 3.14.0
- [IMP] After a widget is edited from its dashboard, the dashboard's widgets
  are read again in place: the page is no longer reloaded.
- [FIX] The button to edit a widget is shown only on the widgets the user
  may change: no longer to viewers, nor on system widgets.
- [IMP] Widgets can no longer be archived. To keep a widget without showing
  it, take it off the layout: it waits in the layout editor's panel.

##### Version 3.13.6
- [ADD] A pivot table shades its figures from the first colour of a palette
  to the last (*Color Scale* and *Palette* on Display), by where each value
  sits between the smallest and the largest of its row, of its column, or of
  the whole dataset. Each measure is scaled on its own. A sequential palette
  is a gradient through every colour; any other runs from its first colour
  to its last. None chosen uses *Red-Yellow-Green*, a new palette: the
  smallest figure red, the largest green. *Green-Yellow-Red*, also new, is
  the other way round, for figures where less is better, such as costs. A
  zero is a figure on the scale; Blank when zero is what leaves it out.
  Totals, subtotals and blank cells stay plain.
- [ADD] Exporting that pivot to Excel paints the same fills, with light text
  on a dark fill so the number stays readable. The sheet uses the palette's
  light colours.


