- [ADD] A pivot table shades its figures from the first colour of a palette
  to the last (*Color Scale* and *Palette* on Display), by where each value
  sits between the smallest and the largest of its row, of its column, or of
  the whole dataset. Each measure is scaled on its own. A sequential palette
  is a gradient through every colour; any other runs from its first colour
  to its last. None chosen uses *Red-Yellow-Green*, a new palette: the
  smallest figure red, the largest green. *Green-Yellow-Red*, also new, is
  the other way round, for figures where less is better, such as costs. A
  zero is a figure on the scale; Blank when zero is what leaves it out.
  Totals, subtotals and blank cells stay plain.
- [ADD] Exporting that pivot to Excel paints the same fills, with light text
  on a dark fill so the number stays readable. The sheet uses the palette's
  light colours.
