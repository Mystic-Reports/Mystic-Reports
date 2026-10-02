- [ADD] Pages that draw themselves can now be printed to PDF with headless
  Chrome, which runs their JavaScript and honours modern CSS. The page says
  when it has finished drawing, so nothing is caught half-drawn.
- [ADD] A page lets the browser in on its own terms: a one-time key in its
  address, or a session lent for the length of the render. Nothing is opened to
  the public either way, and the browser is driven down a pipe, not a port.
- [ADD] The browser, its deadline and the address it fetches from are set in
  the server's configuration file, under `[mystic_chrome_headless]`, not in the
  database. One that refuses to start says why.
- [ADD] A page the server would not serve — one it cannot reach, or one it
  answers with an error — is reported as a failure instead of coming back as a
  PDF of the browser's own error sheet.
