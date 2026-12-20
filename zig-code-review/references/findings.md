# Zig review findings

Each pattern records a trigger, evidence to check, impact, caveats, and a suggested response. Use synthetic examples only; do not include private project identifiers, source excerpts, paths, URLs, or issue references.

## Reusable Zig patterns

### Lexical cleanup of handles used outside a block

- **Trigger/evidence:** A handle is assigned in an `if`, loop, or inner block and freed by a `defer` in that block, then used after the block exits. Trace the actual lexical scope, not indentation or the variable's declaration scope.
- **Impact:** Later calls use a handle past its documented lifetime.
- **Caveat:** A separately retained reference can make later use valid; verify the foreign API's ownership contract. A library cache masking the invalid access does not establish ownership.
- **Response:** Put cleanup in the scope of the final use, or finish consuming the handle inside its owning scope. Preserve cleanup on errors.

### Borrowed C memory retained for later serialization

- **Trigger/evidence:** A slice made with `std.mem.span` or a pointer cast is stored in an array or result, while its owning blob, commit, buffer, or query row is released or advanced before serialization.
- **Impact:** The serializer reads invalid or reused memory. This is a lifetime defect; a crash or corrupt output depends on runtime behavior.
- **Caveat:** Constructing a Zig slice does not copy bytes. A request arena only owns allocations made through that arena, not foreign memory. An independently retained owner can keep the borrow valid.
- **Response:** Copy the needed bytes into the result allocator before releasing the owner, or retain the owner through the final consumption. Check every borrowed field, including metadata and history messages.

### Allocator lifetime versus ownership contracts

- **Trigger/evidence:** A helper allocates nested data or builds a partial result, then discards it or returns an error. Trace callers to establish whether the allocator is a request arena or a longer-lived allocator.
- **Impact:** A long-lived allocator can retain unreachable allocations; an arena can instead retain them only until arena teardown.
- **Caveat:** Do not report a current request leak when the request arena reclaims the memory. Foreign handles still require their own cleanup.
- **Response:** Document arena-only contracts where intentional, avoid unnecessary allocations, or provide ownership and partial-failure cleanup that matches the supported callers.

### Worker lifetime exceeds its dependencies

- **Trigger/evidence:** A detached worker borrows allocator, I/O, configuration, or service state whose owner can return or deinitialize. Follow startup failures as well as normal shutdown.
- **Impact:** Shutdown can race with worker access to released dependencies.
- **Caveat:** State guaranteed to live until process exit may be safe. Describe the actual return/shutdown path before claiming an observed failure.
- **Response:** Stop and join the worker before releasing dependencies, or use an existing structured task lifetime. A stop flag alone does not unblock a listener.

### Retained interfaces point into moved or expired state

- **Trigger/evidence:** An initializer passes a stateful interface to a consumer that stores it, then returns or copies the backing owner. Trace the interface's context pointer or random-source pointer, not just the visible owner field. Check whether the consumer retains the interface and invokes it from multiple threads.
- **Impact:** A copied interface can still refer to the initializer's stack frame. Copying the backing state into the returned struct does not rebase that pointer. Keeping an unsynchronized mutable source alive also leaves a race when callbacks run concurrently.
- **Caveat:** Stateless interfaces or documented copies of the backing state may be safe. A stable address fixes lifetime, not thread safety; an interface that borrows caller-owned I/O also requires that I/O to outlive all callbacks.
- **Response:** Prefer an existing thread-safe platform source. Initialize retained state at a stable address before creating its interface, or initialize a caller-owned object in place. Release it only after consumers stop using it, including on initialization failure. Check a callback after the initializer returns and concurrent calls where supported.

### Nested acquisition while retaining a bounded-resource lease

- **Trigger/evidence:** A result, connection, or permit is held until a deferred cleanup, while a later helper acquires from the same bounded pool. Trace indirect calls, fallback branches, and telemetry. Inspect the dependency's release behavior; reaching the end of a result or committing a transaction may not return its connection.
- **Impact:** Work can wait for a resource it still holds. A single-slot pool exposes this directly; concurrent callers can exhaust a larger pool and stall until acquisition times out. Without a timeout or cancellation, the wait can be indefinite.
- **Caveat:** Verify pool capacity, release semantics, and whether the helper actually reacquires. A helper that reuses the held connection or a result that releases on exhaustion can be safe. Nested acquisition is confirmed by source tracing; a production timeout requires separate evidence.
- **Response:** End the owning scope before reacquiring, copying any data needed afterward, or reuse the held connection where transaction semantics allow. Keep error cleanup intact and avoid double cleanup. Increasing pool size alone does not remove the acquisition cycle. Check with a single-slot pool or controlled saturation, and include a case that releases before reacquiring.

### Resource limits after expensive work or on only one representation

- **Trigger/evidence:** A size check follows object decompression, full allocation, traversal, or serialization; or disk accounting counts final packs but excludes staging files and materialized views. Compare the advertised limit to everything it is meant to bound.
- **Impact:** A bounded response or pack cache can still permit large transient memory, CPU, or disk use.
- **Caveat:** Output limits are not automatically intended as total resource quotas. Identify the contract and workload; distinguish compressed bytes from expanded data and concurrency.
- **Response:** Enforce the intended bound before expensive work where the API permits it, or explicitly account for staging and derived data. Preserve integrity verification. Do not invent new quotas without a requirement.

### Blocking I/O and repeated scans under a shared lock

- **Trigger/evidence:** A global mutex covers directory iteration, stat, deletion, hashing, or repeated candidate selection. Count work over all entries and evictions, not just one loop iteration.
- **Impact:** Unrelated operations can wait behind filesystem latency; repeatedly finding a minimum can take quadratic work when many entries are evicted.
- **Caveat:** Complexity is not a measured latency regression. Small caches may make the existing approach adequate; moving I/O out of the lock must preserve lease and eviction safety.
- **Response:** Measure lock wait, entry count, eviction batch size, and cold/warm latency. If justified, sort candidates once or shorten lock scope while revalidating shared state. Reuse existing structures before adding an index or cache layer.

## Collection and data flow checks

- **Aggregate construction cost**. Trace the whole load. Calling a linear duplicate check before each append compares up to n(n−1)/2 keys. If a map is justified, verify key ownership and ordinal updates after removal.
- **Budget accounting**. Charge work before scanning. A filter that skips binary records after searching for a zero byte can read the entire input without spending its scan budget. Test a delimiter in the final byte and a skipped record that exceeds the remaining budget.
- **Peak live memory**. Draw the overlap of input, temporary payload and encoded output. Two copies of a 64 MiB payload add 128 MiB before allocator overhead. Check size arithmetic before reserving storage and preserve checksums and atomic replacement.
- **Serialization round trips**. If one helper encodes records and the next parses them to check one field, share typed records internally. Preserve validation, access checks and limits when bypassing the wire format.
- **Ownership transfer**. When a list is discarded after duplicating its elements, consider transferring its storage with `toOwnedSlice`. Check the allocator and error cleanup. The transfer can still allocate and does not copy borrowed fields.
- **Parser state**. A delimiter in a header may also be valid data. Test the same prefix before and inside a record, then verify the following record offset.
- **Allocation failure**. Inject failure at each allocation in insertion and replacement. After failure, check the previous value, secondary indexes and safe teardown. An arena can hide missing cleanup in a reusable container.
- **Loop invariants**. If every iteration opens the same immutable parent, acquire it once around the loop. Check empty inputs, snapshot consistency and whether holding it longer blocks other work.

## Generic examples

### A handle released by an inner scope

```zig
var selected = root;
if (has_child) {
    selected = try openChild(root);
    defer closeChild(selected);
}
try enumerate(selected);
```

The separately opened child is closed before `enumerate`. Keep its cleanup in the scope of the final use, or enumerate inside the child-owning block. The root and child may have different ownership contracts.

### Borrowed bytes outlive their owner

```zig
for (keys) |key| {
    const object = try loadObject(key);
    defer releaseObject(object);
    try records.append(allocator, .{ .text = borrowedText(object) });
}
return serialize(allocator, records.items);
```

If `borrowedText` returns memory owned by `object`, serialization uses a borrow after release. Copy the retained text before release, or keep the owner alive through serialization. An arena owning `records` does not own the borrowed bytes.

### Exhausted rows still hold a pool slot

Assume this synthetic pool returns the connection only in `rows.deinit()`, and `fallbackCount` queries the same pool:

```zig
const rows = try pool.query("SELECT item FROM inventory");
defer rows.deinit();
var count: usize = 0;
while (try rows.next()) |_| count += 1;
return if (count == 0) try fallbackCount(pool) else count;
```

An empty result takes the fallback while the first connection is still leased. With one pool slot, the fallback cannot acquire until the outer scope exits, but that scope is waiting for the fallback. A bounded acquisition times out; an unbounded acquisition can wait indefinitely. A larger pool can encounter the same condition when concurrent callers hold all slots.

Scope cleanup before the fallback, retaining only the owned count:

```zig
const count = blk: {
    const rows = try pool.query("SELECT item FROM inventory");
    defer rows.deinit();
    var total: usize = 0;
    while (try rows.next()) |_| total += 1;
    break :blk total;
};
return if (count == 0) try fallbackCount(pool) else count;
```

The corrected scope releases on both success and iteration failure, and the fallback runs after release. If retaining row data instead of a scalar, copy borrowed fields before cleanup. Review both an empty result that reaches the fallback and a nonempty result that skips it; do not flag a pool whose documented contract already releases on exhaustion.

### An unnecessary allocation in an existence check

```zig
return (try loadRecord(allocator, key)) != null;
```

If `loadRecord` allocates a record, discarding it can lose ownership. With a request arena, the memory is reclaimed at request teardown; this is not a current request leak. With a longer-lived allocator, release the record or use a nonallocating existence query. Classify the finding using the actual caller's allocator lifetime.


### Returning an interface to local state

```zig
fn makeSource() Source {
    var state = SourceState.init();
    return state.interface();
}
```

If `interface()` retains a pointer to `state`, the returned source borrows expired stack memory. Returning a struct containing both `state` and that interface does not repair the pointer. Construct the interface after its backing state has a stable address, and preserve that owner through the consumer's final call.
