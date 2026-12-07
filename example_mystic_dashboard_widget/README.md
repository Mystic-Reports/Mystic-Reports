# Example: a Mystic dashboard widget

A counter of a model's records, added to Mystic dashboards from outside the
dashboard addon. It is here to be read and copied, and its tests run with the
repository's: a change of the dashboard that breaks a widget of another addon
breaks them.

## The files

| File | What it shows |
|---|---|
| `models/counter_widget.py` | The widget's model, on `mystic.dashboard.widget.mixin` and the mixins filtering its records; the dashboard item allowed to hold it |
| `views/counter_widget_views.xml` | Its form, opened by the layout editor's *Add counter*: the filters and the preview |
| `security/ir.model.access.csv` | Who reads and who edits it: the dashboard's viewers and managers |
| `static/src/counter_view.js`, `.xml`, `.scss` | The component drawing its data, its entry in the registry of kinds, and the frame restyled for a cell one row high |
| `tests/`, `static/tests/tours/` | The dashboard treating it as one of its own, on the server and in a browser |

## What a kind of widget may rely on

Changed on purpose only, with this addon changed in the same commit.

### On the server

A model inheriting `mystic.dashboard.widget.mixin`, which gives it `name`,
`title`, `note` and `system`, makes its item when it is created from
a dashboard, deletes its items when it is deleted, and guards who edits it.

The model says:

- `_dashboard_kind`: the kind's name, by which the client finds what draws it.
- `get_widget_data()`: its data, a dict the view can draw, for the dashboard
  period the context carries. Marked `@api.private`. A kind that comes with
  its content sets `_dashboard_has_data = False` instead.

It may say:

- `_dashboard_view_fields`: the fields sent with the widget for its box
  (`name`, `title` and `note` by default).
- `_dashboard_text_fields`: the fields whose text may hold placeholders
  (`title` and `note` by default).
- `_dashboard_drilldown_action(target)`: the action opening the records behind
  what was clicked. It checks that the user may read their model.
- `_dashboard_new_widget_action(dashboard)`: the action opening the form of a
  new widget, to change its title or its defaults.
- `_dashboard_min_size()`, `_dashboard_default_width(size)`,
  `_dashboard_default_height(size)`, `_dashboard_item_size`,
  `_dashboard_sketch_kind()`: its room on the grid and its drawing on a
  dashboard's card.
- `_dashboard_placeholder_values(dashboard, now)`: the placeholders' text for
  its title and note, the dashboard period's by default. A kind with a period
  of its own answers `dashboard._placeholder_values(bounds, name, now)`.

A kind counting records of a model the user picks takes them from two more
mixins, as the counter does:

- `mystic.domain.builder.mixin`: `model_id`, `domain`, `filter_ids` and
  `date_field_id`; `_build_domain()` is the domain of the records, in the
  period in force on the date field.
- `mystic.dashboard.period.mixin`: the period in force is the dashboard's,
  unless the widget overrides it (`override_dashboard_period`) with its own.

The dashboard view asks a widget through `dashboard_data(period)`,
`dashboard_drilldown(target, period)` and `dashboard_preview(config, period)`.
A method of its own that the view should ask the same way is decorated with
`@widget_query(on_error=...)`: it takes the period, and answers what goes
wrong as `{"error": message}`: a `UserError` as its message, so a widget
that cannot be drawn as it is raises one saying why; anything else as
`on_error` alone, its cause in the server log. Only for a method that writes
nothing.

The item's `item_model` takes the model through `selection_add`.

### In the browser

An entry in the registry of kinds, `widgetKinds`
(`@mystic_reports_dashboard/dashboard/widget_kinds`), under the model's
`_dashboard_kind`:

- `view`: the component drawing the widget's content. Its props: `widget`
  (the fields above, with `id`, `_kind`, `_model` and `can_edit`, whether the
  user may change it), `data` (what `get_widget_data()` answered) and
  `widgetContext`, what it may know of where it is drawn. The view is drawn
  once the data is in: the reading, the loading and the error are not its
  concern. Data of no records are: nothing draws them for the view, which
  shows what fits its kind (a counter's 0 is a figure; an empty table may
  say it has no rows). A dashboard and a print draw it in the common frame;
  a form's preview draws the form's values as `widget`, with no `id`.
- `add`, optional: the kind's button in the layout editor (`label`, `icon`,
  `sequence`).
- `buttons`, optional: a component of the kind's own buttons in the frame
  (props `widget` and `widgetContext`).
- `untitled`, optional: what a widget with neither a title nor a name is
  called.
- `canFitContent(widget)`, optional: whether its box grows with its content.
- `model` and `preview`, for a kind whose form previews it
  (`<field name="id" widget="widget_preview"/>`): the model the form edits,
  and `status(config)`: "empty", "partial" or "complete", whether the form
  says enough to draw. The server builds an unsaved record from the form's
  values and answers its `get_widget_data()`.

A form laid out as the dashboard's own widget forms is
`<form class="o_mystic_widget_form">`, with the preview field inside a
`.o_form_preview_panel`.

The `widgetContext` (`WidgetContext`,
`@mystic_reports_dashboard/dashboard/widget_context`) is what a view may know
of where it is drawn. It is not Odoo's context, and is never sent as one. It
is passed on, to the hook below; of its members a view reads `period`, the
period it is drawn for as the server takes it (`requestPeriod(widgetContext)`
to send it), null for the widget's own.

`useDrilldown()` (`@mystic_reports_dashboard/composables/use_drilldown`), in
a component given `widget` and `widgetContext`, gives `drilldown(target)`,
which opens what `_dashboard_drilldown_action` answers for the period of its
widget context.

The frame is `.o_dashboard_widget.o_dashboard_<kind>_widget`.
