# Zig style guidance

Keep stylistic guidance here so it can grow without crowding the main skill instructions.

## Finite alternatives

Prefer enums and exhaustive `switch` statements for finite alternatives. Convert strings to an enum once, then switch on it instead of chaining equality checks. Use `if` for guards and boolean conditions.

## Imports

Prefer named file-scope imports for dependencies used by production code. Relative paths such as `@import("../api.zig")` are normal within a module. Bind the import once with `const api = @import("../api.zig");` and call `api.parsePage(...)` at the use site. Reuse existing bindings for types too.
