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
- [ADD] A dashboard can carry a separate print layout, which starts from the
  screen arrangement and keeps its own paper size and orientation.
- [ADD] The print layout can be arranged like the screen one. In layout mode,
  *Screen* and *Print* switch between the two; the print canvas marks where
  each page ends, outlines any widget that crosses a break, and lets the paper
  size and orientation be chosen, saying how many rows fit a page.
- [IMP] Arranging a print layout happens on a sheet: the canvas takes the
  proportions of the paper it will be printed on, so a widget's share of the
  page on screen is the share it gets on paper.
- [ADD] *Print Dashboard* produces a PDF on the server, and the period you are
  looking at goes with it. The document is the dashboard itself, drawn by a
  browser from a page that carries nothing else: every widget prints — charts
  included — at the size and in the place the print layout gives it, and a row
  of the layout is a fixed 13mm of paper, so the pages the canvas marks are the
  pages that come out.
- [ADD] Each widget on a print layout carries two page rules, as buttons in its
  top-left corner: *start this widget on a new page*, and *keep it whole*
  rather than letting a page break fall inside it.
- [ADD] *Print Preview* opens the page a dashboard is printed from, on a sheet
  of its own paper: the margins, the width and the line where each page ends
  are the ones the document will have.
- [IMP] A printed table is set for paper rather than for a screen: smaller type
  to begin with, and smaller still — measured, not guessed — until its columns
  fit the width the layout gives it. A figure is never shortened to "1...", and
  columns no longer claim a screen's worth of width before anything is drawn in
  them, which is what used to push a wide table off the page.
- [IMP] The sheet in the print layout editor now shows paper: it is the page at
  its own size, with its margins, and the widgets on it are drawn as they will
  be printed — same type size, same columns, same cut where a box ends. A
  layout can be arranged by what is on the screen rather than by guesswork.
