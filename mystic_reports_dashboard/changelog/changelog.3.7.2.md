- [FIX] Tables in a printed dashboard no longer come out smaller than the
  print layout editor shows them when the server lacks the fonts the screen
  uses: the editor and the PDF set paper text, chart labels included, in the
  same font (Roboto, as shipped with Odoo).
- [FIX] The print layout editor and the printed dashboard leave the same gap
  between a widget's title, its table or chart and its note, narrower than on
  screen, so a chart comes out as tall in the PDF as in the editor.
- [FIX] The sheet in the print layout editor no longer narrows a page's content
  by the width of its edge, so a table fits at the same type size in the editor
  as in the PDF.
