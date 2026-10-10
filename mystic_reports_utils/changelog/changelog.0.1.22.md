- [FIX] A widget's domain can no longer use the current user's record,
  which let it run any action as superuser. The current user is `uid`;
  stored domains using `user.id` are rewritten. A domain that cannot be
  evaluated is refused on save and, if stored, selects nothing instead of
  everything.
