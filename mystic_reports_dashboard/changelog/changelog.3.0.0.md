- [ADD] A dashboard can be laid out on a grid instead of having its widgets
  flow one after another. *Do Layout* opens layout mode: drag widgets from the
  *Not placed* panel onto the grid, move them by dragging and resize them by
  the bottom-right corner. A widget dropped onto another pushes it down, the
  pencil on a widget opens its settings, *Tidy Up* closes the gaps, and
  *Remove Layout* returns to the flowing arrangement.
- [ADD] A dashboard can have a separate print layout, edited in layout mode
  under *Print*. It starts from the screen arrangement and is arranged on a
  sheet of the chosen paper size and orientation, with page ends marked. Each
  widget can be told to start on a new page or to stay whole across a page
  break.
- [IMP] *Print Dashboard* now downloads a PDF rendered on the server for the
  period being viewed. It follows the print layout when there is one, and
  charts are printed along with everything else. Chrome or Chromium must be
  installed on the server.
- [ADD] *Print Preview* opens the page the PDF is printed from, on a sheet of
  its paper with page ends marked.
- [IMP] Printed tables use a smaller type, reduced further for a table too
  wide for its widget, and numbers are wrapped instead of cut short.
- [IMP] The widget list on the dashboard form shows which layouts each widget
  is placed in, and marks the widgets placed in none.
