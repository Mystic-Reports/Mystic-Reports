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
- [ADD] A dashboard can be printed to PDF from its *Print* menu. The document
  carries the dashboard's name, its period and when it was generated, numbers
  its pages, and lays the widgets out as the print layout places them — a long
  table running onto the next page keeps its header.
- [ADD] Each widget states whether it can be printed. Tables and text can;
  charts cannot yet, so they are left out of print layouts and shown greyed in
  the layout palette instead of failing quietly on paper.
- [ADD] The print layout can now be arranged like the screen one. In layout
  mode, *Screen* and *Print* switch between the two; the print canvas marks
  where each page ends, outlines any widget that crosses a break, and lets the
  paper size and orientation be chosen, saying how many rows fit a page.
- [IMP] *Print Dashboard* now produces the PDF on the server instead of opening
  the browser's print dialog, and the period you are looking at goes with it.
- [FIX] A widget that cannot be printed is skipped when the PDF is built, so a
  print layout arranged before it lost its printed form no longer leaves a
  title with nothing under it.
- [IMP] Arranging a print layout now happens on a sheet: the canvas takes the
  proportions of the paper it will be printed on, so a widget's share of the
  page on screen is the share it gets on paper.
- [FIX] A wide table no longer runs off the edge of the printed page — it fits
  the width it was given, in smaller type when it has many columns — and a
  widget with nothing to show for the period says so instead of printing an
  empty title.
- [FIX] Figures in a printed table no longer run into each other when the table
  has many columns.
- [IMP] A printed pivot table now gives its name columns more of the width than
  its figure columns, instead of splitting the page evenly: long names stay
  readable rather than wrapping to pieces beside half-empty number columns.
- [FIX] A printed table had lost its styling altogether: figures printed
  left-aligned, wide tables ran their columns past the page edge and the header
  row had no shading.
- [ADD] A text widget now prints its text instead of an empty box with the
  widget's name above it, and a page break widget breaks the printed page.
- [IMP] A printed pivot keeps the group each set of columns belongs to, spanned
  above them, instead of a page of identical measure names.
- [IMP] The printed page now follows the print layout: widgets placed side by
  side print side by side, each keeps the column it was placed in, blank rows
  left between them print as blank paper, and the box a widget was given is the
  least room it takes. A widget left alone on a line starts at the margin
  instead of floating in from the left.
- [ADD] Each widget on a print layout carries two page rules, as buttons in its
  top-left corner: *start this widget on a new page*, and *keep it whole*
  instead of letting it run onto the next page. Widgets otherwise flow and fill
  each page: how tall a table prints depends on its rows and on how far its
  labels wrap, which the grid cannot know, so where a page ends is yours to
  say. The page marks on the canvas are a guide to roughly where that falls.
- [IMP] A table with more columns than its place on the page can hold is now
  printed in smaller type, down to a floor, rather than moved or widened: where
  a widget sits on paper is the layout's business. Small print on a printed
  table means the widget wants more width in the print layout.
