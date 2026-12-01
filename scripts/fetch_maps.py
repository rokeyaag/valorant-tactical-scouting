"""Fetch VALORANT top-down minimap images and transform scalars from valorant-api.com."""

from __future__ import annotations

import json
from pathlib import Path

import requests

OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "maps"


def main() -> None:
    """Download competitive map displayIcon PNGs and scalar metadata."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    resp = requests.get("https://valorant-api.com/v1/maps", timeout=20)
    resp.raise_for_status()
    payload = resp.json().get("data") or []

    meta_out: dict[str, dict[str, float | str]] = {}
    for entry in payload:
        name = str(entry.get("displayName") or "").strip().lower()
        icon_url = entry.get("displayIcon")
        x_mult = entry.get("xMultiplier")
        y_mult = entry.get("yMultiplier")
        x_add = entry.get("xScalarToAdd")
        y_add = entry.get("yScalarToAdd")

        if not name or not icon_url or x_mult is None or y_mult is None:
            continue
        # Keep the primary standard map entry (skip TDM/Skirmish duplicates if already stored)
        if name in meta_out:
            continue

        img_resp = requests.get(icon_url, timeout=20)
        img_resp.raise_for_status()
        img_file = OUT_DIR / f"{name}.png"
        img_file.write_bytes(img_resp.content)

        meta_out[name] = {
            "displayName": str(entry.get("displayName")),
            "xMultiplier": float(x_mult),
            "yMultiplier": float(y_mult),
            "xScalarToAdd": float(x_add or 0.0),
            "yScalarToAdd": float(y_add or 0.0),
            "image": f"{name}.png",
        }
        print(f"Saved {name}.png")

    (OUT_DIR / "maps_meta.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")
    print(f"Saved metadata for {len(meta_out)} maps to {OUT_DIR / 'maps_meta.json'}")


if __name__ == "__main__":
    main()
