---
name: solution-architecture-diagrams
description: Convert plain Mermaid flowcharts (or any rough diagram description) into polished, senior-solution-architect Visio architecture diagrams in Microsoft reference-architecture style (explicit boundaries, trust boundary, icon cards, one-way labelled flows, numbered dataflow, legend, diagram information block). Use whenever a Mermaid diagram in diagrams/mermaids/ should become a "reference", "polished" or "architecture" diagram, or when a new context, integration, security, data, environment or transition diagram is needed in the same style.
metadata:
  author: Client Solution Architect
  version: "1.0"
---

# Solution architecture diagrams (reference style)

Turns a plain Mermaid flowchart into a diagram that reads like a Microsoft Azure Architecture Center
reference architecture, drawn the way a senior solution architect would draw it. The output is a Visio
`.vsdx` file plus an SVG preview, built from a JSON spec by `scripts/render_architecture.py`.

The approved set is the 14 specs in `diagrams/specs/` (`01-` to `10-`, `e1-` to `e4-`), built into
`diagrams/architecture-visio/` plus a combined pack. Start a new diagram from the closest one and match its
look and its level of care. `03-target-saas-solution-context.json` is the canonical context example.

Also read the workspace steering file `vsdx-generation` (Visio pitfalls) before changing the renderer.

## Workflow

1. **Read the source and its context.** Read the Mermaid file. Also read what it describes. In this
   workspace, that means the Client SA Discovery Pack (`Client SA Discovery Pack/`), especially:
   - 02 Enterprise Architecture Standards
   - 04 Security Architecture Requirements
   - 13 Architecture Element Register (SYS / INT / DATA / ENV IDs)
   - 14 Review Gates

   Element IDs, standards and requirement IDs belong on the diagram.
2. **Apply the architect's pass.** Follow `references/architect-rules.md` before you lay anything out.
   This is the part that matters most. Do not transcribe the Mermaid as is. Decide the boundaries,
   groups, flow direction and numbered steps. Record each deliberate change from the source (for example,
   "CRM now connects via the integration platform per EAS-P03"), so you can report it.
3. **Write the spec.** Save it to `diagrams/specs/<kebab-name>.json`. The format is in
   `references/spec-format.md`. Start from the worked example rather than from a blank file.
4. **Build and review.** From the workspace root, run:
   ```
   powershell -NoProfile -ExecutionPolicy Bypass -STA -File .kiro\skills\solution-architecture-diagrams\scripts\build_and_review.ps1 -Spec diagrams\specs\<name>.json
   ```
   The script renders the diagram, runs `tools/validate_vsdx.py` and exports a PNG to
   `%TEMP%\arch_review\`. Visio produces the PNG when it is installed, so the PNG shows what users will
   actually see. Open the PNG and inspect it.
   For a whole set, use `scripts/build_set.ps1 -Specs diagrams\specs\*.json -Out diagrams\architecture-visio
   -Combined "SaaS Replacement Architecture Pack"`. It names files `<diagram no> <title>.vsdx`, validates
   every file and exports one PNG per diagram to `%TEMP%\arch_review\set\`. Use `-NoPng` for fast layout
   passes. Inspect every PNG.
5. **Fix and repeat.** Work through the review checklist in `references/style-guide.md`. Fix problems
   in the spec, not in the `.vsdx`. Use `--layout` on the renderer to print element coordinates. Use
   `points`, `callout_at` and `label_at` overrides only when the automatic router cannot produce a
   clean result.
6. **Report.** Tell the user:
   - the output path
   - the validator result
   - that you checked a Visio export
   - the architectural changes you made relative to the source, with the standard behind each one

## Non-negotiables

- The validator must report 0 errors and 0 warnings. The only accepted gaps are the optional theme
  part and its relationship.
- Do not accept an SVG preview as proof. It does not show Visio-only defects. For example, unreadable
  second lines of text appear only in the Visio export. If Visio is unavailable, say so.
- The renderer must print no `WARN flow ... crosses N card(s)` lines. Any such warning is a defect.
- Never hand-edit a generated `.vsdx`. Never overwrite the plain conversion from
  `tools/build_mermaid_vsdx.py`. Reference diagrams use the ` - Reference` suffix.
- Keep the Mermaid file as the business source. The spec is the architecture view of it.
- If the output file is locked (it is open in Visio), ask the user to close it. Do not kill Visio.

## Files

| Path | Purpose |
|---|---|
| `scripts/render_architecture.py` | Spec to `.vsdx` and SVG. Handles layout, orthogonal routing, callouts, labels, legend and the info block |
| `scripts/build_set.ps1` | Render a whole set (numbered names, combined multi-page pack), validate all, export PNGs |
| `scripts/export_visio_png.ps1` | Helper: one Visio export in a child process (so a hung Visio can be timed out) |
| `scripts/build_and_review.ps1` | Render, validate and export a PNG through Visio (falls back to Edge). Exits 1 if validation fails |
| `references/architect-rules.md` | How a senior SA turns a flowchart into an architecture diagram |
| `references/spec-format.md` | JSON spec reference: zones, groups, cards, flows, steps, meta, icons and kinds |
| `references/style-guide.md` | Visual conventions (Microsoft WAF guidance) and the review checklist |
| `diagrams/specs/*.json` | Approved specs for the 14 discovery diagrams (worked examples) |
