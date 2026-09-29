- [IMP] Fullscreen now hides the Odoo menu bar and breadcrumb, so the whole
  screen belongs to the dashboard. Its own header keeps the title, the period,
  auto-refresh, print and the button to leave fullscreen.
- [ADD] A dashboard can now set the page orientation used when printing:
  *Automatic* (as before: the page turns only for a wide table), *Portrait* or
  *Landscape*. Set it under *Configuration → Printing* on the dashboard.
- [ADD] Bar charts can print each bar's value inside it — switch on *Value
  Labels* under the chart's *Display Options*. On a 100% stacked chart the
  label is the share. A bar too small to hold its label is left blank rather
  than having the text spill over its neighbours.
