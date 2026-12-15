"""Wanted-item lists for the iPhone account (its own character and items already found); the
rules are in triglav/wanted.py, which loads this module through TRIGLAV_WANT (set by ios/run.sh)."""

# Equipment by slot (the item type, triglav/item_types.tsv: Axe, Armor, Helm, Gloves, Boots,
# Mantle, Ring, ...): the best stats already worn. Wanted when every stat is strictly better
# (a number: greater; ("<", n): less), whatever the name. Slots not listed: by name only.
# Stat names as the item info shows them ("Damage Reflection", "Vitality on Hit", "Defense").
BEST = {
    # "Axe": {"Damage Reflection": 55},
    # "Mantle": {"Damage Reflection": 0},
    # "Ring": {"Damage Reflection": 60},
    # "Helm": {"Damage Reflection": 0},
    # "Armor": {"Damage Reflection": 0},
    # "Gloves": {"Damage Reflection": 0},
    # "Boots": {"Damage Reflection": 0},
}
# By name: whole words (or runs of words) of the name -> stats that must also be better, as in
# BEST ({}: the name is enough, e.g. items that are not worn).
WANT_NAMES = {
    # "ADAMANT SCARAB": {},
    # "BANANA": {},
    "ROAST LEG WITH BONE": {},
    "CRUNCHY SKELETON COOKIE": {},
    # "GIFT BOX": {},
    # "BUTTON": {},
    "POISON": {},
    # "POTION": {},
    # "SPLENDID": {},
    "DANCE": {},
    "MONKEY": {},
    # "TICKET": {},
    "YOHGEN": {},
    "COME": {},
    "Resonance": {},
}
# Already have these: not wanted by WANT_NAMES even if the name matches (BEST still applies).
HAVE_NAMES = {
    "ROTTEN BANANA",
    # "FATTY CHAMPIONSHIP TICKET",

    # "DEFENDER",
    # "PUPPET",

    # "MARTIAL MONKEY",
    # "PROUD MONKEY",
    # "BRAVE MONKEY",
    # "CUNNING MONKEY",
    # "GRACE MONKEY",
}
# Item types the character (an axe master) cannot use: never wanted. The type comes from the
# name (triglav.items, game data: "Katar" is a Dagger); for a name not in the table, these words
# in the name count instead.
UNUSABLE = {"Sword", "Dagger", "Shield"}
