- [ADD] A table or text widget on a layout can grow with its content: its
  box then takes the height its rows need, at least the height set in the
  editor, and moves the widgets below it down. On paper, a growing table runs
  onto the next page with its header repeated, or moves to the next page
  whole when it is kept whole, and a widget it pushes down starts the next
  page instead of being cut by a page end.
- [ADD] Filters, under Configuration: a named domain of a model, defined once.
  On its Filter tab a widget takes any filters of its model; it shows the
  records matching its own domain and all of them, and follows every change
  to them. A filter in use cannot be deleted.
- [ADD] *Convert to Filter*, under a widget's domain: the domain moves into a
  new filter, which the widget then names, so other widgets can name it too;
  the widget shows the same records as before.
- [ADD] A filter shows how many widgets and dashboards use it, in the list and
  as buttons on its form opening them.
