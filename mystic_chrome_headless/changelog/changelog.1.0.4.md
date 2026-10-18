- [FIX] The configuration example in the README works as written. Its comments
  shared a line with the values, which Odoo reads as part of the value: copied,
  `no_sandbox = False` turned Chrome's sandbox off. It also says where the
  sandbox has to go: in a container that refuses it, not only as root.
