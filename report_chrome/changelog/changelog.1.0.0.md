- [ADD] Pages that draw themselves can now be printed to PDF with headless
  Chrome, which runs their JavaScript and honours modern CSS. The browser
  doing the printing is lent a session for the one page it prints, so
  nothing has to be opened to the public for a document to be produced.
- [IMP] A browser that refuses to start now says why -- a confined package, a
  version too old for the flags it is given -- instead of reporting only that
  it stopped.
