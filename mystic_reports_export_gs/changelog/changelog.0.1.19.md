[ADD] Export lines can now have a custom column header (Alias), overriding
the field's label — handy when the destination doesn't accept the default
name (e.g. BigQuery rejecting certain characters). Available for a plain
field or a Many2one line with a single related-model field selected; not
available once several related-model fields are selected, since one alias
can't label every resulting column.
