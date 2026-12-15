"""UHA ring parts for the 14F farms (Android farms/14f, iPhone ios/farms/14f): count them in the
inventory, pick the chest's item info screenshot to read, and decide if the item is wanted
(WANT_NAMES only: UHA parts and Darkthorn).

All 4 ring bases share one icon, so any base in the inventory counts as a UHA base. Only count on an
undimmed inventory (no pause menu or dialog): dimming pushes the color difference over the limit.
"""
import os

from .vision import inventory, item_info
from .wanted import words

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
# Inventory icon (game icon from guide/img) -> item name (as triglav.wanted.words).
PARTS = {
    os.path.join(TEMPLATES, "ring_base.png"): "UHA RING BASE",  # ring02_010
    os.path.join(TEMPLATES, "uha_jewel.png"): "UHA RING JEWEL",  # ring02_002
}
NEED = 2
# The only items the 14F farms want (whole words of the name; not triglav.wanted's shared list).
WANT_NAMES = ("UHA", "DARKTHORN")


def wanted(name):
    padded = f" {' '.join(words(name or '').split())} "
    return any(f" {w} " in padded for w in WANT_NAMES)


def count(img, rows=inventory.ROWS_1522):
    """{name: slots} of the PARTS in the inventory."""
    return {name: len(inventory.icon_slots(img, inventory.load_icon(path), rows))
            for path, name in PARTS.items()}


def enough(have):
    return all(n >= NEED for n in have.values())


def have_enough_of(name, have):
    """The part the item called name is, if there are NEED of it already (else None; never for
    Darkthorn, which is not counted)."""
    padded = f" {' '.join(words(name).split())} "
    return next((p for p, n in have.items() if n >= NEED and f" {p} " in padded), None)


def readable(img, layout):
    """The item info is open with a readable name (a hit flashes the screen red: the name color is
    "?" and OCR fails)."""
    return (item_info.overlay_open(img, layout)
            and item_info.name_color(img, layout) in ("white", "blue", "purple")
            and len(words(item_info.name(img, layout) or "").replace(" ", "")) >= 3)


def readable_frame(frames, layout):
    """Index of the frame to read: the first readable one, else the first with the item info open;
    None if it is open on none (gold: collected right away, no item info)."""
    opened = [i for i, f in enumerate(frames) if item_info.overlay_open(f, layout)]
    return next((i for i in opened if readable(frames[i], layout)), opened[0] if opened else None)
