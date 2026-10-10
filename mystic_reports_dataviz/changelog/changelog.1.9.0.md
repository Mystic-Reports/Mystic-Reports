- [ADD] A group set line can hold several selection values, or a record with
  its whole subtree or the subtree alone, shown as one group. The first line
  in the set claims a value; a line left with nothing is not shown.
- [ADD] *% Matching* pivot measure: the share of a cell's records that match
  a condition, such as successful flights out of all flights.
- [ADD] A *Condition* on any pivot measure: only the records it matches are
  aggregated.
- [FIX] Two records sharing a name are two groups, not one.
- [FIX] Subtotals and totals of Average, Minimum and Maximum measures are
  exact; Average measures get totals.
