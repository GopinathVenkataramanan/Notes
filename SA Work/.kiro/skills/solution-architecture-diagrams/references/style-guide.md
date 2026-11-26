# Style guide and review checklist

This guide is based on the Microsoft Well-Architected Framework,
[Architecture design diagrams](https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams).
The layout follows Azure Architecture Center reference architectures, as described on the
[Azure icons page](https://learn.microsoft.com/azure/architecture/icons/).

## Conventions the renderer applies

| Convention | Source | How it is drawn |
|---|---|---|
| Explicit boundary, so scope is never inferred | WAF: context diagram | Colour plus line pattern for each ownership zone. Red dash-dot trust boundary |
| Generic shapes for external systems, not product logos | WAF: context diagram, icon terms | White glyphs on coloured badges. Product names appear only as "e.g." text |
| Directional, single-headed arrows from the initiator | WAF: use directional arrows, avoid bidirectional arrows | Two offset flows for two-way traffic |
| Label lines when the meaning isn't obvious | WAF: label everything clearly | White-backed labels with the protocol or pattern |
| Consistent colours, line weights and arrowheads | WAF: maintain consistency | Fixed palette and weights in the renderer |
| Legend for line and border meanings | WAF: provide a legend | Built automatically from what the diagram uses |
| Colour never used alone | WAF: design for accessibility | Each zone kind and flow style also has its own line pattern |
| Metadata: title, description, date, author, version, references | WAF: include metadata | Header, subtitle and the Diagram information block |
| Numbered dataflow | Azure Architecture Center articles | Blue numbered callouts, with a Dataflow list underneath |
| Source files under version control | WAF: version control | The spec JSON sits next to the Mermaid source |

**Palette:**
- Ink #201F1E and #605E5C. Accent Azure blue #0078D4 and #004E8C.
- Client zone: green #107C10. Vendor zone: blue #0078D4. External zone: purple #6B4F9E.
- Trust boundary: red #C50F1F.
- Font: Calibri. Titles 0.27 in, card titles 0.118 in, labels 0.088 in.

## Review checklist (inspect the PNG from Visio)

**Text**
- [ ] Every card shows readable title, sub and ID lines. No tiny boxes and no clipped text.
- [ ] No label overlaps a card, a callout or another label.

**Flows**
- [ ] Every arrow has exactly one head, pointing from the initiator.
- [ ] Two-way traffic is drawn as two separate flows.
- [ ] No line passes through a card. Lines may cross group or zone borders.
- [ ] Each numbered callout sits on its own flow and not on a boundary line. Numbers increase along
      the reading path.

**Layout**
- [ ] Cross-boundary flows run straight across aligned rows wherever possible.
- [ ] The trust boundary label is clear of the flows that cross it.

**Content**
- [ ] The Dataflow text matches the arrows. Each step cites a protocol, pattern or standard where
      relevant.
- [ ] The legend lists only what the diagram uses.
- [ ] The info block is complete, with version, owner, classification and source.

**Checks**
- [ ] `validate_vsdx.py` reports 0 errors and 0 warnings. The renderer printed no WARN lines.

If any item fails, fix it in this order:
1. Change the spec structure: rows, columns, zone order or flow order.
2. Adjust a `lane`.
3. As a last resort, use a `points`, `callout_at` or `label_at` override.
