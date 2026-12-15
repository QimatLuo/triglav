"""Build guide/data.json from the extracted Triglav APK.

Run inside the triglav-re podman image (UnityPy, pycryptodome, binutils):
  podman run --rm -v <RE>:/re -v <repo>/guide:/g -w /re triglav-re python3 /g/extract.py /re /g/data.json

<RE> must contain apk/base.apk (for the version shown on the site), out/base (unzipped APK), out/dump (Il2CppDumper output),
out/lib/libil2cpp.so and out/define.json (decrypted GatekeeperDefineDataSet keys).
"""
import base64, collections, datetime, hashlib, json, os, re, struct, subprocess, sys, zipfile
import UnityPy
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from layout import Layouts, read_mono

RE, OUT = sys.argv[1], sys.argv[2]
P = lambda *a: os.path.join(RE, *a)
L = Layouts(P("out/dump/dump.cs"))
env = UnityPy.load(P("out/base/assets/bin/Data/data.unity3d"))
FLAG_LABELS = {"F50.b0": "reached 50F (set on floor50)"}
log = lambda *a: print(*a, file=sys.stderr, flush=True)

# ---------- APK version (shown on every page so old data isn't mistaken for current) ----------
def manifest_attrs(apk):
    b = zipfile.ZipFile(apk).read("AndroidManifest.xml")
    u16 = lambda o: struct.unpack_from("<H", b, o)[0]; u32 = lambda o: struct.unpack_from("<I", b, o)[0]
    o, strings = 8, []
    while o < len(b):
        t, hs, sz = u16(o), u16(o + 2), u32(o + 4)
        if t == 0x0001:  # string pool
            n, utf8, so = u32(o + 8), u32(o + 16) & 0x100, u32(o + 20)
            for i in range(n):
                p = o + so + u32(o + hs + i * 4)
                if utf8:
                    p += 2 if b[p] & 0x80 else 1
                    l = b[p]
                    if l & 0x80: l, p = ((l & 0x7f) << 8) | b[p + 1], p + 2
                    else: p += 1
                    strings.append(b[p:p + l].decode("utf8", "replace"))
                else:
                    l = u16(p); strings.append(b[p + 2:p + 2 + l * 2].decode("utf16"))
        elif t == 0x0102 and strings[u32(o + 20)] == "manifest":  # start element
            ao, out = o + 16 + u16(o + 24), {}
            for i in range(u16(o + 28)):
                a = ao + i * 20; raw = u32(a + 8)
                out[strings[u32(a + 4)]] = strings[raw] if raw != 0xffffffff else u32(a + 16)
            return out
        o += sz
    return {}
apk_path = P("apk/base.apk")
META = {"extracted": datetime.date.today().isoformat(), "unity": env.objects[0].assets_file.unity_version}
if os.path.exists(apk_path):
    m = manifest_attrs(apk_path)
    META.update({"package": m.get("package"), "versionName": m.get("versionName"), "versionCode": m.get("versionCode"),
                 "sha256": hashlib.sha256(open(apk_path, "rb").read()).hexdigest()})
log("apk", META)

# ---------- floor display names (FloorNameDefine..cctor) ----------
def floor_names():
    sj = json.load(open(P("out/dump/script.json")))
    strs = {m["Address"]: m["Value"] for m in sj["ScriptString"]}
    meths = {m["Name"]: m["Address"] for m in sj["ScriptMethod"]}
    cctor = meths["SmokymonkeyS.Triglav.FloorNameDefine$$.cctor"]
    ctor = meths["SmokymonkeyS.Triglav.FloorNameDataSet$$.ctor"]
    nxt = min(a for a in meths.values() if a > cctor)
    lib = P("out/lib/libil2cpp.so")
    rel = {}
    for line in subprocess.run(["readelf", "-rW", lib], capture_output=True, text=True).stdout.splitlines():
        p = line.split()
        if len(p) >= 4 and p[2] == "R_AARCH64_RELATIVE":
            try: rel[int(p[0], 16)] = int(p[-1], 16)
            except ValueError: pass
    dis = subprocess.run(["objdump", "-d", "--no-show-raw-insn", f"--start-address={cctor}", f"--stop-address={nxt}", lib],
                         capture_output=True, text=True).stdout
    reg, out, last = {}, {}, None
    x = lambda n: "x" + n[1:]
    for line in dis.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+(\S+)\s+(.*)", line)
        if not m: continue
        op, args = m.group(2), m.group(3).split("//")[0].split("<")[0].strip()
        a = [s.strip() for s in re.split(r",(?![^\[]*\])", args)]
        if op == "adrp":
            reg[x(a[0])] = ("page", int(a[1], 16))
        elif op == "ldr" and len(a) == 2 and a[1].startswith("["):
            mm = re.match(r"\[(\w+)(?:, #(-?\d+))?\]", a[1])
            base, imm = reg.get(x(mm.group(1))), int(mm.group(2) or 0)
            if base and base[0] == "page":
                t = rel.get(base[1] + imm, base[1] + imm)
                reg[x(a[0])] = ("slot", strs[t]) if t in strs else None
            elif base and base[0] == "slot" and imm == 0: reg[x(a[0])] = ("str", base[1])
            else: reg[x(a[0])] = None
        elif op == "mov" and a[1].startswith("#"): reg[x(a[0])] = ("int", int(a[1][1:], 0))
        elif op == "mov" and re.match(r"[xw]\d+$", a[1]): reg[x(a[0])] = reg.get(x(a[1]))
        elif op in ("bl", "b"):
            s = lambda r: reg[r][1] if reg.get(r) and reg[r][0] == "str" else None
            tgt = int(a[0], 16)
            if tgt == ctor:
                n = reg.get("x1"); num = n[1] if n and n[0] == "int" else None
                last = {"number": None if num is None or num > 1000 else num, "en": s("x2"), "jp": s("x3")}
            elif last and s("x1") and tgt != ctor and "Add" in "".join(k for k, v in meths.items() if v == tgt):
                out[s("x1")] = last
            for i in range(19): reg.pop(f"x{i}", None)
        elif a and re.match(r"[xw]\d+$", a[0]) and op not in ("str", "stp", "cmp", "cbz", "cbnz", "tbz", "tbnz", "strb", "strh"):
            reg[x(a[0])] = None
    out.setdefault("floor00", {"number": 0, "en": "Entering the Tower", "jp": "塔の前庭"})
    return out

FLOORNAMES = floor_names()
log("floor names", len(FLOORNAMES))

# ---------- object index ----------
byfile = collections.defaultdict(dict)
scenes = {}
for o in env.objects:
    byfile[o.assets_file.name.lower()][o.path_id] = o
    if o.type.name == "BuildSettings":
        scenes = {f"level{i}": s.split("/")[-1].replace(".unity", "") for i, s in enumerate(o.read().scenes)}

def resolve(af, ptr):
    fid, pid = ptr["fid"], ptr["pid"]
    if pid == 0: return None
    if fid == 0: return (af.name.lower(), pid)
    if fid - 1 >= len(af.externals): return None
    return (af.externals[fid - 1].path.split("/")[-1].lower(), pid)

def obj(key): return byfile.get(key[0], {}).get(key[1]) if key else None

# ---------- text assets ----------
defs = json.load(open(P("out/define.json")))
keys = [v for v in defs.values() if isinstance(v, str) and len(v.encode()) in (16, 24, 32)]
def decrypt(t):
    t = t.strip()
    for k in keys:
        try: return unpad(AES.new(k.encode(), AES.MODE_CBC, t[12:28].encode()).decrypt(base64.b64decode(t[40:])), 16).decode()
        except Exception: pass
    return None
texts = {}
for o in env.objects:
    if o.type.name != "TextAsset": continue
    ta = o.read()
    raw = ta.m_Script if isinstance(ta.m_Script, str) else bytes(ta.m_Script).decode("utf-8", "replace")
    texts[(o.assets_file.name.lower(), o.path_id)] = (ta.m_Name, raw)
itemlib = None
lists, list_key = {}, {}
shop_csv = None
for k, (name, raw) in sorted(texts.items(), key=lambda kv: kv[1][0]):
    if name.startswith("ItemLib"):
        itemlib = json.loads(decrypt(raw)); continue
    if name == "quack_items":
        shop_csv = decrypt(raw) or raw; continue
    if name == "BillingMode": continue
    plain = decrypt(raw)
    if plain is None or plain.lstrip().startswith(("{", "[")): continue
    ids = plain.split()
    if not ids or not all(re.match(r"^[\w\-,]+$", i) for i in ids): continue
    lname = name
    if name in lists and lists[name] != ids:
        lname = f"{name}~{k[1]}"
    lists[lname] = ids; list_key[k] = lname
log("lists", len(lists))

STAT_FIELDS = ["strength", "damageLow", "damageHigh", "defense", "defenseLow", "defenseHigh", "dexterity", "vitality",
               "range", "speed", "attackTime", "special", "specialDamageAmp", "reflect", "leech", "luck", "missile",
               "experience_incomeAmp", "duration", "sa_strength", "sa_dexterity", "sa_defense", "sa_vitality",
               "sa_vitality_charge", "sa_gold", "sa_experience", "isNonDeathPenalty", "isReturnToBase", "isConsumable"]
STAT_FIELDS += [f"{s}_{k}" for s in ("strength", "defense", "dexterity", "range", "speed", "vitality", "attackTime", "special",
                                     "specialDamageAmp", "missile") for k in ("killOn", "killOn_killMax", "expOn", "expOn_expMax")]
items = {}
for iid, v in itemlib.items():
    c = v.get("common") or next((v[x] for x in ("sword", "axe", "dagger") if v.get(x)), None) or {}
    items[iid] = {"n": c.get("dispName"), "jp": c.get("dispName_jp"), "t": c.get("itemType"), "k": c.get("name"),
                  "d": c.get("description_en"), "b": c.get("baseItemID"), "i": c.get("iconName")}
    per = {}
    for cl in ("common", "sword", "axe", "dagger"):
        s = v.get(cl)
        if not s: continue
        st = {f: s[f] for f in STAT_FIELDS if s.get(f) not in (None, 0, 0.0, False, "")}
        if s.get("addonName_equip"): st["addon"] = s["addonName_equip"]
        if s.get("addonName_active"): st["addonActive"] = s["addonName_active"]
        if s.get("nonParamText_en"): st["text"] = s["nonParamText_en"]
        if st: per[cl] = st
    if per: items[iid]["s"] = per

# ---------- item icons -> <OUT dir>/img/<iconName>.png ----------
icon_names = {it["i"] for it in items.values() if it.get("i")}
img_dir = os.path.join(os.path.dirname(os.path.abspath(OUT)), "img")
os.makedirs(img_dir, exist_ok=True)
saved = set()
for o in env.objects:
    if o.type.name != "Sprite": continue
    try: sp = o.read()
    except Exception: continue
    if sp.m_Name not in icon_names or sp.m_Name in saved: continue
    try: sp.image.save(os.path.join(img_dir, sp.m_Name + ".png")); saved.add(sp.m_Name)
    except Exception as e: log("icon failed", sp.m_Name, e)
for it in items.values():
    if it.get("i") not in saved: it.pop("i", None)
log("icons", len(saved), "of", len(icon_names))

# ---------- parse MonoBehaviours ----------
mono, go_comps, script_cls = {}, collections.defaultdict(list), {}
for o in env.objects:
    if o.type.name != "MonoBehaviour": continue
    try:
        mb = o.read(check_read=False); cls = mb.m_Script.read().m_ClassName
        d, full = read_mono(L, cls, o.get_raw_data())
    except Exception:
        continue
    key = (o.assets_file.name.lower(), o.path_id)
    gk = resolve(o.assets_file, {"fid": mb.m_GameObject.file_id, "pid": mb.m_GameObject.path_id})
    mono[key] = {"cls": cls, "go": gk, "d": d, "af": o.assets_file}
    go_comps[gk].append(key)
log("monobehaviours", len(mono))

# ---------- hierarchy ----------
tr_go, tr_parent, go_tr = {}, {}, {}
for o in env.objects:
    if o.type.name not in ("Transform", "RectTransform"): continue
    try: t = o.read()
    except Exception: continue
    k = (o.assets_file.name.lower(), o.path_id)
    tr_go[k] = (k[0], t.m_GameObject.path_id)
    go_tr[tr_go[k]] = k
    tr_parent[k] = (k[0], t.m_Father.path_id) if t.m_Father.path_id else None
go_name, go_active = {}, {}
for o in env.objects:
    if o.type.name != "GameObject": continue
    try: g = o.read()
    except Exception: continue
    k = (o.assets_file.name.lower(), o.path_id)
    go_name[k], go_active[k] = g.m_Name, bool(g.m_IsActive)

def parent(gk):
    t = go_tr.get(gk); p = tr_parent.get(t) if t else None
    return tr_go.get(p) if p else None

def ancestors(gk):
    out = []
    while gk and len(out) < 40:
        out.append(gk); gk = parent(gk)
    return out

def gpath(gk):
    names = [go_name.get(g, "?") + ("" if go_active.get(g, True) else "(off)") for g in reversed(ancestors(gk))]
    return re.sub(r"^Stage/StageCanvas/Floor/", "", "/".join(names))

child_index = collections.defaultdict(list)
for c, p in tr_parent.items():
    if p and c in tr_go and p in tr_go: child_index[tr_go[p]].append(tr_go[c])

def descendants(gk, limit=4000):
    out, stack = [], [gk]
    while stack and len(out) < limit:
        g = stack.pop(); out.append(g); stack.extend(child_index.get(g, []))
    return out

def comp_of(gk, cls):
    return next((m for m in go_comps.get(gk, []) if mono[m]["cls"] == cls), None)

# ---------- helpers for summaries ----------
def fmt_flags(lst, work=False):
    out = []
    for f in lst or []:
        bits = [f"b{b}={f[f'flag{b}']}" for b in range(15, -1, -1) if f.get(f"useBit{b}")]
        if bits: out.append(f"{'W' if work else ''}F{f['index']}[{','.join(bits)}]")
    return out

def flag_bits(lst):
    for f in lst or []:
        for b in range(16):
            if f.get(f"useBit{b}"): yield f"F{f['index']}.b{b}", f[f"flag{b}"]

ENUMS = {}
def enum_val(tname, v):
    if tname not in ENUMS:
        ENUMS[tname] = {}
        cur = None
        for line in open(P("out/dump/dump.cs"), encoding="utf-8"):
            if line.startswith("public enum "):
                cur = line.split()[2].split(".")[-1] == tname
            elif cur and (m := re.match(r"\tpublic const \S+ (\w+) = (-?\d+);", line)):
                ENUMS[tname][int(m.group(2))] = m.group(1)
            elif line.startswith("}"):
                cur = False
    return ENUMS[tname].get(v, v)

def summary(m):
    d, cls = m["d"], m["cls"]
    s = {}
    if "AND_FlagsPattern" in d:
        for k, lab in (("AND_FlagsPattern", "AND"), ("AND_WorkFlagsPattern", "ANDw"), ("OR_FlagsPattern", "OR"), ("OR_WorkFlagsPattern", "ORw")):
            if fmt_flags(d.get(k)): s[lab] = fmt_flags(d[k], "Work" in k)
    for k, lab in (("flagsPattern", "SET"), ("workFlagsPattern", "SETw")):
        if fmt_flags(d.get(k)): s[lab] = fmt_flags(d[k], "work" in k)
    if "itemNameAry" in d:
        s["items"] = [i["itemName"] for i in d["itemNameAry"]]
        s["consumes"] = not d.get("isNotRemove")
    if "itemIDAry" in d:
        s["itemIDs"] = [i.get("itemID") or i.get("itemName") for i in d["itemIDAry"]]
        s["consumes"] = not d.get("isNotRemove")
    if "andItemNameAry" in d:
        s["AND items"] = [("" if i.get("isPossession", 1) else "NOT ") + i["itemName"] for i in d["andItemNameAry"]]
        s["OR items"] = [("" if i.get("isPossession", 1) else "NOT ") + i["itemName"] for i in d["orItemNameAry"]]
        s = {k: v for k, v in s.items() if v}
    if cls == "CheckPlayerItemUsingToAction":
        s["item"] = d["itemName"]; s["equipped"] = bool(d["isEquip"])
    if cls == "FlagAction_EventCardCheckToAction": s["eventID"] = d["eventID"]
    if cls.startswith("FlagAction_MFL_"):
        s.update({k: v for k, v in d.items() if isinstance(v, (int, float)) and not k.startswith("is")})
    if cls == "FlagAction_MFL_PhaseRangeToAction":
        s["phases"] = [[r["phaseRange"]["min"], r["phaseRange"]["max"]] for r in d.get("phaseRanges", [])]
    if cls == "FlagAction_RecordCheckToAction":
        s["record"] = enum_val("RecordParamNames", d["paramName"]); s["count"] = d["count"]
        s["check"] = enum_val("EAB", d["checkPattern"])
    if cls == "FlagAction_SwitchActionByPlayerClass": s["data"] = {k: v for k, v in d.items() if not isinstance(v, (dict, list))}
    if cls == "FloorJump": s["to"] = f"{d['floorName']}#{d['entryIndex']}"
    if d.get("isForceSave"): s["forceSave"] = True
    return s

GATE_SKIP = {"Transform", "RectTransform"}
# incoming "activation-like" references: event calls and explicit target fields
refs_to = collections.defaultdict(list)
def walk(v, path, cb):
    if isinstance(v, dict):
        if "fid" in v and "pid" in v and len(v) == 2: cb(v, path); return
        if "m_Target" in v and "m_MethodName" in v:
            mode = v.get("m_Mode"); a = v.get("m_Arguments", {})
            arg = {2: "obj", 3: a.get("m_IntArgument"), 4: a.get("m_FloatArgument"), 5: repr(a.get("m_StringArgument")),
                   6: bool(a.get("m_BoolArgument"))}.get(mode, "")
            cb(v["m_Target"], f"{path}→{v['m_MethodName']}({'' if arg is None else arg})", call=True); return
        for k, x in v.items(): walk(x, f"{path}.{k}" if path else k, cb)
    elif isinstance(v, list):
        for i, x in enumerate(v): walk(x, f"{path}[{i}]", cb)

ACT_FIELDS = re.compile(r"(^|\.)(targets?|prefabs?|fixedPrefabs|closeView|openView|activeObjects?|deactiveObjects?)(\[|$|\.)")
for mk, m in mono.items():
    if not m["af"].name.startswith("level"): continue
    def cb(ptr, path, call=False, mk=mk, m=m):
        tk = resolve(m["af"], ptr)
        if not tk: return
        o = obj(tk)
        if o is None: return
        if o.type.name == "GameObject": gk = tk
        elif tk in mono: gk = mono[tk]["go"]
        elif o.type.name in ("Transform", "RectTransform"):
            if not call: return
            gk = tr_go.get(tk)
        else: return
        if not call and not ACT_FIELDS.search(path): return
        if gk and (gk != m["go"] or call and m["cls"] != "EnemyController"):
            refs_to[gk].append((mk, re.sub(r"\.m_PersistentCalls\.m_Calls\[\d+\]", "", path)))
    walk(m["d"], "", cb)

def gate_tree(gk, depth=0, seen=None, budget=None):
    seen = seen if seen is not None else set()
    budget = budget if budget is not None else [60]
    out = []
    for a in ancestors(gk):
        for src, via in refs_to.get(a, []):
            if src in seen or budget[0] <= 0: continue
            seen.add(src); budget[0] -= 1
            m = mono[src]
            node = {"cls": m["cls"], "path": gpath(m["go"]), "via": via, "on": gpath(a), "s": summary(m)}
            if depth < 3:
                kids = gate_tree(m["go"], depth + 1, seen, budget)
                if kids: node["by"] = kids
            out.append(node)
    return out

def own_gates(gk):
    """checker-type components on the object itself or its ancestors that have no incoming refs (e.g. trigger zones)."""
    out = []
    for a in ancestors(gk)[:6]:
        for mk in go_comps.get(a, []):
            m = mono[mk]
            if m["cls"] in ("TriggerToItemAndFlagAndAction", "FlagAction_ItemToAction", "CheckPlayerItemUsingToAction",
                            "FlagAction_EventCardCheckToAction", "TriggerToRemoveItemByItemIDAndFlagAndAction", "FlagAction_ItemAndFlagAndAction"):
                out.append({"cls": m["cls"], "path": gpath(m["go"]), "via": "(on ancestor)", "on": gpath(a), "s": summary(m)})
    return out

# ---------- enemies ----------
def drop_lists(af, dropper):
    out = []
    for l in dropper.get("lists", []):
        k = resolve(af, l["listText"])
        out.append([list_key.get(k, texts.get(k, ("?",))[0] if k else "?"), l["weight"], round(l["notEmptyWeight"], 4)])
    return out

ENEMY_KEYS = {}
mob_dir = os.path.join(os.path.dirname(os.path.abspath(OUT)), "img", "mob")
os.makedirs(mob_dir, exist_ok=True)
mob_saved = {}
def sprite_alpha(spr):
    a = spr.image.getchannel("A").histogram()
    return sum(i * n for i, n in enumerate(a)) / 255
def enemy_sprite(gk):
    """Most visible frame of the idle pose (CharacterAnimationController -> prefab -> SpriteAnimation.spriteList) -> img/mob/<sprite>.png.
    Ghost-like monsters are (nearly) invisible while idle, so fall back to move/attack poses when idle is < 50% as visible."""
    cac = comp_of(gk, "CharacterAnimationController")
    if cac is None: return None
    m = mono[cac]; best = []  # (score, sprite key, sprite) per animation, in preference order
    for key in ("idleDown", "UIIdleDown", "idleRight", "idleLeft", "moveDown", "moveRight", "moveLeft", "attackDown", "attackRight", "attackLeft"):
        pk = resolve(m["af"], m["d"].get(key) or {"fid": 0, "pid": 0})
        sa = comp_of(pk, "SpriteAnimation") if pk else None
        frames = mono[sa]["d"].get("spriteList") if sa else None
        top = None
        for f in frames or []:
            sk = resolve(mono[sa]["af"], f["sprite"]); so = obj(sk) if sk else None
            if so is None or so.type.name != "Sprite": continue
            try: spr = so.read(); sc = sprite_alpha(spr)
            except Exception: continue
            if top is None or sc > top[0]: top = (sc, sk, spr)
        if top: best.append(top)
    if not best: return None
    peak = max(b[0] for b in best)
    sc, sk, spr = next(b for b in best if b[0] >= peak * 0.5)
    return save_sprite(sk, spr, go_name.get(gk))
def save_sprite(sk, spr, who):
    if sk not in mob_saved:
        name = re.sub(r"[^\w.-]", "_", spr.m_Name)
        if name in mob_saved.values(): name = f"{name}_{sk[1]}"
        try: spr.image.save(os.path.join(mob_dir, name + ".png")); mob_saved[sk] = name
        except Exception as e: log("sprite failed", who, e); return None
    return mob_saved[sk]
enemies = {}
def enemy_of(gk):
    if gk in ENEMY_KEYS: return ENEMY_KEYS[gk]
    ec = comp_of(gk, "EnemyController")
    if ec is None: ENEMY_KEYS[gk] = None; return None
    m = mono[ec]; d = m["d"]; st = d.get("stats", {})
    dk = comp_of(gk, "CustomItemDropperForMob") or comp_of(gk, "CustomItemDropperForBoss")
    if dk:
        dd = mono[dk]["d"]
        drop = {"kind": "lists", "lists": drop_lists(mono[dk]["af"], dd["itemDropper"]), "cls": mono[dk]["cls"]}
        # doCustonDrop: own roll; if it gives nothing and isUseCommonDrop, roll StageRoot's table as well
        if dd.get("isUseCommonDrop"): drop["common"] = True
        # CustomItemDropperForBoss: fixedItemID instead of the lists when CheckFlags(...) == isLogicInvert
        cond = {k: v for k, v in summary(mono[dk]).items() if k in ("AND", "ANDw", "OR", "ORw")}
        if mono[dk]["cls"] == "CustomItemDropperForBoss" and (cond or dd.get("isLogicInvert")):
            drop["bossFixed"] = {"item": dd.get("fixedItemID") or "", "s": cond, "whenMatch": bool(dd.get("isLogicInvert"))}
    elif d.get("isFixedDrop"): drop = {"kind": "fixed", "item": d.get("fixedDropItemID")}
    else: drop = {"kind": "stage"}
    if d.get("isForceDisableDrop"): drop["disabled"] = True
    stats = {k.replace("_init", ""): st.get(k) for k in ("strength_init", "damage_low_init", "damage_high_init", "defense_init",
             "dexterity_init", "vitality_init", "speed_init", "experience_init", "gold_init", "kill_init", "luck_init")}
    info = {"go": go_name.get(gk), "n": st.get("dispName"), "jp": st.get("dispName_jp"), "boss": bool(d.get("isBoss")),
            "drop": drop, "stats": stats}
    sp = enemy_sprite(gk)
    if sp: info["img"] = sp
    sod = []
    for p in d.get("spawnOnDead", []):
        tk = resolve(m["af"], p)
        if tk: sod.append(tk)
    sig = json.dumps(info, sort_keys=True, ensure_ascii=False)
    name = info["go"] or "?"
    variants = [k for k in enemies if k == name or k.startswith(name + "~")]
    ek = next((k for k in variants if enemies[k]["_sig"] == sig), None)
    if ek is None:
        ek = name if not variants else f"{name}~{len(variants) + 1}"
        info["_sig"] = sig; info["sod"] = []
        enemies[ek] = info
    ENEMY_KEYS[gk] = ek
    for t in sod:
        e2 = enemy_of(t)
        if e2 and e2 not in enemies[ek]["sod"]: enemies[ek]["sod"].append(e2)
    return ek

def prefab_contents(gk, depth=0):
    """enemies inside a (non-enemy) prefab: placed ones and ones referenced by its spawners."""
    out = []
    for g in descendants(gk):
        e = enemy_of(g)
        if e: out.append((e, gpath(g), None)); continue
        if depth < 2:
            for mk in go_comps.get(g, []):
                m = mono[mk]
                if m["cls"] in ("Spawner", "PrefabRandomSetter", "PrefabSetter", "FlagAction_Instantiate", "FlagAction_InstantiateRandom"):
                    for e2, via, w in referenced_enemies(mk, depth + 1):
                        out.append((e2, f"{gpath(g)} [{m['cls']}] {via}", w))
    return out

def referenced_enemies(mk, depth=0):
    m = mono[mk]; out = []
    def visit(v, path, wctx):
        if isinstance(v, dict):
            if "fid" in v and "pid" in v and len(v) == 2:
                if re.search(r"(^|\.)(spawnPoints|positions|parent|spawnParent|spawnOwner|owner|m_Target|position)(\[|$)", path): return
                tk = resolve(m["af"], v); o = obj(tk) if tk else None
                if o is None or o.type.name != "GameObject": return
                e = enemy_of(tk)
                if e: out.append((e, path, wctx))
                elif depth < 2 and tk != m["go"]:
                    for e2, via, w in prefab_contents(tk, depth + 1):
                        out.append((e2, f"{path} → {go_name.get(tk)}/{via}", w or wctx))
                return
            for k, x in v.items(): visit(x, f"{path}.{k}" if path else k, wctx)
        elif isinstance(v, list):
            ws = [x.get("weight") for x in v if isinstance(x, dict) and isinstance(x.get("weight"), int)]
            tot = sum(ws) if len(ws) == len(v) and ws else None
            for i, x in enumerate(v):
                visit(x, f"{path}[{i}]", [x["weight"], tot] if tot else wctx)
    visit(m["d"], "", None)
    return out

# ---------- floor maps -> img/floor/<scene>.jpg (+ _t.jpg thumbnail) ----------
# The painted floor map is the largest scene sprite named "<3-digit code>_..." (e.g. 012_grooveyard_lunatic, 911_grassland);
# plain floorNN scenes without one (5/15/20/... rest floors) fall back to a sprite named "<NNN>_..." anywhere in the assets (e.g. 005_bg).
floor_dir = os.path.join(os.path.dirname(os.path.abspath(OUT)), "img", "floor")
os.makedirs(floor_dir, exist_ok=True)
CODE = re.compile(r"^\d{3}_")
scene_best, named = {}, {}
for o in env.objects:
    if o.type.name == "Sprite":
        try: sp = o.read()
        except Exception: continue
        if CODE.match(sp.m_Name):
            area = sp.m_Rect.width * sp.m_Rect.height
            if area > named.get(sp.m_Name[:3], (0,))[0]: named[sp.m_Name[:3]] = (area, o)
    elif o.type.name == "SpriteRenderer" and o.assets_file.name.startswith("level"):
        try:
            sr = o.read()
            if not sr.m_Sprite.path_id: continue
            sp = sr.m_Sprite.read()
        except Exception: continue
        if not CODE.match(sp.m_Name): continue
        sc = scenes.get(o.assets_file.name); area = sp.m_Rect.width * sp.m_Rect.height
        if sc and area > scene_best.get(sc, (0,))[0]: scene_best[sc] = (area, sp)
floor_img = {}
for lv, sc in scenes.items():
    sp = scene_best.get(sc, (0, None))[1]
    if sp is None:
        mnum = re.fullmatch(r"floor(\d+)", sc)
        if mnum and f"{int(mnum.group(1)):03d}" in named: sp = named[f"{int(mnum.group(1)):03d}"][1].read()
    if sp is None: continue
    try:
        im = sp.image.convert("RGB"); big = im.copy(); big.thumbnail((1024, 1024)); big.save(os.path.join(floor_dir, sc + ".jpg"), quality=82)
        im.thumbnail((192, 192)); im.save(os.path.join(floor_dir, sc + "_t.jpg"), quality=80)
        floor_img[sc] = sp.m_Name
    except Exception as e: log("floor map failed", sc, e)
log("floor maps", len(floor_img), "of", len(scenes))

# ---------- shop stock (ItemLiblary.csvToShopPriceDataSetList / getShopItems) ----------
# Tab-separated: ID, Marketing, Necessary, itemID, name, ItemType, sellPrice, priceMultiplier, rank[, salePriceMultiplier].
# Necessary rows are always sold; Marketing-only rows form the random pool. A shop takes rows with rankL <= rank <= rankH
# whose type is in its itemTypes; price = sellPrice × priceMultiplier (× salePriceMultiplier when isSalePrice).
enum_val("ItemType", 0)
ITEM_TYPE = {v.lower(): k for k, v in ENUMS["ItemType"].items()}
shop_items = []
if shop_csv:
    lines = iter(shop_csv.splitlines()[1:])
    for line in lines:
        cols = line.split("\t")
        while len(cols) < 9:
            nxt = next(lines, None)
            if nxt is None: break
            line += nxt; cols = line.split("\t")
        if len(cols) < 9: break
        mk_, nec = cols[1].strip() == "1", cols[2].strip() == "1"
        if not (mk_ or nec): continue
        t = ITEM_TYPE.get(cols[5].strip().lower())
        if t is None: log("WARN: shop row with unknown ItemType", cols[:6]); continue
        num = lambda s, f=int: f(s.strip()) if re.fullmatch(r"-?[\d.]+", s.strip()) else 0
        sale = num(cols[9], float) if len(cols) > 9 else 1.0
        shop_items.append([cols[3].strip(), num(cols[8]), t, num(cols[6]) * num(cols[7]), round(sale or 1.0, 4), 1 if nec else 0])
log("shop items", len(shop_items))

shops, shop_ix = [], {}
def shop_ref(mk):
    if mk not in shop_ix:
        m = mono[mk]; p = m["d"]["shopParams"]
        shop_ix[mk] = len(shops)
        shops.append({"scene": scenes.get(m["af"].name), "path": gpath(m["go"]), "name": p["shopName"], "rank": [p["rankL"], p["rankH"]],
                      "types": p["itemTypes"], "random": p["randomItemCount"], "sale": bool(p.get("isSalePrice"))})
    return shop_ix[mk]

# ---------- what an item trade gives (forward from its UnityEvents) ----------
def live_desc(gk):
    """gk and the descendants that are active once gk is (children switched off in the scene need their own trigger)."""
    out, stack = [], [gk]
    while stack:
        g = stack.pop(); out.append(g)
        stack.extend(c for c in child_index.get(g, []) if go_active.get(c, True))
    return out

def appears(gk):
    out = []
    for g in live_desc(gk):
        for mk in go_comps.get(g, []):
            m = mono[mk]; cls, d = m["cls"], m["d"]
            if cls == "TreasuryBoxController":
                dl = comp_of(g, "TreasuryBoxSelfDropper")
                if dl:
                    dd = mono[dl]["d"]; dl = dd.get("itemDropper") or next((v for v in dd.values() if isinstance(v, dict) and "lists" in v), None)
                if d.get("itemID"): out.append({"chest": d["itemID"]})
                elif dl: out.append({"lists": drop_lists(mono[mk]["af"], dl)})
            elif cls == "ShopperController": out.append({"shop": shop_ref(mk)})
            elif cls == "FloorJump": out.append({"jump": d["floorName"], "entry": d["entryIndex"]})
            elif cls == "EnemyController" and (e := enemy_of(g)): out.append({"enemy": e})
            elif cls in SPAWN_CLS - {"EnemyController"}:
                out += [{"enemy": e} for e, _, _ in referenced_enemies(mk)]
    return out

def effects(mk, depth=0, seen=None, popup=None):
    seen = seen if seen is not None else {mk}
    popup = popup if popup is not None else []
    m, out = mono[mk], []
    def cb(ptr, path, call=False):
        if not call: return
        mm = re.search(r"→(\w+)\((.*)\)$", path); tk = resolve(m["af"], ptr)
        if not mm or not tk: return
        meth, arg = mm.groups()
        o = obj(tk)
        if o is not None and o.type.name == "GameObject":
            if meth == "SetActive" and arg == "True":
                out.extend(appears(tk))
                if "shop" in go_name.get(tk, "").lower(): popup.append(tk)
        elif tk in mono and tk not in seen and meth != "flagUnmatching" and depth < 3:
            seen.add(tk); out.extend(effects(tk, depth + 1, seen, popup))
            if mono[tk]["cls"] == "FlagAction_FlagSet" and (s := summary(mono[tk]).get("SET")): out.append({"set": s})
    walk(m["d"], "", cb)
    # A "QUEST_Popup_shop" icon has no working target; the shop opens because PlayerController.npcProc calls
    # GetComponent<ShopperController>().doOpenShop() on the NPC the player touches, so take the live shop under this NPC.
    if popup and depth == 0:
        out += [{"shop": shop_ref(k)} for g in live_desc(m["go"]) for k in go_comps.get(g, []) if mono[k]["cls"] == "ShopperController"]
    return out

def npc_sprite(gk):
    """What the trade NPC looks like: the shallowest live SpriteAnimation (most opaque frame), else a SpriteRenderer,
    skipping effects, popups and helper objects ('_...', 'effect...', 'QUEST_...') -> img/mob/<sprite>.png."""
    skip = lambda g: g != gk and re.match(r"(_|effect|QUEST_)", go_name.get(g, ""), re.I)
    level, seen = [gk], set()
    while level:
        for g in level:
            for mk in go_comps.get(g, []):
                if mono[mk]["cls"] != "SpriteAnimation": continue
                top = None
                for f in mono[mk]["d"].get("spriteList") or []:
                    sk = resolve(mono[mk]["af"], f["sprite"]); so = obj(sk) if sk else None
                    if so is None or so.type.name != "Sprite": continue
                    try: spr = so.read(); sc = sprite_alpha(spr)
                    except Exception: continue
                    if top is None or sc > top[0]: top = (sc, sk, spr)
                if top: return save_sprite(top[1], top[2], go_name.get(gk))
        nxt = []
        for g in level:
            nxt += [c for c in child_index.get(g, []) if go_active.get(c, True) and not skip(c) and c not in seen]
        seen.update(nxt); level = nxt
    for g in live_desc(gk):
        if skip(g): continue
        for o in sr_by_go.get(g, []):
            try:
                sr = o.read(); sk = resolve(o.assets_file, {"fid": sr.m_Sprite.file_id, "pid": sr.m_Sprite.path_id})
                if sk: return save_sprite(sk, sr.m_Sprite.read(), go_name.get(gk))
            except Exception: continue
    return None
sr_by_go = collections.defaultdict(list)
for o in env.objects:
    if o.type.name == "SpriteRenderer" and o.assets_file.name.startswith("level"):
        try: sr_by_go[resolve(o.assets_file, {"fid": 0, "pid": o.read().m_GameObject.path_id})].append(o)
        except Exception: pass

TRADE_CLS = {"TriggerToItemAndFlagAndAction", "TriggerToRemoveItemByItemIDAndFlagAndAction", "FlagAction_ItemAndFlagAndAction",
             "FlagAction_ItemToAction", "CheckPlayerItemUsingToAction"}
def trade_info(mk):
    m = mono[mk]
    res = list({json.dumps(r, sort_keys=True): r for r in effects(mk)}.values())
    # only what makes this object appear: skip the NPC's own relays (flag checks, its own trade)
    own = {k for g in descendants(m["go"]) for k in go_comps.get(g, [])}
    gates = gate_tree(m["go"], seen=own)
    img = None
    for g in ancestors(m["go"])[:3]:
        if go_name.get(g) in ("Characters", "FloorParts") or (img := npc_sprite(g)): break
    return {**({"res": res} if res else {}), **({"gates": gates} if gates else {}), **({"img": img} if img else {})}

# ---------- scenes ----------
floors = {}
spawns = []
chests = []
jumps = []
item_uses = collections.defaultdict(list)
flags = collections.defaultdict(lambda: {"set": [], "check": []})
SPAWN_CLS = {"Spawner", "PrefabRandomSetter", "PrefabSetter", "FlagAction_Instantiate", "FlagAction_InstantiateRandom", "EnemyController"}

for lv, sc in scenes.items():
    fn = FLOORNAMES.get(sc, {})
    floors[sc] = {"level": lv, "n": fn.get("en"), "jp": fn.get("jp"), "num": fn.get("number"), "common": []}
    if sc in floor_img: floors[sc]["map"] = floor_img[sc]
for mk, m in mono.items():
    lv = m["af"].name
    if not lv.startswith("level"): continue
    sc = scenes.get(lv)
    if not sc: continue
    cls, d = m["cls"], m["d"]
    here = {"scene": sc, "path": gpath(m["go"]), "cls": cls}
    if cls == "StageRoot":
        if floors[sc]["common"]: log("WARN: second StageRoot in", sc, gpath(m["go"]))
        floors[sc]["common"] = drop_lists(m["af"], d["itemDropper"])
        # MultiFloorLoopController.setupItemDropList replaces these lists at runtime when set
        if d["itemDropper"].get("isUseExternalItemDropList"): floors[sc]["external"] = True
    if cls == "EnemyController":
        e = enemy_of(m["go"])
        if e:
            g = m["go"]
            spawns.append({"scene": sc, "e": e, "how": "placed", "path": gpath(g), "via": "",
                           "gates": gate_tree(g) + own_gates(g)})
    if cls in SPAWN_CLS - {"EnemyController"}:
        for e, via, w in referenced_enemies(mk):
            s = {"scene": sc, "e": e, "how": cls, "path": gpath(m["go"]), "via": via, "gates": gate_tree(m["go"]) + own_gates(m["go"])}
            if w: s["w"] = w
            if cls == "PrefabRandomSetter": s["count"] = [d["instantiateCount"]["min"], d["instantiateCount"]["max"]]
            if cls == "Spawner" and d.get("isForceDisableDrop"): s["nodrop"] = True
            spawns.append(s)
    if cls == "TreasuryBoxSelfDropper":
        dl = d.get("itemDropper") or next((v for v in d.values() if isinstance(v, dict) and "lists" in v), None)
        if dl: chests.append({"scene": sc, "path": gpath(m["go"]), "lists": drop_lists(m["af"], dl), "gates": gate_tree(m["go"]) + own_gates(m["go"])})
    if cls == "FloorJump":
        jumps.append({"scene": sc, "path": gpath(m["go"]), "to": d["floorName"], "entry": d["entryIndex"],
                      "gates": gate_tree(m["go"]) + own_gates(m["go"])})
    s = summary(m)
    if cls == "ShopperController": shop_ref(mk)
    names = s.get("items", []) + s.get("AND items", []) + s.get("OR items", []) + ([s["item"]] if "item" in s else [])
    use = {**here, "s": s, **(trade_info(mk) if cls in TRADE_CLS and (names or s.get("itemIDs")) else {})}
    for nm in dict.fromkeys(n.replace("NOT ", "") for n in names):
        item_uses[nm].append(use)
    for iid in dict.fromkeys(s.get("itemIDs", [])):
        item_uses["id:" + iid].append(use)
    for k in ("AND_FlagsPattern", "OR_FlagsPattern"):
        for fb, v in flag_bits(d.get(k)): flags[fb]["check"].append({**here, "v": v, "k": k[:-13] or k})
    for k in ("AND_WorkFlagsPattern", "OR_WorkFlagsPattern"):
        for fb, v in flag_bits(d.get(k)): flags["W" + fb]["check"].append({**here, "v": v})
    for fb, v in flag_bits(d.get("flagsPattern")): flags[fb]["set"].append({**here, "v": v})
    for fb, v in flag_bits(d.get("workFlagsPattern")): flags["W" + fb]["set"].append({**here, "v": v})
    if cls == "Spawner":
        for ph in d.get("phases", []):
            for fb, v in flag_bits(ph.get("clearFlagsPattern")): flags[fb]["set"].append({**here, "v": v, "note": "spawner clear"})
            for fb, v in flag_bits(ph.get("clearWorkFlagsPattern")): flags["W" + fb]["set"].append({**here, "v": v, "note": "spawner clear"})
log("mob sprites", len(mob_saved), "for", sum(1 for e in enemies.values() if e.get("img")), "of", len(enemies), "enemies")
log("spawns", len(spawns), "enemies", len(enemies), "chests", len(chests), "jumps", len(jumps), "shops", len(shops),
    "trades with results", len({(u["scene"], u["path"]) for us in item_uses.values() for u in us if u.get("res")}))

for e in enemies.values(): e.pop("_sig", None)

# ---------- item addons (equip/active effects) ----------
addon_names = {st[k] for it in items.values() for st in it.get("s", {}).values() for k in ("addon", "addonActive") if k in st}
def addon_obj(mk, depth=0):
    m = mono[mk]; out = {"cls": m["cls"]}
    for k, v in m["d"].items():
        if k.startswith("nonParamText") and k != "nonParamText_en": continue
        if isinstance(v, dict) and set(v) == {"fid", "pid"}:
            tk = resolve(m["af"], v)
            if not tk: continue
            if tk in mono and "ItemAddon" in mono[tk]["cls"] and depth < 5: out[k] = addon_obj(tk, depth + 1)
            elif obj(tk) is not None and obj(tk).type.name == "GameObject": out[k] = go_name.get(tk, "?")
            continue
        if isinstance(v, (dict, list)) or v in ("", None): continue
        out[k] = round(v, 4) if isinstance(v, float) else v
    return out
addons = {}
for gk, n in go_name.items():
    if n not in addon_names or n in addons: continue
    top = [mk for mk in go_comps.get(gk, []) if mono[mk]["cls"].startswith(("ItemAddonEquip", "ItemAddonActive"))]
    if top: addons[n] = addon_obj(top[0])
log("addons", len(addons), "of", len(addon_names))
for k, v in list(lists.items()):
    lists[k] = dict(collections.Counter(v))
# ItemDropController.dropRoll: when the main roll gives nothing, roll UIEventCardController.seasonalItemDrops of the current event
seasonal = {}
for m in mono.values():
    if m["cls"] != "UIEventCardController" or seasonal: continue
    for l in m["d"].get("seasonalItemDrops", []):
        seasonal.setdefault(l.get("eventID", ""), {"lists": []})["lists"] += drop_lists(m["af"], {"lists": [l]})
    for s in m["d"].get("seasonals", []):
        if s.get("eventID") in seasonal: seasonal[s["eventID"]]["dates"] = [s["startMonth"], s["startDay"], s["endMonth"], s["endDay"]]
    # getCurrentEventData: seasonal event by date, else eventsCalender[day of month]
    for ev in seasonal: seasonal[ev]["days"] = [i for i, x in enumerate(m["d"].get("eventsCalender", [])) if x == ev]
log("seasonal drop events", {k: len(v["lists"]) for k, v in seasonal.items()})
data = {"meta": META, "floors": floors, "spawns": spawns, "enemies": enemies, "chests": chests, "jumps": jumps, "lists": lists,
        "items": items, "addons": addons, "itemUses": item_uses, "shops": shops, "shopItems": shop_items,
        "flags": flags, "flagLabels": FLAG_LABELS, "seasonal": seasonal}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
log("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
