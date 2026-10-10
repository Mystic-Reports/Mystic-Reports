- [ADD] A group set line can stand for several values, shown as one group
  with their records folded together: several values of a selection on one
  line, or, for records that form a tree, a record with its whole subtree
  or the subtree alone. The first line in the set's order claims a value,
  so a group listed after a record of its own is the rest of it, and a line
  with nothing left is not shown; the set's form says what each line holds.
  Averages over a folded group are taken over its records.
- [FIX] Two records sharing a name are two groups on a pivot or a chart,
  not one.
- [ADD] *% Matching* among a pivot measure's aggregations: the share of a
  cell's records that match a condition, such as successful flights out of
  all flights of a model in a unit. Subtotals and totals are the share of
  their records, not an average of percentages; the tooltip shows the two
  counts, and a click opens the matching records.
- [ADD] A *Condition* on any pivot measure: only the records it matches are
  counted, summed, averaged or compared, such as the average flight time of
  successful flights next to the count of all flights. The column header
  says *(filtered)*, and a click opens the matching records.
- [FIX] A subtotal row of an Average, Minimum or Maximum measure shows the
  average, minimum or maximum of its records instead of the sum of the rows
  under it. Average measures get totals, exact ones, and a Minimum or
  Maximum total no longer takes an empty cell as a zero.
