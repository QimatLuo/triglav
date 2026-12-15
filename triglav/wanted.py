"""The wanted-item rules shared by every farm. The lists are per platform (the Android and the
iPhone accounts have different characters): android/want.py (edit, ./android/deploy.sh) and
ios/want.py. The module comes from TRIGLAV_WANT (android/bin/tg: android.want, ./ios/run.sh:
ios.want), so triglav does not import android or ios itself.

Wanted: "REFLECT" (Damage Reflection) in the name or description, or WANT_NAMES in the name;
but never an UNUSABLE type or a name with HAVE_NAMES. Names are matched as whole words (or runs
of words) after punctuation becomes a space ("Ved'miak" is "VED MIAK"), so OCR noise such as a
stray category icon before the name ("4 Splendid Helm") does not matter.

    sh android/bin/tg triglav.wanted NAME [DESCRIPTION]      prints True/False and the item type
    ./ios/run.sh triglav.wanted NAME [DESCRIPTION]           the same with the iPhone's lists
"""
import importlib
import os
import re
import sys

from . import items



def lists():
    """The platform's list module (WANT, WANT_NAMES, HAVE_NAMES, UNUSABLE), loaded on first use:
    farms that only need words() run without TRIGLAV_WANT."""
    module = os.getenv("TRIGLAV_WANT")
    if not module:
        raise RuntimeError("TRIGLAV_WANT is not set (android/bin/tg and ios/run.sh set it)")
    return importlib.import_module(module)


def words(text):
    return re.sub(r"[^A-Z]+", " ", text.upper())


def wanted(name, desc=""):
    w = lists()
    name_words = words(name).split()
    padded = f" {' '.join(name_words)} "
    t = items.type_of(name)
    unusable = t in w.UNUSABLE if t else bool({u.upper() for u in w.UNUSABLE} & set(name_words))
    have = any(f" {n} " in padded for n in w.HAVE_NAMES)
    return (w.WANT in words(f"{name} {desc}") or any(f" {n} " in padded for n in w.WANT_NAMES)) \
        and not unusable and not have


def main():
    if not 2 <= len(sys.argv) <= 3:
        print(__doc__, file=sys.stderr)
        return 2
    name, desc = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    print(wanted(name, desc), items.type_of(name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
