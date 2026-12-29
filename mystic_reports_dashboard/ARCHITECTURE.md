# Mystic Reports Dashboard: architecture

Dashboards of widgets over any model's records: charts, big numbers, simple
and pivot tables, charts of several sources, text and page breaks. Widgets sit on a
grid, which the user arranges; a dashboard prints to PDF; a graph or pivot
view's state becomes a widget through *Add to dashboard*.

This document explains how the parts fit together, and why where that is not
plain from the code. For what a kind of widget from another addon may rely on,
see `example_mystic_dashboard_widget/README.md`; for the repository's
conventions and commands, the repository's `AGENTS.md`.

## Map

| Where | What |
|---|---|
| `models/` | dashboards, items, layouts, the widget kinds, palettes, shared filters, group sets, tags |
| `tools/` | the data widget's helpers that need no widget: its settings (`settings.py`), listed groups, empty dates, aggregates, distinct counts, drill-down values |
| `controllers/` | the print page and its PDF; a table's Excel export |
| `static/src/dashboard/` | the dashboard page, its editor, the widget frame, the registry of kinds, the form's preview, the hooks |
| `static/src/components/` | the simple and pivot tables, the dashboard picker, the full-screen button |
| `static/src/composables/` | `useDrilldown` |
| `static/src/utils/` | chart drawing helpers, the pivot's colour scale, number formatting |
| `static/src/widgets/` | field widgets of the forms: a colour, the dashboard's sketch and image, a selection field's values |
| `static/src/design_system/` | shared SCSS: variables, tables, components, dark theme |
| `static/src/print/` | the print page, mounted without the web client |
| `static/src/add_to_dashboard/` | the graph and pivot views' *Add to dashboard* |
| `tests/`, `static/tests/` | Python tests; hoot specs and tours |

## Dashboard, item, widget

A dashboard never references widget models. `mystic.dashboard.item` sits
between them: `dashboard_id`, and a polymorphic `item_model` / `item_id` over
the widget models (`mystic.dashboard.widget`, `mystic.dashboard.multi.widget`,
`mystic.dashboard.static.widget`; another addon adds its own with
`selection_add` on `item_model`). This is what lets a kind of widget come
from another addon without the dashboard knowing it.

- Widgets have no `dashboard_id`. A widget's `create()` makes its item from
  `default_dashboard_id` in the context.
- Deleting an item deletes its widget unless another item holds it: a widget
  lives on its dashboards, not in a library. Deleting a widget deletes the
  items holding it, on every dashboard.
- Widgets and items cannot be archived. A widget kept but not shown is one off
  the layout, waiting in the editor's panel. Dashboards themselves can be
  archived.

## Kinds of widget

Every widget model inherits `mystic.dashboard.widget.mixin`. Its class
attributes declare how the dashboard treats it: `_dashboard_kind` (one kind
per model: `data`, `multi`, `static`), `_dashboard_has_data` (false for a
kind that comes with its content, as the static one), `_dashboard_view_fields`
(sent with the widget for its box), `_dashboard_text_fields` (text that may
hold placeholders) and `_dashboard_item_size`.

What the dashboard view asks of a widget are public methods of the mixin,
called on the widget's own model:

- `dashboard_data(period)`: its data, from `get_widget_data()`, which each
  kind implements and marks `@api.private`: called from outside, it would
  answer without the checks below;
- `dashboard_preview(config, period)`: the data of an unsaved widget, for the
  form's preview;
- `dashboard_drilldown(target, period)`: the action opening the records
  behind what was clicked, from the kind's `_dashboard_drilldown_action`.

The data widget also has `dashboard_dataset(period)`. The dashboard answers
the same way: `get_view_data(layout_kind)` and `get_placeholders(period)` on
`mystic.dashboard`. The only controllers are the print page with its PDF, and
the Excel export, which is sent the table the browser already holds.

`@widget_query(on_error=...)` makes a method one of these: it adds the
`period` keyword, puts that period in the context, marks the method
`api.readonly`, and answers `{"error": ...}` instead of raising, which the
view shows in the widget's place. A `UserError` (a refusal included) is
answered as its message; anything else as `on_error` alone, its cause logged,
since its text may quote the database. Hence:

- a widget that cannot be drawn as it is raises a `UserError` saying why;
  nothing returns an error of its own;
- a `widget_query` method writes nothing: an error answered is a transaction
  committed;
- a method handing out an action checks read access on the records' model
  itself. `tools/drilldown.py`'s `drilldown_action`, which builds every
  drill-down and dataset action, does.

In the browser, the registry `mystic_dashboard_widget_kinds`
(`static/src/dashboard/widget_kinds.js`) mirrors the kinds, keyed by the
`_kind` the server sends with each widget. The widget also comes with its
`_model`, which its data and drill-downs are asked of. A kind with data
gives a `view` (a component drawing from `widget`, `data` and
`widgetContext`) and optionally its own `buttons`; a kind without data gives
a `component` that draws its whole cell. The dashboard registers its own
kinds in `builtin_widget_kinds.js`, as another addon would. The registry's
other members, and a complete kind from another addon in about a hundred
lines, are in the example addon.

## The data widget

`mystic.dashboard.widget` is a chart (bar, line, pie), a big number, a simple
table or a pivot table of one model's records: `widget_type`, and for a table
`table_mode`. Switching the type or the mode keeps the rest of the
configuration: the form hides it, the checks look at the active type only,
and a switch is often made to compare and then undone.

### One model, a file per type

The model's file (`mystic_dashboard_widget.py`) holds what every type shares
and names no type. Each type's code extends the same model in a file of its
own: `_chart`, `_number`, `_table` (what both tables share), `_table_simple`,
`_table_pivot`, and `_slots` (what the chart and the pivot share of their
groupings). A type's file holds its fields, onchanges, checks, figures, the
values it takes from a view, its drill-down and its dataset view.

- What the dashboard asks is answered per type by overriding:
  `get_widget_data`, `_dataset_view`, `_dashboard_drilldown_action`, the
  sketch and the sizes. Each override answers for its own type
  and leaves any other to `super()`; the model's file holds the root of each
  chain, which raises `NotImplementedError` where there is no default. A type
  from another addon would plug in the same way.
- A table's override checks both fields through `_table_is(mode)`: a chart
  keeps the mode it had as a table, or the default one, so the mode alone does
  not say.
- A method of one type carries its prefix (`_chart_`, `_number_`, `_table_` for both
  tables, `_table_simple_`, `_table_pivot_`); shared ones and the overridden
  ones carry none. Odoo's own prefixes (`_compute_`, `_onchange_`, `_check_`)
  come first.
- Each type's onchange on `model_id` resets its own fields, whichever type is
  active. A field it groups by or aggregates is checked
  (`_validate_groupable`, `_validate_aggregatable`) whichever type is active
  too, so a write from outside the form cannot leave one behind.

### Settings: configuration as superuser, data as the user

A widget's configuration references `ir.model.fields` records and is read
with `sudo()`; its data is read as the viewing user, so record rules apply to
what a chart counts. Between the two stand the settings (`tools/settings.py`):
the widget builds them from its fields (`_chart_settings`,
`_table_simple_settings`, `_table_pivot_settings`; a big number needs no more
than its `_number_measure`), and the code computing the
figures reads the configuration through them alone. Settings hold names,
numbers and flags, never a record, and are never changed once built, so the
same settings serve the figures and the drill-downs.

### Slots and groups

A slot is one grouping: a chart's axis and series, a pivot's row dimensions
and column. A slot over a many2one or selection field has a groups policy:
the groups as found, a listed set shown in its order (empty groups included),
the listed set only, or the listed set with the rest folded into *Others*.
The listed sets are group sets (`dataviz.group.set`): named, shared lists, the
vocabulary of an instance defined once. The model keeps its `dataviz.` name:
renaming a model is a data migration of its own.

- *Others* is read with a `read_group` of its own over the records the listed
  groups leave out: summing the shown groups would be wrong for an average, a
  minimum or a maximum (`tools/aggregates.py` carries such values while
  cells, subtotals and folded groups are added up).
- A pivot's distinct count (how many records a many2one refers to) is no
  sum of anything: a record referred to from two rows counts once in their
  total. `tools/distinct_counts.py` reads every level the table shows in one
  query of grouping sets, folded groups and Others grouped in SQL as
  `Slot.fold` keys them; each figure carries the group it covers
  (`Distinct`), and two added cover their smallest common group, whose count
  it reads.
- A pivot measure may compare with another period: the one just before the
  period shown (whole months before whole months, else as long), or a Mystic
  period counted from it. That period's records are read by the same queries
  (`_table_pivot_read`), and its rows and columns join the table's. A difference or a change carries both figures
  until it is settled (`Change`), so a total compares the two totals. A table
  comparing periods cannot group by the date the periods are on: their days
  would not line up.
- A pivot's measures may be drawn in rows rather than in columns
  (`measures_in`). The server sends the same figures in the same order either
  way; `components/tables/pivot_layout.js` lays them out, for the table and
  its Excel export alike. A pivot without row dimensions is one row of every
  record, always drawn with its measures in rows.
- A date slot can show the intervals no record falls in
  (`tools/date_groups.py`), up to a cap that keeps a mistyped date from
  producing an endless axis.

### A big number

One figure, read as a pivot measure reads a cell, without groups.

- Compared with another period, it is compared up to the same point while the
  period shown is running (`same_point_bounds`), where a pivot measure takes
  the whole of the other period. Its drill-down opens the period it was
  compared with, cut the same.
- A change printed as zero (0.001 with two decimals) is drawn as no change.
- An average, an extreme or a share of no records is no figure (`null`), not
  0; nor is a change from 0 a percentage.
- In a box one row of cells high the title and the figure share a line, and
  tooltips hold what has no room. The box's own height decides (a container
  query in `number_widget.scss`), not the cells it takes: a phone, paper and
  full screen draw the same placement at other heights.
- The server alone judges the figure: `_number_status` answers `good`,
  `warning`, `critical` or nothing, and `_number_trend` whether it went the
  better way. The browser draws them and knows no rule, so another way to
  judge a figure is one more value of `number_highlight`, its fields, and its
  answer in `_number_status`.

### Drill-down and dataset

The data carry each group's value as `drill_value` gives it (a date's group as
its interval, a record as `[id, name]`, Others and folded groups as markers);
`group_domain` reads it back into a domain. A click sends those values back;
the type's `_dashboard_drilldown_action` turns them into a domain, and
`_records_action` opens the records under the widget's own domain
(`_build_domain()`: its domain, its filters, its period), as the dataset
button does with the view the type chooses (`_dataset_view`). A pivot's
compared figure opens the records of the period it is read from, given as
`period_domain`. A simple table has nothing to open.

### From a view

*Add to dashboard*, in a graph or pivot view's cog menu, sends the view's
state as the context keys a favorite holds; `create_from_view` makes a chart or
a pivot table of it, and opens its form so the domain can be adjusted. The
client refuses beforehand the states the server would refuse.

### Other kinds

- `mystic.dashboard.multi.widget`: one chart of several sources, each its own
  model, measure and chart type, lined up by period. A source names its value
  axis by a side and a label, and the sources naming the same one share its
  scale: the data list the axes (`axes`), and each dataset names its own
  (`yAxisID`).
- `mystic.dashboard.static.widget`: a text or a page break, by its type; it
  comes with its content and has no data to read.

## Periods, filters, placeholders

From `mystic_reports_utils`: `mystic.domain.builder.mixin` makes one domain
(`_build_domain()`) of a widget's own domain, the shared `mystic.filter`s it
names, and the period on its date field; `mystic.period.mixin` is a record's
own period and the period arithmetic.

`mystic.dashboard.period.mixin` adds "the dashboard's period, unless the
widget overrides it". The dashboard's period travels in the context
(`dashboard_*` keys), written by `_dashboard_period_context()` and read by
`_dashboard_period_config()` only. Every method the view calls takes it as one
`period` dict.

A widget's title and note may hold placeholders, filled with the period they
are shown for (`_dashboard_text_fields`, `get_placeholders`). Shared filters
keep a history of their changes (`mystic.filter.history`). Filters, periods and
group sets are tagged through `generic_tag` (`generic.tag.mixin`); each has its
own tags.

## Layouts

Position is not on the item. `mystic.dashboard.layout`, one per dashboard and
kind (`screen` or `print`), has `mystic.dashboard.layout.placement` rows
(`x`, `y`, `w`, `h` on a 12-column grid). A dashboard without a stored layout
shows one computed on every load from its items' sequence and size
(`_flow_layout_data()`, `_flow_placements()`); nothing is written until
someone edits (`ensure_layout()`), so dashboards defined as module data
follow module updates, and reading never writes.

A dashboard opens on its layout of the lowest `sequence`, the screen one when
they tie (`_opening_layout()`), and its card draws that one. The choice is
written on the layouts (`set_opening_layout()`), so it is an arrangement: on a
system dashboard an administrator makes it.

## Print

`/mystic_dashboard/print/<id>` is a page of its own (asset bundle
`mystic_reports_dashboard.print_assets`, no web client) that mounts the same
dashboard components, every widget's data embedded (`_print_snapshot()`).
The PDF is that page rendered by `mystic.chrome.headless`, which waits for the
page's own ready signal. Chrome's settings are in the server configuration;
`mystic_chrome_headless/README.md` explains them, including why `base_url`
matters behind a proxy or with several databases.

`_render_print_pdf(period)` makes the PDF on the server, as the current user,
whose session Chrome is lent. A print naming no period (a saved link, or a
scheduled send with no viewer to choose one) shows the period the dashboard
opens with, `_default_period_params()`.

## Access

Three groups: viewer, manager, administrator. A dashboard is private, shared
with named users and groups, or public to every viewer (record rules), and
names its editors.

- `can_edit` (content) and `can_edit_layout` (arrangement) are the two
  questions everything asks; `_check_editable()` enforces them. An editor is
  an administrator, or a manager who owns the dashboard or is named its
  editor: a viewer named an editor still only looks.
- `system` records (dashboards and widgets shipped as module data) are locked
  for everyone but the superuser, and only the superuser may set the flag
  (`check_system_flag`). A system dashboard's content comes from code; an
  administrator may still arrange its layout.
- Whether the user may change a widget comes with it, as its `can_edit`.

## The client

OWL components keep fetching apart from drawing.

- `WidgetContent` is a widget drawing itself wherever it is shown: it reads
  the data through `useWidgetData`, shows `DataStateWrapper` (loading,
  error) and then the kind's view. Data of no records are the view's to draw,
  as fits the kind.
- `DashboardWidget` puts that content in `DashboardWidgetFrame` (title, note,
  buttons). The form's preview draws the same content from the form's values.
- A kind's view (`ChartWidget`, `TableWidget`, ...) only draws from its props.
- `useWidgetData()` and `useDrilldown()` take no arguments: they read the
  `widget` and `widgetContext` props of the component using them.
  `useWidgetData` is the one hook for the dashboard, the print page (whose
  widgets come with their snapshot's data, as `_data`) and the preview. When
  a widget's `write_date` changes, it drops the data on screen before drawing
  it again, since they may not fit the widget's new view.

Whatever shows widgets (the dashboard page, the print page, the preview) gives
each one a reactive widget context, its `widgetContext` prop
(`widget_context.js` documents `WidgetContext`, built by
`makeWidgetContext`): the period as the server takes it, a refresh key, the
placeholders' text, optionally `loadStarted`/`loadEnded`, and what may be done
with a widget (`edit`, `copy`). A widget asks nothing else of where it is
drawn. It is not Odoo's context and is never sent as one: only its period
goes to the server, as the `period` argument (`requestPeriod`). The frame's
edit button needs both the widget's `can_edit` and the context's `edit`.

Loader keys (`<kind>_<id>`), print snapshots and placeholders go by kind.
`fit_layout.js` is pure geometry, tested by hoot; it stays free of DOM and
services.

## Styles

The design system's SCSS is first in `web.assets_backend`, so the files after
it use its variables and override its rules. Odoo compiles a bundle's SCSS as
one file, with no `@use`: its variables reach every file compiled after it,
other addons' too, and a name Bootstrap also uses changes Bootstrap's value
(`_variables.scss` lists them). Odoo compiles Bootstrap without its `bs-`
prefix: its custom properties are `--table-bg`, `--border-color`, never
`--bs-*`. Colours go through `--mystic-*` custom properties, which
`theme.dark.scss` (in `web.assets_web_dark`) sets for the dark theme. The
print bundle includes the backend bundle.
