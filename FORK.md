# Local fork defaults

This fork is https://github.com/jonathan6620/blender-mcp, derived from
https://github.com/ahujasid/blender-mcp.

- Default add-on and MCP connection port: **8765**, to coexist with PyMOL MCP
  on ports 9876–9895. The MCP server still accepts `BLENDER_PORT`.
- Add-on telemetry defaults to **off**. The local Codex registration also sets
  `DISABLE_TELEMETRY=true`.
- Install the server from this checkout, not the upstream PyPI release:
  `uv --directory /Users/jward/code/blender-mcp run --frozen blender-mcp`.
  For Google Antigravity (`agy`), register from the cloned repo directory with:
  `agy mcp add blender -- uv --directory "$(pwd)" run --frozen blender-mcp`
  (writes to `~/.gemini/config/mcp_config.json`; verify with `agy mcp list`).
- Install the matching add-on using that same command followed by `install-addon`.

Keep `addon.py` and the bundled copy in sync when making changes.

The add-on status tool reads the Blender consent preference directly; it no
longer depends on the missing upstream telemetry config module.

## Typed scene workflow

The fork exposes 48 MCP tools, including the 17 typed scene tools below and
three inspection/export tools described at the end. The add-on handshake requires
protocol version 6; the socket message format is unchanged; install **both** server and matching add-on from this
checkout. Restart/reload the MCP client to refresh its tool list after updating.

| Tools | Purpose |
| --- | --- |
| `get_camera`, `set_camera` | Inspect/edit camera world matrix, projection, orthographic scale, lens and shifts. Matrices are row-major, right-handed rigid transforms; camera looks along local −Z with +Y up. |
| `camera_view` | Save, restore, list or delete named camera views inside the scene. Save the `.blend` to persist them. Existing names require explicit overwrite. |
| `frame_objects` | Frame evaluated geometry bounds with an orthographic camera, preserving rotation and accounting for image aspect and sensor fit. |
| `get_materials`, `set_material_color` | Inspect shader colour inputs and set unlinked inputs from explicit sRGB values. Linked inputs are rejected; select the upstream colour node instead. |
| `set_attribute_gradient` | Map a numeric POINT attribute to 2–32 evenly spaced sRGB stops, converted to linear FLOAT_COLOR. The existing material must read the target colour attribute. |
| `start_render`, `get_render_job`, `list_render_jobs` | Save a temporary scene snapshot and render in a separate Blender process; query state and log tail while the live UI remains usable. |
| `get_render_image` | Return a bounded PNG preview as MCP image content; no shared client/server filesystem required. |
| `cancel_render`, `remove_render_job` | Stop the child process or clean up a finished job's snapshot/log/preview. Published output images are retained. |
| `display_image` | Load/reload and fit an image in a Blender Image Editor, including an existing editor. An optional screen area index lets callers display references in another existing area. |

For example, inspect the camera and materials, save a named view, set the camera
matrix/scale, set a material's upstream colour input, and start a render. Poll
`get_render_job` until completion, retrieve `get_render_image`, then use
`display_image` with the returned output path. Remove the finished job when its
preview/log are no longer needed. Every tool accepts the verbatim `user_prompt`.

Colours supplied to mutation tools are **sRGB triples in [0,1]**; stored shader
and attribute values are linear. Material and mesh changes affect all objects
sharing the corresponding data. No shader links or geometry positions are
changed. Molecular selections and camera fitting against papers belong in the
molecular-animation workflow, not this general Blender interface.

### Rendering limits

- Render paths are absolute PNG paths on the Blender host, with existing parent
  directories. Existing files require `overwrite=true`; files created while a
  render is in progress are also protected unless overwrite was requested.
- One render runs at a time, with at most 32 retained jobs. Jobs belong to the
  current add-on instance. Polling finalizes a completed render into its output
  path. Disabling the add-on cancels active children. A forced Blender crash can
  leave temporary files; the job status reports the temporary work directory.
- Snapshot saving is synchronous; the render itself is asynchronous. The live
  file path, render settings and molecular geometry are preserved. Scene assets
  must remain accessible to the child; relative paths are remapped by Blender's
  save-copy operation. The child starts with factory preferences, so rendering
  must not depend on an add-on's runtime callbacks or a user's preference-only
  GPU configuration. Baked Molecular Nodes geometry works without the add-on.
- Resolution is 16–8192 pixels per side; samples 1–4096 apply to Cycles. Other
  engines retain their engine-specific sampling settings. Image previews are
  limited to 2048 pixels on their longest side.

### Recovery

Idle closed/dirty sockets are discarded without a per-call ping. Read-only
requests may retry once on transport failure. Edits, arbitrary code and render
starts are **never automatically replayed** after an uncertain send. Valid
Blender command errors retain the connection. Failed sockets are closed, connect
attempts have a timeout, and UTF-8 responses tolerate split multibyte characters.
Recovery reconnects to a running listener; it does not launch Blender for you.

### Validation

```sh
uv run --with pytest python -m pytest tests -q
blender --background --factory-startup --python-exit-code 1 \
  --python tests/blender_scene_smoke.py
```

The Blender smoke test uses a disposable scene to check camera round-trips,
landscape/portrait framing, sRGB conversion, gradient values, linked-input
protection, unchanged live settings, render completion/retrieval/cancellation,
and output preservation. Tested with Blender 5.2.1 LTS.

## Agent skill

[skills/blender-mcp/SKILL.md](skills/blender-mcp/SKILL.md) teaches agents how to use
this fork's tools, including camera/material inspection, render-job handling,
verification and connection recovery. Its [viewport reference](skills/blender-mcp/references/viewport.md)
covers free orbit, publication cameras, Trackball preferences and screenshot
limitations. Molecular interpretation and paper-fitting methods remain outside
this general Blender skill.

To make it discoverable, copy or symlink the **whole `skills/blender-mcp` folder**
into your agent's supported skill directory (`~/.agents/skills/blender-mcp` for
Codex, `~/.claude/skills/blender-mcp` for Claude Code, and
`~/.gemini/config/skills/blender-mcp` for Google Antigravity `agy` CLI/App/IDE),
then reload its skill discovery.
Preserve the relative references, UI metadata and license. Bundling it in this
repository does not automatically install it into an agent or expose it over
MCP. Use it with this fork's server and matching add-on; the upstream PyPI
release does not have the typed tools it describes.

Adapted from VinhElysia's skill at commit
`a23c7fc4ca0a62ee09f3ee1f0edc0cb11191ceb2`. Source attribution and the original MIT
license are included in the skill directory. The adaptation replaces the source
implementation's tool names, port assumptions and project-specific game recipes.

## Interactive viewport controls

`get_viewport` inspects the view and returns window/area indices.
`set_viewport` selects free orbit or a publication camera, sets pivot/orientation,
and switches shading or overlays. `frame_viewport` centres and fits evaluated
object bounds for free orbit. All three support explicit window/area targeting.
They preserve render camera transforms, object selection and global navigation
preferences. Showing a camera disables camera lock; selecting a named camera is
local to that viewport. Orbit-around-selection preferences may override a fixed
pivot during later user navigation.

Run the disposable integration check with:

```sh
blender --background --factory-startup --python-exit-code 1 \
  --python tests/blender_viewport_smoke.py
```

## Biomolecular benchmark

The [ChimeraX-inspired workflow suite](benchmarks/biomolecular/README.md) runs
presentation checks through MCP in an isolated Blender instance. Its
[evaluation](benchmarks/biomolecular/evaluation.md) distinguishes measured tool
passes from molecular workflows requiring adapters and independent scientific
validation. It does not claim ChimeraX-equivalent surface or analysis results.

## Inspection, export and connection updates

Selected implementations adapted directly from ahujasid/blender-mcp, without
merging its branch: node/API introspection and tracebacks (`0b506e1`), deferred
startup (`79ee92b`), connection flags (`f8f5e59`), export interface (`da34bad`) and
server guidance (`22a982a`). Their original MIT attribution remains in the source.

- `describe_node_type` inspects real node properties/sockets in a disposable tree,
  including mode overrides, availability flags and warnings for invalid overrides.
  `bpy_api_lookup` reads RNA types, properties, functions and operators. These
  read-only calls may retry once on a transport failure. Neither describes an
  arbitrary loaded Molecular Nodes group's interface.
- `execute_blender_code` preserves exception type, message and traceback through
  the socket/tool layers. Short server instructions favor typed tools, reuse of
  known state and verification appropriate to the edit.
- `export_scene` exports GLB/FBX with named descendants, selection or whole-scene
  scope. Unlike the upstream implementation it requires an absolute path and an
  existing directory, restores selection/active object/Object or Edit mode on
  failure too, and stages output before atomic publication. It refuses existing
  files unless `overwrite=true`; non-overwrite publication also protects against
  concurrent writers. No automatic replay after a lost response. Export remains
  synchronous, and molecular identity needs a separate manifest.
- `--host` and `--port` override environment variables, which override defaults.
  Port 8765 and telemetry-off defaults are preserved.
- Add-on startup is deferred until the scene is ready, retries failed starts,
  skips background auto-start, avoids competing listeners and respects manual
  disconnect across file loads. The isolated benchmark starts its listener
  explicitly after choosing its dedicated port.

Install the matching add-on and reload the MCP client for the three new schemas.
The feature smoke test exercises actual Blender RNA, GLB and FBX writers,
selection/edit-mode restoration, failed exports and competing output writers:

```sh
blender --background --factory-startup --python-exit-code 1 \
  --python tests/blender_features_smoke.py
```

Validation on Blender 5.2.1 LTS (2026-09-15): 159 unit tests passed; scene,
viewport and feature smoke tests passed; the isolated FGFR MCP benchmark retained
7 passes, 0 failures and 10 scientific-analysis gaps. The earlier checked-in
benchmark evaluation remains a baseline; this run's raw report is in ignored
`benchmarks/artifacts/biomolecular/report.json`.
