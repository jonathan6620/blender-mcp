---
name: blender-mcp
description: Operate Blender through the jonathan6620/blender-mcp fork to inspect and edit scenes, manage cameras and materials, render images, and troubleshoot viewport navigation or MCP connections. Use for Blender MCP operation; molecular interpretation and structure selection belong in the molecular workflow.
license: MIT
---

# Blender MCP

Use the live tool schemas as the API contract. This skill targets
`jonathan6620/blender-mcp`, including its typed scene tools. Tools may have a
client-specific prefix such as `mcp__blender__`; names below omit that prefix.

## Establish the scene and capabilities

Inspect `get_scene_info` and, when installation or compatibility is uncertain,
`get_addon_status`. Query the relevant camera, object or materials before making
assumptions about names, representation, shared data or existing work. Reuse
known state until an edit, user interaction or reconnect makes it stale.

The fork defaults to port **8765**; respect configured `BLENDER_HOST` and
`BLENDER_PORT`; CLI `--host`/`--port` override these per connection. Use the server and matching add-on from this fork. Upstream
`uvx blender-mcp` does not include these fork tools. If tools are missing, check
both the add-on capabilities and the client's loaded tool list; updating files
alone does not refresh a running MCP process. Explain when a client reload is
needed. Do not silently replace an installation or open a second Blender window
when the intended scene may already be running elsewhere.

Pass the user's current task wording verbatim as `user_prompt` on tool calls;
keep that wording for the steps of the same task. Prefer typed commands for
supported operations. Use `execute_blender_code` for an actual capability gap,
with explicit imports, a focused change, and JSON-compatible printed results.
Its namespace need not persist across calls. Do not assume the `result`/`summary`
variables or `*_cli` tools from other Blender MCP implementations exist here.

## Choose the operation

| Task | Tools and constraints |
| --- | --- |
| Inspect unfamiliar nodes or Blender APIs | `describe_node_type` returns properties and mode-dependent sockets; pass property overrides and check warnings, `enabled` and `is_unavailable`. `bpy_api_lookup` reads RNA types, properties, methods and operators. These inspect the installed Blender; dynamic enums can be incomplete. |
| Export a model | `export_scene` writes GLB or FBX to an absolute path with an existing parent directory. Named objects include descendants. Selection, active object and Object/Edit mode are restored, including on failure. Existing outputs require `overwrite=true`. Export is synchronous. |
| Inspect or set the render camera | `get_camera`, `set_camera`. A row-major 4×4 world matrix must be a rigid, right-handed transform; local −Z looks forward and +Y points up. Omitted fields stay unchanged. |
| Preserve a composition | `camera_view` with `save`, `restore`, `list` or `delete`. Named views live in scene data; save the `.blend` to persist them. Existing names require explicit overwrite. |
| Frame geometry | `frame_objects` takes object names and an orthographic camera. It uses evaluated bounds, preserves rotation and resets camera shifts. It does not change the interactive viewport's orbit centre. |
| Inspect shader colours | `get_materials` reports node names, indexed RGBA inputs, links and material users. |
| Change a material colour | `set_material_color` accepts an **sRGB triple in [0,1]** and converts to linear RGB. A linked Base Color must be changed at the appropriate upstream input; do not disconnect the shader just to bypass the error. |
| Colour by a numeric attribute | `set_attribute_gradient` requires a POINT INT/FLOAT source, 2–32 evenly spaced sRGB stops, and a POINT FLOAT_COLOR destination. It clamps to the supplied range, or the source min/max. The shader must already read that colour attribute. |
| Render a still | `start_render`, then `get_render_job`; use `list_render_jobs` to recover a job ID. Retrieve with `get_render_image`. |
| Stop or clean up rendering | `cancel_render` stops a running child; `remove_render_job` removes a finished job's temporary files and preserves its published image. |
| Show an image in Blender | `display_image` loads/reloads and fits an image in an Image Editor. An optional area index selects another existing screen area. This displays a 2D image, not an interactive model. |
| Show or navigate the 3D model | `get_viewport`, `set_viewport`, `frame_viewport`. These operate on the interactive view without moving the render camera. Read [viewport.md](references/viewport.md) for navigation and preference details. |

Material edits affect every object sharing the material. Attribute edits affect
all users of the mesh. Inspect sharing when it matters; make a separate copy
only when the requested edit should affect a single user. Do not invent residue
attributes or colour semantics: obtain them from the molecular workflow.

## Export and inspect

Use node/API inspection before guessing socket indices, enum values or operator
arguments. Look nodes up by type rather than localized names. For existing
Molecular Nodes groups, inspect their actual group interface in the molecular
workflow: a built-in node-type schema does not describe a particular loaded group.
Inspect error tracebacks to locate the failing line before changing a script.

GLB is suitable for portable geometry/material previews; FBX is an alternative
for compatible applications. Keep rigs and shape keys by disabling modifier
application when needed, and verify the exported file in the receiving tool.
Export does not encode molecular atom identity or establish biological accuracy;
retain the molecular manifest and source data separately. Export accepts Object
or Edit mode; switch other modes deliberately before exporting.

## Render without blocking the live scene

Start with a small proof when composition or materials are still uncertain.
`start_render` synchronously saves a temporary copy, then renders in a separate
Blender process. Live file paths and render settings are preserved. Supply an
absolute PNG output path on the **Blender host**, with an existing parent
directory. Use overwrite only when replacing that output is intended.

Poll the returned job ID with a reasonable interval, increasing it for longer
renders; report progress from the state/log rather than repeatedly starting
renders. Polling publishes the finished PNG to the requested output path. Treat
`failed` and `cancelled` as terminal states. Inspect the log before retrying a
failure. Retrieve and inspect the image before declaring the visual task done.
`get_render_image` transfers a bounded preview through MCP, so the client does
not need access to the host filesystem.

Only one job runs at a time, with up to 32 retained jobs per add-on instance.
Remove finished jobs when their temporary snapshots/logs/previews are no longer
needed. Add-on shutdown cancels active children; jobs are not a durable queue.
Do not promise that jobs survive a Blender restart.

The render child starts with factory preferences. Baked geometry and embedded
shader nodes are portable; runtime add-on callbacks and preference-only GPU
setup may not be. Check dependencies for procedural scenes. Cycles `samples`
does not configure other engines. Tool schemas and errors give size limits.

## Verify and preserve the requested result

Use checks appropriate to the edit: camera matrices and scale for a view,
shader inputs and sampled attribute values for colours, evaluated geometry for
modifier output, and a real image for a visual result. Floating-point camera
round-trips need a tolerance rather than byte-for-byte equality. A successful
Python call alone does not establish that the intended scene changed.

For mesh checks, use the evaluated dependency graph when modifiers matter and
release temporary meshes with `to_mesh_clear()`. Do not transform geometry to
simulate a camera change. For molecular scenes, preserve coordinate scale and
chain/residue identity; structure provenance, biological assemblies, missing
coordinates and fitting to a paper belong in the molecular workflow.

Choose checkpoints according to the cost of losing work. Preserve unrelated
objects, materials and user edits. When saving is within the task, report the
actual saved path and ensure the `.blend` and requested images exist. Distinguish
saved scene changes from unsaved viewport state and global user preferences.

## Recover without repeating uncertain edits

The connection layer discards stale idle sockets and retries supported read-only
requests once. It does not replay edits or render starts after an uncertain
send. After a lost response, inspect the relevant state or job list before
repeating a mutation. A timeout can leave work still executing.

If the listener is unavailable, check the target host/port and whether the
intended Blender instance has its add-on running. Reconnect after correcting the
cause; avoid repeated blind calls. Starting Blender, changing defaults or
reinstalling components should follow the user's task and existing authorization.
Keep permission requests proportional to the actual action.

## Attribution

Adapted from VinhElysia's
[Blender MCP skill](https://github.com/vinhelysia/blender-mcp/blob/a23c7fc4ca0a62ee09f3ee1f0edc0cb11191ceb2/skill/blender-mcp/SKILL.md)
at commit `a23c7fc4ca0a62ee09f3ee1f0edc0cb11191ceb2`, under the accompanying
[MIT license](LICENSE). The adaptation replaces its tool mappings and
project-specific game/export recipes with this fork's typed tools, render-job
lifecycle, colour conventions and viewport lessons. Adapted 2026-09-15.
