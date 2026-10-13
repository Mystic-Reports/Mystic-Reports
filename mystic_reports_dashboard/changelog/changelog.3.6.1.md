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
