- [ADD] A dashboard can now be laid out on a grid instead of having its widgets
  flow one after another. Press *Do Layout* to switch to layout mode: widgets
  not yet on the grid wait in the *Not placed* panel, and dragging one onto the
  grid places it where it is dropped. Placed widgets are moved by dragging and
  resized by their bottom-right corner; dropping one on top of another pushes
  that one down. A widget stays exactly where it is put, gaps included, and
  *Tidy Up* pulls everything back to the top. *Remove Layout* goes back to the
  flowing arrangement.
- [IMP] The widget list on a dashboard shows which layouts each widget appears
  in, and marks the ones that appear in none.
- [IMP] A widget placed on a grid now stays inside its frame: a long table
  scrolls within it instead of running over the widgets below. Charts and
  tables also keep a minimum size of four cells by four, so a stray resize
  cannot shrink one to a sliver.
- [FIX] A multi-source widget on a grid no longer spills past its frame: like
  the other widgets, it now fits the cell it was given.
- [FIX] On a dashboard laid out on a grid, the mouse wheel now scrolls the
  dashboard even when the pointer is over a widget, so the widgets at the
  bottom can always be reached. A widget with more content than its cell shows
  still scrolls on its own once the dashboard has reached the end, by its
  scrollbar, or in fullscreen.
- [FIX] Printing a dashboard laid out on a grid no longer cuts its widgets: on
  paper each row takes the height its content needs, a long table runs onto the
  next page with its header repeated, and charts are redrawn for the page
  instead of being stretched to fit it.
- [ADD] A dashboard can carry a separate print layout, which starts from the
  screen arrangement and keeps its own paper size and orientation. Printing
  follows it when it exists.
