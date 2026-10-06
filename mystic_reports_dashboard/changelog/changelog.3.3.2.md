- [IMP] Shares on charts (100% stacked bar axis, labels and tooltips, pie
  slice labels) read as whole percents, with one decimal kept under 5%.
- [ADD] *Last 7 Days* and *Last 14 Days* in the dashboard period picker and
  as a dashboard's default period.
- [ADD] *Mystic Period* as a widget's own period: a period relative to the
  one the viewer picked, such as the week ending with it, the previous period
  or the same period a year earlier. Managed under *Mystic Dashboards →
  Configuration → Periods*.
- [ADD] *Predefined Period* in the dashboard period picker: the periods
  anchored on today (*Up to today*), shown by the dashboard, its print and its
  drilldowns. A dashboard can open on one by default.
- [IMP] The widget form shows the widget's name as its title.
- [ADD] *Time Granularity* beside a chart's series field when it is a date.
- [ADD] *Decimals* on a pivot measure and on a chart's measure, 0 to 3.
- [IMP] A pie labels as many slices as fit around it, largest first, so
  labels never overlap. The rest keep their name in the tooltip and legend.
