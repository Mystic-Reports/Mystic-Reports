- [ADD] Layout editor. *Edit* on a dashboard, or *Edit Layout* on its form,
  places widgets on a grid instead of letting them flow: drag widgets from
  the panel onto the grid, move and resize them; a widget dropped onto
  another pushes it down. The panel also tidies the grid, clears it, adds all
  waiting widgets at once, adds new widgets, and removes a widget placed
  nowhere.
- [ADD] Print layout: a separate arrangement for paper, on a sheet of the
  chosen size and orientation with page ends marked. A widget can start on a
  new page or be kept whole.
- [IMP] *Print Dashboard* downloads a PDF rendered on the server for the
  period on screen, charts included. Chrome or Chromium must be installed on
  the server.
- [ADD] *Print Preview* opens the page the PDF is printed from.
- [IMP] Printed tables use smaller type, shrunk further when too wide, and
  wrap numbers instead of cutting them short.
- [IMP] The dashboard form's widget list shows which layouts place each
  widget.
- [REM] The dashboard's *Printing* orientation setting; the print layout's
  paper settings replace it.
- [FIX] Turning a table widget into a chart on its form no longer crashes the
  preview.
- [FIX] Dashboard managers can edit every dashboard's layout.
- [IMP] Only those who may edit a dashboard can change its widgets and
  layout; a widget on no dashboard, only its creator or a manager.
- [FIX] A printed dashboard no longer shows a widget still loading.
