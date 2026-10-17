- [ADD] Charts and pivot tables grouped by date show the dates without
  records too, as zero: every day, week or month of the period up to today,
  even when no record falls in it, and, grouped by another date than the one
  the period filters (a flight's day when the period filters its time), up to
  the dates found outside it. A bar chart shows them for a date series too
  when its bars are side by side; a pivot table, for a date in its columns or
  as its only row dimension; a pie chart does not. A range of more than 1,000
  days, weeks or months shows only the dates found. *Show Empty Dates* turns
  this off for a widget.
- [FIX] Drilling down on a date of a chart or a pivot table opens the records
  of that date instead of all those of the period.
