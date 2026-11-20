# Changelog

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


