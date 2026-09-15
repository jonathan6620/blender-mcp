# ChimeraX-inspired biomolecular benchmark

This suite evaluates the **typed Blender MCP workflow**, using tasks derived
from the [ChimeraX Quick Start](https://www.cgl.ucsf.edu/chimerax/docs/quickstart/index.html),
[protein–ligand binding-site tutorial](https://www.cgl.ucsf.edu/chimerax/docs/user/tutorials/binding-sites.html)
and linked command documentation. Test descriptions are original paraphrases;
no ChimeraX program, screenshots or documentation copies are bundled.

[Cases](cases.json) define acceptance criteria and source URLs.
[Source provenance](sources.json) records document hashes and retrieval dates.
[Evaluation](evaluation.md) reports the measured results and architecture recommendation.

## Scope and scoring

There are **17 cases**: seven executable presentation tests and ten molecular
workflow review gates. `pass` means the executable assertions passed; `fail`
means a tested workflow failed; `gap` means no validated benchmark adapter exists
for that molecular workflow. A gap is **not a passed test or proof that Blender
cannot implement it**. Review gates are explicitly marked in `cases.json`;
implement scientific fixtures/oracles before converting them into executable cases.
Do not simply mark them passing when a similarly named tool appears.

This is a first workflow-coverage suite, not the full ChimeraX test suite, a
ChimeraX runtime comparison, a scientific-equivalence claim or a visual-quality
score. It does not assess whether an agent independently chooses correct calls:
the runner is deterministic, with operation recipes written for this fork.

The prepared FGFR4/mb7 fixture supplies surface/cartoon geometry and a numeric
residue attribute. These are **external prerequisites**, so their presence does
not establish that Blender MCP can import molecular structures, calculate a
solvent-excluded surface or preserve complete atom identities.

## Run

Use a GUI-capable Blender installation and this checkout's Python environment.
The normal MCP dependencies are sufficient; the runner has no new package
requirements. Prepare the FGFR4 fixture with the existing molecular-animation
project (`scripts/fetch_fgfr4.py`, then `scripts/build_fgfr4.py`). The accepted
fixture has 41,206 receptor mesh vertices and 6,332 binder mesh vertices,
from 7TYD chains A/B; the exact `.blend` SHA-256 is recorded on every run.

```sh
uv sync --frozen
uv run --frozen python benchmarks/biomolecular/run.py \
  --blender /Applications/Blender.app/Contents/MacOS/Blender \
  --fixture ../molecular-animation/builds/fgfr4/fgfr4.blend
```

`--port` defaults to **8876**; it must be unused. The runner starts a separate
Blender GUI process with factory preferences, verifies a unique fixture marker
before mutation, and terminates only that child afterward. It does not connect
to the normal 8765 workspace listener. GUI access is needed because the add-on's
socket dispatcher runs through Blender's main-loop timer. The startup shim
suppresses automatic listening until the isolated port is selected.

`--output` defaults to ignored `benchmarks/artifacts/biomolecular/`. It contains:

- `report.json`: case status, numeric evidence, tool-call timing, implementation
  hashes, tool inventory and geometry invariance.
- `fgfr4.png`: renderer output, 512×512 RGBA.
- `mcp_preview.png`: image retrieved through MCP, decoded pixel equality checked.
- `blender.log`: isolated process output.

The run exits nonzero on a failed executable case or a setup/invariance failure.
Explicit review gaps do not make presentation regressions fail. Full logs may
contain local file paths; the committed evaluation summary excludes those paths.
Rerunning intentionally replaces files in the chosen output directory.

## What is actually checked

- Scene and object tools identify both named display meshes and exact counts.
- Material edits produce the independently computed linear RGB values.
- Every binder vertex is checked against an independent residue colour ramp.
- Named camera restore matches matrix, scale and shift within tolerance.
- Framing projects all mesh-bound corners inside the image and in front of the camera.
- Orbit framing uses the world-bound centre while preserving render camera and selection.
- Background rendering preserves live settings, finishes, returns an MCP image,
  has nonempty transparent/opaque regions, and preserves decoded output pixels.
- Vertex coordinate hashes and world matrices remain unchanged across the suite.

Read-only Python probes provide independent observations where no typed query
exposes the required data. They do not perform the operations being scored.
A passing render is inspected separately; the fixture has no pixel-aligned
ChimeraX reference image. Render time is recorded as an observation, not a
portable performance threshold.

## Extending the molecular cases

Use 2BBV for the Quick Start's protein/nucleic-acid selection patterns and 2HYY
for the binding-site tutorial when adding their adapters. These datasets were
**not executed in this initial run**. Add source checksums, explicit atom IDs,
alternate/insertion-code cases and numerical reference results before scoring.
Use independently known transforms for alignment, a typed donor/acceptor
fixture for hydrogen bonds, an analytic grid for map registration and a short
known trajectory for frame/time tests. Surface equivalence needs an independent
SES implementation and declared radii/probe settings, not just a screenshot.
