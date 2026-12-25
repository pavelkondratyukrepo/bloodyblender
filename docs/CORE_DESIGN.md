# Core design: a Blender for agents, in Blood

**Draft, 2026-12-25. Nothing here is built or tested.** Updated with the MCP report and the Sculta port map; the Blood speed and Sculta quality reports are still to come. The reasons are in `docs/reports/`.

## Idea

Blender's operators act on whatever is selected, in whatever mode is active, and assume someone is watching the screen. Here every operation is a plain function: explicit inputs, a structured result, no hidden state. The window is one more client, with no powers of its own.

## The six parts

1. **Handles.** An object, mesh or material is referred to by index plus generation. A handle to something deleted fails cleanly and never points at something else. Names are unique, and can be used wherever a handle can.
2. **Scene data.** Objects refer to shared meshes, so 500 identical bays store one mesh. Meshes are flat arrays with named attributes per vertex, edge, corner and face, so UVs, colours and weights all work the same way.
3. **Operations.** Each has a name, typed parameters with units and ranges, a short description, and declared effects. One registry feeds MCP, the command line, scripts, the window and the tests. An operation that is not in the registry does not exist.
4. **Results.** Every call returns what was created, changed and deleted, measurements before and after, and warnings. Errors say which parameter was wrong, what was given and what is allowed.
5. **Transactions.** Several operations run as one unit that can be previewed, committed or rolled back. Undo uses the same mechanism. Unchanged data is shared between versions, so undo costs only what changed.
6. **Evaluation.** Modifiers and parenting form a dependency graph. Only what depends on a change is recomputed.

Adopted from Sculta, with credit (`docs/reports/06-sculta-port-map.md`):

- **Tags and selectors.** Faces carry tags such as `top` or `side`, stored as an attribute. An operation names its target with a selector, so an agent never has to guess face numbers.
- **Checks on every commit.** Closed, consistent, non-empty. Strictness is set per object, because leaves and cloth are open on purpose. "Could not verify" counts as a failure.
- **Fingerprints.** Each mesh has a content hash. It proves undo, voids old check results and serves as a cache key.
- **Short replies.** `run` reports only what changed; full data on request.

## Storage and undo (decided 2026-12-25)

- Mesh versions never change once stored. They live in one store and are referred to by integer id, because Blood's `Shared<T>` cannot sit in its sorted maps.
- Attribute arrays are split into fixed-size blocks, and versions share the blocks they have in common. A scene revision is a small table of ids.
- Limit: editing one face of a 1M-triangle mesh may store at most 1 MB more.
- Positions are 64-bit. `.glb` stores 32-bit, so rounding happens only on export.

## What an agent sees

A few tools rather than hundreds, so the operation list does not fill its context:

| Tool | Purpose |
|---|---|
| `find_ops` | Search operations by what they do |
| `describe_op` | Exact parameters, limits and one example |
| `run` | Run a list of operations as one transaction, with repeats, variables and an optional dry run |
| `query` | Ask about the scene: summary first, detail on request, with size limits |
| `check` | Non-manifold edges, flipped normals, UV overlap, scale, naming |
| `look` | Small numbered images from several angles |
| `history` | List, undo, or compare two versions |

## Surviving crashes

Measured in the MCP spike: a bug such as an integer overflow stops a Blood program at once and cannot be caught, so the open scene is lost. Therefore:
- Every operation is written to a journal before the reply is sent, and checkpoints are saved in a native format that loses nothing.
- A small supervisor restarts the engine, replays the journal and reports which operation crashed.
- One process owns the scene. The window and the agent are both clients; each change has a revision number, and edits based on an old revision are refused.
- Local connections need a random token.

## Example

```
run  ops: [ add_cylinder {name: "drum", radius_m: 2, height_m: 1, sides: 64},
            bevel {target: "drum", edges: "sharp", width_m: 0.05} ]
->   created: drum    faces: 66 -> 194    closed: yes    volume_m3: 12.5
     warnings: none   undo_id: 7
```

The numbers are only illustrative.

## First spike: prove the core before adding features

Small on purpose: handles, meshes, registry, transactions, and about five operations (add primitive, transform, extrude, radial array, delete), driven only over MCP.

It passes when:
1. Random create, edit, delete and undo runs never leave a stale handle that resolves, and undo restores the same scene hash every time.
2. Every operation runs headless and returns a structured result or a typed error. Bad input never crashes or half-applies.
3. Exported `.glb` files open in Blender 5.2.2 and match on counts, bounds, volume and non-manifold edges.
4. Moving one object out of 10,000 re-evaluates one object.
5. Editing one face of a 1M-triangle mesh stores at most 1 MB more, and undo restores the same hash.
6. A fresh agent that has never seen the tool completes a small task using only the tool's own descriptions.
7. If the engine is killed or crashes mid-operation, a restart restores every operation that was confirmed.

If 1 to 5 or 7 cannot be met in Blood without fighting the language, that is the evidence for changing language, found early and cheaply.

## Open questions

- Can Blood share unchanged arrays between versions cheaply, given its ownership rules? (Blood report, then the spike)
- Which libraries sit behind C: candidates are Manifold, Embree, meshoptimizer and xatlas. (Blood report)
- Are agents better at typed operations or at writing scripts? Probably both are needed; the fair test should show it.
