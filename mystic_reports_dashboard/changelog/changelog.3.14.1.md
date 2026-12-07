- [FIX] What a widget says in its place when it cannot be shown is in the
  user's language: over records the user may not read, Odoo's refusal
  instead of "read_group failed: …". An unexpected failure says only that
  the widget could not be loaded: the details are in the server log.
- [FIX] A multi-source chart with a source the user may not read says so,
  instead of drawing that source as zeros.
- [FIX] A table with no records shows its columns instead of an empty box.
