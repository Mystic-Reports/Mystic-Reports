- [FIX] Table values are no longer cut short: a number is shown in full, and a
  table whose columns no longer fit its widget scrolls sideways instead of
  squeezing them. Printing still fits the whole table onto the page.
- [IMP] Turned column headers now pack their columns as tightly as the values
  allow, so a table with many columns fits on screen more often.
- [FIX] A turned column header that does not fit on one line now wraps onto a
  second instead of being cut short, and the *Total* column header is turned
  along with the others.
