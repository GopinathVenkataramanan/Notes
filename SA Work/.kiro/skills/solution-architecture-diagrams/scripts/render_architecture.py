"""Render a reference-style architecture diagram (Visio .vsdx + SVG preview) from a JSON spec.

Usage:
  python render_architecture.py <spec.json> [--out DIR] [--layout]
    --out     output folder (default: diagrams/mermaid-visio under the workspace root)
    --layout  print card / zone coordinates (inches, top-left origin) to help tune "via" waypoints

The spec format is documented in ../references/spec-format.md; worked example: diagrams/specs/target-saas-solution-context.json.
Style follows Microsoft Well-Architected "Architecture design diagrams" guidance
(https://learn.microsoft.com/azure/well-architected/architect-role/design-diagrams) and the Azure
Architecture Center layout: explicit boundaries, generic icons, one-way arrows from the initiator, labelled
lines, numbered dataflow, a legend pairing colour with pattern, and a diagram information block.
Stdlib only, Python 3.12+. Packaging reuses tools/build_vsdx.py so output passes tools/validate_vsdx.py.
"""
import datetime as dt
import json
import math
import os
import sys
from xml.sax.saxutils import escape


def _find_root(start):
    d = os.path.abspath(start)
    while True:
        if os.path.isfile(os.path.join(d, "tools", "build_vsdx.py")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            raise SystemExit("Cannot find tools/build_vsdx.py above " + start)
        d = parent


ROOT = _find_root(os.getcwd() if os.path.isfile(os.path.join(os.getcwd(), "tools", "build_vsdx.py"))
                  else os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from build_mermaid_vsdx import write_vsdx  # noqa: E402  (package skeleton that passes validate_vsdx.py)
from build_vsdx import STYLE, NS  # noqa: E402

OUT_DIR = os.path.join(ROOT, "diagrams", "mermaid-visio")
PW, PH = 16.54, 11.69  # A3 landscape, inches (grown automatically when content needs more room)

INK, INK2, INK3 = "#201F1E", "#605E5C", "#8A8886"
AZ, AZ_DARK = "#0078D4", "#004E8C"
LINE = "#3B3A39"
CLIENT_FILL, CLIENT_LINE, CLIENT_INK = "#F3F9F1", "#107C10", "#0B5A0B"
VENDOR_FILL, VENDOR_LINE, VENDOR_INK = "#EFF6FC", "#0078D4", "#004E8C"
GROUP_LINE = "#D2D0CE"
TRUST = "#C50F1F"
BADGE = {"user": "#5C6B7A", "identity": "#5C2D91", "integration": "#0078D4", "app": "#00809D",
         "system": "#486991", "data": "#B5830A", "report": "#C55A11", "security": "#A4262C",
         "external": "#6B4F9E", "ops": "#3A7D44", "network": "#2B579A"}
ZONE_STYLE = {  # fill, line, ink, dash, legend text
    "client": ("#F3F9F1", "#107C10", "#0B5A0B", None, "Client-owned boundary"),
    "vendor": ("#EFF6FC", "#0078D4", "#004E8C", "dash", "Vendor-managed boundary"),
    "external": ("#F7F4FB", "#6B4F9E", "#4B3575", "dot", "External party boundary"),
    "shared": ("#FFF9EB", "#B5830A", "#7A5800", "dashdotdot", "Shared client / vendor boundary"),
    "neutral": ("#FAFAFA", "#8A8886", "#3B3A39", "dash", None),
    "actors": ("#FAFAFA", "#8A8886", "#605E5C", "dash", None),
}


# ----------------------------------------------------------------- item model (top-left inches)
class Canvas:
    def __init__(self):
        self.items = []

    def box(self, x, y, w, h, fill=None, line=None, lw=0.01, dash=None, rnd=0.0, runs=None, ha="l", va="m",
            margins=(0.08, 0.08, 0.05, 0.05), geom="rect", angle=0.0):
        self.items.append(dict(t="box", x=x, y=y, w=w, h=h, fill=fill, line=line, lw=lw, dash=dash, rnd=rnd,
                               runs=runs or [], ha=ha, va=va, m=margins, geom=geom, angle=angle))

    def text(self, x, y, w, h, s, size=0.11, color=INK, bold=False, ha="l", va="m", fill=None, angle=0.0):
        self.box(x, y, w, h, fill=fill, runs=[(s, size, color, bold)], ha=ha, va=va, margins=(0.02, 0.02, 0.0, 0.0),
                 angle=angle)

    def glyph(self, x, y, s, sections, color="#FFFFFF", lw=0.018):
        self.items.append(dict(t="glyph", x=x, y=y, w=s, h=s, sections=sections, color=color, lw=lw))

    def line(self, pts, dash=None, color=LINE, lw=0.0139, end=True, begin=False):
        self.items.append(dict(t="line", pts=pts, dash=dash, color=color, lw=lw, end=end, begin=begin))


# ----------------------------------------------------------------- generic icon glyphs (unit box 0..1)
def arc(cx, cy, rx, ry, a0, a1, n=18):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy - ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def E(cx, cy, rx, ry, fill=True):
    return dict(k="ell", cx=cx, cy=cy, rx=rx, ry=ry, fill=fill)


def P(pts, closed=True, fill=True):
    return dict(k="poly", pts=pts, closed=closed, fill=fill)


def g_person():
    return [E(0.5, 0.28, 0.17, 0.17), P(arc(0.5, 0.98, 0.36, 0.42, 180, 0) + [(0.14, 0.98)])]


def g_people():
    return [E(0.33, 0.3, 0.13, 0.13), P(arc(0.33, 0.9, 0.26, 0.32, 180, 0)),
            E(0.7, 0.36, 0.12, 0.12), P(arc(0.7, 0.95, 0.24, 0.3, 180, 0))]


def g_shield():
    return [P([(0.5, 0.0), (0.92, 0.16), (0.86, 0.6), (0.5, 1.0), (0.14, 0.6), (0.08, 0.16)]),
            P([(0.3, 0.5), (0.45, 0.66), (0.72, 0.34)], closed=False, fill=False)]


def g_gateway():
    hexa = [(0.5 + 0.48 * math.cos(math.radians(a)), 0.5 + 0.48 * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    return [P(hexa, fill=False), P([(0.38, 0.32), (0.22, 0.5), (0.38, 0.68)], closed=False, fill=False),
            P([(0.62, 0.32), (0.78, 0.5), (0.62, 0.68)], closed=False, fill=False)]


def g_nodes():
    return [P([(0.2, 0.78), (0.5, 0.22), (0.8, 0.78), (0.2, 0.78)], closed=False, fill=False),
            E(0.5, 0.2, 0.15, 0.15), E(0.2, 0.78, 0.15, 0.15), E(0.8, 0.78, 0.15, 0.15)]


def g_window():
    return [P([(0.0, 0.1), (1.0, 0.1), (1.0, 0.9), (0.0, 0.9)], fill=False),
            P([(0.0, 0.1), (1.0, 0.1), (1.0, 0.32), (0.0, 0.32)]),
            P([(0.15, 0.5), (0.85, 0.5)], closed=False, fill=False), P([(0.15, 0.7), (0.6, 0.7)], closed=False, fill=False)]


def g_page(lines=True, check=False):
    s = [P([(0.15, 0.0), (0.65, 0.0), (0.88, 0.23), (0.88, 1.0), (0.15, 1.0)], fill=False),
         P([(0.65, 0.0), (0.65, 0.23), (0.88, 0.23)], closed=False, fill=False)]
    if lines:
        s += [P([(0.3, 0.45), (0.73, 0.45)], closed=False, fill=False), P([(0.3, 0.62), (0.73, 0.62)], closed=False, fill=False)]
    if check:
        s += [P([(0.3, 0.8), (0.42, 0.9), (0.65, 0.72)], closed=False, fill=False)]
    return s


def g_flow():
    return [P([(0.0, 0.0), (0.3, 0.0), (0.3, 0.3), (0.0, 0.3)]), P([(0.7, 0.35), (1.0, 0.35), (1.0, 0.65), (0.7, 0.65)]),
            P([(0.0, 0.7), (0.3, 0.7), (0.3, 1.0), (0.0, 1.0)]),
            P([(0.3, 0.15), (0.5, 0.15), (0.5, 0.85), (0.3, 0.85)], closed=False, fill=False),
            P([(0.5, 0.5), (0.7, 0.5)], closed=False, fill=False)]


def g_chart():
    return [P([(0.08, 0.6), (0.3, 0.6), (0.3, 0.92), (0.08, 0.92)]), P([(0.39, 0.3), (0.61, 0.3), (0.61, 0.92), (0.39, 0.92)]),
            P([(0.7, 0.05), (0.92, 0.05), (0.92, 0.92), (0.7, 0.92)]), P([(0.0, 0.98), (1.0, 0.98)], closed=False, fill=False)]


def g_pie():
    return [E(0.5, 0.5, 0.46, 0.46, fill=False), P([(0.5, 0.5)] + arc(0.5, 0.5, 0.46, 0.46, 90, 0) + [(0.5, 0.5)])]


def g_db():
    body = [(0.08, 0.18)] + arc(0.5, 0.82, 0.42, 0.14, 180, 360) + [(0.92, 0.18)]
    return [P(body, closed=False, fill=False), E(0.5, 0.18, 0.42, 0.14, fill=False),
            P(arc(0.5, 0.5, 0.42, 0.14, 180, 360), closed=False, fill=False)]


def g_api():
    return [P([(0.3, 0.2), (0.02, 0.5), (0.3, 0.8)], closed=False, fill=False),
            P([(0.7, 0.2), (0.98, 0.5), (0.7, 0.8)], closed=False, fill=False),
            P([(0.58, 0.12), (0.42, 0.88)], closed=False, fill=False)]


def g_crm():
    return [P([(0.0, 0.12), (1.0, 0.12), (1.0, 0.88), (0.0, 0.88)], fill=False), E(0.3, 0.4, 0.1, 0.1),
            P(arc(0.3, 0.76, 0.17, 0.2, 180, 0)), P([(0.55, 0.38), (0.86, 0.38)], closed=False, fill=False),
            P([(0.55, 0.6), (0.86, 0.6)], closed=False, fill=False)]


def g_coins():
    return [E(0.5, 0.74, 0.42, 0.15, fill=False), E(0.5, 0.5, 0.42, 0.15, fill=False), E(0.5, 0.26, 0.42, 0.15)]


def g_queue():
    return [P([(0.0, 0.15), (0.72, 0.15), (0.72, 0.35), (0.0, 0.35)]), P([(0.0, 0.42), (0.72, 0.42), (0.72, 0.62), (0.0, 0.62)]),
            P([(0.0, 0.69), (0.72, 0.69), (0.72, 0.89), (0.0, 0.89)]),
            P([(0.82, 0.3), (1.0, 0.52), (0.82, 0.74)], closed=False, fill=False)]


def g_globe():
    return [E(0.5, 0.5, 0.46, 0.46, fill=False), E(0.5, 0.5, 0.2, 0.46, fill=False),
            P([(0.06, 0.5), (0.94, 0.5)], closed=False, fill=False)]


def g_server():
    return [P([(0.08, 0.05), (0.92, 0.05), (0.92, 0.45), (0.08, 0.45)], fill=False),
            P([(0.08, 0.55), (0.92, 0.55), (0.92, 0.95), (0.08, 0.95)], fill=False),
            E(0.25, 0.25, 0.06, 0.06), E(0.25, 0.75, 0.06, 0.06)]


def g_lock():
    return [P([(0.15, 0.45), (0.85, 0.45), (0.85, 1.0), (0.15, 1.0)]),
            P(arc(0.5, 0.45, 0.24, 0.32, 180, 0), closed=False, fill=False)]


def g_gear():
    s = [E(0.5, 0.5, 0.3, 0.3, fill=False), E(0.5, 0.5, 0.1, 0.1)]
    for a in range(0, 360, 45):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        s.append(P([(0.5 + 0.3 * ca, 0.5 + 0.3 * sa), (0.5 + 0.47 * ca, 0.5 + 0.47 * sa)], closed=False, fill=False))
    return s


def g_folder():
    return [P([(0.0, 0.2), (0.38, 0.2), (0.48, 0.32), (1.0, 0.32), (1.0, 0.9), (0.0, 0.9)], fill=False),
            P([(0.0, 0.45), (1.0, 0.45)], closed=False, fill=False)]


def g_mail():
    return [P([(0.0, 0.18), (1.0, 0.18), (1.0, 0.82), (0.0, 0.82)], fill=False),
            P([(0.0, 0.18), (0.5, 0.55), (1.0, 0.18)], closed=False, fill=False)]


GLYPHS = {"person": g_person, "people": g_people, "shield": g_shield, "gateway": g_gateway, "nodes": g_nodes,
          "window": g_window, "claims": lambda: g_page(check=True), "doc": g_page, "flow": g_flow, "chart": g_chart,
          "pie": g_pie, "db": g_db, "api": g_api, "crm": g_crm, "coins": g_coins, "queue": g_queue, "globe": g_globe,
          "server": g_server, "lock": g_lock, "gear": g_gear, "folder": g_folder, "mail": g_mail}


# ----------------------------------------------------------------- drawing primitives
CARD_H, GROUP_H, ROW_PITCH = 0.75, 1.2, 1.4
COL_GAP, GPAD, ZPAD = 0.6, 0.15, 0.2
ROW0, ZONE_TOP, CORRIDOR = 2.15, 1.75, 1.45


def card(c, box, kind, glyph, title, sub, ident=None):
    x, y, x1, y1 = box
    w, h = x1 - x, y1 - y
    runs = [(title, 0.118, INK, True)]
    if sub:
        runs.append(("\n" + sub, 0.092, INK2, False))
    if ident:
        runs.append(("\n" + ident, 0.085, AZ_DARK, True))
    c.box(x, y, w, h, fill="#FFFFFF", line="#C8C6C4", lw=0.0104, rnd=0.05, runs=runs, ha="l", va="m",
          margins=(0.66, 0.06, 0.04, 0.04))
    b = 0.44
    bx, by = x + 0.12, y + (h - b) / 2
    c.box(bx, by, b, b, fill=BADGE.get(kind, BADGE["system"]), rnd=0.07)
    s = 0.26
    c.glyph(bx + (b - s) / 2, by + (b - s) / 2, s, GLYPHS.get(glyph, g_server)())


def group_box(c, box, label):
    x, y, x1, y1 = box
    c.box(x, y, x1 - x, y1 - y, fill="#FFFFFF", line=GROUP_LINE, lw=0.0104, rnd=0.04)
    if label:
        c.text(x + 0.12, y + 0.04, x1 - x - 0.24, 0.24, label.upper(), size=0.085, color=INK2, bold=True)


def zone_box(c, box, kind, title, note):
    x, y, x1, y1 = box
    fill, line, ink, dash, _ = ZONE_STYLE[kind]
    if kind == "actors":
        c.box(x, y, x1 - x, y1 - y, fill=fill, line=line, lw=0.0104, dash="dash", rnd=0.05)
        c.text(x + 0.12, y + 0.04, x1 - x - 0.24, 0.24, title.upper(), size=0.085, color=INK2, bold=True)
        return
    c.box(x, y, x1 - x, y1 - y, fill=fill, line=line, lw=0.0208, dash=dash, rnd=0.06)
    runs = [(title, 0.135, ink, True)] + ([("   " + note, 0.095, INK2, False)] if note else [])
    c.box(x + 0.15, y + 0.08, x1 - x - 0.3, 0.3, runs=runs, ha="l", va="m", margins=(0.02, 0.02, 0, 0))


def callout(c, n, cx, cy, d=0.25):
    c.box(cx - d / 2, cy - d / 2, d, d, fill=AZ, line="#FFFFFF", lw=0.0139, geom="ellipse",
          runs=[(str(n), 0.105, "#FFFFFF", True)], ha="c", va="m", margins=(0, 0, 0, 0))


def label_size(s, size=0.088):
    lines = s.split("\n")
    return max(len(t) for t in lines) * size * 0.5 + 0.14, len(lines) * size * 1.25 + 0.06


def label(c, cx, cy, s, size=0.088):
    w, h = label_size(s, size)
    c.box(cx - w / 2, cy - h / 2, w, h, fill="#FFFFFF", runs=[(s, size, INK2, False)], ha="c", va="m",
          margins=(0.03, 0.03, 0.01, 0.01))


# ----------------------------------------------------------------- layout (zones left to right, rows top to bottom)
def row_top(r):
    return ROW0 + r * ROW_PITCH


class Layout:
    def __init__(self, spec):
        global PW, PH
        self.spec = spec
        zones = spec["zones"]
        trust = {tuple(t["between"]) for t in spec.get("trust_boundaries", [])}
        self.R = max(g.get("row", 0) + g.get("rows", 1) for z in zones for g in z["groups"])
        # Labelled flows between adjacent zones need room for a label and a callout: widen that gap.
        home = {z["id"]: z["id"] for z in zones}
        for z in zones:
            for g in z["groups"]:
                for cd in g["cards"]:
                    home[cd["id"]] = z["id"]
                if g.get("id"):
                    home[g["id"]] = z["id"]
        labelled = {frozenset((home.get(f["from"]), home.get(f["to"]))) for f in spec.get("flows", []) if f.get("label")}
        widths, gaps = [], []
        for k, z in enumerate(zones):
            cols, cw = z.get("columns", 1), z.get("card_width", 2.0 if z.get("kind") == "actors" else 2.25)
            inner = cols * cw + (cols - 1) * COL_GAP
            widths.append(inner + 2 * ZPAD + (0 if z.get("kind") == "actors" else 2 * GPAD))
            if k:
                pair = (zones[k - 1]["id"], z["id"])
                gap = 1.1 if pair in trust or pair[::-1] in trust else 0.4
                if frozenset(pair) in labelled:
                    gap = max(gap, 1.7)
                gaps.append(zones[k - 1].get("gap_after", gap))
        total = sum(widths) + sum(gaps)
        PW = max(16.54, total + 0.9)
        x = (PW - total) / 2
        self.zone, self.group, self.card, self.zone_of = {}, {}, {}, {}
        self.vchannels, self.trust_x = [], []
        bottom = 0
        for k, z in enumerate(zones):
            kind, cols = z.get("kind", "neutral"), z.get("columns", 1)
            cw = z.get("card_width", 2.0 if kind == "actors" else 2.25)
            r0 = min(g.get("row", 0) for g in z["groups"])
            r1 = max(g.get("row", 0) + g.get("rows", 1) - 1 for g in z["groups"])
            if kind == "actors":
                zb = (x, row_top(r0), x + widths[k], row_top(r1) + GROUP_H + 0.15)
                cx0 = x + ZPAD
            else:
                zb = (x, row_top(r0) - 0.4, x + widths[k], row_top(r1) + GROUP_H + 0.25)
                cx0 = x + ZPAD + GPAD
            title_w = len(z.get("title", "")) * 0.135 * 0.52 + (len(z.get("note", "")) + 3) * 0.095 * 0.5
            self.zone[z["id"]] = dict(box=zb, kind=kind, title=z.get("title", ""), note=z.get("note", ""),
                                      title_end=zb[0] + 0.2 + title_w)
            bottom = max(bottom, zb[3])
            for c in range(cols - 1):
                self.vchannels.append(cx0 + (c + 1) * cw + c * COL_GAP + COL_GAP / 2)
            for gi, g in enumerate(z["groups"]):
                r, nr = g.get("row", 0), g.get("rows", 1)
                gb = (x + ZPAD, row_top(r), x + widths[k] - ZPAD, row_top(r) + GROUP_H + (nr - 1) * ROW_PITCH)
                gid = g.get("id", f'{z["id"]}.g{gi}')
                self.group[gid] = dict(box=gb, label=g.get("label"), draw=kind != "actors")
                for cd in g["cards"]:
                    col, span = cd.get("col", 0), cd.get("span", 1)
                    cxs = cx0 + col * (cw + COL_GAP)
                    sub, rs = cd.get("subrow", 0), cd.get("rowspan", 1)  # position / height inside a multi-row group
                    cy0 = row_top(r + sub) + 0.33
                    cb = (cxs, cy0, cxs + span * cw + (span - 1) * COL_GAP, cy0 + CARD_H + (rs - 1) * ROW_PITCH)
                    if cd["id"] in self.card:
                        raise SystemExit(f'duplicate card id {cd["id"]}')
                    self.card[cd["id"]] = dict(box=cb, **cd)
                    self.zone_of[cd["id"]] = z["id"]
            if k < len(zones) - 1:
                gx0, gx1 = x + widths[k], x + widths[k] + gaps[k]
                pair = (z["id"], zones[k + 1]["id"])
                if pair in trust or pair[::-1] in trust:
                    self.trust_x.append(((gx0 + gx1) / 2, next(t for t in spec["trust_boundaries"]
                                                                if set(t["between"]) == set(pair))))
                    self.vchannels += [gx0 + 0.18, gx1 - 0.18]
                else:
                    self.vchannels.append((gx0 + gx1) / 2)
                x = gx1
        self.canvas_bottom = bottom
        self.gutters = [row_top(r) + GROUP_H + (ROW_PITCH - GROUP_H) / 2 for r in range(self.R - 1)]
        self.footer_top = bottom + 0.6
        PH = max(11.69, self.footer_top + footer_height(spec) + 0.35)

    def box(self, ref):
        if ref in self.card:
            return self.card[ref]["box"]
        if ref in self.zone:
            return self.zone[ref]["box"]
        if ref in self.group:
            return self.group[ref]["box"]
        raise SystemExit(f"unknown element id in flow: {ref}")

    def members(self, ref):
        """Card ids contained in a zone or group reference (excluded from collision checks)."""
        if ref in self.card:
            return {ref}
        b = self.box(ref)
        return {k for k, v in self.card.items() if v["box"][0] >= b[0] - 1e-6 and v["box"][2] <= b[2] + 1e-6
                and v["box"][1] >= b[1] - 1e-6 and v["box"][3] <= b[3] + 1e-6}

    def dump(self):
        for k, z in self.zone.items():
            print(f"zone  {k:22} " + " ".join(f"{v:6.2f}" for v in z["box"]))
        for k, v in self.card.items():
            print(f"card  {k:22} " + " ".join(f"{q:6.2f}" for q in v["box"]))
        print("vchannels", [round(v, 2) for v in self.vchannels], "gutters", [round(v, 2) for v in self.gutters])


# ----------------------------------------------------------------- orthogonal routing
def _hits(p, q, b, eps=0.02):
    x0, x1 = sorted((p[0], q[0]))
    y0, y1 = sorted((p[1], q[1]))
    return x1 > b[0] + eps and x0 < b[2] - eps and y1 > b[1] + eps and y0 < b[3] - eps


def _overlap(a, b):
    """Collinear overlap length between two axis-aligned segments."""
    (p, q), (r, s) = a, b
    if abs(p[1] - q[1]) < 1e-6 and abs(r[1] - s[1]) < 1e-6 and abs(p[1] - r[1]) < 0.03:
        lo, hi = max(min(p[0], q[0]), min(r[0], s[0])), min(max(p[0], q[0]), max(r[0], s[0]))
        return max(0.0, hi - lo)
    if abs(p[0] - q[0]) < 1e-6 and abs(r[0] - s[0]) < 1e-6 and abs(p[0] - r[0]) < 0.03:
        lo, hi = max(min(p[1], q[1]), min(r[1], s[1])), min(max(p[1], q[1]), max(r[1], s[1]))
        return max(0.0, hi - lo)
    return 0.0


def _clean(pts):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > 1e-6 or abs(p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    return out


def candidates(L, S, T, lane, via=None):
    """Orthogonal candidate routes. `lane` shifts the whole route (ports, channel and gutter tracks) so that
    flows sharing a card side or a channel run as parallel lines instead of on top of each other."""
    sc, tc = ((S[0] + S[2]) / 2, (S[1] + S[3]) / 2), ((T[0] + T[2]) / 2, (T[1] + T[3]) / 2)
    right, left = S[2] <= T[0] + 1e-6, T[2] <= S[0] + 1e-6
    below, above = S[3] <= T[1] + 1e-6, T[3] <= S[1] + 1e-6
    sy0, ty0, sx0, tx0 = sc[1] + lane, tc[1] + lane, sc[0] + lane, tc[0] + lane
    out = []
    if right or left:
        sx, tx = (S[2], T[0]) if right else (S[0], T[2])
        ov0, ov1 = max(S[1], T[1]), min(S[3], T[3])
        if ov1 - ov0 >= 0.25:
            y = (ov0 + ov1) / 2 + lane
            out.append(([(sx, y), (tx, y)], 0))
        for X in L.vchannels:
            if min(sx, tx) + 0.1 < X < max(sx, tx) - 0.1:
                Xl = X + lane
                out.append(([(sx, sy0), (Xl, sy0), (Xl, ty0), (tx, ty0)], 0.2))
    if below or above:
        sy, ty = (S[3], T[1]) if below else (S[1], T[3])
        ov0, ov1 = max(S[0], T[0]), min(S[2], T[2])
        if ov1 - ov0 >= 0.25:
            x = (ov0 + ov1) / 2 + lane
            out.append(([(x, sy), (x, ty)], 0))
        for Y in L.gutters:
            if min(sy, ty) < Y < max(sy, ty):
                Yl = Y + lane
                out.append(([(sx0, sy), (sx0, Yl), (tx0, Yl), (tx0, ty)], 0.2))
    down = tc[1] > sc[1]
    sy = S[3] if down else S[1]
    near = [Y for Y in L.gutters if (Y > sy if down else Y < sy)]
    if near:
        Yl = (min(near) if down else max(near)) + lane
        for X in L.vchannels:
            if T[0] - 0.05 <= X <= T[2] + 0.05:
                continue
            tx = T[0] if X < T[0] else T[2]
            Xl = X + lane
            out.append(([(sx0, sy), (sx0, Yl), (Xl, Yl), (Xl, ty0), (tx, ty0)], 0.5))
    for X in L.vchannels:
        if S[0] - 0.05 <= X <= S[2] + 0.05:
            continue
        sx = S[0] if X < S[0] else S[2]
        ty = T[1] if down else T[3]
        nearT = [Y for Y in L.gutters if (Y < ty if down else Y > ty)]
        if nearT:
            Yl = (max(nearT) if down else min(nearT)) + lane
            Xl = X + lane
            out.append(([(sx, sy0), (Xl, sy0), (Xl, Yl), (tx0, Yl), (tx0, ty)], 0.5))
    if S[1] > CORRIDOR + 0.2 and T[1] > CORRIDOR + 0.2:
        def clear_x(B, x):  # drop into a box without cutting through a zone title
            for z in L.zone.values():
                zb = z["box"]
                if zb[0] <= x <= zb[2] and zb[1] < B[1] and x < z["title_end"] + 0.15:
                    x = min(max(x, z["title_end"] + 0.25), B[2] - 0.3)
            return x
        sx, tx = clear_x(S, sx0), clear_x(T, tx0)
        cy = CORRIDOR + lane
        top = ([(sx, S[1]), (sx, cy), (tx, cy), (tx, T[1])], 1.2)
        if via == "top":
            return [(_clean(top[0]), 0)]
        out.append(top)
    return [(_clean(p), pen) for p, pen in out]


def route(L, f, existing, lane):
    S, T = L.box(f["from"]), L.box(f["to"])
    if f.get("points"):
        return [tuple(p) for p in f["points"]], 0
    skip = L.members(f["from"]) | L.members(f["to"])
    obst = [v["box"] for k, v in L.card.items() if k not in skip]
    # A flow leaving a whole zone (e.g. "all users -> UI") reads best over the top corridor, unless told otherwise.
    via = f.get("via", "top" if f["from"] in L.zone else None)
    best = None
    for pts, pen in candidates(L, S, T, lane, via):
        segs = list(zip(pts, pts[1:]))
        hits = sum(1 for p, q in segs for b in obst if _hits(p, q, b))
        length = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in segs)
        shared = sum(_overlap(s, e) for s in segs for e, src, dst in existing
                     if src != f["from"] and dst != f["to"])
        score = hits * 100 + length + 0.3 * (len(pts) - 2) + pen + 4 * shared
        if best is None or score < best[0]:
            best = (score, pts, hits)
    if best is None:
        raise SystemExit(f'no route for {f["from"]} -> {f["to"]}')
    return best[1], best[2]


def _clear(b, blocks):
    return not any(b[2] > o[0] and b[0] < o[2] and b[3] > o[1] and b[1] < o[3] for o in blocks)


def _along(pts, start=0.3, step=0.05):
    segs = list(zip(pts, pts[1:]))
    total = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in segs)
    d = start
    while d < total - 0.25:
        acc = 0.0
        for p, q in segs:
            ln = abs(p[0] - q[0]) + abs(p[1] - q[1])
            if acc + ln >= d:
                t = (d - acc) / ln if ln else 0
                yield (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                break
            acc += ln
        d += step


def edge_blocks(L):
    """Thin boxes along zone, group and trust boundary lines: callouts must not sit on them."""
    out = []
    for b in [z["box"] for z in L.zone.values()] + [g["box"] for g in L.group.values() if g["draw"]]:
        x0, y0, x1, y1 = b
        out += [(x0 - 0.02, y0, x0 + 0.02, y1), (x1 - 0.02, y0, x1 + 0.02, y1),
                (x0, y0 - 0.02, x1, y0 + 0.02), (x0, y1 - 0.02, x1, y1 + 0.02)]
    for x, _ in L.trust_x:
        out.append((x - 0.03, CORRIDOR, x + 0.03, L.canvas_bottom + 0.2))
    return out


def place_callout(L, pts, blocks):
    r = 0.135
    for cx, cy in _along(pts):
        b = (cx - r, cy - r, cx + r, cy + r)
        if _clear(b, blocks):
            return cx, cy
    segs = list(zip(pts, pts[1:]))
    p, q = max(segs, key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
    return (p[0] + q[0]) / 2, (p[1] + q[1]) / 2


def place_label(pts, text, blocks):
    w, h = label_size(text)
    segs = sorted(zip(pts, pts[1:]), key=lambda s: -(abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1])))
    for p, q in segs:  # longest segment first, then the others
        horiz = abs(p[1] - q[1]) < 1e-6
        for frac in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
            mx, my = p[0] + (q[0] - p[0]) * frac, p[1] + (q[1] - p[1]) * frac
            # Keep 0.16 in clear of the line so a callout (radius 0.125) can still sit on the line under the label.
            offs = [(0, -(h / 2 + 0.16)), (0, h / 2 + 0.16)] if horiz else [(w / 2 + 0.17, 0), (-(w / 2 + 0.17), 0)]
            if horiz and abs(p[1] - CORRIDOR) < 0.3:
                offs = [(0, 0)]  # top corridor: label inline on the line (white background breaks the line)
            for dx, dy in offs:
                cx, cy = mx + dx, my + dy
                b = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                if _clear(b, blocks):
                    return cx, cy, b
    p, q = segs[0]
    cx, cy = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    return cx, cy, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


# ----------------------------------------------------------------- page assembly
def footer_height(spec):
    return max(2.9, 0.62 + len(spec.get("steps", [])) * 0.27 + 0.45)


def build(spec):
    L = Layout(spec)
    c = Canvas()
    hdr = spec.get("header_right", ["Client Solution Architecture", ""])
    c.text(0.45, 0.28, PW - 5.4, 0.45, spec["title"], size=0.27, color=INK, bold=True)
    c.text(0.45, 0.74, PW - 5.0, 0.28, spec.get("subtitle", ""), size=0.11, color=INK2)
    c.text(PW - 4.95, 0.34, 4.5, 0.3, hdr[0], size=0.12, color=AZ_DARK, bold=True, ha="r")
    if len(hdr) > 1:
        c.text(PW - 4.95, 0.62, 4.5, 0.28, hdr[1], size=0.1, color=INK2, ha="r")
    c.box(0.45, 1.1, PW - 0.9, 0.035, fill=AZ)
    for zid, z in L.zone.items():
        zone_box(c, z["box"], z["kind"], z["title"], z["note"])
    for g in L.group.values():
        if g["draw"]:
            group_box(c, g["box"], g["label"])
    for x, t in L.trust_x:
        c.line([(x, CORRIDOR + 0.17), (x, L.canvas_bottom + 0.15)], dash="dashdot", color=TRUST, lw=0.0208, end=False)
        c.text(x - 0.75, L.canvas_bottom + 0.18, 1.5, 0.22, "TRUST BOUNDARY", size=0.08, color=TRUST, bold=True, ha="c")
        mid = (ROW0 + L.canvas_bottom) / 2
        t["_x"], t["_mid"] = x, mid
    for v in L.card.values():
        card(c, v["box"], v.get("kind", "system"), v.get("icon", "server"), v["title"], v.get("sub"), v.get("ref"))
    flows = spec.get("flows", [])
    pairs = {(f["from"], f["to"]) for f in flows}
    existing, routes, warn = [], [], []
    # Fan-out lanes: flows that share a source card (or, failing that, a target card) get parallel tracks.
    by_src, by_dst = {}, {}
    for k, f in enumerate(flows):
        by_src.setdefault(f["from"], []).append(k)
        by_dst.setdefault(f["to"], []).append(k)
    for k, f in enumerate(flows):
        lane = f.get("lane")
        if lane is None:
            lane = (-0.14 if (f["from"], f["to"]) < (f["to"], f["from"]) else 0.14) if (f["to"], f["from"]) in pairs else 0.0
            grp = by_src[f["from"]] if len(by_src[f["from"]]) > 1 and f["from"] in L.card else by_dst[f["to"]]
            if len(grp) > 1 and (f["to"], f["from"]) not in pairs:
                i, n = grp.index(k), len(grp)
                step = min(0.13, 0.5 / (n - 1))
                lane = (i - (n - 1) / 2) * step
        pts, hits = route(L, f, existing, lane)
        if hits:
            warn.append(f'flow {f["from"]} -> {f["to"]} crosses {hits} card(s); add "points" or rearrange')
        existing += [(s, f["from"], f["to"]) for s in zip(pts, pts[1:])]
        routes.append(pts)
        c.line(pts, dash="dash" if f.get("style") == "async" else None)
    cards = [v["box"] for v in L.card.values()]
    blocks = cards + edge_blocks(L)
    fixed = []  # trust labels: placed in the tallest stretch of the boundary that no flow crosses
    for t in spec.get("trust_boundaries", []):
        if "_x" not in t:
            continue
        x = t["_x"]
        ys = sorted(p[1] for pts in routes for p, q in zip(pts, pts[1:])
                    if abs(p[1] - q[1]) < 1e-6 and min(p[0], q[0]) < x < max(p[0], q[0]))
        # Size the rotated label to its text, then put it in the tallest stretch of the boundary that no
        # flow crosses; stay inside the diagram area so it never collides with the header or top corridor.
        hl = max(len(t.get("label", "Trust boundary")) * 0.09, len(t.get("note", "")) * 0.08) * 0.26 + 0.12
        if "label_y" in t:
            y = t["label_y"]
        else:
            edges = [ROW0] + [v for v in ys if ROW0 < v < L.canvas_bottom] + [L.canvas_bottom]
            a, b = max(zip(edges, edges[1:]), key=lambda g: g[1] - g[0])
            y = (a + b) / 2 if b - a >= 2 * hl + 0.1 else t["_mid"]
            y = min(max(y, ROW0 + hl), L.canvas_bottom - hl)
        runs = [(t.get("label", "Trust boundary"), 0.09, TRUST, True)]
        if t.get("note"):
            runs.append(("\n" + t["note"], 0.08, INK2, False))
        c.box(x - hl, y - 0.16, 2 * hl, 0.32, fill="#FFFFFF", angle=90, runs=runs, ha="c", va="m",
              margins=(0.02, 0.02, 0, 0))
        fixed.append((x - 0.17, y - hl, x + 0.17, y + hl))
    blocks += fixed
    # Labels first: they are large and have few legal spots. They have a white background, so they may
    # cross zone and group borders, but never cards or the trust label. Callouts then slide along
    # their own line to a spot clear of labels, cards and boundary lines.
    lab_blocks = cards + fixed + [(0, 0, PW, 1.25)]  # header band and blue rule
    labels = []
    for f, pts in zip(flows, routes):
        if f.get("label"):
            if f.get("label_at"):
                cx, cy = f["label_at"]
                w, h = label_size(f["label"])
                b = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
            else:
                cx, cy, b = place_label(pts, f["label"], lab_blocks)
            lab_blocks.append(b)
            labels.append((cx, cy, f["label"], b))
    blocks += [b for *_, b in labels]
    seen = set()
    for f, pts in zip(flows, routes):
        n = f.get("step")
        if n is None or n in seen or f.get("callout") is False:
            continue
        seen.add(n)
        cx, cy = f["callout_at"] if f.get("callout_at") else place_callout(L, pts, blocks)
        blocks.append((cx - 0.15, cy - 0.15, cx + 0.15, cy + 0.15))
        callout(c, n, cx, cy)
    for cx, cy, s, _ in labels:
        label(c, cx, cy, s)
    footer(c, spec, L, flows)
    return c, L, warn


def footer(c, spec, L, flows):
    top = L.footer_top
    h = footer_height(spec)
    lw_, iw = 3.0, 3.49
    dw = PW - 0.9 - lw_ - iw - 0.6
    c.box(0.45, top, dw, h, fill="#FFFFFF", line=GROUP_LINE, lw=0.0104, rnd=0.04)
    c.text(0.62, top + 0.1, 4, 0.3, spec.get("steps_title", "Dataflow"), size=0.15, color=INK, bold=True)
    for k, st in enumerate(spec.get("steps", [])):
        y = top + 0.55 + k * 0.27
        callout(c, st["n"], 0.8, y, d=0.21)
        c.text(1.0, y - 0.12, dw - 0.65, 0.24, st["text"], size=0.097, color=INK)
    if spec.get("note"):
        c.text(0.62, top + h - 0.36, dw - 0.3, 0.3, spec["note"], size=0.085, color=INK2)
    lx = 0.45 + dw + 0.3
    c.box(lx, top, lw_, h, fill="#FFFFFF", line=GROUP_LINE, lw=0.0104, rnd=0.04)
    c.text(lx + 0.17, top + 0.1, 2.6, 0.3, "Legend", size=0.15, color=INK, bold=True)
    rows = [("sync", "Synchronous request (from initiator)")]
    if any(f.get("style") == "async" for f in flows):
        rows.append(("async", "Asynchronous: events, scheduled feed"))
    for kind in ("client", "vendor", "shared", "external"):
        if any(z["kind"] == kind for z in L.zone.values()):
            rows.append((kind, ZONE_STYLE[kind][4]))
    if L.trust_x:
        rows.append(("trust", "Trust boundary"))
    if spec.get("steps"):
        rows.append(("step", f'Numbered step (see {spec.get("steps_title", "Dataflow")})'))
    if any(v.get("ref") for v in L.card.values()):
        rows.append(("ref", spec.get("ref_legend", "Element ID (register)")))
    pitch = min(0.32, (h - 0.7) / max(len(rows), 1))
    for k, (key, s) in enumerate(rows):
        y = top + 0.6 + k * pitch
        x0 = lx + 0.2
        if key == "sync":
            c.line([(x0, y), (x0 + 0.55, y)])
        elif key == "async":
            c.line([(x0, y), (x0 + 0.55, y)], dash="dash")
        elif key in ZONE_STYLE:
            fill, line, _, dash, _ = ZONE_STYLE[key]
            c.box(x0, y - 0.1, 0.55, 0.2, fill=fill, line=line, lw=0.0208, dash=dash, rnd=0.03)
        elif key == "trust":
            c.line([(x0, y), (x0 + 0.55, y)], dash="dashdot", color=TRUST, lw=0.0208, end=False)
        elif key == "step":
            callout(c, "n", x0 + 0.27, y, d=0.21)
        else:
            c.text(x0, y - 0.11, 0.62, 0.22, "SYS-nnn", size=0.085, color=AZ_DARK, bold=True)
        c.text(x0 + 0.68, y - 0.12, 2.1, 0.24, s, size=0.092, color=INK)
    tx = lx + lw_ + 0.3
    c.box(tx, top, iw, h, fill="#FFFFFF", line=GROUP_LINE, lw=0.0104, rnd=0.04)
    c.box(tx, top, iw, 0.36, fill=AZ_DARK, rnd=0.04, runs=[("Diagram information", 0.11, "#FFFFFF", True)],
          ha="l", va="m", margins=(0.17, 0.05, 0, 0))
    meta = [("Title", spec["title"])] + [(k, v) for k, v in spec.get("meta", {}).items()]
    if not any(k == "Updated" for k, _ in meta):
        meta.insert(min(4, len(meta)), ("Updated", dt.date.today().strftime("%d %b %Y")))
    y = top + 0.44
    for k, (a, b) in enumerate(meta):
        b = str(b)
        rh = 0.36 if "\n" in b else 0.27
        c.text(tx + 0.17, y, 1.0, rh, a, size=0.088, color=INK2, bold=True)
        c.text(tx + 1.15, y, iw - 1.25, rh, b, size=0.088, color=INK)
        y += rh
        if k < len(meta) - 1:
            c.box(tx + 0.17, y - 0.005, iw - 0.34, 0.006, fill="#EDEBE9")


# ----------------------------------------------------------------- Visio rendering
PATTERN = {None: 1, "dash": 2, "dot": 3, "dashdot": 4, "dashdotdot": 5}


def f4(v):
    return f"{v:.4f}"


def _xform(x, y, w, h, angle=0.0):
    px, py = x + w / 2, PH - (y + h / 2)
    return (f'<Cell N="PinX" V="{f4(px)}"/><Cell N="PinY" V="{f4(py)}"/><Cell N="Width" V="{f4(w)}"/>'
            f'<Cell N="Height" V="{f4(h)}"/><Cell N="LocPinX" V="{f4(w / 2)}"/><Cell N="LocPinY" V="{f4(h / 2)}"/>'
            + (f'<Cell N="Angle" V="{f4(math.radians(angle))}"/>' if angle else ""))


def _rows(pts, h, closed):
    pts = list(pts) + ([pts[0]] if closed and pts[0] != pts[-1] else [])
    return "".join(f'<Row T="{"MoveTo" if i == 0 else "LineTo"}" IX="{i + 1}"><Cell N="X" V="{f4(px)}"/>'
                   f'<Cell N="Y" V="{f4(h - py)}"/></Row>' for i, (px, py) in enumerate(pts))


def _ellipse_row(cx, cy, rx, ry, h):
    cy = h - cy
    return (f'<Row T="Ellipse" IX="1"><Cell N="X" V="{f4(cx)}"/><Cell N="Y" V="{f4(cy)}"/>'
            f'<Cell N="A" V="{f4(cx + rx)}"/><Cell N="B" V="{f4(cy)}"/><Cell N="C" V="{f4(cx)}"/>'
            f'<Cell N="D" V="{f4(cy + ry)}"/></Row>')


def _text(runs, ha):
    if not runs:
        return ""
    # Only Character row 0 inherits from the style sheet, so every row carries a full cell set;
    # without Font / FontScale, rows 1+ render as unreadable boxes in Visio.
    base = ('<Cell N="Font" V="Calibri"/><Cell N="Case" V="0"/><Cell N="Pos" V="0"/><Cell N="FontScale" V="1"/>'
            '<Cell N="Letterspace" V="0"/><Cell N="ColorTrans" V="0"/><Cell N="DblUnderline" V="0"/>'
            '<Cell N="Overline" V="0"/><Cell N="Strikethru" V="0"/><Cell N="DoubleStrikethrough" V="0"/>'
            '<Cell N="AsianFont" V="0"/><Cell N="ComplexScriptFont" V="0"/><Cell N="ComplexScriptSize" V="-1"/>'
            '<Cell N="LangID" V="en-US"/>')
    chars = "".join(f'<Row IX="{k}">{base}<Cell N="Size" V="{s}"/><Cell N="Color" V="{col}"/>'
                    f'<Cell N="Style" V="{1 if b else 0}"/></Row>' for k, (_, s, col, b) in enumerate(runs))
    para = f'<Section N="Paragraph"><Row IX="0"><Cell N="HorzAlign" V="{ {"l": 0, "c": 1, "r": 2}[ha]}"/></Row></Section>'
    body = "".join(f'<cp IX="{k}"/>{escape(t)}' for k, (t, *_r) in enumerate(runs))
    return f'<Section N="Character">{chars}</Section>{para}<Text>{body}</Text>'


def shape_xml(sid, it):
    head = f'<Shape ID="{sid}" Type="Shape" LineStyle="{STYLE}" FillStyle="{STYLE}" TextStyle="{STYLE}">'
    if it["t"] == "line":
        xs = [p[0] for p in it["pts"]]
        ys = [p[1] for p in it["pts"]]
        x0, y0 = min(xs), min(ys)
        w, h = max(max(xs) - x0, 0.01), max(max(ys) - y0, 0.01)
        local = [(px - x0, py - y0) for px, py in it["pts"]]
        arrows = ('<Cell N="EndArrow" V="4"/><Cell N="EndArrowSize" V="1"/>' if it["end"] else "") + \
                 ('<Cell N="BeginArrow" V="4"/><Cell N="BeginArrowSize" V="1"/>' if it["begin"] else "")
        return (head + _xform(x0, y0, w, h) +
                f'<Cell N="LineColor" V="{it["color"]}"/><Cell N="LineWeight" V="{it["lw"]}"/>'
                f'<Cell N="LinePattern" V="{PATTERN[it["dash"]]}"/><Cell N="FillPattern" V="0"/>'
                f'<Cell N="Rounding" V="0.06"/>{arrows}'
                f'<Section N="Geometry" IX="0"><Cell N="NoFill" V="1"/><Cell N="NoLine" V="0"/>'
                f'{_rows(local, h, False)}</Section></Shape>')
    w, h = it["w"], it["h"]
    if it["t"] == "glyph":
        secs = []
        for k, s in enumerate(it["sections"]):
            nf = 0 if s["fill"] else 1
            if s["k"] == "ell":
                rows = _ellipse_row(s["cx"] * w, s["cy"] * h, s["rx"] * w, s["ry"] * h, h)
            else:
                rows = _rows([(px * w, py * h) for px, py in s["pts"]], h, s["closed"])
            secs.append(f'<Section N="Geometry" IX="{k}"><Cell N="NoFill" V="{nf}"/><Cell N="NoLine" V="0"/>{rows}</Section>')
        return (head + _xform(it["x"], it["y"], w, h) +
                f'<Cell N="FillForegnd" V="{it["color"]}"/><Cell N="FillPattern" V="1"/>'
                f'<Cell N="LineColor" V="{it["color"]}"/><Cell N="LineWeight" V="{it["lw"]}"/>'
                f'<Cell N="LinePattern" V="1"/><Cell N="LineCap" V="1"/>{"".join(secs)}</Shape>')
    fill, line = it["fill"], it["line"]
    if it["geom"] == "ellipse":
        geo = _ellipse_row(w / 2, h / 2, w / 2, h / 2, h)
    else:
        geo = _rows([(0, 0), (w, 0), (w, h), (0, h)], h, True)
    l, r, t, b = it["m"]
    return (head + _xform(it["x"], it["y"], w, h, it["angle"]) +
            f'<Cell N="FillForegnd" V="{fill or "#FFFFFF"}"/><Cell N="FillPattern" V="{1 if fill else 0}"/>'
            f'<Cell N="LineColor" V="{line or "#FFFFFF"}"/><Cell N="LineWeight" V="{it["lw"]}"/>'
            f'<Cell N="LinePattern" V="{PATTERN[it["dash"]] if line else 0}"/>'
            f'<Cell N="Rounding" V="{f4(it["rnd"])}"/><Cell N="VerticalAlign" V="{ {"t": 0, "m": 1, "b": 2}[it["va"]]}"/>'
            f'<Cell N="LeftMargin" V="{l}"/><Cell N="RightMargin" V="{r}"/><Cell N="TopMargin" V="{t}"/>'
            f'<Cell N="BottomMargin" V="{b}"/>'
            f'<Section N="Geometry" IX="0"><Cell N="NoFill" V="{0 if fill else 1}"/><Cell N="NoLine" V="{0 if line else 1}"/>'
            f'{geo}</Section>{_text(it["runs"], it["ha"])}</Shape>')


class Page:
    def __init__(self, canvas, name):
        self.PW, self.PH, self.name, self.items = PW, PH, name, canvas.items

    def vsdx_xml(self):
        global PW, PH
        PW, PH = self.PW, self.PH
        body = "".join(shape_xml(i, it) for i, it in enumerate(self.items, 1))
        return f'<?xml version="1.0" encoding="utf-8"?><PageContents {NS} xml:space="preserve"><Shapes>{body}</Shapes></PageContents>'

    # --- SVG preview (same geometry, for visual checks)
    def svg(self):
        global PW, PH
        PW, PH = self.PW, self.PH
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PW} {PH}" width="{PW * 100:.0f}" height="{PH * 100:.0f}" '
             'font-family="Calibri,Segoe UI,Arial"><defs><marker id="a" markerWidth="7" markerHeight="7" refX="6" refY="3.5" '
             f'orient="auto-start-reverse"><path d="M0,0 L7,3.5 L0,7 z" fill="{LINE}"/></marker></defs>'
             f'<rect width="{PW}" height="{PH}" fill="#fff"/>']
        dashes = {None: "", "dash": 'stroke-dasharray="0.08 0.05"', "dot": 'stroke-dasharray="0.02 0.04"',
                  "dashdot": 'stroke-dasharray="0.12 0.05 0.02 0.05"',
                  "dashdotdot": 'stroke-dasharray="0.12 0.04 0.02 0.04 0.02 0.04"'}
        for it in self.items:
            if it["t"] == "line":
                p = " ".join(f"{x:.3f},{y:.3f}" for x, y in it["pts"])
                s.append(f'<polyline points="{p}" fill="none" stroke="{it["color"]}" stroke-width="{it["lw"]}" '
                         f'{dashes[it["dash"]]} {"marker-end=\"url(#a)\"" if it["end"] else ""}/>')
                continue
            x, y, w, h = it["x"], it["y"], it["w"], it["h"]
            if it["t"] == "glyph":
                col = it["color"]
                for sec in it["sections"]:
                    st = f'fill="{col if sec["fill"] else "none"}" stroke="{col}" stroke-width="{it["lw"]}" stroke-linecap="round" stroke-linejoin="round"'
                    if sec["k"] == "ell":
                        s.append(f'<ellipse cx="{x + sec["cx"] * w:.3f}" cy="{y + sec["cy"] * h:.3f}" rx="{sec["rx"] * w:.3f}" ry="{sec["ry"] * h:.3f}" {st}/>')
                    else:
                        pts = " ".join(f"{x + px * w:.3f},{y + py * h:.3f}" for px, py in sec["pts"])
                        s.append(f'<{"polygon" if sec["closed"] else "polyline"} points="{pts}" {st}/>')
                continue
            rot = f'transform="rotate({-it["angle"]} {x + w / 2:.3f} {y + h / 2:.3f})"' if it["angle"] else ""
            s.append(f"<g {rot}>")
            if it["fill"] or it["line"]:
                st = (f'fill="{it["fill"] or "none"}" stroke="{it["line"] or "none"}" stroke-width="{it["lw"]}" '
                      f'{dashes[it["dash"]] if it["line"] else ""}')
                if it["geom"] == "ellipse":
                    s.append(f'<ellipse cx="{x + w / 2:.3f}" cy="{y + h / 2:.3f}" rx="{w / 2:.3f}" ry="{h / 2:.3f}" {st}/>')
                else:
                    s.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{it["rnd"]}" {st}/>')
            s.append(_svg_text(it))
            s.append("</g>")
        s.append("</svg>")
        return "".join(s)


def _svg_text(it):
    if not it["runs"]:
        return ""
    lines = [[]]
    for t, size, col, b in it["runs"]:
        parts = t.split("\n")
        for k, part in enumerate(parts):
            if k > 0:
                lines.append([])
            if part:
                lines[-1].append((part, size, col, b))
    lines = [ln for ln in lines if ln]
    hs = [max(seg[1] for seg in ln) * 1.22 for ln in lines]
    l, r, t, b = it["m"]
    x, y, w, h = it["x"], it["y"], it["w"], it["h"]
    total = sum(hs)
    ty = {"t": y + t, "m": y + t + (h - t - b - total) / 2, "b": y + h - b - total}[it["va"]]
    tx, anc = {"l": (x + l, "start"), "c": (x + l + (w - l - r) / 2, "middle"), "r": (x + w - r, "end")}[it["ha"]]
    out = []
    for ln, lh in zip(lines, hs):
        ty += lh
        spans = "".join(f'<tspan font-size="{sz}" fill="{c}" font-weight="{"bold" if bb else "normal"}">'
                        f'{escape(tt).replace("  ", "&#160; ")}</tspan>' for tt, sz, c, bb in ln)
        out.append(f'<text x="{tx:.3f}" y="{ty - lh * 0.22:.3f}" text-anchor="{anc}">{spans}</text>')
    return "".join(out)


def stem_for(spec, numbered):
    if numbered:
        num = str(spec.get("meta", {}).get("Diagram", "")).split("|")[0].strip()
        return f"{num} {spec['title']}".strip()
    return spec.get("file", spec["title"] + " - Reference")


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Render reference-style architecture diagrams from JSON specs")
    ap.add_argument("spec", nargs="+", help="one or more spec files")
    ap.add_argument("--out", default=OUT_DIR)
    ap.add_argument("--layout", action="store_true", help="print element coordinates")
    ap.add_argument("--numbered", action="store_true", help='name files "<diagram no> <title>" from meta.Diagram')
    ap.add_argument("--combined", metavar="NAME", help="also write NAME.vsdx with every diagram as a page")
    a = ap.parse_args()
    os.makedirs(os.path.join(a.out, "preview"), exist_ok=True)
    pages, bad = [], 0
    for path in a.spec:
        with open(path, encoding="utf-8") as f:
            spec = json.load(f)
        canvas, L, warn = build(spec)
        if a.layout:
            L.dump()
        p = Page(canvas, spec.get("page_name", spec["title"])[:31])
        stem = stem_for(spec, a.numbered)
        out = os.path.join(a.out, stem + ".vsdx")
        write_vsdx([p], out, spec["title"])
        with open(os.path.join(a.out, "preview", stem + ".svg"), "w", encoding="utf-8") as f:
            f.write(p.svg())
        for w in warn:
            print("WARN", stem, "|", w)
        bad += len(warn)
        pages.append(p)
        print(f"Saved {os.path.normpath(out)}  page={p.PW:.2f}x{p.PH:.2f} in  shapes={len(p.items)}")
    if a.combined:
        names = set()
        for p in pages:  # Visio page names must be unique
            base, k = p.name, 2
            while p.name in names:
                p.name = f"{base[:28]} {k}"
                k += 1
            names.add(p.name)
        out = os.path.join(a.out, a.combined + ".vsdx")
        write_vsdx(pages, out, a.combined)
        print(f"Saved {os.path.normpath(out)}  pages={len(pages)}")
    if bad:
        print(f"{bad} routing warning(s)")


if __name__ == "__main__":
    main()
