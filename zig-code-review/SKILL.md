---
name: zig-code-review
description: Write or review Zig code with attention to correctness, ownership, resource lifetimes, and performance. Use when implementing Zig changes or reviewing Zig code; not for project layout decisions alone.
---

# Zig code review

Read the relevant code and callers before changing or reviewing it. Use the project's Zig version and conventions; distinguish production code from test helpers and generated dependencies.

Keep implementation under its owning package or module. Do not add a flat bridge module at a package root to avoid the existing package path or ownership conventions; for example, put pack-owned cache code at `pack/cache.zig`, not `pack_cache.zig`. When functionality crosses package boundaries, use the owning package dependency declared in `build.zig.zon` and wire its module through `build.zig` instead of reaching into another package with a relative source import. Relative imports between modules in the same package remain normal.

When writing Zig, check the changed paths before completion: who owns each allocation or foreign handle, when borrowed data is last consumed, which lexical scope runs each `defer`, and what happens on failure. Request arenas reclaim Zig allocations; they do not extend the lifetime of foreign-library objects. Keep the smallest complete change and verify the behavior that could fail.

## Style

Use [style guidance](references/style.md) when making stylistic decisions.

When reviewing, trace callers, allocator lifetimes, cleanup, and error paths. Trace retained callback/interface state through returns, value copies, and thread boundaries. Track bounded-resource leases across helper calls: consuming a result does not necessarily release its pooled connection. For concurrency or performance concerns, identify the shared state, expensive operation, input bound, and conditions that expose the problem. Distinguish measured results from complexity analysis and hypotheses.

Use [references/findings.md](references/findings.md) when reviewing foreign-library ownership, deferred serialization, worker lifetime, retained callback state, nested pool acquisition, resource limits, cache contention, collection growth, serialization, or parser state. It contains reusable patterns and synthetic examples.

Rank findings by impact and reachable inputs. Treat invalid memory access or data loss as high priority. For performance, give input sizes and measured costs or a complexity argument. Keep confidence separate from severity.

Ground findings in specific code evidence and explain the trigger and impact. Label them as confirmed defects, conditional risks, or style preferences. An API lifetime violation is a defect even if a library cache happens to hide it; do not claim a reproduced crash without evidence. Likewise, do not call arena-retained allocations a current request leak.

Reviews are read-only by default. Record findings or change code only when the user asks. Applying this skill while implementing an authorized change does not authorize unrelated fixes.

When recording or publishing examples, make them generic. Use invented identifiers and minimal synthetic snippets; omit private repository names, source excerpts, filesystem paths, URLs, issue numbers, and organization details. Permission to review private code does not authorize publishing its identifying details.
