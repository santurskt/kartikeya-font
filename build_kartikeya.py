#!/usr/bin/env python3
"""
Kartikeya Unicode (कार्तिकेय युनिकोड) OpenType TrueType Font Builder
Converts the user-provided legacy Devanagari outlines into a full Unicode Devanagari
OpenType font (dev2 + deva) with:
  - Authentic bold Devanagari outlines & shirorekha weight
  - Pure Nepali defaults (झ, ५, ८, ९, Nepali conjuncts, eyelash र्‍)
  - All 10 authentic Devanagari digits (०–९)
  - Optically matched English / Latin characters (A–Z, a–z, 0–9, punctuation)
    derived from SIL OFL 1.1 Montserrat-Bold
  - Full OpenType GDEF, GSUB (nukt/akhn/rphf/rkrf/blwf/half/cjct/pres/abvs/blws/ss01),
    and GPOS (abvm/blwm + contextual matraI mark clearance)
  - Desktop TTF + WOFF2 + CSS

Do NOT modify saurabh-font. All outputs go under /home/antigravity/kartikeya-font/.
"""

import copy
import math
import os
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates

SRC_GANESS = "/home/antigravity/kartikeya-font/source/Ganess Regular.otf"
SRC_LATIN = "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf"

OUT_DIR = "/home/antigravity/kartikeya-font"
TTF_PATH = os.path.join(OUT_DIR, "fonts", "ttf", "Kartikeya-Regular.ttf")
WOFF2_PATH = os.path.join(OUT_DIR, "fonts", "webfonts", "Kartikeya-Regular.woff2")
CSS_PATH = os.path.join(OUT_DIR, "fonts", "webfonts", "kartikeya.css")

UPM = 2048
SCALE = 2.56          # 1000 UPM Ganess -> 2048 UPM with 1.25x optical height
LATIN_SCALE = 1.90    # 1000 UPM Montserrat-Bold (cap=700 -> 1330u, stem I/0 ~308u vs Ganess ~322u)

# Ganess shirorekha band in scaled units
SHIRO_BOT = int(round(438 * SCALE))   # 1121
SHIRO_TOP = int(round(498 * SCALE))   # 1275
OVERHANG_R = int(round(18 * SCALE))   # ~46u right overhang

# Vertical metrics (compact modern Nepali book/display rhythm, zero clipping)
TYPO_ASC = 1860
TYPO_DESC = -740
TYPO_GAP = 60

# ---------------------------------------------------------------------------
# Contour & Outline Utilities (Lossless Quadratic TrueType)
# ---------------------------------------------------------------------------

def extract_contours(src_font, gid, scale=SCALE, dx=0.0, dy=0.0):
    """Extract list of (coords_list, flags_list) for each contour of gid."""
    glyf = src_font["glyf"]
    gn = src_font.getGlyphOrder()[gid]
    g = glyf[gn]
    if g.numberOfContours == 0:
        return []
    if g.isComposite():
        # Flatten simple components
        from fontTools.pens.recordingPen import RecordingPen
        parts = []
        gset = src_font.getGlyphSet()
        pen = TTGlyphPen(gset)
        gset[gn].draw(pen)
        tmp = pen.glyph()
        if tmp.numberOfContours <= 0:
            return []
        coords = list(tmp.coordinates)
        flags = list(tmp.flags)
        ends = list(tmp.endPtsOfContours)
    else:
        coords = list(g.coordinates)
        flags = list(g.flags)
        ends = list(g.endPtsOfContours)

    contours = []
    start = 0
    for end in ends:
        c_coords = [
            (int(round(x * scale + dx)), int(round(y * scale + dy)))
            for (x, y) in coords[start : end + 1]
        ]
        # Keep only on-curve bit (0x01)
        c_flags = [int(fl & 0x01) for fl in flags[start : end + 1]]
        contours.append((c_coords, c_flags))
        start = end + 1
    return contours


def extract_contours_by_name(src_font, gn, scale=LATIN_SCALE, dx=0.0, dy=0.0):
    """Extract contours from a font by glyph name (fully decomposing composites)."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    gset = src_font.getGlyphSet()
    if gn not in gset:
        return []
    rec = DecomposingRecordingPen(gset)
    gset[gn].draw(rec)
    pen = TTGlyphPen(None)
    rec.replay(pen)
    g = pen.glyph()
    if g.numberOfContours <= 0:
        return []
    coords = list(g.coordinates)
    flags = list(g.flags)
    ends = list(g.endPtsOfContours)
    contours = []
    start = 0
    for end in ends:
        c_coords = [
            (int(round(x * scale + dx)), int(round(y * scale + dy)))
            for (x, y) in coords[start : end + 1]
        ]
        c_flags = [int(fl & 0x01) for fl in flags[start : end + 1]]
        contours.append((c_coords, c_flags))
        start = end + 1
    return contours


def shift_contours(contours, dx=0.0, dy=0.0):
    out = []
    for coords, flags in contours:
        out.append(([(int(round(x + dx)), int(round(y + dy))) for x, y in coords], list(flags)))
    return out


def scale_contours(contours, sx=1.0, sy=1.0, ox=0.0, oy=0.0, dx=0.0, dy=0.0):
    out = []
    for coords, flags in contours:
        out.append((
            [(int(round((x - ox) * sx + ox + dx)), int(round((y - oy) * sy + oy + dy))) for x, y in coords],
            list(flags),
        ))
    return out


def contours_bbox(contours):
    xs, ys = [], []
    for coords, _ in contours:
        for x, y in coords:
            xs.append(x)
            ys.append(y)
    if not xs:
        return (0, 0, 0, 0)
    return (min(xs), min(ys), max(xs), max(ys))


def rect_contour(x0, y0, x1, y1, cw=True):
    """Return a clean TrueType rectangle contour (default clockwise = solid outer)."""
    x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
    if cw:
        pts = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
    else:
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return (pts, [1, 1, 1, 1])


def polygon_signed_area(pts):
    n = len(pts)
    s = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def ensure_outer_cw(contour):
    """Ensure outer contour is clockwise (negative signed area in Y-up)."""
    pts, fls = contour
    if polygon_signed_area(pts) > 0:
        return (list(reversed(pts)), list(reversed(fls)))
    return (list(pts), list(fls))


def flatten_contour(coords, flags, steps=10):
    """Flatten a TrueType quadratic contour to a dense polygon (all on-curve)."""
    n = len(coords)
    if n == 0:
        return []
    # Build explicit on-off-on segments
    # Rotate so we start on an on-curve point if possible
    first_on = None
    for i, fl in enumerate(flags):
        if fl & 1:
            first_on = i
            break
    if first_on is None:
        # All off-curve: insert implied midpoint before index 0
        p_prev = coords[-1]
        p_curr = coords[0]
        start_pt = ((p_prev[0] + p_curr[0]) / 2.0, (p_prev[1] + p_curr[1]) / 2.0)
        seq = [(start_pt, 1)] + list(zip(coords, flags))
    else:
        seq = list(zip(coords[first_on:] + coords[:first_on], flags[first_on:] + flags[:first_on]))

    poly = []
    m = len(seq)
    i = 0
    cur_pt = seq[0][0]
    poly.append((float(cur_pt[0]), float(cur_pt[1])))
    i = 1
    while i <= m:
        pt, fl = seq[i % m]
        if fl & 1:
            poly.append((float(pt[0]), float(pt[1])))
            cur_pt = pt
            i += 1
        else:
            # One or more off-curve points ending at next on-curve (or implied midpoint)
            offs = []
            while i < m and not (seq[i % m][1] & 1):
                offs.append(seq[i % m][0])
                i += 1
            if i == m and not (seq[0][1] & 1):
                end_pt = cur_pt
            else:
                end_pt = seq[i % m][0]
                i += 1
            # Expand implied midpoints
            qpts = [cur_pt]
            for k, off in enumerate(offs):
                if k < len(offs) - 1:
                    nxt = offs[k + 1]
                    qpts.append(off)
                    qpts.append(((off[0] + nxt[0]) / 2.0, (off[1] + nxt[1]) / 2.0))
                else:
                    qpts.append(off)
                    qpts.append(end_pt)
            for k in range(0, len(qpts) - 2, 2):
                p0, p1, p2 = qpts[k], qpts[k + 1], qpts[k + 2]
                for s in range(1, steps + 1):
                    t = s / float(steps)
                    mt = 1.0 - t
                    poly.append((
                        mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                        mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1],
                    ))
            cur_pt = end_pt
    # Remove trailing duplicate close point
    if len(poly) > 1 and abs(poly[0][0] - poly[-1][0]) < 1e-4 and abs(poly[0][1] - poly[-1][1]) < 1e-4:
        poly.pop()
    return poly


def clip_polygon_xmax(poly, x_max):
    """Sutherland-Hodgman clip polygon to half-plane x <= x_max."""
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        in1 = p1[0] <= x_max
        in2 = p2[0] <= x_max
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            if abs(p2[0] - p1[0]) > 1e-9:
                t = (x_max - p1[0]) / (p2[0] - p1[0])
                out.append((x_max, p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            if abs(p2[0] - p1[0]) > 1e-9:
                t = (x_max - p1[0]) / (p2[0] - p1[0])
                out.append((x_max, p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    return out


def clip_contours_right(contours, x_cut, keep_shiro_to=None):
    """
    Clip contours to x <= x_cut (preserving holes/winding).
    If keep_shiro_to is given, also add a clean shirorekha bar extending to keep_shiro_to.
    """
    out = []
    for coords, flags in contours:
        poly = flatten_contour(coords, flags, steps=10)
        clipped = clip_polygon_xmax(poly, x_cut)
        if len(clipped) >= 3 and abs(polygon_signed_area(clipped)) > 100:
            # Deduplicate adjacent identical integer points
            int_pts = []
            for px, py in clipped:
                ip = (int(round(px)), int(round(py)))
                if not int_pts or int_pts[-1] != ip:
                    int_pts.append(ip)
            if len(int_pts) > 1 and int_pts[0] == int_pts[-1]:
                int_pts.pop()
            if len(int_pts) >= 3:
                out.append((int_pts, [1] * len(int_pts)))
    if keep_shiro_to is not None and keep_shiro_to > x_cut:
        out.append(rect_contour(x_cut - 40, SHIRO_BOT, keep_shiro_to, SHIRO_TOP, cw=True))
    return out


def clip_polygon_xmin(poly, x_min):
    """Sutherland-Hodgman clip polygon to half-plane x >= x_min."""
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        in1 = p1[0] >= x_min
        in2 = p2[0] >= x_min
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            if abs(p2[0] - p1[0]) > 1e-9:
                t = (x_min - p1[0]) / (p2[0] - p1[0])
                out.append((x_min, p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            if abs(p2[0] - p1[0]) > 1e-9:
                t = (x_min - p1[0]) / (p2[0] - p1[0])
                out.append((x_min, p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    return out


def clip_contours_left(contours, x_cut):
    """Clip contours to x >= x_cut (preserving holes/winding)."""
    out = []
    for coords, flags in contours:
        poly = flatten_contour(coords, flags, steps=10)
        clipped = clip_polygon_xmin(poly, x_cut)
        if len(clipped) >= 3 and abs(polygon_signed_area(clipped)) > 100:
            int_pts = []
            for px, py in clipped:
                ip = (int(round(px)), int(round(py)))
                if not int_pts or int_pts[-1] != ip:
                    int_pts.append(ip)
            if len(int_pts) > 1 and int_pts[0] == int_pts[-1]:
                int_pts.pop()
            if len(int_pts) >= 3:
                out.append((int_pts, [1] * len(int_pts)))
    return out


def clip_polygon_ymin(poly, y_min):
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        in1 = p1[1] >= y_min
        in2 = p2[1] >= y_min
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            if abs(p2[1] - p1[1]) > 1e-9:
                t = (y_min - p1[1]) / (p2[1] - p1[1])
                out.append((p1[0] + t * (p2[0] - p1[0]), y_min))
        elif not in1 and in2:
            if abs(p2[1] - p1[1]) > 1e-9:
                t = (y_min - p1[1]) / (p2[1] - p1[1])
                out.append((p1[0] + t * (p2[0] - p1[0]), y_min))
            out.append(p2)
    return out


def clip_contours_bottom(contours, y_min):
    out = []
    for coords, flags in contours:
        poly = flatten_contour(coords, flags, steps=10)
        clipped = clip_polygon_ymin(poly, y_min)
        if len(clipped) >= 3 and abs(polygon_signed_area(clipped)) > 100:
            int_pts = []
            for px, py in clipped:
                ip = (int(round(px)), int(round(py)))
                if not int_pts or int_pts[-1] != ip:
                    int_pts.append(ip)
            if len(int_pts) > 1 and int_pts[0] == int_pts[-1]:
                int_pts.pop()
            if len(int_pts) >= 3:
                out.append((int_pts, [1] * len(int_pts)))
    return out


def clip_polygon_ymax(poly, y_max):
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        in1 = p1[1] <= y_max
        in2 = p2[1] <= y_max
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            if abs(p2[1] - p1[1]) > 1e-9:
                t = (y_max - p1[1]) / (p2[1] - p1[1])
                out.append((p1[0] + t * (p2[0] - p1[0]), y_max))
        elif not in1 and in2:
            if abs(p2[1] - p1[1]) > 1e-9:
                t = (y_max - p1[1]) / (p2[1] - p1[1])
                out.append((p1[0] + t * (p2[0] - p1[0]), y_max))
            out.append(p2)
    return out


def clip_contours_top(contours, y_max):
    out = []
    for coords, flags in contours:
        poly = flatten_contour(coords, flags, steps=10)
        clipped = clip_polygon_ymax(poly, y_max)
        if len(clipped) >= 3 and abs(polygon_signed_area(clipped)) > 100:
            int_pts = []
            for px, py in clipped:
                ip = (int(round(px)), int(round(py)))
                if not int_pts or int_pts[-1] != ip:
                    int_pts.append(ip)
            if len(int_pts) > 1 and int_pts[0] == int_pts[-1]:
                int_pts.pop()
            if len(int_pts) >= 3:
                out.append((int_pts, [1] * len(int_pts)))
    return out


def make_glyph(contours, overlap=False):
    """Build a TrueType Glyph object from list of (coords, flags)."""
    g = Glyph()
    g.program = ttProgram.Program()
    if not contours:
        g.numberOfContours = 0
        g.xMin = g.yMin = g.xMax = g.yMax = 0
        return g
    all_pts = []
    all_flags = []
    end_pts = []
    for coords, flags in contours:
        if len(coords) < 3:
            continue
        all_pts.extend(coords)
        all_flags.extend(int(fl & 0x01) for fl in flags)
        end_pts.append(len(all_pts) - 1)
    if not end_pts:
        g.numberOfContours = 0
        g.xMin = g.yMin = g.xMax = g.yMax = 0
        return g
    if overlap:
        all_flags[0] |= 0x40  # OVERLAP_SIMPLE for clean nonzero fill across apps/PDF
    g.numberOfContours = len(end_pts)
    g.coordinates = GlyphCoordinates(all_pts)
    g.flags = bytearray(all_flags)
    g.endPtsOfContours = end_pts
    return g


def stretch_matra_i_contours(base_contours, extra_dx):
    """
    Stretch only the rightward sweeping arch of matraI (ि) so its hook lands directly
    above the vertical stem of narrow, medium, wide, and multi-consonant clusters.
    Base matraI (g079): adv=548, stem occupies x=[0, ~560], top arch overhangs to x=1592.
    """
    if extra_dx == 0:
        return [ (list(c), list(f)) for c, f in base_contours ]
    # Thresholds in scaled units (2.56x)
    # Only points clearly past the stem top-corner (x > 640 and y > 1180) move right by extra_dx
    # Wait: the arch curves down at the right end (hook tip goes down to ~y=950, x~1300-1592)!
    # So move ALL points with x > 680 rightward by extra_dx!
    # Check: stem itself stops around x <= 560 (except shirorekha bar ending at ~594).
    out = []
    for coords, flags in base_contours:
        new_c = []
        for x, y in coords:
            if x > 640:
                new_c.append((int(round(x + extra_dx)), y))
            else:
                new_c.append((x, y))
        out.append((new_c, list(flags)))
    return out


def make_circle_contour(cx, cy, rx, ry=None, n=16, cw=True):
    if ry is None:
        ry = rx
    pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        if cw:
            ang = -ang
        pts.append((int(round(cx + rx * math.cos(ang))), int(round(cy + ry * math.sin(ang)))))
    return (pts, [1] * len(pts))


def get_stem_top_x(src_font, gid, default_adv_u, side="right"):
    """Estimate the horizontal center of a glyph's vertical stem just below shirorekha."""
    contours = extract_contours(src_font, gid, scale=SCALE)
    if not contours:
        return int(round(default_adv_u * 0.55))
    # Probe y around 850 (between mid and shirorekha bottom 1121)
    y_probe = 850.0
    xs = []
    for coords, flags in contours:
        poly = flatten_contour(coords, flags, steps=8)
        m = len(poly)
        for i in range(m):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % m]
            if (y0 <= y_probe < y1) or (y1 <= y_probe < y0):
                t = (y_probe - y0) / (y1 - y0)
                xs.append(x0 + t * (x1 - x0))
    xs.sort()
    spans = []
    for i in range(0, len(xs) - 1, 2):
        spans.append((xs[i], xs[i + 1], xs[i + 1] - xs[i]))
    if not spans:
        return int(round(default_adv_u * 0.55))
    if side == "right":
        # Pick rightmost substantial vertical stem (width >= 150u)
        good = [sp for sp in spans if sp[2] >= 150]
        sp = good[-1] if good else spans[-1]
        return int(round((sp[0] + sp[1]) / 2.0))
    elif side == "center":
        b0, _, b1, _ = contours_bbox(contours)
        return int(round((b0 + b1) / 2.0))
    else:
        sp = spans[0]
        return int(round((sp[0] + sp[1]) / 2.0))


def main():
    print("Loading source fonts...")
    gan = TTFont(SRC_GANESS)
    lat = TTFont(SRC_LATIN)

    def g_adv(gid):
        return int(round(gan["hmtx"][gan.getGlyphOrder()[gid]][0] * SCALE))

    def g_contours(gid, dx=0.0, dy=0.0, scale=SCALE):
        return extract_contours(gan, gid, scale=scale, dx=dx, dy=dy)

    # Storage: glyph_name -> (contours, advance_width, is_overlap)
    glyphs = {}
    cmap = {}

    def add_glyph(name, contours, adv, cp=None, overlap=False):
        assert name not in glyphs, f"Duplicate glyph name collision: {name}"
        glyphs[name] = (contours, int(round(adv)), overlap)
        if cp is not None:
            cmap[cp] = name

    # Special zero/control glyphs
    # .notdef: clean bold hollow box
    notdef_c = [
        rect_contour(160, 0, 1080, 1340, cw=True),
        rect_contour(320, 160, 920, 1180, cw=False),
    ]
    add_glyph(".notdef", notdef_c, 1240, overlap=False)
    add_glyph("space", [], int(round(240 * SCALE)), cp=0x0020)
    add_glyph("nbspace", [], int(round(240 * SCALE)), cp=0x00A0)
    add_glyph("zwj", [], 0, cp=0x200D)
    add_glyph("zwnj", [], 0, cp=0x200C)

    # Dotted circle U+25CC for isolated combining mark display
    dc_pts = []
    for k in range(12):
        ang = 2.0 * math.pi * k / 12.0
        cx = 640 + 430 * math.cos(ang)
        cy = 560 + 430 * math.sin(ang)
        dc_pts.append(make_circle_contour(cx, cy, 78, 78, n=10, cw=True))
    add_glyph("dottedcircle", dc_pts, 1280, cp=0x25CC)

    # -----------------------------------------------------------------------
    # 1. VERIFIED DIRECT GANESS GLYPHS (Pure Nepali Devanagari!)
    # -----------------------------------------------------------------------
    # Helper to copy directly
    def add_gan(name, gid, cp=None, adv_override=None, dx=0.0, dy=0.0):
        c = g_contours(gid, dx=dx, dy=dy)
        adv = g_adv(gid) if adv_override is None else adv_override
        add_glyph(name, c, adv, cp=cp, overlap=False)
        return c, adv

    # Pure Nepali Devanagari Digits ०-९ (100% authentic Ganess!)
    digit_map = [
        ("zero.deva",  12, 0x0966),  # ०  ')'
        ("one.deva",    4, 0x0967),  # १  '!'
        ("two.deva",   35, 0x0968),  # २  '@'
        ("three.deva",  6, 0x0969),  # ३  '#'
        ("four.deva",   7, 0x096A),  # ४  '$'
        ("five.deva",   8, 0x096B),  # ५  '%'  (Pure Nepali ५)
        ("six.deva",   65, 0x096C),  # ६  '^'
        ("seven.deva",  9, 0x096D),  # ७  '&'
        ("eight.deva", 13, 0x096E),  # ८  '*'  (Pure Nepali ८)
        ("nine.deva",  11, 0x096F),  # ९  '('  (Pure Nepali ९)
    ]
    for gname, gid, cp in digit_map:
        add_gan(gname, gid, cp=cp)

    # Independent Vowels (direct)
    c_a, adv_a = add_gan("a", 70, cp=0x0905)     # अ
    c_i, adv_i = add_gan("i", 50, cp=0x0907)     # इ
    c_u, adv_u = add_gan("u", 83, cp=0x0909)     # उ
    c_r, adv_r = add_gan("rVocalic", 38, cp=0x090B)  # ऋ
    c_e, adv_e = add_gan("e", 51, cp=0x090F)     # ए

    # Spacing Matras & Signs (direct)
    c_aa, adv_aa = add_gan("matraAa", 73, cp=0x093E)     # ा
    c_mi, adv_mi = add_gan("matraI", 79, cp=0x093F)      # ि
    c_mii, adv_mii = add_gan("matraIi", 47, cp=0x0940)   # ी
    add_gan("visarga", 48, cp=0x0903)                    # ः
    c_danda, adv_danda = add_gan("danda", 17, cp=0x0964) # ।
    add_gan("om", 142, cp=0x0950)                        # ॐ

    # Double Danda ॥ (composed from two clean dandas)
    danda_gap = int(round(190 * SCALE))
    danda_dx = int(round(145 * SCALE))
    # Source danda sits at x=[142*2.56=364, 252*2.56=645] (w=282, adv=768)
    dd_c1 = shift_contours(c_danda, dx=-90)
    dd_c2 = shift_contours(c_danda, dx=320)
    add_glyph("dblDanda", dd_c1 + dd_c2, 1080, cp=0x0965, overlap=False)

    # Zero-width marks (direct from Ganess — we keep their shapes and recenter them cleanly at x=0
    # so GPOS abvm/blwm anchors attach every single mark accurately!)
    def extract_centered_mark(gid, ref_mode="center", dy=0.0, scale=SCALE):
        c = g_contours(gid, dy=dy, scale=scale)
        x0, y0, x1, y1 = contours_bbox(c)
        if ref_mode == "center":
            cx = (x0 + x1) / 2.0
            c = shift_contours(c, dx=-cx)
        elif ref_mode == "right":
            c = shift_contours(c, dx=-x1)
        return c

    c_anusvara = extract_centered_mark(14)           # ं dot
    c_chandra = extract_centered_mark(41)            # ँ chandrabindu
    c_halant = extract_centered_mark(63)             # ् virama
    c_reph = extract_centered_mark(94)               # reph र्
    c_matraE = extract_centered_mark(64)             # े
    c_matraAi = extract_centered_mark(96)            # ै
    c_matraU = extract_centered_mark(10)             # ु
    c_matraUu = extract_centered_mark(5)             # ू
    c_matraR = extract_centered_mark(62)             # ृ
    c_rakar = extract_centered_mark(95)              # ्र diagonal
    c_caret = extract_centered_mark(117)             # ^ caret rakar for ट/ठ/ड/ढ/छ

    # Shift above-base marks so their bottom sits cleanly right above/on shirorekha top (1275)
    def align_mark_bot(c, target_bot):
        _, y0, _, _ = contours_bbox(c)
        return shift_contours(c, dy=target_bot - y0)

    def align_mark_top(c, target_top):
        _, _, _, y1 = contours_bbox(c)
        return shift_contours(c, dy=target_top - y1)

    c_matraE = align_mark_bot(c_matraE, SHIRO_TOP - 8)
    c_matraAi = align_mark_bot(c_matraAi, SHIRO_TOP - 8)
    c_reph = align_mark_bot(c_reph, SHIRO_TOP - 10)
    c_anusvara = align_mark_bot(c_anusvara, SHIRO_TOP + 52)
    c_chandra = align_mark_bot(c_chandra, SHIRO_TOP + 34)
    c_matraU = align_mark_top(c_matraU, 0)
    c_matraUu = align_mark_top(c_matraUu, 0)
    c_matraR = align_mark_top(c_matraR, 0)
    c_halant = align_mark_top(c_halant, -40)

    # Candra E (ॅ) mark: extract just the crescent from chandrabindu (contour 0 without dot)
    chandra_raw = g_contours(41)
    # Identify the crescent contour (larger width)
    cres_only = [max(chandra_raw, key=lambda cf: contours_bbox([cf])[2] - contours_bbox([cf])[0])]
    cx0, _, cx1, _ = contours_bbox(cres_only)
    c_candraE = align_mark_bot(shift_contours(cres_only, dx=-(cx0 + cx1) / 2.0), SHIRO_TOP + 34)

    # Nukta dot (़): smaller crisp circle matching Ganess stroke weight
    c_nukta = [make_circle_contour(0, -145, 118, 118, n=14, cw=True)]

    # Double vocalic R mark (ॄ): two stacked ृ curves side-by-side/offset
    c_matraRr = scale_contours(c_matraR, sx=0.82, sy=0.82, ox=0, oy=0, dx=-95, dy=0) + \
                scale_contours(c_matraR, sx=0.82, sy=0.82, ox=0, oy=0, dx=110, dy=-95)

    # Register zero-width marks
    add_glyph("chandrabindu", c_chandra, 0, cp=0x0901)
    add_glyph("anusvara", c_anusvara, 0, cp=0x0902)
    add_glyph("nukta", c_nukta, 0, cp=0x093C)
    add_glyph("matraU", c_matraU, 0, cp=0x0941)
    add_glyph("matraUu", c_matraUu, 0, cp=0x0942)
    add_glyph("matraR", c_matraR, 0, cp=0x0943)
    add_glyph("matraRr", c_matraRr, 0, cp=0x0944, overlap=True)
    add_glyph("matraCandraE", c_candraE, 0, cp=0x0945)
    add_glyph("matraShortE", shift_contours(c_matraE, dy=0), 0, cp=0x0946)
    add_glyph("matraE", c_matraE, 0, cp=0x0947)
    add_glyph("matraAi", c_matraAi, 0, cp=0x0948)
    add_glyph("halant", c_halant, 0, cp=0x094D)
    add_glyph("reph", c_reph, 0)
    add_glyph("rakar", c_rakar, 0)
    add_glyph("rakarCaret", align_mark_top(c_caret, -15), 0)

    # -----------------------------------------------------------------------
    # 2. Direct Consonants & Half Forms
    # -----------------------------------------------------------------------
    direct_cons = [
        ("ka",   86, 0x0915),  # क
        ("kha",  89, 0x0916),  # ख
        ("ga",   88, 0x0917),  # ग
        ("gha",  22, 0x0918),  # घ
        ("nga", 116, 0x0919),  # ङ
        ("ca",   85, 0x091A),  # च
        ("cha",  24, 0x091B),  # छ
        ("ja",   75, 0x091C),  # ज
        # jha (0x091D) is composed PURE NEPALI भ + m-hook below!
        ("nya",  67, 0x091E),  # ञ
        ("tta",  25, 0x091F),  # ट
        ("ttha", 26, 0x0920),  # ठ
        ("dda",  27, 0x0921),  # ड
        ("ddha", 28, 0x0922),  # ढ
        # nna (0x0923) composed from ण् + ा
        ("ta",   87, 0x0924),  # त
        ("tha",  92, 0x0925),  # थ
        ("da",   69, 0x0926),  # द
        ("dha",  90, 0x0927),  # ध
        ("na",   74, 0x0928),  # न
        ("pa",   78, 0x092A),  # प
        ("pha", 100, 0x092B),  # फ
        ("ba",   68, 0x092C),  # ब
        ("bha",  72, 0x092D),  # भ
        ("ma",   71, 0x092E),  # म
        ("ya",   82, 0x092F),  # य
        ("ra",   18, 0x0930),  # र
        ("la",   81, 0x0932),  # ल
        ("va",   77, 0x0935),  # व
        ("sha",  93, 0x0936),  # श
        # ssa (0x0937) composed from ष् + ा
        ("sa",   30, 0x0938),  # स
        ("ha",   91, 0x0939),  # ह
    ]
    for gn, gid, cp in direct_cons:
        add_gan(gn, gid, cp=cp)

    # Alternate Hindi झ forms for ss01
    add_gan("jha.alt1", 134)
    add_gan("jha.alt2", 121)
    add_gan("jha_half.alt", 101)

    # Alternate र / य / ह glyphs kept internal if useful
    add_gan("ra.alt", 155)
    add_gan("ya.alt", 131)

    # Direct Half Forms
    direct_halves = [
        ("ka_half",   54),  # क्
        ("kha_half",  57),  # ख्
        ("ga_half",   56),  # ग्
        ("gha_half", 113),  # घ्
        ("ca_half",   53),  # च्
        ("ja_half",   43),  # ज्
        ("nya_half",  97),  # ञ्
        ("nna_half",  19),  # ण्
        ("ta_half",   55),  # त्
        ("tha_half",  60),  # थ्
        ("dha_half",  58),  # ध्
        ("na_half",   42),  # न्
        ("pa_half",   46),  # प्
        ("ba_half",   36),  # ब्
        ("bha_half",  40),  # भ्
        ("ma_half",   39),  # म्
        ("la_half",   49),  # ल्
        ("va_half",   45),  # व्
        ("sha_half",  61),  # श्
        ("ssa_half",  76),  # ष्
        ("sa_half",   29),  # स् (native g029)
        ("kssa_half", 44),  # क्ष्
        ("tta_ta_half", 102),  # त्त्
    ]
    for gn, gid in direct_halves:
        add_gan(gn, gid)

    # Direct Conjuncts in source font!
    direct_conj = [
        ("jnya",    20),   # ज्ञ
        ("tra",     84),   # त्र
        ("shra",    33),   # श्र
        ("tta_ta",  52),   # त्त
        ("dd_da",   21),   # द्द (cursive Nepali)
        ("dva",    140),   # द्व
        ("d_dha",   23),   # द्ध
        ("dra",    171),   # द्र
        ("tt_tta", 115),   # ट्ट
        ("tt_ttha",122),   # ट्ठ
        ("ngka",   119),   # ङ्क
        ("ngkha",  161),   # ङ्ख
        ("ngga",   123),   # ङ्ग
        ("ruu",     34),   # रू
    ]
    for gn, gid in direct_conj:
        add_gan(gn, gid)

    # Double-check g059 (X) vs composed ह्म: let's inspect g059 in qa_proof.png too —
    # store g059 as hma_src and use composed crisp hma OR g059; actually let's check both!
    add_gan("hma_src", 59)

    # -----------------------------------------------------------------------
    # 3. COMPOSED DEVANAGARI GLYPHS (100% Authentic Ganess Parts!)
    # -----------------------------------------------------------------------

    # Helper: stitch two spacing glyphs flush at adv1
    def join_parts(name, parts, cp=None, adv_override=None):
        """parts = list of (glyph_name, dx, dy)"""
        all_c = []
        tot_adv = 0
        for p_gn, dx, dy in parts:
            pc, padv, _ = glyphs[p_gn]
            all_c.extend(shift_contours(pc, dx=dx, dy=dy))
            tot_adv = max(tot_adv, dx + padv)
        adv = tot_adv if adv_override is None else adv_override
        add_glyph(name, all_c, adv, cp=cp, overlap=True)
        return all_c, adv

    # Independent Vowels
    join_parts("aa", [("a", 0, 0), ("matraAa", adv_a, 0)], cp=0x0906)  # आ

    # ई = इ + reph hook cleanly perched above इ
    reph_i = shift_contours(c_reph, dx=adv_i * 0.56, dy=0)
    add_glyph("ii", c_i + reph_i, adv_i, cp=0x0908, overlap=True)

    # ऊ = उ + smooth bold curved tail emerging from उ's mid-curve (matching Ganess stroke ~290u)
    # उ (g083) x=[-2, 1260], adv=1208.
    uu_tail_pts = [
        (920, 725), (1080, 775), (1260, 780), (1440, 720),
        (1585, 585), (1665, 395), (1660, 175), (1570, 20),
        (1400, -55), (1250, -35), (1185, 95), (1235, 220),
        (1345, 270), (1385, 385), (1330, 495), (1185, 535),
        (930, 520),
    ]
    uu_tail = [(uu_tail_pts, [1] * len(uu_tail_pts))]
    add_glyph("uu", c_u + uu_tail, adv_u + 490, cp=0x090A, overlap=True)

    # ॠ = ऋ + extra bottom curve loop tucked closer
    r_extra = scale_contours(c_matraR, sx=0.98, sy=0.92, ox=0, oy=0, dx=adv_r * 0.50, dy=-55)
    add_glyph("rrVocalic", c_r + r_extra, adv_r, cp=0x0960, overlap=True)

    # ऌ, ॡ (rare Sanskrit vowels)
    c_lvoc = g_contours(81, scale=0.82, dy=0)
    lvoc_shiro = [rect_contour(0, SHIRO_BOT, int(round(glyphs["la"][1] * 0.82)) + OVERHANG_R, SHIRO_TOP)]
    add_glyph("lVocalic", lvoc_shiro + shift_contours(c_lvoc, dy=0) + scale_contours(c_matraU, sx=0.85, sy=0.85, ox=0, oy=0, dx=480, dy=0), int(round(glyphs["la"][1] * 0.82)), cp=0x090C, overlap=True)
    add_glyph("llVocalic", glyphs["lVocalic"][0] + scale_contours(c_matraU, sx=0.85, sy=0.85, ox=0, oy=0, dx=620, dy=-120), glyphs["lVocalic"][1], cp=0x0961, overlap=True)

    # ऐ = ए + े
    e_stem_x = get_stem_top_x(gan, 51, adv_e, side="right")
    add_glyph("ai", c_e + shift_contours(c_matraE, dx=e_stem_x - 30), adv_e, cp=0x0910, overlap=True)
    # ऎ = ए + short E
    add_glyph("shortE", c_e + shift_contours(c_candraE, dx=e_stem_x - 80), adv_e, cp=0x090E, overlap=True)
    # ऍ = ए + candra
    add_glyph("candraE", c_e + shift_contours(c_candraE, dx=e_stem_x - 80), adv_e, cp=0x090D, overlap=True)
    # ॲ = अ + candra
    a_stem_x = adv_a + adv_aa // 2
    add_glyph("candraA", c_a + shift_contours(c_candraE, dx=adv_a - 260), adv_a, cp=0x0972, overlap=True)
    # ऑ = आ + candra
    add_glyph("candraO", glyphs["aa"][0] + shift_contours(c_candraE, dx=adv_a + adv_aa // 2 - 40), adv_a + adv_aa, cp=0x0911, overlap=True)
    # ओ = आ + े
    add_glyph("o", glyphs["aa"][0] + shift_contours(c_matraE, dx=adv_a + adv_aa // 2 + 20), adv_a + adv_aa, cp=0x0913, overlap=True)
    # ऒ = आ + short E
    add_glyph("shortO", glyphs["aa"][0] + shift_contours(c_candraE, dx=adv_a + adv_aa // 2 - 40), adv_a + adv_aa, cp=0x0912, overlap=True)
    # औ = आ + ै
    add_glyph("au", glyphs["aa"][0] + shift_contours(c_matraAi, dx=adv_a + adv_aa // 2 + 20), adv_a + adv_aa, cp=0x0914, overlap=True)

    # Spacing Matras composed
    add_glyph("matraO", c_aa + shift_contours(c_matraE, dx=adv_aa // 2 + 40), adv_aa, cp=0x094B, overlap=True)
    add_glyph("matraAu", c_aa + shift_contours(c_matraAi, dx=adv_aa // 2 + 40), adv_aa, cp=0x094C, overlap=True)
    add_glyph("matraCandraO", c_aa + shift_contours(c_candraE, dx=adv_aa // 2), adv_aa, cp=0x0949, overlap=True)
    add_glyph("matraShortO", c_aa + shift_contours(c_candraE, dx=adv_aa // 2), adv_aa, cp=0x094A, overlap=True)

    # ण, ष, क्ष (authentic half + ा)
    join_parts("nna", [("nna_half", 0, 0), ("matraAa", glyphs["nna_half"][1], 0)], cp=0x0923)
    join_parts("ssa", [("ssa_half", 0, 0), ("matraAa", glyphs["ssa_half"][1], 0)], cp=0x0937)
    join_parts("kssa", [("kssa_half", 0, 0), ("matraAa", glyphs["kssa_half"][1], 0)])

    # PURE NEPALI झ (U+091D) = भ (g072) + m-hook (g080)!
    # Inspect: भ adv=588*2.56=1505, m-hook c0 shiro=[-70,322], c1 curl=[-70,251]
    c_bha_src = g_contours(72)
    c_mhook = g_contours(80, dx=g_adv(72) - 8)
    # Slightly ensure smooth top shirorekha across भ + m-hook
    jha_adv = g_adv(72) + int(round(255 * SCALE))
    jha_c = c_bha_src + c_mhook
    add_glyph("jha", jha_c, jha_adv, cp=0x091D, overlap=True)

    # Half Nepali झ् (for clusters like झ्+य -> झ्य, झ्+न): keep भ + clipped right curl or full curl with subtle cut
    jha_half_c = clip_contours_right(jha_c, jha_adv - 120, keep_shiro_to=jha_adv - 40)
    # Even cleaner: Nepali झ् keeps the right curl cleanly and attaches halant OR uses g072+m-hook slightly narrower
    # Actually let's use full pure Nepali झ + halant for झ् (super clear & never looks like भ!) OR keep clipped right curl.
    #Wait: let's add jha_half as भ + clipped m-hook? No, in Devanagari typing झ्+य with pure Nepali झ
    # literally renders as Nepali झ + halant or slightly tightened झ + य. Using full-shape झ् WITH halant guarantees readability!
    add_glyph("jha_half", jha_c + shift_contours(c_halant, dx=adv_a * 0.55 if False else 1340, dy=0), jha_adv, overlap=True)

    # Half फ् (from g100 = फ): clip right outer tip slightly so it joins the next consonant tightly!
    # Wait: g100 (adv=1436) has stem around x=[?, ~1180] and hook out to x=1556.
    # For half फ्, clip hook right side after stem (just like क् g054!)
    c_pha_full, adv_pha, _ = glyphs["pha"]
    pha_stem_x = get_stem_top_x(gan, 100, adv_pha, side="right")
    # Clip right hook cleanly around x = adv_pha - 190
    pha_half_c = clip_contours_right(c_pha_full, adv_pha - 160, keep_shiro_to=adv_pha - 60)
    add_glyph("pha_half", pha_half_c, adv_pha - 120, overlap=True)

    # Half ज्ञ्, त्र्, श्र् (clip right vertical stem cleanly!)
    for base_gn, base_gid, half_gn in [("jnya", 20, "jnya_half"), ("tra", 84, "tra_half"), ("shra", 33, "shra_half")]:
        bc, badv, _ = glyphs[base_gn]
        scx = get_stem_top_x(gan, base_gid, badv, side="right")
        cut_x = scx - 165
        hc = clip_contours_right(bc, cut_x, keep_shiro_to=cut_x + 115)
        add_glyph(half_gn, hc, cut_x + 70, overlap=True)

    # Half य् (rare, e.g. य्य): clip right stem of य
    ya_c, ya_adv, _ = glyphs["ya"]
    ya_scx = get_stem_top_x(gan, 82, ya_adv, side="right")
    ya_cut = ya_scx - 165
    add_glyph("ya_half", clip_contours_right(ya_c, ya_cut, keep_shiro_to=ya_cut + 115), ya_cut + 70, overlap=True)

    # Authentic bold रु (र + waist-attached curved ु hook matching g034 रू weight!)
    ra_c, ra_adv, _ = glyphs["ra"]
    ru_adv = 1360
    # Smooth curved hook emerging right from र's waist (x=680..914, y=520..760), sweeping right & down-left
    ru_hook_pts = [
        (680, 745), (900, 765), (1095, 760), (1250, 690),
        (1345, 560), (1355, 395), (1285, 240), (1145, 145),
        (985, 125), (895, 210), (930, 325), (1035, 365),
        (1100, 425), (1075, 505), (955, 540), (680, 520),
    ]
    ru_hook = [(ru_hook_pts, [1] * len(ru_hook_pts))]
    ru_shiro = [rect_contour(0, SHIRO_BOT, ru_adv + OVERHANG_R, SHIRO_TOP, cw=True)]
    add_glyph("ru", ra_c + ru_hook + ru_shiro, ru_adv, overlap=True)

    # Authentic native Eyelash Ra र्‍ (gid 114, U+00A5 ¥ in Ganess — floating curve + shirorekha)
    add_gan("ra_eyelash", 114)

    # ळ (Marathi/Sanskrit Lla, U+0933) — cleanly composed mirrored double-loop matching Ganess weight
    lla_c = (
        scale_contours(g_contours(81), sx=0.72, sy=0.90, ox=0, oy=0, dx=0, dy=0)
        + [rect_contour(0, SHIRO_BOT, 1280, SHIRO_TOP)]
    )
    add_glyph("lla", lla_c, 1240, cp=0x0933, overlap=True)
    add_glyph("lla_half", lla_c + shift_contours(c_halant, dx=980), 1240, overlap=True)

    # Avagraha ऽ (U+093D), Abbreviation ॰ (U+0970)
    av_src = scale_contours(g_contours(27), sx=0.75, sy=1.08, ox=0, oy=0, dx=0, dy=-120)
    # Remove shirorekha from top of avagraha by clipping top below 1100
    av_c = clip_contours_top(av_src, 1100)
    add_glyph("avagraha", av_c, 920, cp=0x093D, overlap=False)
    abbr_c = [
        make_circle_contour(420, 650, 260, 260, n=18, cw=True),
        make_circle_contour(420, 650, 110, 110, n=14, cw=False),
    ]
    add_glyph("abbrSign", abbr_c, 840, cp=0x0970, overlap=False)

    # Nukta consonants U+0958..U+095F (precomposed with bold Ganess nukta dot underneath!)
    nukta_pairs = [
        ("qa",   "ka",  0x0958),
        ("khha", "kha", 0x0959),
        ("ghha", "ga",  0x095A),
        ("za",   "ja",  0x095B),
        ("dddha","dda", 0x095C),
        ("rha",  "ddha",0x095D),
        ("fa",   "pha", 0x095E),
        ("yya",  "ya",  0x095F),
    ]
    for ngn, bgn, cp in nukta_pairs:
        bc, badv, _ = glyphs[bgn]
        bx0, by0, bx1, _ = contours_bbox(bc)
        ncx = (bx0 + bx1) / 2.0
        ncy = min(by0, 0) - 165
        add_glyph(ngn, bc + shift_contours(c_nukta, dx=ncx, dy=ncy + 145), badv, cp=cp, overlap=True)

    # -----------------------------------------------------------------------
    # 4. RAKAR CONJUNCTS (rkrf) — Authentic Ganess Diagonal & Caret Rakar!
    # -----------------------------------------------------------------------
    # Diagonal rakar (g125 ») — bolder and deeper (y=[-330, +369]) than g095 so ्र is unmistakable!
    c_rakar_bold = g_contours(125)
    rk_x0, rk_y0, rk_x1, rk_y1 = contours_bbox(c_rakar_bold)

    # Measure raw gids for stem positioning
    stem_rakar_defs = [
        ("ka_rakar",   "ka",   86),
        ("kha_rakar",  "kha",  89),
        ("ga_rakar",   "ga",   88),
        ("gha_rakar",  "gha",  22),
        ("ca_rakar",   "ca",   85),
        ("ja_rakar",   "ja",   75),
        ("nna_rakar",  "nna",  None),
        ("tha_rakar",  "tha",  92),
        ("dha_rakar",  "dha",  90),
        ("na_rakar",   "na",   74),
        ("pa_rakar",   "pa",   78),
        ("pha_rakar",  "pha",  100),
        ("ba_rakar",   "ba",   68),
        ("bha_rakar",  "bha",  72),
        ("ma_rakar",   "ma",   71),
        ("ya_rakar",   "ya",   82),
        ("la_rakar",   "la",   81),
        ("va_rakar",   "va",   77),
        ("ssa_rakar",  "ssa",  None),
        ("sa_rakar",   "sa",   30),
        ("kssa_rakar", "kssa", None),
        ("jnya_rakar", "jnya", 20),
    ]
    for rname, bname, gid in stem_rakar_defs:
        bc, badv, _ = glyphs[bname]
        if gid is not None:
            sx = get_stem_top_x(gan, gid, badv, side="right")
        else:
            sx = badv - 285
        # Special case: क, फ have central stems
        if bname == "ka":
            sx = 850
        elif bname == "pha":
            sx = 820
        elif bname == "va" or bname == "ba":
            sx = badv - 270
        # Anchor top-right tip of g125 cleanly into vertical stem, sweeping down to y≈-330
        rk = shift_contours(c_rakar_bold, dx=(sx + 40) - rk_x1, dy=0)
        add_glyph(rname, bc + rk, badv, overlap=True)

    # Pure Nepali झ्र (jha_rakar)
    add_glyph(
        "jha_rakar",
        glyphs["jha"][0] + shift_contours(c_rakar_bold, dx=(1220 + 40) - rk_x1, dy=0),
        glyphs["jha"][1],
        overlap=True,
    )

    # Caret rakar (g117 ^) for round-bottomed consonants: ट्र, ठ्र, ड्र, ढ्र, छ्र, ङ्र!
    caret_defs = [
        ("tta_rakar",  "tta"),
        ("ttha_rakar", "ttha"),
        ("dda_rakar",  "dda"),
        ("ddha_rakar", "ddha"),
        ("cha_rakar",  "cha"),
        ("nga_rakar",  "nga"),
    ]
    for rname, bname in caret_defs:
        bc, badv, _ = glyphs[bname]
        bx0, by0, bx1, _ = contours_bbox(bc)
        cx = (bx0 + bx1) / 2.0
        rk = align_mark_top(shift_contours(c_caret, dx=cx), by0 + 40)
        add_glyph(rname, bc + rk, badv, overlap=True)

    # ह्र (ha_rakar): bold diagonal tick protruding cleanly below/left of ह's lower curve
    hc, hadv, _ = glyphs["ha"]
    h_rk = shift_contours(scale_contours(c_rakar_bold, sx=0.90, sy=0.90, ox=rk_x1, oy=0), dx=810 - rk_x1, dy=-190)
    add_glyph("ha_rakar", hc + h_rk, hadv, overlap=True)

    # -----------------------------------------------------------------------
    # 5. ESSENTIAL COMPOSED NEPALI CONJUNCTS (क्त, प्त, ष्ट, ष्ठ, ष्ट्र, द्य, द्म, द्भ,
    #    ड्ड, ड्ढ, ङ्घ, ह्म, ह्य, ह्व, हृ, दृ, क्क, त्र्/श्र्, etc.)
    # -----------------------------------------------------------------------
    # ष्ट, ष्ठ, ष्ट्र (CRITICAL for राष्ट्र, राष्ट्रिय, अन्तर्राष्ट्रिय, दृष्टि, सृष्टि!)
    ssa_h_c, ssa_h_adv, _ = glyphs["ssa_half"]
    # Tuck ट/ठ/ट्र cleanly right under/against ष्!
    join_parts("ssta",  [("ssa_half", 0, 0), ("tta",  ssa_h_adv - 95, 0)], adv_override=ssa_h_adv - 95 + glyphs["tta"][1])
    join_parts("sstha", [("ssa_half", 0, 0), ("ttha", ssa_h_adv - 95, 0)], adv_override=ssa_h_adv - 95 + glyphs["ttha"][1])
    join_parts("sstra", [("ssa_half", 0, 0), ("tta_rakar", ssa_h_adv - 95, 0)], adv_override=ssa_h_adv - 95 + glyphs["tta_rakar"][1])
    # Also make a slightly tightened sstra_half? Not needed since ष्ट्र is terminal cluster.

    # क्त (भक्ति, शक्ति, मुक्त, व्यक्ति) = क् + त (actually tucked tightly!)
    join_parts("kta", [("ka_half", 0, 0), ("ta", glyphs["ka_half"][1] - 110, 0)], adv_override=glyphs["ka_half"][1] - 110 + glyphs["ta"][1])
    # क्क (पक्का, ढक्का) = क् + क
    join_parts("kka", [("ka_half", 0, 0), ("ka", glyphs["ka_half"][1] - 90, 0)], adv_override=glyphs["ka_half"][1] - 90 + glyphs["ka"][1])
    # प्त (प्राप्त, गुप्त, समाप्त) = प् + त
    join_parts("pta", [("pa_half", 0, 0), ("ta", glyphs["pa_half"][1] - 80, 0)], adv_override=glyphs["pa_half"][1] - 80 + glyphs["ta"][1])
    # क्र, प्र half forms? Wait: क्र/प्र can be followed by य/व/त -> क् + र is handled by rkrf.

    # Helper: strip ONLY the top shirorekha bar BEFORE scaling a tucked sub-glyph
    def noshiro_sub(gname, sx, sy, dx, dy, y_clip=SHIRO_BOT - 25):
        stripped = clip_contours_top(glyphs[gname][0], y_clip)
        return scale_contours(stripped, sx=sx, sy=sy, ox=0, oy=0, dx=dx, dy=dy)

    # द्य (विद्या, विद्यालय, उद्योग, पद्य): द + right-tucked य
    da_c, da_adv, _ = glyphs["da"]
    ya_dx = da_adv - 255
    ya_c_sub = scale_contours(glyphs["ya"][0], sx=0.82, sy=0.88, ox=0, oy=0, dx=ya_dx, dy=-15)
    add_glyph("dya", da_c + ya_c_sub + [rect_contour(da_adv - 330, SHIRO_BOT, ya_dx + int(round(glyphs["ya"][1] * 0.82)) + OVERHANG_R, SHIRO_TOP)],
              ya_dx + int(round(glyphs["ya"][1] * 0.82)), overlap=True)

    # द्म, द्भ, द्ग, द्ब (clean native-feeling tucked sub-glyphs without double shirorekha!)
    da_body = clip_contours_bottom(da_c, -45)
    add_glyph("dma",  da_body + noshiro_sub("ma",  0.64, 0.62, 310, -470), max(da_adv, 310 + int(round(glyphs["ma"][1] * 0.64)) - 50), overlap=True)
    add_glyph("dbha", da_body + noshiro_sub("bha", 0.60, 0.60, 340, -460), max(da_adv, 340 + int(round(glyphs["bha"][1] * 0.60)) - 50), overlap=True)
    add_glyph("dga",  da_body + noshiro_sub("ga",  0.62, 0.60, 340, -460), max(da_adv, 340 + int(round(glyphs["ga"][1] * 0.62)) - 50), overlap=True)
    add_glyph("dba",  da_body + noshiro_sub("ba",  0.62, 0.60, 340, -460), max(da_adv, 340 + int(round(glyphs["ba"][1] * 0.62)) - 50), overlap=True)

    # दृ (दृष्टि, दृश्य, दृढ) = द + ृ attached cleanly below
    _, da_y0, _, _ = contours_bbox(da_c)
    add_glyph("dri", da_c + align_mark_top(shift_contours(c_matraR, dx=610), da_y0 + 30), da_adv, overlap=True)

    # हृ (हृदय, हृदयाघात) = ह + ृ nestled cleanly inside lower curve of ह
    ha_c, ha_adv, _ = glyphs["ha"]
    _, ha_y0, _, _ = contours_bbox(ha_c)
    add_glyph("hri", ha_c + align_mark_top(shift_contours(c_matraR, dx=650), ha_y0 + 55), ha_adv, overlap=True)

    # ह्म, ह्य, ह्व (ब्रह्मा, ब्राह्मण, सह्य, आह्वान) — full body of म/य/व cleanly tucked!
    ha_hma_top = clip_contours_bottom(ha_c, -40)
    add_glyph("hma", ha_hma_top + noshiro_sub("ma", 0.64, 0.60, 440, -340), max(ha_adv, 1340), overlap=True)
    add_glyph("hya", ha_hma_top + noshiro_sub("ya", 0.64, 0.60, 450, -340), max(ha_adv, 1360), overlap=True)
    add_glyph("hva", ha_hma_top + noshiro_sub("va", 0.62, 0.60, 490, -340), max(ha_adv, 1280), overlap=True)

    # ड्ड (लड्डु, अड्डा) & ड्ढ (stacked vertically just like ट्ट/ट्ठ, zero double shirorekha!)
    dda_c, dda_adv, _ = glyphs["dda"]
    ddha_c, ddha_adv, _ = glyphs["ddha"]
    add_glyph("dd_dda",  dda_c + noshiro_sub("dda",  0.72, 0.62, 190, -560), dda_adv, overlap=True)
    add_glyph("dd_ddha", dda_c + noshiro_sub("ddha", 0.72, 0.62, 190, -560), dda_adv, overlap=True)

    # ङ्घ (सङ्घ, सङ्घर्ष) = ङ (g116) + scaled घ tucked cleanly below (matching ङ्क/ङ्ख/ङ्ग!)
    nga_c, nga_adv, _ = glyphs["nga"]
    add_glyph("nggha", scale_contours(nga_c, sx=1.0, sy=0.76, ox=0, oy=SHIRO_TOP) + noshiro_sub("gha", 0.66, 0.60, 260, -520), max(nga_adv, 1516), overlap=True)

    # ठ्ठ = ठ + small ठ underneath
    ttha_c, ttha_adv, _ = glyphs["ttha"]
    add_glyph("tth_ttha", ttha_c + noshiro_sub("ttha", 0.70, 0.62, 210, -550), ttha_adv, overlap=True)

    # -----------------------------------------------------------------------
    # 6. CONTEXTUAL MATRA I (ि) — 7 Widths (matraI.0 .. matraI.6)
    # -----------------------------------------------------------------------
    # Base g079: adv=548, stem x=[0, 560], arch tip at x=1592.
    matra_i_widths = [
        ("matraI.0", -220),  # @BASE_NARROW: र, व, ब, ट, द, प, ड, ढ, त, क, फ, प्र, ब्र, व्र, ट्र, ड्र
        ("matraI.1",   80),  # @BASE_MED: ग, घ, च, थ, ध, न, म, भ, य, ल, श, स, ह, ण, ष, झ, त्र, श्र, क्र
        ("matraI.2",  380),  # @BASE_WIDE: ख, छ, ज, ञ, ज्ञ, क्ष
        ("matraI.3",  720),  # @BASE_XWIDE: क्त, क्क, प्त, ष्ट, ष्ठ, ष्ट्र, द्य, द्म, द्भ, द्ग, द्ब
        ("matraI.4", 1060),  # @HALF @BASE_NARROW: ल्पि (वैकल्पिक), स्ति (स्वस्ति), न्ति (शान्ति)
        ("matraI.5", 1380),  # @HALF @BASE_MED: न्द्र, स्मि, स्त्र, र्‍या+ि
        ("matraI.6", 1750),  # @HALF @BASE_WIDE / @HALF @BASE_XWIDE / @HALF @HALF ...
    ]
    for mname, edx in matra_i_widths:
        mc = stretch_matra_i_contours(c_mi, edx)
        add_glyph(mname, mc, adv_mi, overlap=False)

    # -----------------------------------------------------------------------
    # 7. COMBINED ABOVE-BASE MARK LIGATURES (Zero Collision!)
    # -----------------------------------------------------------------------
    def add_abv_combo(name, parts):
        all_c = []
        for c, dx, dy in parts:
            all_c.extend(shift_contours(c, dx=dx, dy=dy))
        add_glyph(name, all_c, 0, overlap=True)

    # Standalone mark combos (all zero-width, attached to base top_x)
    add_abv_combo("reph_anusvara",        [(c_reph, 120, 0),    (c_anusvara, -140, 105)])
    add_abv_combo("reph_chandrabindu",    [(c_reph, 210, 0),    (c_chandra, -150, 95)])
    add_abv_combo("matraE_reph",          [(c_matraE, -90, 0),  (c_reph, 260, 0)])
    add_abv_combo("matraE_anusvara",      [(c_matraE, -60, 0),  (c_anusvara, 200, 150)])
    add_abv_combo("matraE_chandrabindu",  [(c_matraE, -90, 0),  (c_chandra, 240, 110)])
    add_abv_combo("matraE_reph_anus",     [(c_matraE, -140, 0), (c_reph, 250, 0), (c_anusvara, 285, 420)])
    add_abv_combo("matraE_reph_chandra",  [(c_matraE, -180, 0), (c_reph, 250, 0), (c_chandra, 290, 390)])
    add_abv_combo("matraAi_reph",         [(c_matraAi, -120, 0),(c_reph, 310, 0)])
    add_abv_combo("matraAi_anusvara",     [(c_matraAi, -70, 0), (c_anusvara, 240, 175)])
    add_abv_combo("matraAi_chandrabindu", [(c_matraAi, -110, 0),(c_chandra, 280, 130)])
    add_abv_combo("matraAi_reph_anus",    [(c_matraAi, -150, 0),(c_reph, 290, 0), (c_anusvara, 320, 445)])
    add_abv_combo("matraAi_reph_chandra", [(c_matraAi, -190, 0),(c_reph, 290, 0), (c_chandra, 330, 420)])

    # Post-base spacing matra combos (ी, ो, ौ + reph/anusvara/chandrabindu — ZERO collision!)
    def add_post_combo(name, base_matra_c, adv, extra_parts):
        all_c = list(base_matra_c)
        for c, dx, dy in extra_parts:
            all_c.extend(shift_contours(c, dx=dx, dy=dy))
        add_glyph(name, all_c, adv, overlap=True)

    # ी (matraIi, adv=584): stem center ~320
    mii_cx = adv_mii // 2 + 30
    add_post_combo("matraIi_reph",         c_mii, adv_mii, [(c_reph, mii_cx + 260, 40)])
    add_post_combo("matraIi_anusvara",     c_mii, adv_mii, [(c_anusvara, mii_cx + 120, 185)])
    add_post_combo("matraIi_chandrabindu", c_mii, adv_mii, [(c_chandra, mii_cx + 130, 155)])
    add_post_combo("matraIi_reph_anus",    c_mii, adv_mii, [(c_reph, mii_cx + 290, 40), (c_anusvara, mii_cx + 100, 325)])
    add_post_combo("matraIi_reph_chandra", c_mii, adv_mii, [(c_reph, mii_cx + 300, 40), (c_chandra, mii_cx + 110, 320)])

    # ो (matraO, adv=556): stem center ~315
    mo_cx = adv_aa // 2 + 40
    add_post_combo("matraO_reph",          glyphs["matraO"][0], adv_aa, [(c_reph, mo_cx + 270, 30)])
    add_post_combo("matraO_anusvara",      glyphs["matraO"][0], adv_aa, [(c_anusvara, mo_cx + 190, 175)])
    add_post_combo("matraO_chandrabindu",  glyphs["matraO"][0], adv_aa, [(c_chandra, mo_cx + 200, 130)])
    add_post_combo("matraO_reph_anus",     glyphs["matraO"][0], adv_aa, [(c_reph, mo_cx + 300, 30), (c_anusvara, mo_cx + 185, 420)])
    add_post_combo("matraO_reph_chandra",  glyphs["matraO"][0], adv_aa, [(c_reph, mo_cx + 310, 30), (c_chandra, mo_cx + 165, 395)])

    # ौ (matraAu, adv=556): CRITICAL for काठमाडौँ, गर्छौँ, हौँ, छौँ!
    add_post_combo("matraAu_reph",         glyphs["matraAu"][0], adv_aa, [(c_reph, mo_cx + 320, 30)])
    add_post_combo("matraAu_anusvara",     glyphs["matraAu"][0], adv_aa, [(c_anusvara, mo_cx + 240, 195)])
    add_post_combo("matraAu_chandrabindu", glyphs["matraAu"][0], adv_aa, [(c_chandra, mo_cx + 230, 150)])
    add_post_combo("matraAu_reph_anus",    glyphs["matraAu"][0], adv_aa, [(c_reph, mo_cx + 350, 30), (c_anusvara, mo_cx + 225, 445)])
    add_post_combo("matraAu_reph_chandra", glyphs["matraAu"][0], adv_aa, [(c_reph, mo_cx + 355, 30), (c_chandra, mo_cx + 190, 420)])

    # -----------------------------------------------------------------------
    # 8. OPTICALLY MATCHED ENGLISH / LATIN GLYPHS (Montserrat-Bold, SIL OFL)
    # -----------------------------------------------------------------------
    lat_cmap = lat.getBestCmap()
    lat_hmtx = lat["hmtx"]

    latin_cps = list(range(0x0021, 0x007F)) + [
        0x00A9, 0x00AE, 0x00B0, 0x00B1, 0x00D7, 0x00F7,
        0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D,
        0x2022, 0x2026, 0x2122, 0x20B9,
    ]

    # Measure scaled Latin digits 0-9 widths to make clean tabular digits matching ०-९ (1091..1178)
    lat_digit_target_adv = 1140
    for cp in latin_cps:
        if cp not in lat_cmap:
            continue
        src_gn = lat_cmap[cp]
        orig_adv, _ = lat_hmtx[src_gn]
        scaled_adv = int(round(orig_adv * LATIN_SCALE))
        c = extract_contours_by_name(lat, src_gn, scale=LATIN_SCALE)

        # Clean postscript-friendly name
        if 0x0030 <= cp <= 0x0039:
            digit_names = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
            gname = "lat." + digit_names[cp - 0x0030]
            # Center in tabular box matching Devanagari ०–९ rhythm (1140u)
            if scaled_adv < lat_digit_target_adv:
                shift_x = (lat_digit_target_adv - scaled_adv) / 2.0
                c = shift_contours(c, dx=shift_x)
                scaled_adv = lat_digit_target_adv
        elif 0x0041 <= cp <= 0x005A or 0x0061 <= cp <= 0x007A:
            gname = "lat." + chr(cp)
        else:
            gname = f"lat.uni{cp:04X}"
        add_glyph(gname, c, scaled_adv, cp=cp, overlap=False)

    # Compose ₹ (Indian Rupee U+20B9) if missing in Montserrat-Bold
    if 0x20B9 not in cmap:
        rupee_base = scale_contours(g_contours(18), sx=0.88, sy=1.02, ox=0, oy=0, dx=0, dy=0)
        # Strip shirorekha, draw two crisp horizontal bars matching Montserrat-Bold thickness (~200u)
        r_b0, _, r_b1, _ = contours_bbox(rupee_base)
        bar_x0 = 40
        bar_x1 = max(r_b1, 980) + 40
        bar1 = rect_contour(bar_x0, 1130, bar_x1, 1320)
        bar2 = rect_contour(bar_x0, 820, bar_x1, 1000)
        add_glyph("lat.uni20B9", rupee_base + [bar1, bar2], bar_x1 + 90, cp=0x20B9, overlap=True)

    # Also match Nepalese/Devanagari glyph order cleanly
    glyph_order = [".notdef"] + sorted(k for k in glyphs.keys() if k != ".notdef")

    # -----------------------------------------------------------------------
    # 9. BUILD BASE TTFont USING FontBuilder
    # -----------------------------------------------------------------------
    print(f"Total glyphs constructed: {len(glyph_order)}, mapped codepoints: {len(cmap)}")
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)

    glyf_dict = {}
    metrics_dict = {}
    for gn in glyph_order:
        contours, adv, ov = glyphs[gn]
        g = make_glyph(contours, overlap=ov)
        glyf_dict[gn] = g
        metrics_dict[gn] = (adv, 0)

    fb.setupGlyf(glyf_dict)
    # Recalc bounds first so exact lsb is stored!
    glyf_tbl = fb.font["glyf"]
    max_y = 0
    min_y = 0
    for gn in glyph_order:
        g = glyf_tbl[gn]
        g.recalcBounds(glyf_tbl)
        adv, _ = metrics_dict[gn]
        lsb = g.xMin if g.numberOfContours != 0 else 0
        metrics_dict[gn] = (adv, lsb)
        if g.numberOfContours != 0:
            max_y = max(max_y, g.yMax)
            min_y = min(min_y, g.yMin)

    fb.setupHorizontalMetrics(metrics_dict)
    win_asc = max(2060, max_y + 30)
    win_desc = max(880, abs(min_y) + 30)
    print(f"Actual glyph vertical extent: yMin={min_y}, yMax={max_y} -> winAsc={win_asc}, winDesc={win_desc}")

    fb.setupHorizontalHeader(ascent=TYPO_ASC, descent=TYPO_DESC, lineGap=TYPO_GAP)

    name_strings = {
        "familyName": "Kartikeya",
        "styleName": "Regular",
        "uniqueFontIdentifier": "1.000;KRTK;Kartikeya-Regular",
        "fullName": "Kartikeya",
        "version": "Version 1.000",
        "psName": "Kartikeya-Regular",
        "copyright": (
            "Kartikeya Unicode font (2026). "
            "Devanagari outlines converted from user-provided source outlines. "
            "Matched Latin/English outlines derived from Montserrat-Bold "
            "(Copyright 2011 The Montserrat Project Authors, SIL Open Font License 1.1)."
        ),
        "manufacturer": "Kartikeya Unicode Font Project",
        "designer": "Kartikeya Unicode Font Project",
        "description": (
            "Kartikeya (कार्तिकेय युनिकोड) — Bold Nepali Devanagari Unicode display font "
            "with pure Nepali forms (झ, ५, ८, ९), authentic Devanagari digits (०–९), "
            "and optically matched English/Latin characters (A–Z, a–z, 0–9)."
        ),
        "sampleText": "कार्तिकेय युनिकोड फन्ट — ०१२३४५६७८९ | Kartikeya Unicode 0123456789",
        "typographicFamily": "Kartikeya",
        "typographicSubfamily": "Regular",
    }
    fb.setupNameTable(name_strings)
    fb.setupOS2(
        version=4,
        achVendID="KRTK",
        usWeightClass=400,
        usWidthClass=5,
        fsType=0,
        sTypoAscender=TYPO_ASC,
        sTypoDescender=TYPO_DESC,
        sTypoLineGap=TYPO_GAP,
        usWinAscent=win_asc,
        usWinDescent=win_desc,
        # USE_TYPO_METRICS (bit 7) | REGULAR (bit 6)
        fsSelection=(1 << 7) | (1 << 6),
        # Basic Latin (0), Devanagari (15), General Punctuation (31)
        ulUnicodeRange1=(1 << 0) | (1 << 15) | (1 << 31),
        ulCodePageRange1=(1 << 0),
    )
    fb.setupPost(formatType=2.0)

    font = fb.font
    font["head"].fontRevision = 1.0
    font["OS/2"].recalcAvgCharWidth(font)

    gasp = newTable("gasp")
    gasp.gaspRange = {0xFFFF: 0x000F}
    font["gasp"] = gasp

    # -----------------------------------------------------------------------
    # 10. BUILD OPENTYPE LAYOUT (GDEF, GSUB, GPOS) VIA feaLib
    # -----------------------------------------------------------------------
    print("Generating OpenType GDEF/GSUB/GPOS feature file...")

    mark_glyphs = [
        "chandrabindu", "anusvara", "nukta",
        "matraU", "matraUu", "matraR", "matraRr",
        "matraCandraE", "matraShortE", "matraE", "matraAi",
        "halant", "reph", "rakar", "rakarCaret",
        "reph_anusvara", "reph_chandrabindu",
        "matraE_reph", "matraE_anusvara", "matraE_chandrabindu", "matraE_reph_anus", "matraE_reph_chandra",
        "matraAi_reph", "matraAi_anusvara", "matraAi_chandrabindu", "matraAi_reph_anus", "matraAi_reph_chandra",
    ]
    mark_set = set(mark_glyphs)

    base_glyphs = [
        gn for gn in glyph_order
        if gn not in mark_set and gn not in (".notdef", "space", "nbspace", "zwj", "zwnj")
    ]

    # Classify base glyphs for contextual matraI widths
    base_narrow = [
        "ra", "va", "ba", "tta", "ttha", "dda", "ddha", "da", "pa", "ta", "ha",
        "ka", "ka_rakar", "pha", "pha_rakar",
        "ru", "ruu", "dra", "dva", "d_dha", "dd_da", "tt_tta", "tt_ttha", "tth_ttha",
        "dd_dda", "dd_ddha", "dri", "hri", "ra.alt",
        "pa_rakar", "ba_rakar", "va_rakar",
        "dda_rakar", "ddha_rakar", "tta_rakar", "ttha_rakar",
    ]
    base_med = [
        "ga", "gha", "ca", "tha", "dha", "na", "bha", "ma", "ya", "la", "sha", "sa",
        "nna", "ssa", "nga", "lla", "ya.alt",
        "jha", "jha_rakar",
        "kha_rakar", "ga_rakar", "gha_rakar", "ca_rakar", "ja_rakar",
        "nna_rakar", "tha_rakar", "dha_rakar", "na_rakar",
        "bha_rakar", "ma_rakar", "ya_rakar", "la_rakar",
        "ssa_rakar", "sa_rakar", "ha_rakar", "tra", "shra", "tta_ta",
        "qa", "khha", "ghha", "za", "dddha", "rha", "fa", "yya",
        "ngka", "ngkha", "ngga", "nggha", "hma", "hya", "hva",
        "cha_rakar", "nga_rakar",
    ]
    base_wide = [
        "kha", "cha", "ja", "nya", "jnya", "kssa",
        "jha.alt1", "jha.alt2", "kssa_rakar", "jnya_rakar",
    ]
    base_xwide = [
        "kta", "kka", "pta", "ssta", "sstha", "sstra", "dya", "dma", "dbha", "dga", "dba",
    ]

    # Filter to existing glyphs
    base_narrow = [g for g in base_narrow if g in glyphs]
    base_med = [g for g in base_med if g in glyphs]
    base_wide = [g for g in base_wide if g in glyphs]
    base_xwide = [g for g in base_xwide if g in glyphs]

    half_glyphs = [
        "ka_half", "kha_half", "ga_half", "gha_half", "ca_half", "ja_half",
        "jha_half", "jha_half.alt", "nya_half", "nna_half", "ta_half", "tha_half",
        "dha_half", "na_half", "pa_half", "pha_half", "ba_half", "bha_half",
        "ma_half", "ya_half", "la_half", "va_half", "sha_half", "ssa_half",
        "sa_half", "kssa_half", "jnya_half", "tra_half", "shra_half",
        "tta_ta_half", "lla_half", "ra_eyelash",
    ]
    half_glyphs = [g for g in half_glyphs if g in glyphs]

    matra_i_all = ["matraI", "matraI.0", "matraI.1", "matraI.2", "matraI.3", "matraI.4", "matraI.5", "matraI.6"]

    abv_marks_all = [
        "chandrabindu", "anusvara", "matraCandraE", "matraShortE", "matraE", "matraAi", "reph",
        "reph_anusvara", "reph_chandrabindu",
        "matraE_reph", "matraE_anusvara", "matraE_chandrabindu", "matraE_reph_anus", "matraE_reph_chandra",
        "matraAi_reph", "matraAi_anusvara", "matraAi_chandrabindu", "matraAi_reph_anus", "matraAi_reph_chandra",
    ]
    blw_marks_all = ["nukta", "matraU", "matraUu", "matraR", "matraRr", "halant"]

    # Compute exact GPOS abvm & blwm anchors for every Devanagari base glyph
    deva_bases_for_anchor = [
        g for g in (
            base_narrow + base_med + base_wide + base_xwide + half_glyphs
            + ["a", "aa", "i", "ii", "u", "uu", "rVocalic", "rrVocalic", "lVocalic", "llVocalic",
               "e", "ai", "o", "au", "candraE", "candraA", "candraO", "shortE", "shortO",
               "matraAa", "matraIi", "matraO", "matraAu", "matraCandraO", "matraShortO",
               "matraIi_reph", "matraIi_anusvara", "matraIi_chandrabindu", "matraIi_reph_anus", "matraIi_reph_chandra",
               "matraO_reph", "matraO_anusvara", "matraO_chandrabindu", "matraO_reph_anus", "matraO_reph_chandra",
               "matraAu_reph", "matraAu_anusvara", "matraAu_chandrabindu", "matraAu_reph_anus", "matraAu_reph_chandra",
               "dottedcircle"]
        ) if g in glyphs
    ]
    # Deduplicate preserving order
    seen_b = set()
    deva_bases_for_anchor = [x for x in deva_bases_for_anchor if not (x in seen_b or seen_b.add(x))]

    # Direct gid lookup for precise stem top x
    name_to_gid = {
        "ka": 86, "kha": 89, "ga": 88, "gha": 22, "nga": 116, "ca": 85, "cha": 24,
        "ja": 75, "nya": 67, "tta": 25, "ttha": 26, "dda": 27, "ddha": 28,
        "ta": 87, "tha": 92, "da": 69, "dha": 90, "na": 74, "pa": 78, "pha": 100,
        "ba": 68, "bha": 72, "ma": 71, "ya": 82, "ra": 18, "la": 81, "va": 77,
        "sha": 93, "sa": 30, "ha": 91, "a": 70, "i": 50, "u": 83, "e": 51,
        "rVocalic": 38, "jnya": 20, "tra": 84, "shra": 33, "tta_ta": 52,
        "dd_da": 21, "dva": 140, "d_dha": 23, "dra": 171, "tt_tta": 115,
        "tt_ttha": 122, "ngka": 119, "ngkha": 161, "ngga": 123, "ruu": 34,
        "matraAa": 73, "matraIi": 47,
    }

    abv_pos_lines = []
    blw_pos_lines = []

    center_top_bases = {
        "ka", "pha", "ra", "ra.alt", "cha", "tta", "ttha", "dda", "ddha", "da", "ha", "nga",
        "ru", "ruu", "dra", "dva", "d_dha", "dd_da", "tt_tta", "tt_ttha", "tth_ttha",
        "dd_dda", "dd_ddha", "ngka", "ngkha", "ngga", "nggha", "hma", "hya", "hva",
        "dri", "hri", "tta_rakar", "ttha_rakar", "dda_rakar", "ddha_rakar", "cha_rakar",
        "nga_rakar", "ha_rakar", "u", "uu", "i", "ii", "dottedcircle",
    }

    for bn in deva_bases_for_anchor:
        bc, badv, _ = glyphs[bn]
        bx0, by0, bx1, by1 = contours_bbox(bc)
        if bn in ("matraAa", "matraIi", "matraO", "matraAu",
                  "matraIi_reph", "matraIi_anusvara", "matraIi_chandrabindu", "matraIi_reph_anus", "matraIi_reph_chandra",
                  "matraO_reph", "matraO_anusvara", "matraO_chandrabindu", "matraO_reph_anus", "matraO_reph_chandra",
                  "matraAu_reph", "matraAu_anusvara", "matraAu_chandrabindu", "matraAu_reph_anus", "matraAu_reph_chandra"):
            top_x = badv // 2 + 25
            bot_x = badv // 2
        elif bn in ("aa", "o", "au", "candraO", "shortO"):
            top_x = badv - adv_aa // 2 + 20
            bot_x = badv // 2
        elif bn in ("nna", "ssa", "kssa", "ssta", "sstha", "sstra", "kta", "kka", "pta", "dya"):
            top_x = badv - 275
            bot_x = badv - 320
        elif bn in ("jha", "jha_rakar"):
            top_x = 1220
            bot_x = 1180
        elif bn == "ka_rakar":
            top_x = 850
            bot_x = 830
        elif bn == "pha_rakar":
            top_x = 820
            bot_x = 760
        elif bn in name_to_gid and bn not in center_top_bases:
            top_x = get_stem_top_x(gan, name_to_gid[bn], badv, side="right")
            bot_x = top_x - 30
        elif bn in center_top_bases:
            top_x = int(round((bx0 + bx1) / 2.0))
            bot_x = top_x
        else:
            top_x = max(200, badv - 280)
            bot_x = int(round((bx0 + bx1) / 2.0))

        # Top anchor y sits cleanly at shirorekha top (1275), raised slightly if glyph protrudes
        top_y = SHIRO_TOP
        if bn in ("ii", "matraIi", "ai", "o", "au", "matraO", "matraAu"):
            top_y = max(SHIRO_TOP + 380, by1 + 20)
        # Bottom anchor y: clear descending glyphs completely!
        if bn in ("d_dha", "dd_da", "dva", "dra", "tt_tta", "tt_ttha", "tth_ttha",
                  "dd_dda", "dd_ddha", "ngka", "ngkha", "ngga", "nggha",
                  "hma", "hya", "hva", "dma", "dbha", "dga", "dba",
                  "tta_rakar", "ttha_rakar", "dda_rakar", "ddha_rakar", "cha_rakar", "nga_rakar",
                  "dri", "hri"):
            bot_y = by0 - 20
        elif by0 < -200:
            bot_y = by0 - 15
        else:
            bot_y = min(by0, 0) - 10

        abv_pos_lines.append(f"  pos base {bn} <anchor {top_x} {top_y}> mark @ABV_MC;")
        blw_pos_lines.append(f"  pos base {bn} <anchor {bot_x} {bot_y}> mark @BLW_MC;")

    # Build FEA text
    def join_names(lst):
        return " ".join(lst)

    fea_parts = []
    fea_parts.append("""
languagesystem DFLT dflt;
languagesystem dev2 dflt;
languagesystem dev2 NEP ;
languagesystem deva dflt;
languagesystem deva NEP ;
languagesystem latn dflt;
""")

    fea_parts.append(f"""
@BASE = [{join_names(base_glyphs)}];
@MARK = [{join_names(mark_glyphs)}];
@HALF = [{join_names(half_glyphs)}];
@BASE_NARROW = [{join_names(base_narrow)}];
@BASE_MED = [{join_names(base_med)}];
@BASE_WIDE = [{join_names(base_wide)}];
@BASE_XWIDE = [{join_names(base_xwide)}];
@MATRA_I = [{join_names(matra_i_all)}];
@ABV_MARK = [{join_names(abv_marks_all)}];

table GDEF {{
  GlyphClassDef @BASE, , @MARK, ;
}} GDEF;

markClass [{join_names(abv_marks_all)}] <anchor 0 {SHIRO_TOP}> @ABV_MC;
markClass [{join_names(blw_marks_all)}] <anchor 0 0> @BLW_MC;
""")

    fea_parts.append("""
lookup nukt_lk {
  sub ka nukta by qa;
  sub kha nukta by khha;
  sub ga nukta by ghha;
  sub ja nukta by za;
  sub dda nukta by dddha;
  sub ddha nukta by rha;
  sub pha nukta by fa;
  sub ya nukta by yya;
} nukt_lk;

lookup akhn_lk {
  sub ka halant ssa by kssa;
  sub ja halant nya by jnya;
} akhn_lk;

lookup rphf_lk {
  sub ra halant by reph;
} rphf_lk;

lookup rkrf_lk {
  sub ta halant ra by tra;
  sub sha halant ra by shra;
  sub da halant ra by dra;
  sub ka halant ra by ka_rakar;
  sub kha halant ra by kha_rakar;
  sub ga halant ra by ga_rakar;
  sub gha halant ra by gha_rakar;
  sub nga halant ra by nga_rakar;
  sub ca halant ra by ca_rakar;
  sub cha halant ra by cha_rakar;
  sub ja halant ra by ja_rakar;
  sub jha halant ra by jha_rakar;
  sub tta halant ra by tta_rakar;
  sub ttha halant ra by ttha_rakar;
  sub dda halant ra by dda_rakar;
  sub ddha halant ra by ddha_rakar;
  sub nna halant ra by nna_rakar;
  sub tha halant ra by tha_rakar;
  sub dha halant ra by dha_rakar;
  sub na halant ra by na_rakar;
  sub pa halant ra by pa_rakar;
  sub pha halant ra by pha_rakar;
  sub ba halant ra by ba_rakar;
  sub bha halant ra by bha_rakar;
  sub ma halant ra by ma_rakar;
  sub ya halant ra by ya_rakar;
  sub la halant ra by la_rakar;
  sub va halant ra by va_rakar;
  sub ssa halant ra by ssa_rakar;
  sub sa halant ra by sa_rakar;
  sub ha halant ra by ha_rakar;
  sub kssa halant ra by kssa_rakar;
  sub jnya halant ra by jnya_rakar;
} rkrf_lk;

lookup blwf_dev2_lk {
  sub ra halant zwj by ra_eyelash;
  sub ra zwj halant by ra_eyelash;
  sub ra halant by rakar;
} blwf_dev2_lk;

lookup blwf_deva_lk {
  sub ra halant zwj by ra_eyelash;
  sub ra zwj halant by ra_eyelash;
  sub halant ra by rakar;
} blwf_deva_lk;

lookup half_lk {
  sub ra halant zwj by ra_eyelash;
  sub ra zwj halant by ra_eyelash;
  sub kssa halant by kssa_half;
  sub jnya halant by jnya_half;
  sub tra halant by tra_half;
  sub shra halant by shra_half;
  sub tta_ta halant by tta_ta_half;
  sub ka halant by ka_half;
  sub kha halant by kha_half;
  sub ga halant by ga_half;
  sub gha halant by gha_half;
  sub ca halant by ca_half;
  sub ja halant by ja_half;
  sub jha halant by jha_half;
  sub nya halant by nya_half;
  sub nna halant by nna_half;
  sub ta halant by ta_half;
  sub tha halant by tha_half;
  sub dha halant by dha_half;
  sub na halant by na_half;
  sub pa halant by pa_half;
  sub pha halant by pha_half;
  sub ba halant by ba_half;
  sub bha halant by bha_half;
  sub ma halant by ma_half;
  sub ya halant by ya_half;
  sub la halant by la_half;
  sub va halant by va_half;
  sub sha halant by sha_half;
  sub ssa halant by ssa_half;
  sub sa halant by sa_half;
  sub lla halant by lla_half;
} half_lk;

lookup cjct_lk {
  # CRITICAL dev2 rule order: half ran BEFORE cjct!
  # Match half + base forms first for consonants that have half forms:
  sub ssa_half tta_rakar by sstra;
  sub ssa_half tta halant ra by sstra;
  sub ssa_half tta by ssta;
  sub ssa_half ttha by sstha;
  sub ka_half ta by kta;
  sub ka_half ka by kka;
  sub pa_half ta by pta;
  sub ta_half ta by tta_ta;
  # Also fallback raw halant sequences (e.g., if half did not run):
  sub ssa halant tta_rakar by sstra;
  sub ssa halant tta halant ra by sstra;
  sub ssa halant tta by ssta;
  sub ssa halant ttha by sstha;
  sub ka halant ta by kta;
  sub ka halant ka by kka;
  sub pa halant ta by pta;
  sub ta halant ta by tta_ta;
  # Consonants without half forms (da, tta, ttha, dda, nga, ha):
  sub da halant dha by d_dha;
  sub da halant da by dd_da;
  sub da halant va by dva;
  sub da halant ya by dya;
  sub da halant ma by dma;
  sub da halant bha by dbha;
  sub da halant ga by dga;
  sub da halant ba by dba;
  sub tta halant tta by tt_tta;
  sub tta halant ttha by tt_ttha;
  sub ttha halant ttha by tth_ttha;
  sub dda halant dda by dd_dda;
  sub dda halant ddha by dd_ddha;
  sub nga halant ka by ngka;
  sub nga halant kha by ngkha;
  sub nga halant ga by ngga;
  sub nga halant gha by nggha;
  sub ha halant ma by hma;
  sub ha halant ya by hya;
  sub ha halant va by hva;
  # Also handle rakar variants created before cjct:
  sub da_rakar by dra;
  # Clean half of tta_ta after cjct if followed by halant:
  sub tta_ta halant by tta_ta_half;
} cjct_lk;
""")

    fea_parts.append("""
lookup pres_matra_i_lk {
  lookupflag IgnoreMarks;
  # Longest clusters first!
  sub matraI' @HALF @HALF @HALF @BASE_NARROW by matraI.6;
  sub matraI' @HALF @HALF @HALF @BASE_MED by matraI.6;
  sub matraI' @HALF @HALF @HALF @BASE_WIDE by matraI.6;
  sub matraI' @HALF @HALF @BASE_XWIDE by matraI.6;
  sub matraI' @HALF @HALF @BASE_WIDE by matraI.6;
  sub matraI' @HALF @HALF @BASE_MED by matraI.6;
  sub matraI' @HALF @HALF @BASE_NARROW by matraI.6;
  sub matraI' @HALF @BASE_XWIDE by matraI.6;
  sub matraI' @HALF @BASE_WIDE by matraI.6;
  sub matraI' @HALF @BASE_MED by matraI.5;
  sub matraI' @HALF @BASE_NARROW by matraI.4;
  sub matraI' @BASE_XWIDE by matraI.3;
  sub matraI' @BASE_WIDE by matraI.2;
  sub matraI' @BASE_MED by matraI.1;
  sub matraI' @BASE_NARROW by matraI.0;
} pres_matra_i_lk;

lookup abvs_lk {
  # 3-mark combinations first (both possible HarfBuzz orderings!)
  sub matraAu reph anusvara by matraAu_reph_anus;
  sub matraAu anusvara reph by matraAu_reph_anus;
  sub matraAu reph chandrabindu by matraAu_reph_chandra;
  sub matraAu chandrabindu reph by matraAu_reph_chandra;
  sub matraO reph anusvara by matraO_reph_anus;
  sub matraO anusvara reph by matraO_reph_anus;
  sub matraO reph chandrabindu by matraO_reph_chandra;
  sub matraO chandrabindu reph by matraO_reph_chandra;
  sub matraIi reph anusvara by matraIi_reph_anus;
  sub matraIi anusvara reph by matraIi_reph_anus;
  sub matraIi reph chandrabindu by matraIi_reph_chandra;
  sub matraIi chandrabindu reph by matraIi_reph_chandra;
  sub matraAi reph anusvara by matraAi_reph_anus;
  sub matraAi anusvara reph by matraAi_reph_anus;
  sub matraAi reph chandrabindu by matraAi_reph_chandra;
  sub matraAi chandrabindu reph by matraAi_reph_chandra;
  sub matraE reph anusvara by matraE_reph_anus;
  sub matraE anusvara reph by matraE_reph_anus;
  sub matraE reph chandrabindu by matraE_reph_chandra;
  sub matraE chandrabindu reph by matraE_reph_chandra;
  # 2-mark combinations with post-base spacing matras (ी, ो, ौ)
  sub matraAu reph by matraAu_reph;
  sub reph matraAu by matraAu_reph;
  sub matraAu chandrabindu by matraAu_chandrabindu;
  sub matraAu anusvara by matraAu_anusvara;
  sub matraO reph by matraO_reph;
  sub reph matraO by matraO_reph;
  sub matraO chandrabindu by matraO_chandrabindu;
  sub matraO anusvara by matraO_anusvara;
  sub matraIi reph by matraIi_reph;
  sub reph matraIi by matraIi_reph;
  sub matraIi chandrabindu by matraIi_chandrabindu;
  sub matraIi anusvara by matraIi_anusvara;
  # 2-mark combinations with above-base marks (े, ै, reph, ं, ँ)
  sub matraAi reph by matraAi_reph;
  sub reph matraAi by matraAi_reph;
  sub matraAi chandrabindu by matraAi_chandrabindu;
  sub matraAi anusvara by matraAi_anusvara;
  sub matraE reph by matraE_reph;
  sub reph matraE by matraE_reph;
  sub matraE chandrabindu by matraE_chandrabindu;
  sub matraE anusvara by matraE_anusvara;
  sub reph chandrabindu by reph_chandrabindu;
  sub chandrabindu reph by reph_chandrabindu;
  sub reph anusvara by reph_anusvara;
  sub anusvara reph by reph_anusvara;
} abvs_lk;

lookup blws_lk {
  sub ra matraU by ru;
  sub ra matraUu by ruu;
  sub ha matraR by hri;
  sub da matraR by dri;
} blws_lk;

lookup ss01_lk {
  sub jha by jha.alt1;
  sub jha_half by jha_half.alt;
} ss01_lk;
""")

    # Map features to scripts
    fea_parts.append("""
feature nukt {
  script dev2;
    lookup nukt_lk;
  script deva;
    lookup nukt_lk;
  script DFLT;
    lookup nukt_lk;
} nukt;

feature akhn {
  script dev2;
    lookup akhn_lk;
  script deva;
    lookup akhn_lk;
  script DFLT;
    lookup akhn_lk;
} akhn;

feature rphf {
  script dev2;
    lookup rphf_lk;
  script deva;
    lookup rphf_lk;
  script DFLT;
    lookup rphf_lk;
} rphf;

feature rkrf {
  script dev2;
    lookup rkrf_lk;
  script deva;
    lookup rkrf_lk;
  script DFLT;
    lookup rkrf_lk;
} rkrf;

feature blwf {
  script dev2;
    lookup blwf_dev2_lk;
  script deva;
    lookup blwf_deva_lk;
  script DFLT;
    lookup blwf_dev2_lk;
} blwf;

feature half {
  script dev2;
    lookup half_lk;
  script deva;
    lookup half_lk;
  script DFLT;
    lookup half_lk;
} half;

feature cjct {
  script dev2;
    lookup cjct_lk;
  script deva;
    lookup cjct_lk;
  script DFLT;
    lookup cjct_lk;
} cjct;

feature pres {
  script dev2;
    lookup pres_matra_i_lk;
  script deva;
    lookup pres_matra_i_lk;
  script DFLT;
    lookup pres_matra_i_lk;
} pres;

feature abvs {
  script dev2;
    lookup abvs_lk;
  script deva;
    lookup abvs_lk;
  script DFLT;
    lookup abvs_lk;
} abvs;

feature blws {
  script dev2;
    lookup blws_lk;
  script deva;
    lookup blws_lk;
  script DFLT;
    lookup blws_lk;
} blws;

feature ss01 {
  script dev2;
    lookup ss01_lk;
  script deva;
    lookup ss01_lk;
  script DFLT;
    lookup ss01_lk;
} ss01;
""")

    # GPOS abvm + blwm + contextual clearance for matraI + reph/anusvara/chandrabindu!
    # Also note: in abvm lookup, matraI.* precedes the base consonant and has an overhanging top arch
    # (y up to 1800u!). Shift any above-base mark (reph/anusvara/chandrabindu) slightly right & up
    # when preceded by matraI.* so आर्थिक, धार्मिक, वार्षिक, निर्माण, किं never collide!
    abv_ctx_pos = """
lookup abvm_matra_i_shift {
  pos @MATRA_I @BASE [reph]' <165 75 0 0>;
  pos @MATRA_I @HALF @BASE [reph]' <165 75 0 0>;
  pos @MATRA_I @BASE [anusvara chandrabindu]' <105 130 0 0>;
  pos @MATRA_I @HALF @BASE [anusvara chandrabindu]' <105 130 0 0>;
  pos @MATRA_I @BASE [reph_anusvara reph_chandrabindu]' <160 95 0 0>;
} abvm_matra_i_shift;
"""
    fea_parts.append(f"""
{abv_ctx_pos}

lookup abvm_base {{
{chr(10).join(abv_pos_lines)}
}} abvm_base;

lookup blwm_base {{
{chr(10).join(blw_pos_lines)}
}} blwm_base;

feature abvm {{
  script dev2;
    lookup abvm_base;
    lookup abvm_matra_i_shift;
  script deva;
    lookup abvm_base;
    lookup abvm_matra_i_shift;
  script DFLT;
    lookup abvm_base;
    lookup abvm_matra_i_shift;
}} abvm;

feature blwm {{
  script dev2;
    lookup blwm_base;
  script deva;
    lookup blwm_base;
  script DFLT;
    lookup blwm_base;
}} blwm;
""")

    fea_text = "\n".join(fea_parts).replace("  sub da_rakar by dra;\n", "")
    fea_path = os.path.join(OUT_DIR, "debug", "kartikeya.fea")
    with open(fea_path, "w", encoding="utf-8") as fp:
        fp.write(fea_text)
    print(f"Wrote {fea_path} ({len(fea_text):,} chars)")

    addOpenTypeFeaturesFromString(font, fea_text)

    # Save TTF & WOFF2 & CSS
    os.makedirs(os.path.dirname(TTF_PATH), exist_ok=True)
    os.makedirs(os.path.dirname(WOFF2_PATH), exist_ok=True)
    font.save(TTF_PATH)
    font.flavor = "woff2"
    font.save(WOFF2_PATH)
    font.close()

    css = """/* Kartikeya Unicode (कार्तिकेय युनिकोड) — Bold Nepali Devanagari & English Display Font */

@font-face {
  font-family: 'Kartikeya';
  src: url('./Kartikeya-Regular.woff2') format('woff2');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
"""
    with open(CSS_PATH, "w", encoding="utf-8") as fp:
        fp.write(css)

    print(f"Saved {TTF_PATH} ({os.path.getsize(TTF_PATH):,} bytes)")
    print(f"Saved {WOFF2_PATH} ({os.path.getsize(WOFF2_PATH):,} bytes)")
    print(f"Saved {CSS_PATH}")


if __name__ == "__main__":
    main()
