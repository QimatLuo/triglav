"""Item type (Axe, Sword, Dagger, Shield, Armor, ...) from the item name read by OCR.

The table item_types.tsv (name TAB type, one per item name) is built from the guide's game data:
    python3 triglav/items.py build guide/data.json      (on this computer, after guide/extract.py)
Every name maps to exactly one type, and names are often not the type ("Katar" is a Dagger,
"Butterfly Sword" a Dagger, "Claymore" a Sword).

    sh android/bin/tg triglav.items NAME...                      print the type of each OCR name
"""
import json
import os
import re
import sys

TABLE = os.path.join(os.path.dirname(__file__), "item_types.tsv")
_types = None


def key(name):
    """Upper-case words only: OCR noise in punctuation and spacing does not matter."""
    return " ".join(re.sub(r"[^A-Z]+", " ", name.upper()).split())


def _load():
    global _types
    if _types is None:
        with open(TABLE) as f:
            _types = dict(line.rstrip("\n").split("\t") for line in f if line.strip())
    return _types


def type_of(name):
    """Type of the item called name, None if unknown. OCR reads the category icon before the
    name as a stray word ("X Chilanum of Pripegala", "4 Portal"), so leading words are dropped
    until the rest is a known name."""
    types = _load()
    words = key(name or "").split()
    for i in range(min(len(words), 3)):
        t = types.get(" ".join(words[i:]))
        if t:
            return t
    return None


def clean(name):
    """name without the stray icon words OCR reads in front of it ("4 Portal" -> "Portal"), as
    in type_of; unchanged if no part of it is a known name."""
    types = _load()
    words = (name or "").split()
    while words and not key(words[0]):
        words.pop(0)
    for i in range(min(len(words), 3)):
        if key(" ".join(words[i:])) in types:
            return " ".join(words[i:])
    return name


def label(color, name):
    """"[color] (type) name", the item as items.log (and the farms' logs) show it."""
    return f"[{color}] ({type_of(name) or '?'}) {clean(name) or '?'}"


# itemType flags (guide/app.js ITEM_FLAGS): data.json has the enum name when the value is a single
# flag, the number when flags are combined (e.g. Butter Knife = NoStorage | Dagger).
TYPE_FLAGS = [(1, "Other"), (4, "Potion"), (8, "Puppet"), (16, "Ring"), (32, "Armor"), (64, "Helm"),
              (128, "Gloves"), (256, "Boots"), (512, "Sword"), (1024, "Shield"), (2048, "Axe"),
              (4096, "Mantle"), (8192, "Dagger"), (32768, "Freshy"), (262144, "Ticket")]


def type_name(t):
    if isinstance(t, str):
        return t
    return next((n for bit, n in TYPE_FLAGS if t & bit), None)


def build(data_json):
    with open(data_json) as f:
        items = json.load(f)["items"]
    table = {}
    for v in items.values():
        t = type_name(v.get("t"))
        if v.get("n") and t:
            table[key(v["n"])] = t
    with open(TABLE, "w") as f:
        f.writelines(f"{n}\t{t}\n" for n, t in sorted(table.items()))
    print(f"{len(table)} names -> {TABLE}")


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "build":
        build(a[1])
        return 0
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    for name in a:
        print(f"{type_of(name)}\t{name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
