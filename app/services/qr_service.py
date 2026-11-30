"""Module 1 QR Code generator service (scannable ISO/IEC 18004 SVG via segno)."""

from __future__ import annotations

import io
import segno


def generate_asset_qr_svg(url_or_payload: str, scale: int = 5) -> str:
    """Generate a crisp scannable SVG QR Code string for an asset tag."""
    qr = segno.make(url_or_payload, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=scale, border=2, xmldecl=False, dark="#0f172a", light="#ffffff")
    return buf.getvalue().decode("utf-8")
