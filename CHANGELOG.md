# Changelog

## Release 18.0.4.2.0 (2026-Dec-31 20:14:50)

### Updated addons

- `mystic_reports_utils` (18.0.0.3.1 -> 18.0.0.3.3)
- `mystic_reports_dashboard` (18.0.3.22.0 -> 18.0.3.23.1)

### Notable changes

#### Addon `mystic_reports_dashboard`

##### Version 3.23.0
- [ADD] A widget can be a *Big Number*: one figure of the records (a count, a
  percentage matching a condition, a sum, an average, a minimum, a maximum or
  a distinct count), as large as its box allows. A click on it opens its
  records. In a box one row high its title and figure share a line, so that
  several read as a list.
- [ADD] A big number can be compared with the previous period, or with a Mystic
  period such as a year earlier, as a difference or a % change. While the
  period shown is still running, it is compared with the other one up to the
  same point. The days compared are shown beside the figure.
- [ADD] A big number can be highlighted: choose which way is better, and the
  *Warning* and *Critical* thresholds, on the figure or on its % change. The
  status colours the figure or the background.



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



## Release 18.0.3.1.0 (2026-Dec-07 09:47:41)

### Added addons

- `example_mystic_dashboard_widget` (18.0.1.0.0)

### Updated addons

- `mystic_reports_dataviz` (18.0.1.10.5 -> 18.0.1.10.6)
- `mystic_reports_dashboard` (18.0.3.13.4 -> 18.0.3.13.5)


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



## Release 18.0.2.2.0 (2026-Nov-20 15:54:56)

### Updated addons

- `mystic_reports_dataviz` (18.0.1.10.2 -> 18.0.1.10.3)
- `mystic_reports_utils` (18.0.0.2.1 -> 18.0.0.2.3)
- `mystic_reports_dashboard` (18.0.3.8.1 -> 18.0.3.12.0)

### Notable changes

#### Addon `mystic_reports_utils`

##### Version 0.2.2
- [FIX] The example of a period whose days start at a time of day shows its
  end as dashboards do: *08:00 to 08:00*, not *08:00 to 07:59*.


#### Addon `mystic_reports_dashboard`

##### Version 3.12.0
- [ADD] A multi-source widget can have a period of its own, as a data widget
  can, on its new *Period* page: a preset, a fixed start, a range of dates, or
  a Mystic period relative to the dashboard's period. Every source is then
  filtered by it, and its title and note name it.
- [ADD] The sources of a multi-source widget can use shared filters, as data
  widgets do: a source then counts only the records its custom domain and all
  its filters keep. A filter a source uses cannot be deleted.

##### Version 3.11.0
- [ADD] The form of a multi-source widget previews it, as the form of a data
  widget does: its sources drawn as on the dashboard, for the period chosen
  above the preview, and redrawn as its settings change.
- [IMP] The form of a multi-source widget is laid out as a data widget's: its
  name and title on top, its settings on the *Sources*, *Display* and *Note*
  pages, the preview beside them.
- [IMP] A source of a multi-source widget opens in a form of its own, its
  filter edited as rules, as a data widget's is, instead of typed as a domain.
- [FIX] Auto refresh no longer stops after one refresh on a dashboard that
  shows no chart or table (only texts, for instance), nor after a refresh
  that failed.

##### Version 3.10.2
- [FIX] Multi-source widgets look like the other widgets: the same title, no
  header band, and their buttons show only while the pointer is over the
  widget. Printed, they no longer show their buttons.
- [FIX] A multi-source chart mixing bars and lines shows its axis titles and
  follows *Show Grid*; its legend lists the sources in their order.
- [IMP] A multi-source widget no longer has a chart type of its own: each
  source is drawn as bars or a line, and the widget's type shown in the
  dashboard and in the widget list follows its sources.
- [IMP] Ukrainian translations for *Copy to another dashboard* and the
  *Layout* switch.

##### Version 3.10.1
- [IMP] In fullscreen, the dashboard's header shows its name, the period and
  when it was updated; its controls appear while the pointer is over the
  header.
- [FIX] In fullscreen, a widget's fullscreen button enlarges the widget instead
  of leaving fullscreen, and leaving the widget's fullscreen returns to the
  dashboard's.
- [FIX] Printed from the browser (Ctrl+P), the print layout comes out as its
  PDF does: alone on its own paper, on as many pages, without the dashboard's
  header or the sheet's frame. The screen layout prints without the header's
  controls.

##### Version 3.10.0
- [ADD] A dashboard with a print layout has a *Layout* switch at the start of
  its header: *Screen* or *Print*. *Print* shows the print layout on its paper,
  with the page ends marked; the period, drilling down and auto refresh work
  there as on screen. *Edit* opens the layout shown, and leaving the editor
  returns to it.
- [IMP] *Print Preview* is gone from the dashboard's header: the *Print* layout
  shows the same sheet, and *Print Dashboard* still downloads the PDF.

##### Version 3.9.0
- [ADD] *Copy to another dashboard* in a widget's header puts a copy of the
  widget on a dashboard you can edit, under the same or a new name. Widgets of
  system dashboards can be copied too, and their copies changed. The copy shows
  on that dashboard at once; its print layout, if it has one, keeps the copy in
  the layout editor's palette.



## Release 18.0.2.1.0 (2026-Oct-26 15:01:04)

### Updated addons

- `mystic_chrome_headless` (18.0.1.0.2 -> 18.0.1.0.4)
- `mystic_reports_dataviz` (18.0.1.6.0 -> 18.0.1.10.2)
- `mystic_reports_export_gs` (18.0.0.1.20 -> 18.0.0.1.22)
- `mystic_reports_design_system` (18.0.1.1.2 -> 18.0.1.2.0)
- `mystic_reports_utils` (18.0.0.1.21 -> 18.0.0.2.1)
- `mystic_reports_dashboard` (18.0.3.4.1 -> 18.0.3.8.1)

### Notable changes

#### Addon `mystic_chrome_headless`

##### Version 1.0.4
- [FIX] The configuration example in the README works as written. Its comments
  shared a line with the values, which Odoo reads as part of the value: copied,
  `no_sandbox = False` turned Chrome's sandbox off. It also says where the
  sandbox has to go: in a container that refuses it, not only as root.

##### Version 1.0.3
- [IMP] A page answering 404 names the likely cause: the configured
  base_url is not a host the server's dbfilter accepts.


#### Addon `mystic_reports_dataviz`

##### Version 1.10.0
- [ADD] Charts and pivot tables grouped by date show the dates without
  records too, as zero: every day, week or month of the period up to today,
  even when no record falls in it, and, grouped by another date than the one
  the period filters (a flight's day when the period filters its time), up to
  the dates found outside it. A bar chart shows them for a date series too
  when its bars are side by side; a pivot table, for a date in its columns or
  as its only row dimension; a pie chart does not. A range of more than 1,000
  days, weeks or months shows only the dates found. *Show Empty Dates* turns
  this off for a widget.
- [FIX] Drilling down on a date of a chart or a pivot table opens the records
  of that date instead of all those of the period.

##### Version 1.9.3
- [FIX] Changing a widget's model clears its pivot rows and measures, and a
  widget naming fields of another model is refused.
- [FIX] Simple tables show Yes/No for booleans, and coordinates as text
  instead of blank cells.
- [IMP] Pivots and charts labelled by a display field load faster: the field
  is read once for all rows, columns or categories.
- [FIX] Drilling down opens the records even when the model's own action
  expects to be opened from a record.
- [FIX] Pivot rows and columns, and chart categories and series, come in
  their own order, months in time order, even when the first row or series
  lacks some of them or only an Others group has them.
- [FIX] Value labels show on bar charts without a series too.

##### Version 1.9.2
- [FIX] A copied widget keeps the conditions of its measures; a widget with a
  *% Matching* measure can be copied at all.

##### Version 1.9.0
- [ADD] A group set line can hold several selection values, or a record with
  its whole subtree or the subtree alone, shown as one group. The first line
  in the set claims a value; a line left with nothing is not shown.
- [ADD] *% Matching* pivot measure: the share of a cell's records that match
  a condition, such as successful flights out of all flights.
- [ADD] A *Condition* on any pivot measure: only the records it matches are
  aggregated.
- [FIX] Two records sharing a name are two groups, not one.
- [FIX] Subtotals and totals of Average, Minimum and Maximum measures are
  exact; Average measures get totals.

##### Version 1.8.0
- [ADD] *Shown As* on a group set line: the name the group has on every
  widget showing the set, in place of the record's or value's own name.
- [FIX] Pivot totals are taken per measure: with several measures the
  *Total* column and the grand total show one value for each, instead of
  adding a count and a percentage together. A measure is totalled only where
  that means something — a share along its base, a minimum or maximum as the
  least or greatest, an average not at all — and is blank elsewhere.

##### Version 1.7.0
- [ADD] A colour on a group set line: the group's colour on every chart.
- [ADD] *Measure Headers* on a pivot table: when needed, always, or never
  for a single measure.
- [ADD] *% of Parent Group* among a pivot measure's *Show Values As*: each
  row as a share of the row group above it, within its column — with rows
  *Drone model › Result* and units as columns, the result breakdown of every
  model in every unit. Neither total is shown for it.


#### Addon `mystic_reports_design_system`

##### Version 1.2.0
- [ADD] A chart palette: eight hues in a fixed order, each in three lightness
  steps, and a neutral for *Others* and *Not set*, with their dark-mode
  values.


#### Addon `mystic_reports_utils`

##### Version 0.2.0
- [ADD] Filters: named domains that widgets of the same model can share. A
  filter in use cannot be deleted or change its model.

##### Version 0.1.26
- [FIX] The module declares its dependency on Odoo's base module, which
  Odoo's JavaScript test runner needs to load the modules built on it.

##### Version 0.1.25
- [IMP] A widget can name the period its figures cover, for the placeholders
  of Mystic Dashboards' text widgets and notes.

##### Version 0.1.24
- [FIX] A widget's predefined period anchored on a dashboard's custom range of
  dates includes the range's last day.

##### Version 0.1.22
- [FIX] A widget's domain can no longer use the current user's record,
  which let it run any action as superuser. The current user is `uid`;
  stored domains using `user.id` are rewritten. A domain that cannot be
  evaluated is refused on save and, if stored, selects nothing instead of
  everything.


#### Addon `mystic_reports_dashboard`

##### Version 3.8.0
- [ADD] Table and text widgets on a layout can grow with their content,
  pushing the widgets below down. On paper, a growing table continues on the
  next page with its header repeated.
- [ADD] Filters (Configuration → Filters): named domains that widgets of the
  same model can share. A widget shows the records matching its own domain
  and all its filters. Only administrators can edit filters.
- [ADD] *Convert to Filter* on a widget's Filter tab moves its domain into a
  new filter.
- [ADD] Filters show how many widgets and dashboards use them and keep a
  history of their changes: who, when, before and after. Their chatter takes
  notes and links each change to its history record.

##### Version 3.7.3
- [IMP] The widget form groups its settings in tabs, Data, Filter, Display and
  Note, beside the preview, so each fits on one screen; the widget type, its
  chart type or table mode and the model stay above the tabs.
- [IMP] The widget form is easier to scan: the explanatory banners are gone,
  settings take the full width, and field choices show the field's name
  without its model.
- [IMP] In the widget form, the custom domain has its own label and the full
  width of the Filter tab, and the list of placeholders appears once, under
  the title, for both the title and the note.

##### Version 3.7.2
- [FIX] Tables in a printed dashboard no longer come out smaller than the
  print layout editor shows them when the server lacks the fonts the screen
  uses: the editor and the PDF set paper text, chart labels included, in the
  same font (Roboto, as shipped with Odoo).
- [FIX] The print layout editor and the printed dashboard leave the same gap
  between a widget's title, its table or chart and its note, narrower than on
  screen, so a chart comes out as tall in the PDF as in the editor.
- [FIX] The sheet in the print layout editor no longer narrows a page's content
  by the width of its edge, so a table fits at the same type size in the editor
  as in the PDF.

##### Version 3.7.1
- [IMP] Multi-source widgets read each source as a chart of that source
  alone would, so the two always agree on the period, the dates without
  records and what drilling down opens.
- [FIX] A cloned multi-source widget is named "<name> copy", like any other
  cloned widget, instead of taking the very same name.

##### Version 3.7.0
- [ADD] Placeholders in text widgets and in the titles and notes of widgets,
  filled with the period shown: `{period}` (one date for a single day, the
  first and the last day for longer, date-times for a range of moments),
  `{period_label}` (the period's name, such as *Yesterday*), `{start_date}`,
  `{end_date}`, `{start_datetime}`, `{end_datetime}`, `{date_today}` and
  `{datetime_now}` (when the data was read, on a PDF when it was printed). A
  widget's title and note name the period of its own figures, which may differ
  from the dashboard's. Dates are written as the user's language writes them,
  in their timezone.
- [ADD] A widget can have a title, shown above it instead of its name and in
  the form's preview; the name stays what the widget is listed by.
- [FIX] A table whose name or title holds `/`, `\`, `?`, `*`, `[`, `]` or `:`
  exports to Excel instead of failing.
- [ADD] Multi-source widgets show the dates without records too, as zero:
  every interval of the dashboard period up to today, even when no record
  falls in it, and on to the last date found; without a period, those between
  the first and the last date found. A range of more than 1,000 intervals
  shows only the dates found. Their form has a *Show Empty Dates* setting to
  turn this off.

##### Version 3.6.1
- [FIX] A module update can remove the system dashboards, widgets and items
  its data no longer ships, and only module data marks a record as system.
- [FIX] A copied system text widget can be edited.
- [FIX] The form preview follows date granularities, display fields and group
  sets of the rows, and the columns of a simple table.
- [FIX] A copy of a dashboard keeps its archived widgets.
- [FIX] The labels Mystic Dashboards draws beside pie slices no longer appear
  on other charts of the page, such as Odoo's own pies.
- [FIX] A dashboard prints when a pivot measure's condition compares with a
  date.
- [FIX] Deleting a dashboard deletes its widgets, and removing a widget from a
  dashboard keeps it on the other dashboards that show it.
- [FIX] A multi-source chart's filter can use dates and the current user as a
  widget's filter does; a filter that cannot be read shows nothing instead of
  every record.
- [FIX] In the layout editor, a drag started while a widget is still being
  placed no longer pushes other widgets around without moving the dragged
  one, and an auto-refresh finishing after the editor opens no longer undoes
  the first moves.
- [FIX] The layout sketch of a long dashboard draws the widgets of its last
  row instead of near-empty boxes.
- [FIX] Multi-source charts show their periods in time order with their usual
  labels, line up sources on dates and on date-times in the user's timezone,
  and drill down into the period clicked instead of the whole dashboard period.
- [FIX] Users with the Viewer role can load and drill into multi-source charts.
- [FIX] Pressing F puts the whole dashboard in fullscreen, instead of one of
  its widgets, and Ctrl+F searches the page again.
- [FIX] The Excel export of a pivot names its Total column when only row
  totals are shown.
- [FIX] Charts drawn with the built-in palette no longer start with several
  shades of yellow: values take different colours before lighter or darker
  shades, and yellow, the hardest to see, only after the seven others. Some
  existing charts change colours.
- [FIX] A value keeps its colour when a chart shows it in another place, as
  a pie does when its slices change size.
- [FIX] Pies without a legend no longer cut the labels beside their slices at
  the edges of a narrow or printed widget: a label wraps to the room it has,
  and a slice whose label cannot fit goes unnamed. Such pies change size in
  some widgets, to leave their labels room.

##### Version 3.6.0
- [ADD] Chart palettes under *Configuration → Palettes*: the default one is
  chosen in the settings, a dashboard or a chart can name its own. A
  categorical palette keeps each value's colour, and adding or removing a
  colour recolours only a few values; a sequential one colours dates and
  other ordered values along a gradient. Colours have an optional dark mode
  variant and, here and in group sets, can be typed as codes such as
  #c9daf8. Three palettes ship with the module and follow its updates:
  *Colour-blind safe*, *Blues* and *Yellow-Green-Blue*; they can be
  archived or duplicated, not changed.
  Charts on the built-in palette change their colours once.
- [FIX] Each source of a multi-source chart has its own colour again; folded
  groups no longer come out as shades of one colour; a group set's colour on
  a pie slice stays on that slice.

##### Version 3.5.4
- [ADD] On group set lines: several values of a selection, a *Tree* choice
  for records that form a tree, and a *Members* column saying what each line
  holds.
- [IMP] Pivot measures open in a form, with room for their *Condition*.

##### Version 3.5.3
- [FIX] A widget note deleted in the editor no longer leaves an empty line
  under the widget; notes already cleared that way are dropped on update.
- [IMP] In the layout editor a table can be made as low as two rows; charts
  keep their minimum of four.

##### Version 3.5.2
- [ADD] *Shown As* column on a group set's lines.
- [FIX] A pivot table exported to XLSX carries one *Total* column per
  measure, as the table on the dashboard does.

##### Version 3.5.0
- [IMP] Charts colour a category or series by what it is, so the same value
  has the same colour on every widget, in print and in the preview. *Others*
  and *Not set* are grey. A group set line can fix a group's colour. Beyond
  eight categories the palette continues in lighter and darker steps of the
  same hues; pie slices are separated by a thin gap.
- [ADD] *Measure Headers* under a pivot's display options: name the measure
  under each column value when needed, always, or never for a single
  measure, so a lone titled measure can do without its own header row.
- [ADD] *Note* on a widget: a caption shown under its content, on the
  dashboard, in print and in the preview, for what the data includes or
  where it comes from.
- [IMP] The layout editor's side panel can be resized by dragging its left
  edge; the width is remembered in the browser. A waiting widget's full name
  shows on hover where it is cut short.



## Release 18.0.2.0.0 (2026-Oct-07 15:57:49)

### Updated addons

- `mystic_reports_export_gs` (18.0.0.1.19 -> 18.0.0.1.20)
- `mystic_chrome_headless` (18.0.1.0.1 -> 18.0.1.0.2)
- `mystic_reports_design_system` (18.0.1.1.1 -> 18.0.1.1.2)
- `mystic_reports_utils` (18.0.0.1.19 -> 18.0.0.1.21)
- `mystic_reports_dashboard` (18.0.2.7.0 -> 18.0.3.4.1)
- `mystic_reports_dataviz` (18.0.1.3.1 -> 18.0.1.6.0)
- `mystic_gs` (18.0.0.0.12 -> 18.0.0.0.13)

### Notable changes

#### Addon `mystic_reports_export_gs`

##### Version 0.1.20
- [ADD] *Mystic Period* among the export periods, counted from today, so a
  rolling period such as *Last 7 days to yesterday* with a day starting at
  08:00 can drive a scheduled export.


#### Addon `mystic_reports_design_system`

##### Version 1.1.2
- [IMP] Tables on a dashboard's print page are printed exactly as the page
  shows them on screen.


#### Addon `mystic_reports_utils`

##### Version 0.1.21
- [ADD] *Last 7 Days* among the widget periods, next to *Last 14 Days*.
- [ADD] *Mystic Periods*: named periods relative to the dashboard period a
  viewer has chosen, or to today, selectable as a widget's own period. Kinds:
  the days, weeks, months or years ending with the dashboard period (or
  stopping before its last day), the ones before it starts, the previous
  period of the same length, the dashboard period shifted back, and a rolling
  period up to today whose day may start at a time such as 08:00. A period
  ending in the future stops with today.

##### Version 0.1.20
- [IMP] A widget's custom domain no longer gets `env`: it can filter on
  the record's own fields, the current user and dates, but not read other
  models.


#### Addon `mystic_reports_dashboard`

##### Version 3.4.1
- [IMP] Value labels on bar charts are drawn without the white outline: dark
  on light blocks, white on dark ones.

##### Version 3.4.0
- [ADD] *Mystic Dashboards → Configuration → Group Sets*: named lists of
  records or selection values, shared by every widget that names one.
- [IMP] A pivot's *Row Dimensions* lines open a form when clicked, instead of
  editing in place. The form and *Column Configuration* carry *Groups Shown*,
  the group set and the label of *Others*; so do a chart's axis and series,
  where *Top N* gives way to them.
- [ADD] *Blank When Zero* on a pivot measure.
- [IMP] Value labels on bar charts are drawn without the white outline: dark
  on light blocks, white on dark ones.

##### Version 3.3.2
- [IMP] Shares on charts (100% stacked bar axis, labels and tooltips, pie
  slice labels) read as whole percents, with one decimal kept under 5%.
- [ADD] *Last 7 Days* and *Last 14 Days* in the dashboard period picker and
  as a dashboard's default period.
- [ADD] *Mystic Period* as a widget's own period: a period relative to the
  one the viewer picked, such as the week ending with it, the previous period
  or the same period a year earlier. Managed under *Mystic Dashboards →
  Configuration → Periods*.
- [ADD] *Predefined Period* in the dashboard period picker: the periods
  anchored on today (*Up to today*), shown by the dashboard, its print and its
  drilldowns. A dashboard can open on one by default.
- [IMP] The widget form shows the widget's name as its title.
- [ADD] *Time Granularity* beside a chart's series field when it is a date.
- [ADD] *Decimals* on a pivot measure and on a chart's measure, 0 to 3.
- [IMP] A pie labels as many slices as fit around it, largest first, so
  labels never overlap. The rest keep their name in the tooltip and legend.

##### Version 3.3.1
- [FIX] A manager can no longer edit or delete a widget of someone else's
  dashboard by putting it on a dashboard of their own.
- [FIX] The print layout's pages end where the printed page does on every
  paper size and orientation, not only on A4 portrait.
- [FIX] A widget dropped onto a tall column of widgets pushes every one of
  them down, not only the first four.
- [FIX] In the layout editor, the wheel over the widget list scrolls the
  list, and Ctrl+wheel zooms the page as usual.
- [FIX] A move made just before leaving the layout editor is saved; a widget
  taken off the grid while another was being placed stays off it.
- [FIX] Printing with a custom date range no longer fails the widgets whose
  data the print page has to fetch itself.

##### Version 3.3.0
- [ADD] A third access level, *Administrator*, above *Manager*. Managers
  make dashboards and edit their own, and those where they are named an
  editor; administrators see and edit every dashboard, and are the only
  ones to arrange a system dashboard. Viewers only look: they no longer make
  dashboards of their own or arrange any. On upgrade every manager becomes
  an administrator, so nothing changes until an administrator demotes
  someone. A dashboard's editors are managers now; a viewer named in a
  group of editors sees the dashboard and nothing more.

##### Version 3.2.0
- [ADD] *Add to Mystic dashboard* in the cog menu of any pivot or graph view
  puts what the view shows on a dashboard of your choice as a widget: the
  pivot's rows, column and measures, or the graph's axis, series, measure
  and type, over the records as filtered. An active date filter is not
  frozen: the widget follows the dashboard period on that field.
- [ADD] *View dataset* on a widget opens every record it is drawn from, for
  the period on screen, in the view closest to the widget: a chart as a
  graph grouped as the chart is, a pivot table as a pivot with its rows,
  column and measures, a table as a list.
- [IMP] *Print Dashboard* stays available while the print layout is edited,
  so the arrangement can be checked on paper without leaving the editor.
- [IMP] Dashboards have readable addresses: `/odoo/mystic-dashboards` for
  the list, `/odoo/mystic-dashboards/<id>/mystic-dashboard` for a dashboard.

##### Version 3.1.0
- [IMP] Every dashboard is shown on the grid. Until its layout is edited, a
  dashboard shows its widgets as they flowed before, so one defined by a
  module reflects the module's changes at once; editing starts from that
  arrangement.
- [IMP] The layout editor's panel now edits, duplicates and removes widgets,
  so widgets are managed in one place. *Edit Layout* is on the dashboard
  list too.
- [REM] The dashboard form's widget list and *Add …* buttons; the form keeps
  the dashboard's name, access and default period.
- [ADD] Dashboard managers can arrange a system dashboard's widgets, on
  screen and for print, though not change which widgets it has.
- [FIX] Copying a dashboard copies its layouts too.
- [ADD] A card view of the dashboards, next to the list. A card shows the
  dashboard's picture, set on its form, or an outline of its layout, and
  opens the dashboard or its layout editor.
- [ADD] On a chart widget's form, *Label By* next to the dimension and *Name
  By* next to the series choose the field of the related record shown on
  the axis and in the legend.
- [ADD] An icon for the app in the apps menu.
- [ADD] An empty dashboard says what to do next — add a widget, or drag one
  from the panel — and opens its layout editor from there.
- [FIX] Copying a dashboard whose widget was deleted no longer fails.
- [REM] The hidden widget library (*My Widgets*, *Add Existing Widget*):
  widgets belong to one dashboard and are duplicated from its layout editor.
- [FIX] The preview on a widget's form applies the widget's domain and
  period, as the dashboard does, and can be drawn for any dashboard period
  chosen above it.

##### Version 3.0.0
- [ADD] Layout editor. *Edit* on a dashboard, or *Edit Layout* on its form,
  places widgets on a grid instead of letting them flow: drag widgets from
  the panel onto the grid, move and resize them; a widget dropped onto
  another pushes it down. The panel also tidies the grid, clears it, adds all
  waiting widgets at once, adds new widgets, and removes a widget placed
  nowhere.
- [ADD] Print layout: a separate arrangement for paper, on a sheet of the
  chosen size and orientation with page ends marked. A widget can start on a
  new page or be kept whole.
- [IMP] *Print Dashboard* downloads a PDF rendered on the server for the
  period on screen, charts included. Chrome or Chromium must be installed on
  the server.
- [ADD] *Print Preview* opens the page the PDF is printed from.
- [IMP] Printed tables use smaller type, shrunk further when too wide, and
  wrap numbers instead of cutting them short.
- [IMP] The dashboard form's widget list shows which layouts place each
  widget.
- [REM] The dashboard's *Printing* orientation setting; the print layout's
  paper settings replace it.
- [FIX] Turning a table widget into a chart on its form no longer crashes the
  preview.
- [FIX] Dashboard managers can edit every dashboard's layout.
- [IMP] Only those who may edit a dashboard can change its widgets and
  layout; a widget on no dashboard, only its creator or a manager.
- [FIX] A printed dashboard no longer shows a widget still loading.


#### Addon `mystic_reports_dataviz`

##### Version 1.6.0
- [ADD] *Group Sets*: named lists of records or selection values, in order,
  defined once and shared by widgets.
- [ADD] *Groups Shown* on a pivot row dimension, on the pivot column and on
  a chart's axis and series, for Many2one and Selection fields: *Listed and found* always shows the groups of
  a group set, zeros included; *Listed only* shows nothing else, so totals and
  shares count only them; *Listed, rest as Others* folds every other value,
  unset ones included, into one *Others* group, which opens its records when
  clicked and can be given its own label. Listed groups come first, in the
  set's order.
- [ADD] *Blank When Zero* on a pivot measure: print nothing instead of 0.
  Totals keep their numbers.

##### Version 1.5.2
- [IMP] Pivot shares (*% of Column*, *% of Row*, *% of Total*) read as whole
  percents, with one decimal kept under 5%.
- [ADD] A chart's series can be a date grouped by day, week, month, quarter
  or year. *View dataset* and *Add to Mystic dashboard* carry the interval.
- [ADD] *Decimals* on a pivot measure and on a chart's values: 0 to 3 digits
  after the point, printed for every value. Left empty, whole numbers print
  as such and anything else with two digits.
- [ADD] *Group the rest as Others* beside a chart's *Top N*: the categories
  left out become one last category, records with the field unset among
  them. Clicking *Others* opens those records.

##### Version 1.5.0
- [ADD] A widget's whole dataset can be opened in the view closest to the
  widget — graph, pivot or list — laid out as the widget is.

##### Version 1.4.1
- [ADD] A chart's categories, and its series, can be labelled by a field of
  the related record — a country's code rather than its name, say — chosen
  next to the axis and series fields, as pivot columns already could.
- [ADD] *Top N* on charts keeps only the N categories with the highest
  values, highest first; time axes are left whole.
- [FIX] A table's *Rows* set to 0 shows every row, as its help always said;
  the setting is shown for tables only.
- [IMP] Drilling down from a chart or a pivot cell opens the records in the
  model's own window when it has one — its views, its filters — and
  otherwise with every view the model has, not only the list.

##### Version 1.4.0
- [IMP] Tables on a dashboard's print page are printed exactly as the page
  shows them on screen.
- [FIX] Switching a widget between chart and table, or a table between
  simple and pivot, no longer wipes the settings of the mode switched away
  from; switching back finds them as they were.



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

