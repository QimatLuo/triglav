"""The wanted-item rules shared by every farm. The lists are per platform (the Android and the
iPhone accounts have different characters): android/want.py (edit, ./android/deploy.sh) and
ios/want.py. The module comes from TRIGLAV_WANT (android/bin/tg: android.want, ./ios/run.sh:
ios.want), so triglav does not import android or ios itself.

An item is wanted when its type is not UNUSABLE and
- its name has a WANT_NAMES key (not one of HAVE_NAMES) and the stats of that rule are all
  better ({}: the name is enough), or
- its type (the slot: Axe, Armor, Helm, ...) is in BEST and every stat there is better.
"Better" is strictly greater than the number, or strictly less for ("<", number). Stats are read
from the description lines "<stat> <value>[ %| sec]" ("Damage Reflection 80 %"; a range "28~38"
counts as its upper end). A stat line that is there but whose value cannot be read, or an empty
description when a stat is needed, makes the item unreadable: not wanted, and judge() says so
(the farms log it and keep a screenshot in unreadable/).

Names are matched as whole words (or runs of words) after punctuation becomes a space
("Ved'miak" is "VED MIAK"), so OCR noise such as a stray category icon before the name
("4 Splendid Helm") does not matter.

    sh android/bin/tg triglav.wanted NAME [DESCRIPTION]   prints True/False, the type and why
    ./ios/run.sh triglav.wanted NAME [DESCRIPTION]        the same with the iPhone's lists
"""
import importlib
import os
import re
import sys
import time

from . import files, items
from .log import log

UNREADABLE_DIR = "unreadable"
# What follows the stat name on its line: the value, or another stat that starts with the same
# words ("Vitality" / "Vitality on Hit 3", "Defense" / "Defense Based on XP (4)").
_VALUE = re.compile(r"^\s*(-?\d+)\s*(?:~\s*(-?\d+)\s*)?(?:%|sec)?\s*$")
_LONGER_STAT = re.compile(r"^\s+[A-Za-z]+\s+[A-Za-z(]")


def lists():
    """The platform's list module (WANT_NAMES, HAVE_NAMES, BEST, UNUSABLE), loaded on first use:
    farms that only need words() run without TRIGLAV_WANT."""
    module = os.getenv("TRIGLAV_WANT")
    if not module:
        raise RuntimeError("TRIGLAV_WANT is not set (android/bin/tg and ios/run.sh set it)")
    return importlib.import_module(module)


def words(text):
    return re.sub(r"[^A-Z]+", " ", text.upper())


class Unreadable(Exception):
    pass


def stat(desc, name):
    """Value of the stat called name in the description, None if the item has no such stat.
    Raises Unreadable if its line is there but the value cannot be read."""
    label = r"\W+".join(map(re.escape, name.split()))
    for line in desc.splitlines():
        m = re.match(rf"^\W*{label}(?![A-Za-z])(.*)$", line, re.I)
        if not m:
            continue
        rest = m.group(1)
        v = _VALUE.match(rest)
        if v:
            return int(v.group(2) or v.group(1))
        if not _LONGER_STAT.match(rest):
            raise Unreadable(f"{line.strip()!r}")
    return None


def better(desc, stats):
    """(True if every stat in stats is better than its number, why). Raises Unreadable."""
    if stats and not desc.strip():
        raise Unreadable("no description")
    why = []
    for name, limit in stats.items():
        op, n = limit if isinstance(limit, tuple) else (">", limit)
        v = stat(desc, name)
        if v is None:
            return False, f"no {name}"
        ok = v < n if op == "<" else v > n
        why.append(f"{name} {v} {op if ok else ('>=' if op == '<' else '<=')} {n}")
        if not ok:
            return False, ", ".join(why)
    return True, ", ".join(why)


def judge(name, desc=""):
    """(wanted, why, unreadable) for the item; unreadable: a needed stat value could not be read
    (the item counts as not wanted)."""
    w = lists()
    name_words = words(name).split()
    padded = f" {' '.join(name_words)} "
    t = items.type_of(name)
    if t in w.UNUSABLE if t else {u.upper() for u in w.UNUSABLE} & set(name_words):
        return False, f"unusable {t or 'type'}", False
    unreadable = []
    why = []
    have = next((n for n in w.HAVE_NAMES if f" {n} " in padded), None)
    for n, stats in w.WANT_NAMES.items():
        if f" {n} " not in padded:
            continue
        if have:
            why.append(f"have {have}")
            break
        try:
            ok, r = better(desc, stats)
        except Unreadable as e:
            unreadable.append(f"{n}: {e}")
            continue
        if ok:
            return True, f"name {n}" + (f": {r}" if r else ""), False
        why.append(f"name {n}: {r}")
    if t in w.BEST:
        try:
            ok, r = better(desc, w.BEST[t])
        except Unreadable as e:
            unreadable.append(f"{t}: {e}")
        else:
            if ok:
                return True, f"{t}: {r}", False
            why.append(f"{t}: {r}")
    elif t is None and name_words and re.search(r"\d", desc):
        # A name that is not in the game data: the slot is unknown, so its stats can't be judged.
        unreadable.append("unknown type")
    if unreadable:
        return False, "unreadable " + "; ".join(unreadable), True
    return False, "; ".join(why) or "not listed", False


def wanted(name, desc=""):
    return judge(name, desc)[0]


def note_unreadable(tag, label, desc, why, img, save_screenshot):
    """Log an item judged unreadable and keep its screenshot (unreadable/<time>_<tag>.png) to
    improve the OCR later."""
    if not os.path.isdir(UNREADABLE_DIR):
        os.makedirs(UNREADABLE_DIR)
        files.own(UNREADABLE_DIR)
    path = f"{UNREADABLE_DIR}/{time.strftime('%Y%m%d_%H%M%S')}_{tag}.png"
    log(f"  unreadable stat: {label}: {why}: {desc!r} (see {path})")
    files.items_log(f"{tag} unreadable {label}: {why}")
    save_screenshot(path, img)


def main():
    if not 2 <= len(sys.argv) <= 3:
        print(__doc__, file=sys.stderr)
        return 2
    name, desc = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    ok, why, unreadable = judge(name, desc.replace("\\n", "\n"))
    print(ok, items.type_of(name), why)
    return 0


if __name__ == "__main__":
    sys.exit(main())
