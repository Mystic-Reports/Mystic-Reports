- [ADD] Pages that draw themselves can now be printed to PDF with headless
  Chrome, which runs their JavaScript and honours modern CSS. The page says
  when it has finished drawing and the browser waits for that, so nothing is
  caught half-drawn.
- [ADD] How a page lets the browser in is the page's own business: a one-time
  key in the address is enough for a page that carries its own data, and a
  session can be lent for the length of the render when a page needs one.
  Either way, nothing is opened to the public.
- [ADD] Which browser to run, how long to wait for it and where it fetches
  from are set in the server's configuration file, under
  `[mystic_chrome_headless]`, rather than in the database. A browser that
  refuses to start says why.
- [ADD] The browser is driven down a pipe rather than through a debugging port,
  so nothing on the host can reach it while a document is being printed, and
  the module needs no Python libraries of its own.
