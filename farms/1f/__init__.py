"""1f farm (recorded route): the 1F chest until it holds TARGET. See AGENTS.md in this directory.

Only TARGET is wanted here (not the shared triglav/wanted.py list): the user asked for this one item.
"""
from triglav.wanted import words

TARGET = "LEATHER VEST OF VED MIAK"  # whole words of the OCR name (triglav.wanted.words)


def want(name, desc=""):
    return f" {TARGET} " in f" {' '.join(words(name).split())} "
