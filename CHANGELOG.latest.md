# Changelog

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


