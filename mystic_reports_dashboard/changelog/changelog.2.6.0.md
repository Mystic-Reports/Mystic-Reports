- [ADD] Pivot measures can now be shown as a percentage: as a share of their
  column, of their row, or of the whole table. Each measure is set separately,
  so a table can mix absolute and percentage columns, and column headers name
  the base a share is taken from. Hovering a percentage shows the value it was
  computed from. Percentages are available for Count and Sum measures.
- [ADD] Table columns can be given a title: pivot measures, pivot row
  dimensions and simple table columns each take an optional header of your own.
  Left empty, the header is built from the field as before.
- [ADD] Table column headers can be turned vertically, so a table with many
  narrow columns fits on screen. Headers spanning several columns stay
  horizontal. Set it per widget under *Column Headers*.
- [ADD] Pivot row labels can be set to wrap (as before), take the full width
  they need, or be cut to one line with the full text in the tooltip. Printing
  always wraps them, so the whole table reaches the page.
- [FIX] The dashboard's *Updated* timestamp is no longer printed.
- [FIX] Long table labels no longer break in the middle of a word; they wrap at
  spaces and only split a word that cannot fit on its own.
- [IMP] Rows, columns and chart series that group records with nothing set are
  now labelled *Not set* instead of being left blank.
- [ADD] Stacked bar charts have a new *100% Stacked* option: every bar fills the
  full height and each block shows that series' share of the category. The
  tooltip shows the value with its share, e.g. `100 500 (57,06%)`.
