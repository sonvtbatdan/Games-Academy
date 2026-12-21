#!/usr/bin/env python3
"""pixel_forge.py — Even-Pixels Sprite Quantizer, Foot-Locker & 1x Map Generator.

Enforces the Even-Pixels Rule for 2D / 2.5D pixel-art pipelines:
  1. Immutable source protection (refuses in-place overwrite or writes under art/originals).
  2. Area/Box downsampling locking bottom-most opaque pixel to an exact integer foot_y.
  3. Hard binary alpha threshold (alpha >= threshold -> 255, else 0) — zero semi-transparent fringe.
  4. 4-connected 1x1 orphan pixel removal.
  5. Shared palette quantization while preserving bright emissive highlights.
  6. 1px dark-tinted silhouette outline (default #120E16).
  7. Optional 1x-aligned Normal Map (*_n.png) and Emissive Mask (*_e.png).

Uses Pillow + NumPy when installed, with a pure-stdlib PNG + RGBA fallback so
--self-test and basic quantization work in any Python 3.10+ environment.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
RGB = Tuple[int, int, int]

# Default 24-color curated dark-fantasy / retro balanced fallback palette
DEFAULT_PALETTE: List[RGB] = [
    (18, 14, 22), (38, 30, 48), (64, 54, 78), (102, 92, 118),
    (154, 148, 168), (218, 214, 226), (248, 246, 240), (74, 38, 36),
    (132, 58, 48), (196, 94, 62), (238, 162, 84), (248, 222, 128),
    (36, 70, 56), (62, 118, 82), (118, 176, 108), (186, 224, 142),
    (34, 54, 92), (56, 96, 152), (96, 156, 208), (166, 216, 242),
    (92, 44, 104), (148, 72, 162), (212, 118, 198), (246, 196, 232),
]


# ---------------------------------------------------------------------------
# Pure-stdlib minimal PNG codec (RGBA 8-bit) for zero-dependency fallback
# ---------------------------------------------------------------------------
def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def _write_png_stdlib(path: Path, width: int, height: int, pixels: List[RGBA]) -> None:
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # Filter type 0 (None)
        row_start = y * width
        for x in range(width):
            r, g, b, a = pixels[row_start + x]
            raw.extend((r & 255, g & 255, b & 255, a & 255))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    compressed = zlib.compress(bytes(raw), level=6)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", compressed) + _png_chunk(b"IEND", b"")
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
                raise ValueError(f"Stdlib PNG reader supports 8-bit RGB/RGBA only (got depth={bit_depth}, type={color_type})")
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
# Color & Parsing Helpers
# ---------------------------------------------------------------------------
def parse_size(size_str: str) -> Tuple[int, int]:
    parts = size_str.lower().replace("*", "x").split("x")
    if len(parts) != 2:
        raise ValueError(f"Invalid --size '{size_str}', expected WxH (e.g. 64x64)")
    w, h = int(parts[0]), int(parts[1])
    if w < 4 or h < 4:
        raise ValueError(f"Size too small: {w}x{h}")
    return w, h


def parse_hex_color(hex_str: str) -> Optional[RGB]:
    s = hex_str.strip().lower()
    if s in ("", "none", "off", "null"):
        return None
    if s.startswith("#"):
        s = s[1:]
    if len(s) != 6:
        raise ValueError(f"Invalid hex color: {hex_str}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def load_palette(palette_path: Optional[Path]) -> List[RGB]:
    if palette_path is None:
        return list(DEFAULT_PALETTE)
    text = palette_path.read_text(encoding="utf-8").strip()
    if palette_path.suffix.lower() == ".json":
        raw = json.loads(text)
        colors_raw = raw.get("colors", raw) if isinstance(raw, dict) else raw
        out: List[RGB] = []
        for entry in colors_raw:
            if isinstance(entry, str):
                c = parse_hex_color(entry)
                if c:
                    out.append(c)
            elif isinstance(entry, (list, tuple)) and len(entry) >= 3:
                out.append((int(entry[0]), int(entry[1]), int(entry[2])))
        return out or list(DEFAULT_PALETTE)
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") and len(line) != 7:
            continue
        if line.startswith("#") and len(line) == 7:
            c = parse_hex_color(line)
            if c:
                out.append(c)
        else:
            toks = line.split()
            if len(toks) >= 3 and all(t.isdigit() for t in toks[:3]):
                out.append((int(toks[0]), int(toks[1]), int(toks[2])))
    return out or list(DEFAULT_PALETTE)


def _luma(r: int, g: int, b: int) -> float:
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _is_emissive(r: int, g: int, b: int, threshold: int) -> bool:
    luma = _luma(r, g, b)
    cmax = max(r, g, b)
    cmin = min(r, g, b)
    sat = (cmax - cmin) / float(cmax) if cmax > 0 else 0.0
    return luma >= threshold or (cmax >= threshold and sat >= 0.65 and luma >= threshold * 0.72)


def _nearest_color(r: int, g: int, b: int, palette: Sequence[RGB]) -> RGB:
    best = palette[0]
    best_d = 10**12
    for pr, pg, pb in palette:
        dr, dg, db = r - pr, g - pg, b - pb
        # Redmean perceptual approximation
        rmean = (r + pr) >> 1
        d = (((512 + rmean) * dr * dr) >> 8) + 4 * dg * dg + (((767 - rmean) * db * db) >> 8)
        if d < best_d:
            best_d = d
            best = (pr, pg, pb)
    return best


# ---------------------------------------------------------------------------
# Core Even-Pixels Pipeline
# ---------------------------------------------------------------------------
def _alpha_bbox(w: int, h: int, pixels: List[RGBA]) -> Optional[Tuple[int, int, int, int]]:
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        off = y * w
        for x in range(w):
            if pixels[off + x][3] > 0:
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y
    if max_x < min_x:
        return None
    return (min_x, min_y, max_x + 1, max_y + 1)


def _box_downsample_crop(
    w: int, h: int, pixels: List[RGBA],
    bbox: Tuple[int, int, int, int],
    dst_w: int, dst_h: int,
    force_stdlib: bool = False,
) -> List[RGBA]:
    x0, y0, x1, y1 = bbox
    crop_w, crop_h = x1 - x0, y1 - y0
    if HAS_PIL and not force_stdlib:
        im = Image.new("RGBA", (w, h))
        im.putdata(pixels)
        cropped = im.crop((x0, y0, x1, y1))
        # Premultiply alpha before BOX resampling to avoid dark fringe averaging
        premul = []
        for r, g, b, a in _im_pixels(cropped):
            f = a / 255.0
            premul.append((int(round(r * f)), int(round(g * f)), int(round(b * f)), a))
        im_p = Image.new("RGBA", (crop_w, crop_h))
        im_p.putdata(premul)
        resized = im_p.resize((dst_w, dst_h), Image.Resampling.BOX)
        out: List[RGBA] = []
        for r, g, b, a in _im_pixels(resized):
            if a > 0:
                inv = 255.0 / a
                out.append((min(255, int(round(r * inv))), min(255, int(round(g * inv))), min(255, int(round(b * inv))), a))
            else:
                out.append((0, 0, 0, 0))
        return out

    # Pure-stdlib exact area/box downsampler with premultiplied RGB
    out = [(0, 0, 0, 0)] * (dst_w * dst_h)
    sx = crop_w / float(dst_w)
    sy = crop_h / float(dst_h)
    for dy in range(dst_h):
        fy0 = y0 + dy * sy
        fy1 = y0 + (dy + 1) * sy
        iy0 = max(y0, int(math.floor(fy0)))
        iy1 = min(y1, int(math.ceil(fy1)))
        for dx in range(dst_w):
            fx0 = x0 + dx * sx
            fx1 = x0 + (dx + 1) * sx
            ix0 = max(x0, int(math.floor(fx0)))
            ix1 = min(x1, int(math.ceil(fx1)))
            acc_r = acc_g = acc_b = acc_a = acc_w = 0.0
            for sy_i in range(iy0, iy1):
                wy = min(fy1, sy_i + 1.0) - max(fy0, float(sy_i))
                if wy <= 0.0:
                    continue
                row_off = sy_i * w
                for sx_i in range(ix0, ix1):
                    wx = min(fx1, sx_i + 1.0) - max(fx0, float(sx_i))
                    if wx <= 0.0:
                        continue
                    wt = wx * wy
                    r, g, b, a = pixels[row_off + sx_i]
                    af = a / 255.0
                    acc_r += r * af * wt
                    acc_g += g * af * wt
                    acc_b += b * af * wt
                    acc_a += a * wt
                    acc_w += wt
            if acc_w > 0.0 and acc_a > 0.0:
                out_a = min(255, int(round(acc_a / acc_w)))
                denom = (acc_a / 255.0)
                if denom > 1e-6 and out_a > 0:
                    out[dy * dst_w + dx] = (
                        min(255, int(round(acc_r / denom))),
                        min(255, int(round(acc_g / denom))),
                        min(255, int(round(acc_b / denom))),
                        out_a,
                    )
    return out


def forge_sprite(
    src_w: int,
    src_h: int,
    src_pixels: List[RGBA],
    target_w: int,
    target_h: int,
    foot_y: Optional[int] = None,
    outline_rgb: Optional[RGB] = (18, 14, 22),
    alpha_threshold: int = 128,
    palette: Optional[Sequence[RGB]] = None,
    emissive_luma: int = 220,
    clean_orphans: bool = True,
    emit_maps: bool = False,
    force_stdlib: bool = False,
) -> Dict[str, Any]:
    margin = 1 if outline_rgb is not None else 0
    resolved_foot_y = (target_h - 1 - margin) if foot_y is None else max(margin, min(target_h - 1 - margin, foot_y))
    bbox = _alpha_bbox(src_w, src_h, src_pixels)
    if bbox is None:
        empty = [(0, 0, 0, 0)] * (target_w * target_h)
        return {
            "width": target_w, "height": target_h, "pixels": empty,
            "normal_pixels": empty if emit_maps else None,
            "emissive_pixels": empty if emit_maps else None,
            "stats": {"opaque_pixels": 0, "semi_transparent_pixels": 0, "orphans_removed": 0,
                      "outline_pixels": 0, "emissive_pixels": 0, "target_foot_y": resolved_foot_y,
                      "actual_foot_y": -1, "unique_colors": 0},
        }

    crop_w = bbox[2] - bbox[0]
    crop_h = bbox[3] - bbox[1]
    avail_w = max(1, target_w - 2 * margin)
    avail_h = max(1, resolved_foot_y - margin + 1)
    scale = min(avail_w / float(crop_w), avail_h / float(crop_h))
    dst_w = max(1, min(avail_w, int(round(crop_w * scale))))
    dst_h = max(1, min(avail_h, int(round(crop_h * scale))))

    downsampled = _box_downsample_crop(src_w, src_h, src_pixels, bbox, dst_w, dst_h, force_stdlib=force_stdlib)

    # Hard binary alpha threshold on downsampled sprite
    bin_down: List[RGBA] = [
        (r, g, b, 255) if a >= alpha_threshold else (0, 0, 0, 0)
        for (r, g, b, a) in downsampled
    ]

    # Find actual lowest opaque row in downsampled grid to lock strictly onto resolved_foot_y
    lowest_row = -1
    for y in range(dst_h - 1, -1, -1):
        row_off = y * dst_w
        if any(bin_down[row_off + x][3] == 255 for x in range(dst_w)):
            lowest_row = y
            break
    if lowest_row < 0:
        lowest_row = dst_h - 1

    # Place onto target canvas with exact integer coordinates
    canvas: List[RGBA] = [(0, 0, 0, 0)] * (target_w * target_h)
    offset_x = (target_w - dst_w) // 2
    offset_y = resolved_foot_y - lowest_row
    for y in range(dst_h):
        ty = offset_y + y
        if ty < margin or ty > target_h - 1 - margin:
            continue
        for x in range(dst_w):
            tx = offset_x + x
            if margin <= tx <= target_w - 1 - margin:
                p = bin_down[y * dst_w + x]
                if p[3] == 255:
                    canvas[ty * target_w + tx] = p

    # Orphan 1x1 pixel cleanup (0 4-connected opaque neighbors)
    orphans_removed = 0
    if clean_orphans:
        to_clear: List[int] = []
        for y in range(target_h):
            for x in range(target_w):
                idx = y * target_w + x
                if canvas[idx][3] == 0:
                    continue
                neighbors = 0
                if x > 0 and canvas[idx - 1][3] > 0:
                    neighbors += 1
                if x + 1 < target_w and canvas[idx + 1][3] > 0:
                    neighbors += 1
                if y > 0 and canvas[idx - target_w][3] > 0:
                    neighbors += 1
                if y + 1 < target_h and canvas[idx + target_w][3] > 0:
                    neighbors += 1
                if neighbors == 0:
                    to_clear.append(idx)
        for idx in to_clear:
            canvas[idx] = (0, 0, 0, 0)
        orphans_removed = len(to_clear)

    # Shared palette quantization preserving bright emissive pixels
    active_palette = list(palette) if palette else list(DEFAULT_PALETTE)
    emissive_mask: List[bool] = [False] * (target_w * target_h)
    emissive_count = 0
    for idx, (r, g, b, a) in enumerate(canvas):
        if a == 0:
            continue
        if _is_emissive(r, g, b, emissive_luma):
            emissive_mask[idx] = True
            emissive_count += 1
        else:
            nr, ng, nb = _nearest_color(r, g, b, active_palette)
            canvas[idx] = (nr, ng, nb, 255)

    # Measure silhouette foot_y prior to outline
    silhouette_foot_y = -1
    for y in range(target_h - 1, -1, -1):
        off = y * target_w
        if any(canvas[off + x][3] == 255 for x in range(target_w)):
            silhouette_foot_y = y
            break

    # 1px dark-tinted silhouette outline (4-connected perimeter)
    outline_pixels = 0
    if outline_rgb is not None:
        outline_indices: List[int] = []
        for y in range(target_h):
            for x in range(target_w):
                idx = y * target_w + x
                if canvas[idx][3] > 0:
                    continue
                touches = (
                    (x > 0 and canvas[idx - 1][3] == 255)
                    or (x + 1 < target_w and canvas[idx + 1][3] == 255)
                    or (y > 0 and canvas[idx - target_w][3] == 255)
                    or (y + 1 < target_h and canvas[idx + target_w][3] == 255)
                )
                if touches:
                    outline_indices.append(idx)
        or_, og, ob = outline_rgb
        for idx in outline_indices:
            canvas[idx] = (or_, og, ob, 255)
        outline_pixels = len(outline_indices)

    # Optional 1x Normal Map & Emissive Mask
    normal_pixels: Optional[List[RGBA]] = None
    emissive_pixels: Optional[List[RGBA]] = None
    if emit_maps:
        # Heightfield from luminance + distance from transparent border
        height_field = [0.0] * (target_w * target_h)
        for y in range(target_h):
            for x in range(target_w):
                idx = y * target_w + x
                r, g, b, a = canvas[idx]
                if a == 0:
                    height_field[idx] = 0.0
                else:
                    # 1-ring border check for subtle pixel bevel
                    border = (
                        x == 0 or y == 0 or x == target_w - 1 or y == target_h - 1
                        or canvas[idx - 1][3] == 0 or canvas[idx + 1][3] == 0
                        or canvas[idx - target_w][3] == 0 or canvas[idx + target_w][3] == 0
                    )
                    base_h = 0.25 if border else 0.75
                    height_field[idx] = base_h + 0.25 * (_luma(r, g, b) / 255.0)

        normal_pixels = [(128, 128, 255, 0)] * (target_w * target_h)
        emissive_pixels = [(0, 0, 0, 0)] * (target_w * target_h)
        strength = 2.2
        for y in range(target_h):
            for x in range(target_w):
                idx = y * target_w + x
                r, g, b, a = canvas[idx]
                if a == 0:
                    continue
                hl = height_field[y * target_w + max(0, x - 1)]
                hr = height_field[y * target_w + min(target_w - 1, x + 1)]
                hu = height_field[max(0, y - 1) * target_w + x]
                hd = height_field[min(target_h - 1, y + 1) * target_w + x]
                nx = (hl - hr) * strength
                ny = (hu - hd) * strength
                nz = 1.0
                inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx * inv_len, ny * inv_len, nz * inv_len
                normal_pixels[idx] = (
                    max(0, min(255, int(round(128.0 + 127.0 * nx)))),
                    max(0, min(255, int(round(128.0 + 127.0 * ny)))),
                    max(0, min(255, int(round(128.0 + 127.0 * nz)))),
                    255,
                )
                if emissive_mask[idx]:
                    emissive_pixels[idx] = (r, g, b, 255)

    opaque_count = sum(1 for p in canvas if p[3] == 255)
    semi_count = sum(1 for p in canvas if 0 < p[3] < 255)
    unique_colors = len({(r, g, b) for (r, g, b, a) in canvas if a == 255})

    return {
        "width": target_w,
        "height": target_h,
        "pixels": canvas,
        "normal_pixels": normal_pixels,
        "emissive_pixels": emissive_pixels,
        "stats": {
            "opaque_pixels": opaque_count,
            "semi_transparent_pixels": semi_count,
            "orphans_removed": orphans_removed,
            "outline_pixels": outline_pixels,
            "emissive_pixels": emissive_count,
            "target_foot_y": resolved_foot_y,
            "silhouette_foot_y": silhouette_foot_y,
            "unique_colors": unique_colors,
        },
    }


def _guard_immutable_paths(inp: Path, out: Path) -> None:
    if inp.resolve() == out.resolve():
        raise ValueError("Refusing in-place overwrite: --output must differ from --input.")
    lower_parts = [p.lower() for p in out.resolve().parts]
    if "originals" in lower_parts:
        raise ValueError("Refusing to write inside an immutable 'originals' directory.")


def _run_self_test() -> int:
    # Build a synthetic 192x192 sprite with anti-aliased edges, bright emissive gem, and an orphan dot
    sw, sh = 192, 192
    synth: List[RGBA] = [(0, 0, 0, 0)] * (sw * sh)
    cx, cy = sw // 2, sh // 2
    for y in range(28, 172):
        for x in range(44, 148):
            dx = (x - cx) / 48.0
            dy = (y - cy) / 68.0
            d = math.sqrt(dx * dx + dy * dy)
            if d < 0.85:
                # Armor body + bright emissive core
                if abs(x - cx) < 12 and abs(y - (cy - 12)) < 12:
                    synth[y * sw + x] = (255, 245, 190, 255)
                else:
                    synth[y * sw + x] = (92, 130, 185, 255)
            elif d < 0.98:
                # Soft anti-aliased fringe that must collapse to hard binary alpha
                alpha = int(round((0.98 - d) / 0.13 * 255))
                synth[y * sw + x] = (92, 130, 185, max(1, min(254, alpha)))
    # Inject a stray 4x4 speckle (downsamples to a 1x1 orphan pixel at 48x48)
    for oy in range(36, 40):
        for ox in range(44, 48):
            synth[oy * sw + ox] = (200, 50, 50, 255)

    results = {}
    with tempfile.TemporaryDirectory(prefix="pixel_forge_test_") as td:
        tmp = Path(td)
        src_path = tmp / "synthetic_hero.png"
        _write_png_stdlib(src_path, sw, sh, synth)

        for mode_name, force_stdlib in (("primary", False), ("stdlib_fallback", True)):
            out_path = tmp / f"out_{mode_name}.png"
            w, h, pix = _load_rgba(src_path, force_stdlib=force_stdlib)
            res = forge_sprite(
                w, h, pix,
                target_w=48, target_h=48,
                foot_y=45,
                outline_rgb=(18, 14, 22),
                alpha_threshold=128,
                emissive_luma=220,
                clean_orphans=True,
                emit_maps=True,
                force_stdlib=force_stdlib,
            )
            _save_rgba(out_path, res["width"], res["height"], res["pixels"], force_stdlib=force_stdlib)
            norm_path = out_path.with_name(f"{out_path.stem}_n.png")
            emis_path = out_path.with_name(f"{out_path.stem}_e.png")
            _save_rgba(norm_path, res["width"], res["height"], res["normal_pixels"], force_stdlib=force_stdlib)
            _save_rgba(emis_path, res["width"], res["height"], res["emissive_pixels"], force_stdlib=force_stdlib)

            st = res["stats"]
            assert res["width"] == 48 and res["height"] == 48
            assert st["semi_transparent_pixels"] == 0, f"Semi-transparent leak in {mode_name}"
            assert st["silhouette_foot_y"] == 45, f"Foot lock mismatch: {st['silhouette_foot_y']} != 45"
            assert st["outline_pixels"] > 0, f"Missing outline in {mode_name}"
            assert st["emissive_pixels"] > 0, f"Missing emissive pixels in {mode_name}"
            assert out_path.stat().st_size > 0 and norm_path.stat().st_size > 0 and emis_path.stat().st_size > 0
            # Round-trip decode verify
            rw, rh, rpix = _load_rgba(out_path, force_stdlib=force_stdlib)
            assert (rw, rh) == (48, 48) and all(p[3] in (0, 255) for p in rpix)
            results[mode_name] = st

    payload = {
        "self_test": "PASS",
        "pil_available": HAS_PIL,
        "numpy_available": HAS_NUMPY,
        "modes_verified": list(results.keys()),
        "primary_stats": results["primary"],
    }
    print(json.dumps(payload))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Even-Pixels sprite quantizer, foot-locker & 1x map generator.")
    ap.add_argument("--input", type=Path, help="Input RGBA PNG path (read-only)")
    ap.add_argument("--output", type=Path, help="Output forged pixel-art PNG path")
    ap.add_argument("--size", default="64x64", help="Target integer pixel grid WxH (default: 64x64)")
    ap.add_argument("--foot-y", type=int, default=None, help="Exact integer row to lock sprite feet (default: H-2)")
    ap.add_argument("--outline-hex", default="#120E16", help="1px dark-tinted outline hex or 'none' (default: #120E16)")
    ap.add_argument("--alpha-threshold", type=int, default=128, help="Hard binary alpha cutoff (default: 128)")
    ap.add_argument("--palette", type=Path, default=None, help="Optional shared palette (.json, .hex, or .gpl)")
    ap.add_argument("--emissive-luma", type=int, default=220, help="Luma cutoff preserving emissive highlights (default: 220)")
    ap.add_argument("--no-clean-orphans", action="store_true", help="Disable 1x1 orphan pixel cleanup")
    ap.add_argument("--emit-maps", action="store_true", help="Also write 1x *_n.png (normal) and *_e.png (emissive)")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON summary")
    ap.add_argument("--self-test", action="store_true", help="Run built-in verification suite and exit")
    args = ap.parse_args()

    if args.self_test:
        return _run_self_test()

    if not args.input or not args.output:
        ap.error("--input and --output are required unless --self-test is set.")

    _guard_immutable_paths(args.input, args.output)
    tw, th = parse_size(args.size)
    outline_rgb = parse_hex_color(args.outline_hex)
    palette = load_palette(args.palette)

    w, h, pixels = _load_rgba(args.input)
    res = forge_sprite(
        w, h, pixels,
        target_w=tw, target_h=th,
        foot_y=args.foot_y,
        outline_rgb=outline_rgb,
        alpha_threshold=args.alpha_threshold,
        palette=palette,
        emissive_luma=args.emissive_luma,
        clean_orphans=not args.no_clean_orphans,
        emit_maps=args.emit_maps,
    )

    _save_rgba(args.output, tw, th, res["pixels"])
    emitted: Dict[str, str] = {"albedo": str(args.output)}
    if args.emit_maps and res["normal_pixels"] and res["emissive_pixels"]:
        norm_path = args.output.with_name(f"{args.output.stem}_n.png")
        emis_path = args.output.with_name(f"{args.output.stem}_e.png")
        _save_rgba(norm_path, tw, th, res["normal_pixels"])
        _save_rgba(emis_path, tw, th, res["emissive_pixels"])
        emitted["normal"] = str(norm_path)
        emitted["emissive"] = str(emis_path)

    report = {
        "ok": True,
        "input": str(args.input),
        "outputs": emitted,
        "size": f"{tw}x{th}",
        "backend": "pil" if HAS_PIL else "stdlib",
        "stats": res["stats"],
    }
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Forged {args.output} ({tw}x{th}) | foot_y={res['stats']['silhouette_foot_y']} | semi_alpha={res['stats']['semi_transparent_pixels']} | colors={res['stats']['unique_colors']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
