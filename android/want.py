"""Wanted-item lists for the Android account (its own character and items already found); the
rules are in triglav/wanted.py, which loads this module through TRIGLAV_WANT (set by android/bin/tg)."""

WANT = "REFLECT"  # "Damage Reflection" in the name or description (upper case, spaces kept)
# Also wanted: whole words (or runs of words) of the name.
WANT_NAMES = {
    "ADAMANT SCARAB",
    "BANANA",
    "ROAST LEG WITH BONE",
    "CRUNCHY SKELETON COOKIE",
    "GIFT BOX",
    "BUTTON",
    "POISON",
    "POTION",
    "SPLENDID",
    "TICKET",
    "MONKEY",
    "YOHGEN",
}
# Already have these: not wanted even if they match the above.
HAVE_NAMES = {
    "GIFT BOX",
    "BANANA",
    "ROTTEN BANANA",
    "SPLENDID",
    "STINGER",
    "FATTY CHAMPIONSHIP TICKET",
    # "VED MIAK",

    "UHA RING BASE",
    "UHA RING JEWEL",
    "RING OF VED MIAK",

    "DEFENDER",
    # "EVERY ROSE HAS ITS THORN",
    "PUPPET",

    "MANTLE OF VED MIAK",
    "JIMBAORI",

    "CLAW TOES",
    # "WORN OUT SOCKS",
    # "UNDERCURRENT",
    # "SPIKED CARAPACE",

    "BROAD AXE OF VED MIAK",
    "WAR AXE OF VED MIAK",
    "COMBAT AXE OF VED MIAK",
    # "CRESCENT MOON OF VED MIAK",
    # "OSMOSIS",
    # "BIPENNIS OF VED MIAK",
    # "DARKTHORN",

    "POMPON CLOTHES",
    "LEATHER ARMOR OF VED MIAK",
    "PLATE MAIL OF VED MIAK",
    "CHAIN MAIL OF VED MIAK",
    "RING MAIL OF VED MIAK",
    "PLATE ARMOR OF VED MIAK",
    "SILA SHROUD",
    "SPIKED ARMOR",
    "BATTLEPLATE OF VED MIAK",
    "JUGGERNAUT OF VED MIAK",
    "BONE ARMOR",

    # "MARTIAL MONKEY",
    # "PROUD MONKEY",
    # "BRAVE MONKEY",
    # "CUNNING MONKEY",
    "GRACE MONKEY",
}
# Item types the character (an axe master) cannot use: never wanted. The type comes from the
# name (triglav.items, game data: "Katar" is a Dagger); for a name not in the table, these words
# in the name count instead.
UNUSABLE = {"Sword", "Dagger", "Shield"}
