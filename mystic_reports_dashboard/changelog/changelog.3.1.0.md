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
- [IMP] Dashboards have readable addresses: `/odoo/mystic-dashboards` for
  the list, `/odoo/mystic-dashboards/<id>/mystic-dashboard` for a dashboard.
- [IMP] *Print Dashboard* stays available while the print layout is edited,
  so the arrangement can be checked on paper without leaving the editor.
- [ADD] *View dataset* on a widget opens every record it is drawn from, for
  the period on screen, in the view closest to the widget: a chart as a
  graph grouped as the chart is, a pivot table as a pivot with its rows,
  column and measures, a table as a list.
