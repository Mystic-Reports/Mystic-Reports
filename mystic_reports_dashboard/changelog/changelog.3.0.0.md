- [ADD] A dashboard can be laid out on a grid instead of having its widgets
  flow one after another. *Edit* on the dashboard, or *Edit Layout* on its
  form, opens the layout editor: drag widgets from the *Widgets* panel onto
  the grid, move them by dragging and resize them by the bottom-right corner.
  A widget dropped onto another pushes it down and the pencil on a widget
  opens its settings. The *Manage* panel tidies the grid up, clears it, adds
  every waiting widget at once, and adds new widgets to the dashboard; *Save*
  at the foot of the panel closes the editor. A waiting widget shows which
  other layout places it, and one placed nowhere can be removed from the
  dashboard there.
- [ADD] A dashboard can have a separate print layout, chosen under *Layouts*
  in the editor. It starts from the screen arrangement and is arranged on a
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
- [FIX] Turning a table widget into a chart on its form no longer crashes the
  preview, which also works for a form opened on a table rather than a chart.
- [FIX] Dashboard managers can edit the layout of every dashboard, as they
  can edit everything else about it.
- [IMP] A dashboard's widgets and layout are changed only by those who may
  edit the dashboard; a widget on no dashboard only by whoever created it, or
  a manager.
- [FIX] A printed dashboard no longer shows a widget still loading: the
  page waits for every widget to be drawn before it is printed.
