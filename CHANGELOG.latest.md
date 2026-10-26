# Changelog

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


