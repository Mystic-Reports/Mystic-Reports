- [IMP] Shares on charts — the axis, labels and tooltips of a 100% stacked
  bar chart, and the slice labels of a pie — read as whole percents. Under 5%
  one decimal is kept, so a small share stays readable (0.3%, 4.2%) while the
  rest read as 12% or 54%.
- [ADD] *Last 7 Days* and *Last 14 Days* in the dashboard period picker, the
  widget preview and a dashboard's default period: the rolling days up to and
  including today. Until now only a widget's own period could use 14 days.
- [ADD] A widget overriding the dashboard period can follow it instead:
  *Last Days of Dashboard Period* shows the chosen number of whole days
  ending with the day the dashboard period ends, so a trend widget tracks
  the day a user picks.
