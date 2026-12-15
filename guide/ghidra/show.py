import re, sys
s = open(sys.argv[1]).read()
parts = re.split(r"(?=^// ===== )", s, flags=re.M)
for p in parts:
    h = p.split("\n", 1)[0]
    if not any(h.endswith("$$" + w) or h.endswith(w) for w in sys.argv[2:]): continue
    t = re.sub(r"SmokymonkeyS_Triglav_|System_Collections_Generic_|CodeStage_AntiCheat_ObscuredTypes_|UnityEngine_", "", p)
    t = re.sub(r"\(void \*\)0x0|\(\w+_o \*\)0x0", "0", t)
    t = re.sub(r"\n\s*if \(\(bRam\w+ & 1\) == 0\) \{\n(?:\s*(?:__this\w* = \(\w+ \*\)\s*)?func_0x0233a6c0\([^;]*;\n)+\s*bRam\w+ = 1;\n\s*\}", "", t)
    out = []
    for l in t.splitlines():
        if not l.strip() or "WARNING: Unknown calling" in l or "PIC construction" in l: continue
        if re.match(r"\s{2}[\w\s\*<>,]+ \*?\w+( \[\d+\])?;$", l) and "=" not in l and "return" not in l: continue
        out.append(l)
    print("\n".join(out)); print()
