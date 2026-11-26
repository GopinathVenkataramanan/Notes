# Architect's pass: from flowchart to architecture diagram

A Mermaid flowchart records *what connects to what*. An architecture diagram must also answer:

- **Who owns what?** Show boundaries.
- **Where does trust change?** Show the trust boundary.
- **Who starts each interaction?** Show arrow direction.
- **How does each interaction happen?** Show the protocol or pattern.
- **In what order do things happen?** Show numbered steps.

Work through these steps in order.

## 1. Pick the diagram type and level

Name the type in the subtitle, for example `Diagram 03 | L1 system context`. Use the level defined in
reference3 and pack doc 01:

| Type | Level | Shows | Leave out |
|---|---|---|---|
| Context | L1 | Actors, the system boundary, and external and enterprise systems | Internal design |
| Application landscape / integration / security / data migration / environment | L2 | Logical components, patterns, protocols | Low-level configuration |
| Responsibility / decommissioning | Conceptual | Ownership and transition stages | Technology detail |

Layer diagrams instead of overloading one. If the Mermaid mixes levels, keep the level the title
promises, and note what belongs in a separate diagram.

## 2. Draw boundaries (zones)

- Every element sits in exactly one ownership zone:
  - `actors` for people and channels
  - `client` for client-owned systems
  - `vendor` for SaaS or vendor-managed systems
  - `external` for third parties and government services
  - `neutral` for anything else
- Mermaid `subgraph`s usually map to zones or groups. Mermaid nodes outside any subgraph are usually
  actors or external parties.
- Order zones left to right in the direction of the main flow: actors → client → vendor, or
  actors → vendor → client.
- Add a `trust_boundary` wherever data crosses an ownership or network boundary, such as client↔vendor
  or client↔external. Name the connectivity, for example "Internet or private connectivity, TLS 1.2+,
  IP allowlisting".

## 3. Group by capability (rows)

Inside a zone, cluster cards into labelled capability groups. Typical groups are:

- Identity and access
- Integration
- Enterprise applications
- Data and analytics
- Experience
- API and core services
- Business services
- Data and reporting

**Align rows across zones** so that the main cross-boundary flows run straight across. For example:

- the identity provider sits in the same row as the SaaS UI
- the API gateway sits in the same row as the SaaS APIs
- enterprise reporting sits in the same row as SaaS reporting

Row alignment is the main driver of a clean diagram. Spend time on it.

When one system talks to many (a legacy application, a WBS, an estimate), make it a tall card that spans
the rows of its partners (`rows` on the group, `rowspan` on the card). Every spoke then runs straight
across. Where many items share an owner, label the group with the owner and draw one flow from the
group instead of one per card.

Within a row, place the card that talks across the boundary in the column nearest that boundary. For
example, the API gateway goes in the right-hand column of the client zone when the vendor zone is to
the right.

## 4. Correct the architecture, citing standards

Do not reproduce anti-patterns from the source. Apply the client's standards and say so in the report
and in the step text:

- **No point-to-point integration (EAS-P03).** Route enterprise systems through the integration
  platform and API gateway.
- **No direct database access to the SaaS (EAS-I05).** Show an API, event or bulk import layer.
- **Identity:** federate through the enterprise identity provider (SEC-001..006). Use SSO with SAML or
  OIDC, and SCIM provisioning.
- **Data residency (SAR-003)** goes on vendor-managed data stores.

Add a component only when the standard requires it, for example "SaaS APIs and events". Never invent
business scope.

## 5. Make every flow one-way and specific

- The arrow points from the **initiator** to the **dependency**.
- For two-way traffic, use two flows:
  - a request flow with `style: sync`
  - a reverse flow with `style: async` for events, webhooks and callbacks

  The renderer offsets the pair automatically. Never use double-headed arrows. A Mermaid `<-->` always
  becomes two flows, or one flow with a clear initiator.
- Label any flow whose purpose isn't obvious, using the protocol or pattern. Examples:
  - "SAML 2.0 / OIDC tokens, SCIM provisioning"
  - "REST API calls (OAuth 2.0)"
  - "Webhooks and events"
  - "Scheduled data feed"
  - "SFTP batch file"
- Keep labels to two short lines.
- Use `async` (dashed) for events, queues, webhooks, batch and scheduled feeds. Use `sync` (solid) for
  request/response.
- A flow can start from a zone, for example `"from": "users"` when every actor in that zone uses the
  same channel. This avoids repeated arrows.

## 6. Number the story

- Assign `step` numbers in the order a reader should follow, usually the order of the user journey
  and then the data path. A context diagram typically has 5 to 10 steps.
- Several flows can share one step, such as internal fan-out. The callout appears only on the first
  flow of that step.
- Write one `steps` sentence per number, under 120 characters:
  - present tense, active voice
  - name the protocol or pattern
  - cite the standard where one applies

## 7. Label cards like a register

Each card has three parts:

- **title:** a generic capability name, such as "Enterprise API gateway"
- **sub:** a short qualifier, or an example product with "e.g.", such as "e.g. Azure API Management"
- **ref:** the element ID from the register, such as SYS-004

Use generic names for external systems, and keep product names as "e.g." examples. If an ID is
unknown, omit `ref` rather than inventing one, and mention the gap in your report.

## 8. Add metadata and notes

- The `meta` block holds Diagram, Owner, Version, Classification, Source and Style. Updated is added
  automatically.
- The `note` holds the diagram's status and assumptions, for example "Client-level conceptual view for
  vendor validation".
- Where the pack uses example data, keep the "(example)" markers.
