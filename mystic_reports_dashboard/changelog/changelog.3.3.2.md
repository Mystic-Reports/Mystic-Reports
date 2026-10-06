- [IMP] Shares on charts — the axis, labels and tooltips of a 100% stacked
  bar chart, and the slice labels of a pie — read as whole percents. Under 5%
  one decimal is kept, so a small share stays readable (0.3%, 4.2%) while the
  rest read as 12% or 54%.
- [ADD] *Last 7 Days* and *Last 14 Days* in the dashboard period picker, the
  widget preview and a dashboard's default period: the rolling days up to and
  including today. Until now only a widget's own period could use 14 days.
- [ADD] A widget overriding the dashboard period can still follow it: with
  *Mystic Period* it shows a period relative to the one the viewer picked,
  such as the week ending with it, the previous period or the same period a
  year earlier. Periods are managed under *Mystic Dashboards → Configuration →
  Periods* by managers.
- [ADD] *Predefined Period* in the dashboard period picker: once a manager
  has defined periods anchored on today (*Up to today*), a viewer picks one
  from its own list, and the dashboard, its print and its drilldowns show
  it. A dashboard can open on one by default.
- [IMP] The widget form opens with the widget's name as its title.
- [ADD] *Time Granularity* beside a chart's series field when it is a date,
  as the axis already had.
- [ADD] *Decimals* beside a pivot measure and a chart's measure, to print
  values with 0 to 3 digits after the point.
- [IMP] A pie labels as many slices as fit around it, largest first, so
  labels never overlap: a small widget names the few biggest slices and a
  wide one names most of them. The rest keep their name in the tooltip and
  the legend.
