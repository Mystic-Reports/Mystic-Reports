# Mystic Chrome Headless

Headless Chrome for rendering pages of this server, used to print dashboards
to PDF. Chrome fetches the page itself, with a session lent to it for one
render when the page is behind a login.

## Configuration

In the server's configuration file:

```ini
[mystic_chrome_headless]
; Found on PATH when unset
binary = /usr/bin/google-chrome
; Seconds for the page to load and get ready
timeout = 60
; Only where Chrome's sandbox cannot run: as root, or in a container that
; refuses it to other users, where Chrome stops with "Zygote process exited
; prematurely"
no_sandbox = False
base_url = https://dashboards.example.org
```

Keep comments on lines of their own: Odoo reads a comment after a value as
part of the value.

`base_url` is where Chrome fetches pages from. It defaults to
`http://127.0.0.1:<http_port>`, which is only right when the server serves a
single database and runs without a proxy. Otherwise set it to the address
users reach the server by, for two reasons:

- Odoo keeps a session's database only for a host its `dbfilter` accepts;
  for any other host the request runs without a database and the page
  answers 404.
- A page includes the bus, which opens a websocket; on a server with workers
  that socket must reach the evented port through the proxy, or the server
  logs an error for every print.

The host must resolve to this server from where Odoo runs, which may take
an entry in `/etc/hosts` when the public name points at a proxy elsewhere.
