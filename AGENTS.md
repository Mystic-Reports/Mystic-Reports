# AGENTS.md

How to work on this repository: for developers and for coding agents.

## What this is

Odoo 18.0 addons, one per top-level directory. The repository is used inside
an [odood](https://github.com/katyukha/odood) project: odood installs Odoo,
links the addons into the project and runs the linters, the tests and the
version checks. There is no Makefile or package.json; every command below is
an `odood` command run from the repository's root.

```
mystic_reports_utils          domain, period and filter mixins; report generator and renderer base classes
├─ mystic_reports_utils_xlsx  XLSX renderer
├─ mystic_reports_utils_gs    Google Sheets renderer (with mystic_gs)
│   └─ mystic_reports_export_gs   scheduled field export to Google Sheets
└─ mystic_reports_dashboard   dashboards: widgets, layouts, print to PDF (with mystic_chrome_headless)
    └─ example_mystic_dashboard_widget   a widget kind added from outside the dashboard addon
mystic_gs                     Google API client, documents
mystic_chrome_headless        headless Chrome: renders a page of this server to PDF
mystic_reports_locale_fixes   read_group's month labels in the Ukrainian nominative case
```

The addons are OPL-1, but for `mystic_reports_locale_fixes` (LGPL-3).

Read before changing them:

- `mystic_reports_dashboard/ARCHITECTURE.md`: how the dashboard addon is built.
- `example_mystic_dashboard_widget/README.md`: what a kind of widget from
  another addon may rely on.
- `mystic_chrome_headless/README.md`: the server configuration Chrome needs.

## Commands

```bash
# Lint: black, isort, flake8, pylint-odoo, eslint, bandit, OCA checks
odood pre-commit run

# Every addon's tests, on a temporary database (what CI runs)
odood test -t --dir .

# One addon
odood test -t mystic_reports_dashboard

# One class, one method (Odoo's test tag syntax)
odood test -t --test-tag /mystic_reports_dashboard:TestDashboardJS mystic_reports_dashboard
odood test -t --test-tag /mystic_reports_dashboard:TestMultiSource.test_name mystic_reports_dashboard

# Migration tests: install the stable branch, update to this one, run the tests
odood test -t --migration --dir .

# The version and changelog checks CI runs
odood repo check-versions --ignore-translations
odood repo ensure-changelog --ignore-translations --require=any

# Apply a change to a running development database
odood addons update mystic_reports_dashboard
```

- The linters see tracked files only: `git add` a new file before running
  them.
- The migration test checks the stable branch out in the repository while it
  runs: start it from a clean working tree and edit nothing until it ends.
- `populate_dashboard.py -d <database>` fills a database with a dashboard
  holding every kind of widget, for checking them by hand.

### Tests that need Chrome

- Tours (`static/tests/tours/*.esm.js`) are each started from a Python test
  (`start_tour`). A new tour needs its Python starter.
- Hoot specs (`static/tests/*.test.js`) run only through
  `mystic_reports_dashboard/tests/test_js.py`, which fails, rather than
  skips, without Chrome. A new spec file needs no registration.
- `mystic_chrome_headless`'s tests launch Chrome too.

## Versions, changelogs, translations

- A change to an addon bumps the version in its `__manifest__.py`
  (`18.0.x.y.z`); CI fails without it. One bump per pull request is enough.
- A change users can see adds `<addon>/changelog/changelog.<x.y.z>.md` for that
  version (no `18.0.` prefix). Its lines are tagged `[ADD]`, `[FIX]` or `[IMP]`
  and written for users: what they see, not how it was done.
- A refactoring gets a version bump and no changelog. CI's changelog job then
  reports a missing entry, but does not fail.
- A changelog file of a version merged to `18.0` is frozen: a further change
  takes a new version.
- The root `CHANGELOG.md` and `CHANGELOG.latest.md` are generated at release:
  do not edit them.
- Translations are `i18n/uk.po` and the addon's `.pot`; there is no `en.po`
  (a pre-commit hook refuses one). **A feature's pull request includes no
  translation changes**: no `.po` or `.pot` edits, no regenerated files.
  Translations are regenerated in one pass of their own just before the
  repository is released.

## Branches and commits

Work happens on `18.0-*` branches (CI runs on every push to one), merged to
`18.0` in small pull requests. A commit subject starts with a tag: `[ADD]`,
`[FIX]`, `[IMP]` or `[REF]`.

## Code conventions

### Comments describe the code as it is now

Comments and docstrings are for someone reading the code fresh. They are not
a changelog, a work journal or a record of how the code got this way.

Never write in code, comments, docstrings or test descriptions:

- dates: `(2026-08-17)`, `since v2`, `as of today`;
- history: "used to", "previously", "before this fix", "no longer",
  "originally", "was rewritten", "replaces the old ...";
- how the work went: "found while debugging X", "as discussed", "TODO from
  review";
- status stamps: "DONE", "NEW", "FIXED";
- references to tickets, pull requests or planning documents.

Keep the *why*: a comment earns its place by recording a constraint, a
trade-off or a trap the code cannot state itself. Leave out the *when* and
the *who*; keep the *because*.

```python
# No:  This used to check is_admin, which refused every click; fixed after
#      the access review.
# Yes: Checked on the permission, not on is_admin: an administrator still
#      passes through the superuser bypass, and the task stays delegable.
```

The test: does the comment read correctly to someone who has never seen the
repository's history? If it only makes sense as "what changed", it belongs in
the commit message.

### Every piece of code earns its place

Add no code, test, migration or data file because this kind of change
usually has one. Before adding it, name the failure it prevents or the need
it serves; if there is none, leave it out and propose it instead.

- **Tests** must be able to fail on a real defect in this repository's code.
  Do not test what Odoo or the tooling already guarantees (a data file loads,
  a field exists), do not assert fixture values back, and make sure the
  assertion is not circular, such as comparing data with itself.
- **Code that runs once** (data migrations, compatibility shims): weigh what
  it saves against what it costs to keep. If the data it would preserve is
  recreated anyway, skip it.
- **No speculative generality**: no options, hooks or abstractions for a user
  that does not exist yet.

### Tests first, at least for a fix

Test-driven development is preferred, and for a fix above all: first a test
that reproduces the defect, run and seen failing for the reason reported;
then the fix, which makes it pass. A test written after the fix and never
seen failing may not exercise the defect at all. A defect in the browser is
reproduced by a hoot spec or a tour.

### Documents follow the code

`mystic_reports_dashboard/ARCHITECTURE.md` and the example addon's README
describe contracts. A change to what they describe updates them in the same
commit; a change to what a widget kind may rely on also changes the example
addon in that commit, and its tests are what fail when a kind from another
addon would break.
