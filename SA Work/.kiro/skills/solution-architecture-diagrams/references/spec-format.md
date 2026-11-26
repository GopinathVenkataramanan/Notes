# Diagram spec format (JSON)

The renderer is `scripts/render_architecture.py`. Coordinates are computed automatically. You describe
the structure, and the renderer handles placement and routing. A complete, approved example is in
`diagrams/specs/03-target-saas-solution-context.json`. The full approved set of 14 is in `diagrams/specs/`.

## Top level

| Key | Required | Meaning |
|---|---|---|
| `title` | yes | Diagram title. Also the default file name, with the ` - Reference` suffix |
| `subtitle` | no | `Diagram NN \| level \| scope \| purpose` |
| `header_right` | no | `[line 1, line 2]` shown top-right, for example the practice and the pack name |
| `file` | no | Output file stem, without `.vsdx` |
| `page_name` | no | Visio page tab name, 31 characters or fewer |
| `zones` | yes | Left-to-right list of ownership zones |
| `trust_boundaries` | no | `[{"between": [zoneA, zoneB], "label": "...", "note": "...", "label_y": 5.6}]`. The zones must be adjacent |
| `flows` | yes | Arrows, drawn in list order. Order matters for routing |
| `steps` | no | `[{"n": 1, "text": "..."}]` for the Dataflow panel |
| `steps_title` | no | Panel title instead of "Dataflow", e.g. "Hand-offs" or "How to read this diagram" for non-flow diagrams |
| `note` | no | One-line footnote under the Dataflow list |
| `ref_legend` | no | Legend text for element IDs, for example "Element ID (doc 13)" |
| `meta` | no | Ordered key/value pairs for the Diagram information block. "Updated" is added automatically. Use `\n` for a second line |

## Zones

```json
{"id": "client", "kind": "client", "title": "Client enterprise", "note": "client-owned and operated",
 "columns": 2, "card_width": 2.25, "groups": [ ... ]}
```

`kind` is one of the following:

| Kind | Appearance |
|---|---|
| `actors` | Grey dashed box with a small caps title, and no group boxes |
| `client` | Green, solid line |
| `vendor` | Blue, dashed line |
| `external` | Purple, dotted line |
| `shared` | Amber, dash-dot-dot line. Joint client / vendor activities |
| `neutral` | Grey dashed, no legend entry |

Other zone settings:
- `columns` is the number of card columns. Use 1 or 2, or 3 at most.
- `card_width` is in inches. It defaults to 2.25, or 2.0 for actors.
- `gap_after` overrides the gap to the next zone. By default it is 0.4 in, 1.1 in at a trust boundary, and
  at least 1.7 in when a labelled flow runs between the two zones (room for the label and its callout).

## Groups (rows)

```json
{"row": 1, "label": "Integration", "id": "client.integration", "cards": [ ... ]}
```

- `row` is the global row index, starting at 0. The same row number lines up across all zones.
- Each zone can have at most one group per row.
- `id` is optional. Flows can start from or target a group, e.g. one arrow per owning team.
- `rows` makes a group span several rows (default 1). Use it for a central system that many systems
  connect to: a tall card lets every spoke run straight across instead of fanning out of one point.

## Cards

```json
{"id": "APIM", "col": 1, "span": 1, "title": "Enterprise API gateway", "sub": "e.g. Azure API Management",
 "ref": "SYS-020", "kind": "integration", "icon": "gateway"}
```

- `id` must be unique across the diagram. Flows use it.
- `col` and `span` set the column position and width in columns.
- `sub` and `ref` are optional.
- In a multi-row group, `subrow` (0-based) places the card on a later row of the group and `rowspan`
  makes it taller (it spans that many rows). Only make a card tall when its flows need it.

**`kind`** sets the icon badge colour:

| Kind | Use for |
|---|---|
| `user` | People |
| `identity` | Identity providers |
| `integration` | Gateways, iPaaS, brokers |
| `app` | SaaS or application components |
| `system` | Enterprise systems of record |
| `data` | Data stores |
| `report` | Reporting and analytics |
| `security` | Security controls |
| `external` | Third parties |
| `ops` | Operations and monitoring |
| `network` | Connectivity |

**`icon`** is a generic glyph:

| Icon | Shows |
|---|---|
| `person` | One person |
| `people` | Several people |
| `shield` | Identity or security |
| `lock` | Encryption or keys |
| `gateway` | API gateway |
| `nodes` | Integration or iPaaS |
| `queue` | Message broker |
| `api` | REST or events |
| `window` | User interface |
| `claims` | Case or record with a tick |
| `doc` | Document |
| `folder` | Files or SFTP |
| `flow` | Workflow |
| `chart` | Reports |
| `pie` | Analytics |
| `db` | Data store |
| `crm` | Customer records |
| `coins` | Finance |
| `server` | Legacy or on-prem |
| `globe` | External or internet service |
| `gear` | Batch or configuration |
| `mail` | Notifications |

## Flows

```json
{"from": "APIM", "to": "API", "step": 5, "style": "sync", "label": "REST API calls (OAuth 2.0)"}
```

- `from` and `to` can be a card id, a zone id or a group id. Using a zone as `from` draws one arrow
  that leaves the top of the zone.
- `style` is `sync` (solid, the default) or `async` (dashed).
- `step` is the callout number. Several flows can share a step. The callout appears on the first one.
- `label` is optional and short. Use `\n` for a second line.

These overrides are for when the automatic result needs fixing:
- `lane` offsets the line in inches. A reverse pair gets ±0.14 automatically.
- `points` is an explicit polyline, `[[x, y], ...]`, in inches from the top-left.
- `callout_at` and `label_at` set an exact centre, `[x, y]`.
- `"callout": false` suppresses the step callout on that flow. Use it on internal links so the
  number sits on the flow the step text describes.
- `via`: `"top"` forces the top corridor (long loops such as a feedback arrow); `null` disables the
  corridor default that applies when `from` is a zone.

## Layout facts (for overrides)

The page is A3 landscape (16.54 × 11.69 in). It grows when the content needs more room. The origin is
top-left, in inches.

| Element | Position or size |
|---|---|
| Header rule | y = 1.1 |
| Corridor for long top routes | y = 1.45 |
| Zone tops | y = 1.75 |
| Row `r` top | y = 2.15 + 1.4·r |
| Group height | 1.2 |
| Card | Group top + 0.33, height 0.75 |
| Column gap | 0.6 |
| Zone gap | 0.4, or 1.1 where there is a trust boundary |

Run `render_architecture.py <spec> --layout` to print every zone and card box, plus the routing
channels.

The router uses these channels:
- vertical channels in column gaps and zone gaps
- horizontal gutters between rows
- the top corridor

Flows that share a source card (or target card) get parallel lanes automatically, so a fan-out never
draws two lines on top of each other. It picks the route that crosses no cards and is shortest, with the fewest bends and the least overlap
with other flows. When it can't avoid a card, it prints `WARN flow A -> B crosses N card(s)`. Fix that
by realigning rows or columns first. Use `points` only as a last resort.
