- [IMP] Shares in a pivot (*% of Column*, *% of Row*, *% of Total*) read as
  whole percents. Under 5% one decimal is kept, so a small share stays
  readable (0.3%, 4.2%) while the rest read as 12% or 54%.
- [ADD] A chart's series can be a date, grouped by day, week, month, quarter
  or year — one series per year over the months, say. Until now a date
  series was always monthly. *View dataset* and *Add to Mystic dashboard*
  carry the interval both ways.
- [ADD] *Decimals* on a pivot measure and on a chart's values: 0 to 3 digits
  after the point, printed for every value so a column lines up. Left empty,
  whole numbers print as such and anything else with two digits, as before.
- [ADD] *Group the rest as Others* beside a chart's *Top N*: the categories
  left out become one last category, so a pie or a 100% stacked bar still
  describes the whole. Records with the field unset count among them, and
  clicking *Others* opens those records.
