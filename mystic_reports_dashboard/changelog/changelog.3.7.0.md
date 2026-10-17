- [ADD] Placeholders in text widgets and in the titles and notes of widgets,
  filled with the period shown: `{period}` (one date for a single day, the
  first and the last day for longer, date-times for a range of moments),
  `{period_label}` (the period's name, such as *Yesterday*), `{start_date}`,
  `{end_date}`, `{start_datetime}`, `{end_datetime}`, `{date_today}` and
  `{datetime_now}` (when the data was read, on a PDF when it was printed). A
  widget's title and note name the period of its own figures, which may differ
  from the dashboard's. Dates are written as the user's language writes them,
  in their timezone.
- [ADD] A widget can have a title, shown above it instead of its name and in
  the form's preview; the name stays what the widget is listed by.
- [FIX] A table whose name or title holds `/`, `\`, `?`, `*`, `[`, `]` or `:`
  exports to Excel instead of failing.
- [ADD] Multi-source widgets show the dates without records too, as zero:
  every interval of the dashboard period up to today, even when no record
  falls in it, or, without a period, those
  between the first and the last date found. The forms of widgets grouped by
  date have a *Show Empty Dates* setting to turn this off.
