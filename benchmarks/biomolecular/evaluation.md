# Biomolecular evaluation — 2026-09-15

**7 executable workflows passed; 0 failed; 10 molecular workflows remain
unimplemented benchmark gates.** Tested Blender 5.2.1 LTS with the
Blender MCP fork at `73324b4` and 45 exposed tools. Fixture
and implementation hashes, numeric evidence and individual call timings are in
[evaluation.json](evaluation.json).

This evaluates a deterministic MCP client driving a prepared FGFR4/mb7 scene,
not an agent's autonomous scientific judgment. No ChimeraX runtime was used;
its documented workflows provide the requirements. The ten gaps were reviewed
against the current interface and were **not executed as scientific tests**.
A skill or arbitrary Python could implement some workflows, but that capability
has not been established by these results.

Table 1. Results for one prepared FGFR4/mb7 scene. Pass/fail applies to executed
assertions; gap denotes a molecular workflow that was not exercised. Call counts
include independent read-only observation probes.

| Workflow | Result | MCP calls in case |
| --- | --- | ---: |
| Inspect molecular display objects | pass | 3 |
| Set receptor surface colour | pass | 3 |
| Colour cartoon by a numeric residue attribute | pass | 2 |
| Save and restore a named camera | pass | 4 |
| Fit the receptor/binder in the render camera | pass | 3 |
| Centre an interactive molecular view | pass | 5 |
| Render and retrieve a publication still | pass | 10 |
| Import and select atoms | gap | 0 |
| Choose assembly and alternate conformations | gap | 0 |
| Build molecular representations | gap | 0 |
| Compute a solvent-excluded surface | gap | 0 |
| Measure ligand contacts | gap | 0 |
| Identify hydrogen bonds | gap | 0 |
| Align structures | gap | 0 |
| Colour by electrostatic potential | gap | 0 |
| Display and fit density maps | gap | 0 |
| Render molecular motion | gap | 0 |

## Measured evidence

- Every one of 6,332 cartoon vertices matches the
  independent residue gradient calculation; maximum linear-colour error
  `2.91e-08`.
- All 16 receptor/binder bound corners fit inside the orthographic frame.
  Named camera restoration meets the `1e-5` tolerance.
- Free orbit centres on the joint world bounds. Render camera and selection
  remain unchanged. Mesh vertex hashes and object world transforms are unchanged
  across the complete run.
- A 512×512 RGBA render completed. The retrieved MCP image has
  72,792 nontransparent pixels and **exactly matches
  the renderer's decoded pixels**. Live render settings were preserved.
- Render submission took 0.26s; completion and retrieval
  took 4.90s total on this machine. These timings are
  observations, not hardware-independent thresholds. The image was inspected;
  no pixel-equivalence claim to ChimeraX is made.

## Interpretation

The generic presentation interface works for an already prepared molecular
scene. The fixture's surface, cartoon and residue attributes came from the
external molecular-animation builder; they do not demonstrate molecular import,
selection or surface computation through Blender MCP.

The scientific gaps are substantial. ChimeraX's
[surface command](https://www.cgl.ucsf.edu/chimerax/docs/user/commands/surface.html)
explicitly supports solvent-excluded surfaces with a probe-radius model.
The present Molecular Nodes surface was not benchmarked against that geometry.
Its [hydrogen-bond command](https://www.cgl.ucsf.edu/chimerax/docs/user/commands/hbonds.html)
uses typing and geometry, so drawing lines between nearby atoms would not fill
that gap. Likewise, a generic colour ramp cannot establish calculated
[electrostatic potential](https://www.cgl.ucsf.edu/chimerax/docs/user/tutorials/binding-sites.html).

## Recommended skill and MCP boundary

1. **Keep `blender-mcp` and its existing skill for presentation.** It should own
   camera, viewport, material, render-job and image-display operations. Avoid
   adding atom typing or simulation chemistry to the generic Blender add-on.
2. **Add a molecular-animation skill in the molecular-animation project.** It
   should preserve source checksums, assembly/alternate-state choices, atom IDs,
   units, missing coordinates, representations and the difference between
   experimental structures, MD frames and illustrative animation. It should
   route to existing validated tools; instructions alone do not fill algorithmic
   gaps.
3. **Reuse the current PyMOL MCP for supported molecular queries.** Source
   inspection confirms typed chain/count/residue/gap queries, `contacts` and
   `measure`. Its `contacts` returns nearby residues, not an atom-pair hydrogen
   bond oracle, so use its actual contract. Cross-backend identity and coordinate
   checks still need tests; this run did not exercise PyMOL.
4. **Add a small molecular adapter when native Blender molecular editing is
   needed.** Prefer Molecular Nodes' existing `Molecule`/MDAnalysis data model
   over a second independent atom store. Its documented API already covers
   [structure loading, selections and styling](https://bradyajohnston.github.io/MolecularNodes/api/reference/Molecule.html)
   and [trajectory playback](https://bradyajohnston.github.io/MolecularNodes/api/trajectories.html).
   These are candidate backend capabilities, not results from this benchmark.
   The adapter can live with molecular-animation and expose MCP tools if a
   persistent interactive molecular state is useful. No new MCP was installed
   or created by this evaluation.

The first adapter milestone should expose `load_structure`, `select_atoms`,
`get_atom_table` and `set_representation`, with stable IDs and coordinate units.
Benchmark these on 2BBV and a deliberately small alternate/insertion-code
fixture. Next add 2HYY binding-site measurements with explicit numerical
references. Evaluate a declared SES backend, hydrogen-bond method, potential/map
backend and MD playback separately; do not bundle these scientific claims into
one visual pass/fail score.

## Limits and next fixtures

This run covers one prepared protein/protein complex, one material network and
one image size. It does not test nucleic acids, glycans, ligands, biological
assembly generation, density/EM grids, MD topology, map interpolation, rendering
movies, full session round-trips or huge structures. Add those fixtures as each
molecular adapter is implemented. Compare visual quality against licensed,
reproducible reference renders only after representation semantics are matched.

Benchmark image-assertion regression checks and the existing unit suite passed: **132 tests**.
