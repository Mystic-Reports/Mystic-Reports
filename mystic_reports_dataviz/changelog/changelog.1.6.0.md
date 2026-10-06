- [ADD] *Group Sets*: named lists of records or selection values, in order,
  defined once and shared by widgets.
- [ADD] *Groups Shown* on a pivot row dimension over a Many2one or Selection
  field: the table shows the groups of a group set. *Listed and found* always
  shows the listed groups, zeros included, and whatever else the data has;
  *Listed only* shows the listed groups and nothing else, so totals and
  shares count only them; *Listed, rest as Others* folds every unlisted
  value, records with the field unset included, into one last *Others* row,
  which opens those records when clicked. Listed groups come first, in their
  listed order; the rest follow as the data orders them. The pivot column
  has the same *Groups Shown* and its own list of groups, so a column can be
  kept, dropped or folded into *Others* alike. The *Others* group can be
  given its own label.
- [ADD] *Blank When Zero* on a pivot measure: print nothing instead of 0,
  so a listed group the data has nothing for stays visibly empty. Totals
  keep their numbers.
