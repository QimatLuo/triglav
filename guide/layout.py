"""Read MonoBehaviour raw data using field layouts parsed from Il2CppDumper's dump.cs.

Metadata v39 is not supported by UnityPy's TypeTreeGenerator, so the Unity
serialization rules are reimplemented here from the dumped class declarations.
"""
import re
import struct

PRIM = {"bool": ("<B", 1), "byte": ("<B", 1), "sbyte": ("<b", 1), "char": ("<H", 2),
        "short": ("<h", 2), "ushort": ("<H", 2), "int": ("<i", 4), "uint": ("<I", 4),
        "float": ("<f", 4), "long": ("<q", 8), "ulong": ("<Q", 8), "double": ("<d", 8)}
BUILTIN = {"Vector2": "2f", "Vector3": "3f", "Vector4": "4f", "Quaternion": "4f", "Color": "4f",
           "Rect": "4f", "Vector2Int": "2i", "Vector3Int": "3i", "Color32": "4B", "LayerMask": "I",
           "Bounds": "6f", "Matrix4x4": "16f"}
UNSUPPORTED = {"AnimationCurve", "Gradient", "RectOffset", "GUIStyle"}
DECL = re.compile(r"^((?:public|internal|private|protected|sealed|abstract|static|\s)*)"
                  r"(class|struct|enum|interface) (\S+?)(?: : (.+?))? // TypeDefIndex")
FIELD = re.compile(r"^\t((?:(?:public|private|protected|internal|static|readonly|const|new|volatile) )+)"
                   r"(.+?) (\S+);(?: // 0x[0-9A-F]+)?$")


class Unsupported(Exception):
    pass


class Layouts:
    def __init__(self, dump_path):
        self.types = {}
        ns, attrs, cur = "", [], None
        for line in open(dump_path, encoding="utf-8"):
            line = line.rstrip("\n")
            if line.startswith("// Namespace: "):
                ns, attrs = line[14:], []
            elif line.startswith("["):
                attrs.append(line)
            elif m := DECL.match(line):
                name = m.group(3)
                cur = {"ns": ns, "name": name, "kind": m.group(2), "mods": m.group(1),
                       "attrs": attrs, "bases": [b.strip() for b in (m.group(4) or "").split(",") if b.strip()],
                       "fields": [], "fattrs": []}
                self.types.setdefault(re.sub(r"<.*", "", name), []).append(cur)
                attrs = []
            elif cur is not None and line.startswith("\t["):
                cur["fattrs"].append(line.strip())
            elif cur is not None and (m := FIELD.match(line)):
                cur["fields"].append((m.group(1).split(), m.group(2), m.group(3), cur["fattrs"]))
                cur["fattrs"] = []
            elif cur is not None and line.startswith("\t//"):
                cur["fattrs"] = []
            elif line == "}":
                cur = None
        self.cache = {}

    def find(self, name, ctx=None):
        name = re.sub(r"<.*", "", name).replace("global::", "")
        cands = []
        if ctx:
            cands += self.types.get(f"{re.sub(r'<.*', '', ctx['name'])}.{name}", [])
        if not cands:
            cands = self.types.get(name, [])
        if not cands and "." in name:
            cands = self.types.get(name.split(".")[-1], [])
        if not cands:
            return None
        cns = ctx["ns"] if ctx else "SmokymonkeyS.Triglav"
        # Same short name in several namespaces (UnityEngine.UI.Image vs UIElements.Image): only a serializable one can be a field
        ser = lambda t: t["kind"] == "enum" or any("Serializable" in a for a in t["attrs"]) or self.is_unity_object(t)
        def score(t):
            common = 0
            for a, b in zip(t["ns"].split("."), cns.split(".")):
                if a != b: break
                common += 1
            return (len(cands) > 1 and ser(t), common, t["ns"] == "SmokymonkeyS.Triglav", t["ns"].startswith("UnityEngine"))
        return max(cands, key=score)

    def chain(self, t):
        out = []
        while t is not None and len(out) < 30:
            out.append(t)
            nxt = None
            for b in t["bases"]:
                bt = self.find(b, t)
                if bt and bt["kind"] == "class":
                    nxt = bt; break
            t = nxt
        return out

    def is_unity_object(self, t):
        return any(c["name"] == "Object" and c["ns"] == "UnityEngine" for c in self.chain(t))

    def serialized_fields(self, t):
        out = []
        for c in reversed(self.chain(t)):
            if c["ns"] == "UnityEngine" and c["name"] in ("MonoBehaviour", "Behaviour", "Component", "Object", "ScriptableObject"):
                continue
            for mods, ftype, fname, fattrs in c["fields"]:
                if {"static", "const", "readonly"} & set(mods): continue
                attr = " ".join(fattrs)
                if "NonSerialized" in attr: continue
                if "public" not in mods and "SerializeField" not in attr: continue
                if "SerializeReference" in attr: raise Unsupported(f"SerializeReference {c['name']}.{fname}")
                out.append((ftype, fname, c))
        return out

    def reader(self, ftype, ctx, depth=0):
        if depth > 10:
            return None
        ftype = ftype.strip()
        if ftype.endswith("[]") or ftype.startswith("List<"):
            inner = ftype[:-2] if ftype.endswith("[]") else ftype[5:-1]
            r = self.reader(inner, ctx, depth + 1)
            return None if r is None else ("array", r)
        if ftype in PRIM: return ("prim", ftype)
        if ftype == "string": return ("string",)
        base = ftype.split(".")[-1]
        if base in BUILTIN: return ("builtin", BUILTIN[base])
        if base in UNSUPPORTED: return ("unsupported", base)
        t = self.find(ftype, ctx)
        if t is None or t["kind"] == "interface": return None
        if t["kind"] == "enum":
            vt = next((f[1] for f in t["fields"] if f[2] == "value__"), "int")
            return ("prim", vt)
        if self.is_unity_object(t): return ("pptr",)
        if not any("Serializable" in a for a in t["attrs"]):
            return None
        key = (t["ns"], t["name"])
        if key not in self.cache:
            self.cache[key] = ("struct", [])
            fs = []
            for ft, fn, c in self.serialized_fields(t):
                r = self.reader(ft, c, depth + 1)
                if r is not None: fs.append((fn, r))
            self.cache[key] = ("struct", fs)
        return self.cache[key]

    def script_fields(self, class_name):
        t = self.find(class_name)
        if t is None: raise Unsupported(f"unknown class {class_name}")
        fs = []
        for ft, fn, c in self.serialized_fields(t):
            r = self.reader(ft, c)
            if r is not None: fs.append((fn, r))
        return fs


def align(o): return (o + 3) & ~3


def read_value(raw, o, r):
    k = r[0]
    if k == "prim":
        fmt, size = PRIM[r[1]]
        v = struct.unpack_from(fmt, raw, o)[0]; o += size
        return v, (align(o) if size < 4 else o)
    if k == "string":
        n = struct.unpack_from("<i", raw, o)[0]
        if n < 0 or o + 4 + n > len(raw): raise ValueError("bad string")
        return raw[o + 4:o + 4 + n].decode("utf-8", "replace"), align(o + 4 + n)
    if k == "pptr":
        fid, pid = struct.unpack_from("<iq", raw, o)
        return {"fid": fid, "pid": pid}, o + 12
    if k == "builtin":
        fmt = "<" + r[1]
        return list(struct.unpack_from(fmt, raw, o)), o + struct.calcsize(fmt)
    if k == "array":
        n = struct.unpack_from("<i", raw, o)[0]; o += 4
        if n < 0 or n > 100000: raise ValueError("bad array")
        el = r[1]
        if el[0] == "prim" and PRIM[el[1]][1] < 4:
            fmt, size = PRIM[el[1]]
            vals = list(struct.unpack_from(f"<{n}{fmt[1]}", raw, o))
            return vals, align(o + n * size)
        out = []
        for _ in range(n):
            v, o = read_value(raw, o, el); out.append(v)
        return out, o
    if k == "struct":
        d = {}
        for fn, fr in r[1]:
            d[fn], o = read_value(raw, o, fr)
        return d, o
    raise Unsupported(r[1] if len(r) > 1 else k)


def read_mono(layouts, class_name, raw):
    """Returns (fields, fully_consumed). Header: m_GameObject, m_Enabled, m_Script, m_Name."""
    o = align(12 + 1) + 12
    nl = struct.unpack_from("<i", raw, o)[0]; o = align(o + 4 + nl)
    d = {}
    for fn, fr in layouts.script_fields(class_name):
        try: d[fn], o = read_value(raw, o, fr)
        except Unsupported:
            # Fields before an unsupported type (e.g. AnimationCurve) are still valid; keep them
            if not d: raise
            return d, False
    return d, o == len(raw)
