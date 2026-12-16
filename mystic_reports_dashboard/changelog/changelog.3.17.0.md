- [ADD] A pivot table's measure can be a *Distinct Count* of a Many2one field:
  how many different records its records refer to, such as how many flights
  carried the deliveries of each month. Every subtotal and total counts such a
  record once, however many rows or columns its records fall in.
- [ADD] *Add to dashboard* from a pivot view counting a Many2one field keeps
  that measure, as a *Distinct Count*.
- [FIX] In a pivot table of several measures, the measures' labels under
  *Total* wrap within their columns instead of running over each other and
  making the table scroll sideways.
