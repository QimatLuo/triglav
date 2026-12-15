import json, re
src = open("out/dump/il2cpp.h", encoding="utf-8", errors="replace").read()
blocks = {}
for m in re.finditer(r"^struct (\w+)(?: : (\w+))? \{\n(.*?)^\};", src, re.M | re.S):
    blocks[m.group(1)] = (m.group(2), m.group(3))
PRE = "SmokymonkeyS_Triglav_"
need, order = set(), []
def add(n):
    if n in need or n not in blocks: return
    need.add(n)
    base, body = blocks[n]
    for t in re.findall(r"struct (\w+) \w+;", body): add(t)          # value-type members
    if base:
        for t in re.findall(r"struct (\w+) \w+;", flat(base)): add(t)
    order.append(n)
def flat(n):
    base, body = blocks[n]
    return (flat(base) if base and base in blocks else "") + body
for n in blocks:
    if n.startswith(PRE) and (n.endswith("_Fields") or n.endswith("_o")): add(n)
FIELD = re.compile(r"^\s*(.+?)\s*(\**)\s*(\w+)(\[\d+\])?;\s*$")
def conv(line):
    m = FIELD.match(line)
    if not m: return None
    t, ptr, name, arr = m.groups(); t = t.replace("struct ", "").strip()
    if t.endswith("*"): ptr += "*" * t.count("*"); t = t.rstrip("* ")
    if ptr:
        return f"\tstruct {t} {ptr}{name};" if t in need else f"\tvoid {ptr}{name};"
    if t in need: return f"\tstruct {t} {name}{arr or ''};"
    if t in TYPES: return f"\t{t} {name}{arr or ''};"
    return f"\tvoid* {name};" if t.endswith(("_o", "_c")) else f"\tint32_t {name};"
TYPES = {"bool", "int8_t", "uint8_t", "int16_t", "uint16_t", "int32_t", "uint32_t", "int64_t", "uint64_t", "float", "double", "Il2CppChar", "intptr_t", "uintptr_t", "il2cpp_array_size_t", "il2cpp_array_lower_bound_t"}
out = ["typedef unsigned short Il2CppChar;", "typedef unsigned long il2cpp_array_size_t;", "typedef int il2cpp_array_lower_bound_t;"]
out += [f"struct {n};" for n in order]
for n in order:
    lines = [conv(l) for l in flat(n).splitlines() if l.strip()]
    lines = [l for l in lines if l] or ["\tint32_t _empty;"]
    out.append(f"struct {n} {{\n" + "\n".join(lines) + "\n};")
open("gh/mini.h", "w").write("\n".join(out) + "\n")
# signatures for Triglav methods
sj = json.load(open("out/dump/script.json"))
sigs = []
def ctype(t):
    t = t.strip().replace("const ", ""); base = t.rstrip("* ").replace("struct ", ""); stars = t.count("*")
    if base in TYPES or base == "void": return base + " " + "*" * stars
    if base in need: return f"struct {base} " + "*" * stars
    return "void *" if stars or base.endswith("_o") else "int32_t "
for m in sj["ScriptMethod"]:
    if not m["Name"].startswith("SmokymonkeyS.Triglav."): continue
    s = m["Signature"]; mm = re.match(r"(.+?)\s*(\b\w+)\s*\((.*)\);$", s)
    if not mm: continue
    ret, fname, args = mm.groups()
    ps = []
    for i, a in enumerate([x for x in args.split(",") if x.strip()]):
        am = re.match(r"(.+?)(\w+)\s*$", a.strip())
        ps.append(f"{ctype(am.group(1))}{am.group(2)}")
    sigs.append(f"{m['Address']:x}\t{ctype(ret)}{fname}({', '.join(ps) or 'void'});")
open("gh/sigs.tsv", "w").write("\n".join(sigs) + "\n")
print(len(order), "structs", len(sigs), "sigs")
# labels for Labels.java: methods (F), metadata (M), string literals (S)
san = lambda s: re.sub(r"[^A-Za-z0-9_.$<>]", "_", s)[:200]
seen = set()
with open("gh/labels.tsv", "w") as f:
    for m in sj["ScriptMethod"]:
        if m["Address"] in seen: continue
        seen.add(m["Address"]); f.write(f"{m['Address']:x}\tF\t{san(m['Name'])}\n")
    for m in sj["ScriptMetadata"] + sj["ScriptMetadataMethod"]:
        f.write(f"{m['Address']:x}\tM\t{san(m['Name'])}\n")
    for m in sj["ScriptString"]:
        f.write(f"{m['Address']:x}\tS\tSTR_{san(m['Value'])[:60]}\n")
print(len(seen), "method labels")
