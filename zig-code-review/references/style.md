# Zig style guidance

Keep stylistic guidance here so it can grow without crowding the main skill instructions.

## Finite alternatives

Prefer enums and exhaustive `switch` statements for finite alternatives. Convert strings to an enum once, then switch on it instead of chaining equality checks. Use `if` for guards and boolean conditions.
