#!/bin/sh
# usage: gh/dec.sh out.c Class$$method [more...]   (names matched exactly against script.json)
out=$1; shift
python3 - "$@" > gh/addrs.txt <<'P'
import json, sys
sj = json.load(open("out/dump/script.json"))
want = sys.argv[1:]
for m in sj["ScriptMethod"]:
    n = m["Name"]
    if any(n == w or n.startswith(w + "$$") or (w.endswith("*") and n.startswith(w[:-1])) for w in want): print(f"{m['Address']:x}")
P
sort -u gh/addrs.txt -o gh/addrs.txt
timeout 3000 podman run --rm -v $PWD/gh:/gh triglav-ghidra /opt/ghidra/support/analyzeHeadless /gh/proj tg -process libil2cpp.so -noanalysis -readOnly -scriptPath /gh -postScript Decomp.java /gh/addrs.txt /gh/$out 2>&1 | grep -E "ERROR|Exception" | head -5
echo "$(grep -c '^// =====' gh/$out) functions -> gh/$out"
