#!/usr/bin/env python3
"""views_align_4x4.py — Orthographic 1x4 / 4x4 View Aligner for Sprite-Stacking 3D.

Prepares AI-generated or hand-drawn orthographic sheets (columns: TOP, SIDE, FRONT, BACK;
1 row for a single asset or 4 rows for a 4x4 batch sheet) for visual-hull voxel slicing:
  1. Valley Slicing: projects alpha occupancy onto Y and X to slice rows and views cleanly.
  2. Orthographic Dimension Parity: enforces Height(SIDE) == Height(FRONT) == Height(BACK)
     and Width(TOP) == Width(FRONT) on a symmetric rotation pivot (target_size - 1) * 0.5.
  3. Thin-Blade Thickening: dilates any horizontal/vertical contiguous foreground run narrower
     than --min-thickness (default 4 texels) so swords, staves, and wings survive hull slicing.

Uses Pillow/NumPy when available, with a pure-stdlib PNG + RGBA fallback so --self-test
always exits 0 and emits valid JSON in minimal Python 3.10+ environments.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from PIL import Image  # type: ignore
    HAS_PIL = True
except Exception:
    HAS_PIL = False

try:
    import numpy as np  # type: ignore
    HAS_NUMPY = True
except Exception:
    HAS_NUMPY = False

RGBA = Tuple[int, int, int, int]
VIEW_NAMES = ("top", "side", "front", "back")


# ---------------------------------------------------------------------------
# Pure-stdlib minimal PNG codec (8-bit RGB/RGBA)
# ---------------------------------------------------------------------------
def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def _write_png_stdlib(path: Path, width: int, height: int, pixels: List[RGBA]) -> None:
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        off = y * width
        for x in range(width):
            r, g, b, a = pixels[off + x]
            raw.extend((r & 255, g & 255, b & 255, a & 255))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _png_chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _read_png_stdlib(path: Path) -> Tuple[int, int, List[RGBA]]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    pos = 8
    width = height = bit_depth = color_type = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", chunk)
            if bit_depth != 8 or color_type not in (2, 6):
                raise ValueError(f"Stdlib PNG reader supports 8-bit RGB/RGBA only")
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
    bpp = 4 if color_type == 6 else 3
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    recon = bytearray(height * stride)
    src = 0
    for y in range(height):
        ftype = raw[src]
        src += 1
        row_off = y * stride
        for i in range(stride):
            xval = raw[src]
            src += 1
            a = recon[row_off + i - bpp] if i >= bpp else 0
            b = recon[row_off - stride + i] if y > 0 else 0
            c = recon[row_off - stride + i - bpp] if (y > 0 and i >= bpp) else 0
            if ftype == 0:
                v = xval
            elif ftype == 1:
                v = (xval + a) & 0xFF
            elif ftype == 2:
                v = (xval + b) & 0xFF
            elif ftype == 3:
                v = (xval + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                v = (xval + _paeth(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unsupported PNG filter {ftype}")
            recon[row_off + i] = v
    pixels: List[RGBA] = []
    for y in range(height):
        row_off = y * stride
        for x in range(width):
            idx = row_off + x * bpp
            if bpp == 4:
                pixels.append((recon[idx], recon[idx + 1], recon[idx + 2], recon[idx + 3]))
            else:
                pixels.append((recon[idx], recon[idx + 1], recon[idx + 2], 255))
    return width, height, pixels


def _im_pixels(im: Any) -> List[RGBA]:
    if hasattr(im, "get_flattened_data"):
        return list(im.get_flattened_data())
    return list(im.getdata())


def _load_rgba(path: Path, force_stdlib: bool = False) -> Tuple[int, int, List[RGBA]]:
    if HAS_PIL and not force_stdlib:
        with Image.open(path) as im:
            rgba = im.convert("RGBA")
            w, h = rgba.size
            return w, h, _im_pixels(rgba)
    return _read_png_stdlib(path)


def _save_rgba(path: Path, width: int, height: int, pixels: List[RGBA], force_stdlib: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if HAS_PIL and not force_stdlib:
        im = Image.new("RGBA", (width, height))
        im.putdata(pixels)
        im.save(path, format="PNG")
    else:
        _write_png_stdlib(path, width, height, pixels)


# ---------------------------------------------------------------------------
# Valley Slicing & Geometry Helpers
# ---------------------------------------------------------------------------
def _crop_rect(w: int, pixels: List[RGBA], x0: int, y0: int, x1: int, y1: int) -> Tuple[int, int, List[RGBA]]:
    cw, ch = max(0, x1 - x0), max(0, y1 - y0)
    out: List[RGBA] = []
    for y in range(y0, y1):
        off = y * w
        out.extend(pixels[off + x0:off + x1])
    return cw, ch, out


def _tight_bbox(w: int, h: int, pixels: List[RGBA], alpha_thresh: int) -> Optional[Tuple[int, int, int, int]]:
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        off = y * w
        for x in range(w):
            if pixels[off + x][3] >= alpha_thresh:
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y
    return None if max_x < min_x else (min_x, min_y, max_x + 1, max_y + 1)


def _find_valley_cuts(profile: List[int], expected_segments: int) -> List[Tuple[int, int]]:
    n = len(profile)
    if expected_segments <= 1:
        return [(0, n)]
    # Search for minimum-density valley near each expected divider k * n / expected_segments
    cuts = [0]
    band = max(2, int(n / (expected_segments * 3.0)))
    for k in range(1, expected_segments):
        center = int(round(k * n / float(expected_segments)))
        lo = max(cuts[-1] + 1, center - band)
        hi = min(n - 1, center + band)
        best_pos = center
        best_val = profile[center] if 0 <= center < n else 10**9
        # Prefer the midpoint of the widest zero-density valley in [lo, hi]
        zero_runs: List[Tuple[int, int]] = []
        run_start: Optional[int] = None
        for i in range(lo, hi + 1):
            if profile[i] == 0:
                if run_start is None:
                    run_start = i
            else:
                if run_start is not None:
                    zero_runs.append((run_start, i - 1))
                    run_start = None
        if run_start is not None:
            zero_runs.append((run_start, hi))
        if zero_runs:
            widest = max(zero_runs, key=lambda r: (r[1] - r[0], -abs((r[0] + r[1]) // 2 - center)))
            best_pos = (widest[0] + widest[1]) // 2
        else:
            for i in range(lo, hi + 1):
                if profile[i] < best_val:
                    best_val = profile[i]
                    best_pos = i
        cuts.append(best_pos)
    cuts.append(n)
    return [(cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]


def _detect_row_count(w: int, h: int, pixels: List[RGBA], layout: str, alpha_thresh: int) -> int:
    if layout == "1x4":
        return 1
    if layout == "4x4":
        return 4
    # Auto-detect: aspect ratio near 1:1 with >= 3 distinct zero/low valleys -> 4 rows; wide 4:1 -> 1 row
    if w >= h * 2.2:
        return 1
    row_profile = [
        sum(1 for x in range(w) if pixels[y * w + x][3] >= alpha_thresh)
        for y in range(h)
    ]
    segments = _find_valley_cuts(row_profile, 4)
    non_empty = sum(1 for (y0, y1) in segments if sum(row_profile[y0:y1]) > 0)
    return 4 if non_empty >= 2 else 1


def _resize_rgba(w: int, h: int, pixels: List[RGBA], dst_w: int, dst_h: int, force_stdlib: bool = False) -> List[RGBA]:
    """Max-alpha preserving cell resampler so 1px thin blades never vanish when downsampling."""
    dst_w = max(1, dst_w)
    dst_h = max(1, dst_h)
    if dst_w >= w and dst_h >= h and HAS_PIL and not force_stdlib:
        im = Image.new("RGBA", (w, h))
        im.putdata(pixels)
        res = im.resize((dst_w, dst_h), Image.Resampling.NEAREST)
        return _im_pixels(res)
    # Coverage-preserving resampler: any source foreground pixel covered by a destination
    # footprint stays opaque (prevents 1px spires/blades from dropping out between sample centers).
    out: List[RGBA] = [(0, 0, 0, 0)] * (dst_w * dst_h)
    sx_step = w / float(dst_w)
    sy_step = h / float(dst_h)
    for dy in range(dst_h):
        y0 = int(math.floor(dy * sy_step))
        y1 = max(y0 + 1, int(math.ceil((dy + 1) * sy_step)))
        y1 = min(h, y1)
        for dx in range(dst_w):
            x0 = int(math.floor(dx * sx_step))
            x1 = max(x0 + 1, int(math.ceil((dx + 1) * sx_step)))
            x1 = min(w, x1)
            best_p: RGBA = (0, 0, 0, 0)
            for sy in range(y0, y1):
                s_off = sy * w
                for sx in range(x0, x1):
                    p = pixels[s_off + sx]
                    if p[3] > best_p[3]:
                        best_p = p
            out[dy * dst_w + dx] = best_p
    return out


def _thicken_thin_runs(w: int, h: int, pixels: List[RGBA], min_thickness: int, alpha_thresh: int) -> Tuple[List[RGBA], int]:
    """Symmetrically dilates horizontal and vertical contiguous foreground runs narrower than min_thickness."""
    if min_thickness <= 1:
        return list(pixels), 0
    buf = list(pixels)
    added = 0

    # Horizontal pass (reads immutable snapshot so newly padded pixels never cascade)
    src_h = list(buf)
    for y in range(h):
        off = y * w
        x = 0
        while x < w:
            if src_h[off + x][3] < alpha_thresh:
                x += 1
                continue
            start = x
            while x < w and src_h[off + x][3] >= alpha_thresh:
                x += 1
            end = x  # exclusive
            run_len = end - start
            if 0 < run_len < min_thickness:
                need = min_thickness - run_len
                left_pad = need // 2
                right_pad = need - left_pad
                left_col = src_h[off + start]
                right_col = src_h[off + end - 1]
                for lx in range(max(0, start - left_pad), start):
                    if buf[off + lx][3] < alpha_thresh:
                        buf[off + lx] = (left_col[0], left_col[1], left_col[2], 255)
                        added += 1
                for rx in range(end, min(w, end + right_pad)):
                    if buf[off + rx][3] < alpha_thresh:
                        buf[off + rx] = (right_col[0], right_col[1], right_col[2], 255)
                        added += 1

    # Vertical pass (reads immutable post-horizontal snapshot so pads never cascade)
    src_v = list(buf)
    for x in range(w):
        y = 0
        while y < h:
            if src_v[y * w + x][3] < alpha_thresh:
                y += 1
                continue
            start = y
            while y < h and src_v[y * w + x][3] >= alpha_thresh:
                y += 1
            end = y
            run_len = end - start
            if 0 < run_len < min_thickness:
                need = min_thickness - run_len
                top_pad = need // 2
                bot_pad = need - top_pad
                top_col = src_v[start * w + x]
                bot_col = src_v[(end - 1) * w + x]
                for ly in range(max(0, start - top_pad), start):
                    if buf[ly * w + x][3] < alpha_thresh:
                        buf[ly * w + x] = (top_col[0], top_col[1], top_col[2], 255)
                        added += 1
                for ry in range(end, min(h, end + bot_pad)):
                    if buf[ry * w + x][3] < alpha_thresh:
                        buf[ry * w + x] = (bot_col[0], bot_col[1], bot_col[2], 255)
                        added += 1

    return buf, added


def _measure_min_run_thickness(w: int, h: int, pixels: List[RGBA], alpha_thresh: int) -> int:
    min_run = max(w, h)
    found = False
    for y in range(h):
        off = y * w
        x = 0
        while x < w:
            if pixels[off + x][3] < alpha_thresh:
                x += 1
                continue
            start = x
            while x < w and pixels[off + x][3] >= alpha_thresh:
                x += 1
            found = True
            min_run = min(min_run, x - start)
    for x in range(w):
        y = 0
        while y < h:
            if pixels[y * w + x][3] < alpha_thresh:
                y += 1
                continue
            start = y
            while y < h and pixels[y * w + x][3] >= alpha_thresh:
                y += 1
            found = True
            min_run = min(min_run, y - start)
    return min_run if found else 0


def _place_centered(
    target_size: int,
    src_w: int, src_h: int, src_pix: List[RGBA],
    baseline_y: Optional[int] = None,
) -> List[RGBA]:
    canvas: List[RGBA] = [(0, 0, 0, 0)] * (target_size * target_size)
    pivot = (target_size - 1) * 0.5
    ox = int(round(pivot - (src_w - 1) * 0.5))
    if baseline_y is None:
        oy = int(round(pivot - (src_h - 1) * 0.5))
    else:
        oy = baseline_y - src_h + 1
    for y in range(src_h):
        ty = oy + y
        if ty < 0 or ty >= target_size:
            continue
        for x in range(src_w):
            tx = ox + x
            if 0 <= tx < target_size:
                p = src_pix[y * src_w + x]
                if p[3] > 0:
                    canvas[ty * target_size + tx] = (p[0], p[1], p[2], 255)
    return canvas


def align_orthographic_sheet(
    sheet_w: int,
    sheet_h: int,
    sheet_pixels: List[RGBA],
    target_size: int = 64,
    min_thickness: int = 4,
    layout: str = "auto",
    alpha_thresh: int = 32,
    force_stdlib: bool = False,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, List[RGBA]]]]:
    num_rows = _detect_row_count(sheet_w, sheet_h, sheet_pixels, layout, alpha_thresh)
    row_profile = [
        sum(1 for x in range(sheet_w) if sheet_pixels[y * sheet_w + x][3] >= alpha_thresh)
        for y in range(sheet_h)
    ]
    row_bands = _find_valley_cuts(row_profile, num_rows)
    margin = max(2, target_size // 16)
    usable = target_size - 2 * margin
    baseline_y = target_size - 1 - margin
    pivot = (target_size - 1) * 0.5

    reports: List[Dict[str, Any]] = []
    aligned_items: List[Dict[str, List[RGBA]]] = []

    for r_idx, (ry0, ry1) in enumerate(row_bands):
        rw, rh, row_pix = _crop_rect(sheet_w, sheet_pixels, 0, ry0, sheet_w, ry1)
        col_profile = [
            sum(1 for y in range(rh) if row_pix[y * rw + x][3] >= alpha_thresh)
            for x in range(rw)
        ]
        col_bands = _find_valley_cuts(col_profile, 4)

        raw_views: Dict[str, Tuple[int, int, List[RGBA]]] = {}
        pre_dims: Dict[str, Tuple[int, int]] = {}
        for v_name, (cx0, cx1) in zip(VIEW_NAMES, col_bands):
            cw, ch, cell_pix = _crop_rect(rw, row_pix, cx0, 0, cx1, rh)
            bb = _tight_bbox(cw, ch, cell_pix, alpha_thresh)
            if bb is None:
                raw_views[v_name] = (0, 0, [])
                pre_dims[v_name] = (0, 0)
            else:
                tw, th, tpix = _crop_rect(cw, cell_pix, bb[0], bb[1], bb[2], bb[3])
                raw_views[v_name] = (tw, th, tpix)
                pre_dims[v_name] = (tw, th)

        if all(pre_dims[v] == (0, 0) for v in VIEW_NAMES):
            continue

        # Canonical orthographic dimensions:
        #   - Elevation height H_canon shared across SIDE, FRONT, BACK
        #   - Front width W_front shared between FRONT, BACK, and TOP width
        #   - Side depth W_side shared between SIDE width and TOP height
        elev_heights = [pre_dims[v][1] for v in ("side", "front", "back") if pre_dims[v][1] > 0]
        h_raw_ref = max(elev_heights) if elev_heights else 1
        w_front_ref = pre_dims["front"][0] or pre_dims["back"][0] or pre_dims["top"][0] or 1
        w_side_ref = pre_dims["side"][0] or pre_dims["top"][1] or w_front_ref

        # Fit canonical 3D box (w_front_ref, w_side_ref, h_raw_ref) into usable cell span
        max_dim = float(max(h_raw_ref, w_front_ref, w_side_ref))
        scale = usable / max_dim
        h_target = max(min_thickness, min(usable, int(round(h_raw_ref * scale))))
        wf_target = max(min_thickness, min(usable, int(round(w_front_ref * scale))))
        ws_target = max(min_thickness, min(usable, int(round(w_side_ref * scale))))

        target_boxes = {
            "top": (wf_target, ws_target),
            "side": (ws_target, h_target),
            "front": (wf_target, h_target),
            "back": (wf_target, h_target),
        }

        out_cells: Dict[str, List[RGBA]] = {}
        post_dims: Dict[str, Tuple[int, int]] = {}
        thickened_total = 0
        min_run_after: Dict[str, int] = {}

        for v_name in VIEW_NAMES:
            vw, vh, vpix = raw_views[v_name]
            tw, th = target_boxes[v_name]
            if vw == 0 or vh == 0:
                out_cells[v_name] = [(0, 0, 0, 0)] * (target_size * target_size)
                post_dims[v_name] = (0, 0)
                min_run_after[v_name] = 0
                continue
            resized = _resize_rgba(vw, vh, vpix, tw, th, force_stdlib=force_stdlib)
            placed = _place_centered(
                target_size, tw, th, resized,
                baseline_y=None if v_name == "top" else baseline_y,
            )
            thickened, added = _thicken_thin_runs(target_size, target_size, placed, min_thickness, alpha_thresh)
            thickened_total += added
            out_cells[v_name] = thickened
            bb_post = _tight_bbox(target_size, target_size, thickened, alpha_thresh)
            post_dims[v_name] = (0, 0) if bb_post is None else (bb_post[2] - bb_post[0], bb_post[3] - bb_post[1])
            min_run_after[v_name] = _measure_min_run_thickness(target_size, target_size, thickened, alpha_thresh)

        # Compose 1x4 strip: [TOP | SIDE | FRONT | BACK]
        strip_w = target_size * 4
        strip: List[RGBA] = [(0, 0, 0, 0)] * (strip_w * target_size)
        for c_idx, v_name in enumerate(VIEW_NAMES):
            cell = out_cells[v_name]
            x_base = c_idx * target_size
            for y in range(target_size):
                s_off = y * target_size
                d_off = y * strip_w + x_base
                strip[d_off:d_off + target_size] = cell[s_off:s_off + target_size]

        out_cells["strip_1x4"] = strip
        aligned_items.append(out_cells)
        reports.append({
            "item_index": r_idx,
            "target_size": target_size,
            "rotation_pivot": pivot,
            "pre_dims": pre_dims,
            "post_dims": post_dims,
            "parity_checks": {
                "height_side_front_back_equal": (
                    post_dims["side"][1] == post_dims["front"][1] == post_dims["back"][1]
                ),
                "width_top_front_equal": (
                    post_dims["top"][0] == post_dims["front"][0]
                ),
            },
            "min_thickness_target": min_thickness,
            "min_run_after": min_run_after,
            "blade_thickened_pixels": thickened_total,
        })

    return reports, aligned_items


def _build_synthetic_4x4_sheet() -> Tuple[int, int, List[RGBA]]:
    """Creates a 256x256 4x4 orthographic sheet with 4 misaligned items including a 1px blade."""
    sw, sh = 256, 256
    pix: List[RGBA] = [(0, 0, 0, 0)] * (sw * sh)
    colors = [
        (190, 200, 220, 255),
        (210, 140, 70, 255),
        (100, 190, 130, 255),
        (170, 110, 210, 255),
    ]

    def fill_rect(x0: int, y0: int, x1: int, y1: int, col: RGBA) -> None:
        for y in range(max(0, y0), min(sh, y1)):
            off = y * sw
            for x in range(max(0, x0), min(sw, x1)):
                pix[off + x] = col

    for row in range(4):
        y_base = row * 64
        col = colors[row]
        # Deliberately give TOP, SIDE, FRONT, BACK slightly mismatched sizes + a 1px thin blade!
        # Col 0: TOP (slightly narrower than FRONT)
        fill_rect(22, y_base + 18, 42, y_base + 44, col)
        # Col 1: SIDE (height 40, thin vertical fin)
        fill_rect(64 + 20, y_base + 12, 64 + 42, y_base + 52, col)
        # Col 2: FRONT (height 46, width 24 + 1px blade spire on top!)
        fill_rect(128 + 20, y_base + 14, 128 + 44, y_base + 56, col)
        fill_rect(128 + 32, y_base + 8, 128 + 33, y_base + 16, (240, 240, 255, 255))  # 1px thin blade
        # Col 3: BACK (height 38, slightly shorter)
        fill_rect(192 + 21, y_base + 16, 192 + 43, y_base + 54, col)
    return sw, sh, pix


def _run_self_test() -> int:
    sw, sh, synth = _build_synthetic_4x4_sheet()
    verified_modes: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="views_align_test_") as td:
        tmp = Path(td)
        src_path = tmp / "synthetic_4x4.png"
        _write_png_stdlib(src_path, sw, sh, synth)

        for mode_name, force_stdlib in (("primary", False), ("stdlib_fallback", True)):
            w, h, pix = _load_rgba(src_path, force_stdlib=force_stdlib)
            reports, items = align_orthographic_sheet(
                w, h, pix,
                target_size=48,
                min_thickness=4,
                layout="4x4",
                force_stdlib=force_stdlib,
            )
            assert len(reports) == 4 and len(items) == 4, f"Expected 4 items, got {len(reports)}"
            out_dir = tmp / mode_name
            out_dir.mkdir(parents=True, exist_ok=True)
            for rep, cells in zip(reports, items):
                idx = rep["item_index"]
                strip_path = out_dir / f"item_{idx:02d}_1x4.png"
                _save_rgba(strip_path, 48 * 4, 48, cells["strip_1x4"], force_stdlib=force_stdlib)
                assert strip_path.stat().st_size > 0
                assert rep["parity_checks"]["height_side_front_back_equal"] is True, f"Height parity failed: {rep}"
                assert rep["parity_checks"]["width_top_front_equal"] is True, f"Width parity failed: {rep}"
                assert rep["rotation_pivot"] == 23.5
                assert rep["min_run_after"]["front"] >= 4, f"Thin blade not thickened: {rep['min_run_after']}"
                assert rep["blade_thickened_pixels"] > 0
            verified_modes[mode_name] = {
                "items_aligned": len(reports),
                "sample_item_0": reports[0],
            }

    print(json.dumps({
        "self_test": "PASS",
        "pil_available": HAS_PIL,
        "numpy_available": HAS_NUMPY,
        "modes_verified": list(verified_modes.keys()),
        "items_aligned": verified_modes["primary"]["items_aligned"],
        "item_0_parity": verified_modes["primary"]["sample_item_0"]["parity_checks"],
        "item_0_min_run_after": verified_modes["primary"]["sample_item_0"]["min_run_after"],
    }))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Orthographic 1x4 / 4x4 view aligner & thin-blade thickener for sprite-stacking.")
    ap.add_argument("--input", type=Path, help="Input RGBA orthographic sheet PNG")
    ap.add_argument("--output-dir", type=Path, help="Output directory for aligned 1x4 strips, individual views & JSON report")
    ap.add_argument("--layout", choices=("auto", "1x4", "4x4"), default="auto", help="Sheet row layout (default: auto)")
    ap.add_argument("--target-size", type=int, default=64, help="Target square pixel size per view (default: 64)")
    ap.add_argument("--min-thickness", type=int, default=4, help="Minimum texel thickness for thin blades/handles (default: 4)")
    ap.add_argument("--alpha-threshold", type=int, default=32, help="Alpha threshold for foreground detection (default: 32)")
    ap.add_argument("--json", action="store_true", help="Emit JSON summary to stdout")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification test and exit")
    args = ap.parse_args()

    if args.self_test:
        return _run_self_test()

    if not args.input or not args.output_dir:
        ap.error("--input and --output-dir are required unless --self-test is set.")

    lower_parts = [p.lower() for p in args.output_dir.resolve().parts]
    if "originals" in lower_parts:
        raise ValueError("Refusing to write inside an immutable 'originals' directory.")

    w, h, pixels = _load_rgba(args.input)
    reports, items = align_orthographic_sheet(
        w, h, pixels,
        target_size=args.target_size,
        min_thickness=args.min_thickness,
        layout=args.layout,
        alpha_thresh=args.alpha_threshold,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    written_files: List[str] = []
    for rep, cells in zip(reports, items):
        idx = rep["item_index"]
        strip_path = args.output_dir / f"item_{idx:02d}_1x4.png"
        _save_rgba(strip_path, args.target_size * 4, args.target_size, cells["strip_1x4"])
        written_files.append(str(strip_path))
        for v_name in VIEW_NAMES:
            vp = args.output_dir / f"item_{idx:02d}_{v_name}.png"
            _save_rgba(vp, args.target_size, args.target_size, cells[v_name])
            written_files.append(str(vp))

    report_path = args.output_dir / "alignment_report.json"
    summary = {
        "ok": True,
        "input": str(args.input),
        "output_dir": str(args.output_dir),
        "backend": "pil" if HAS_PIL else "stdlib",
        "items_aligned": len(reports),
        "items": reports,
        "written_files_count": len(written_files),
    }
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(summary))
    else:
        print(f"Aligned {len(reports)} item(s) into {args.output_dir} (target_size={args.target_size}, min_thickness={args.min_thickness})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
