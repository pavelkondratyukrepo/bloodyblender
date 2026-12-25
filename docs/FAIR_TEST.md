# Fair test: which setup helps Claude do the best 3D work?

Written before any side has run. Revised 2026-12-25 after the critique in `docs/reports/03-mcp.md`, still before any run.

## Sides
1. **Blender MCP** as shipped, Python allowed
2. **Blender plus our typed tools** as an add-on. Without this side, a win for our tool could come from the better interface alone, not from the new application.
3. **Our tool**
4. **Sculta** (`wrong-nebula/sculta`, 0.5.0)

## Setup
- **Hidden tasks.** Contestants and the people building the tools do not see them until every tool version is frozen. The Richmond Coliseum is a public demo and development target, so it does not count towards the score.
- **Same brief** for all sides: dimensions, required parts, output format, and wording that favours no tool.
- **Same contestant:** a fresh agent per run, same model, effort, time and token limits. It works in a neutral folder outside this project, because our `CLAUDE.md` says we want to replace Blender.
- **Same extras:** each side gets its tool's own documentation and a way to view images. No shell, and no other 3D program.
- **Blender at its best:** 5.2.2, factory settings plus the MCP add-on, polling timer at its 0.05 s minimum, OptiX on. Every side starts with an empty scene (no default cube).
- **At least 5 runs per side and task,** in shuffled order, on an idle PC. Report every run. A crash is part of the result: the agent may restart the tool within its limits.

## Tasks
Several kinds, never only buildings: exact modelling, repairing a broken mesh, cleaning up an AI-generated model, changing one part of a large scene, LODs and collision, finding planted faults, simple rigging. A feature our tool lacks counts as a failure; the task stays.

## Scoring
By one script for all sides:
1. Pass or fail for each requirement in the brief, and unwanted changes
2. Geometry, after merging vertices by position (`.glb` splits them at seams)
3. Tokens (input, output, images), tool calls, tool time and total time kept apart, errors and recoveries, crashes. Read Blender's inner `status`, since it reports failed code as success.

Check the files in Blender and in a second program such as Godot. For looks, render all files the same way, strip names, shuffle the order, and let Pavel and an agent judge blind.

## Decide before the first run
- What margin counts as a win. Anything less is a tie, and a tie goes to Blender: then these ideas become an add-on.
- What counts as "overlapping parts" and "flipped normals" for each task.
- Changing a task or the scoring means rerunning all sides.

Stated limit: the model knows Blender from training and does not know the newer tools. That cannot be evened out.
