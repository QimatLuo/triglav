# Ghidra 反編譯流程（Q&A 查證用）

在逆向工作目錄 `<RE>` 建 `gh/`，把本資料夾的檔案放進去，之後都在 `<RE>` 執行。

1. `podman build -t triglav-ghidra guide/ghidra`（需先下載 `j.tgz`，見 Containerfile）
2. `python3 gh/gen_header.py`：從 `out/dump/il2cpp.h`、`script.json` 產生 `gh/mini.h`（只留 `SmokymonkeyS_Triglav_*` 型別、攤平繼承）和 `gh/sigs.tsv`，並把方法名、metadata、字串寫成 `gh/labels.tsv`
3. 匯入並套用名稱、型別：
   ```sh
   podman run --rm -e MAXMEM=16G -v $PWD/gh:/gh -v $PWD/out/lib:/lib2:ro triglav-ghidra \
     /opt/ghidra/support/analyzeHeadless /gh/proj tg -import /lib2/libil2cpp.so -noanalysis \
     -loader ElfLoader -loader-imagebase 0 -scriptPath /gh -postScript Labels.java
   podman run --rm -e MAXMEM=16G -v $PWD/gh:/gh triglav-ghidra /opt/ghidra/support/analyzeHeadless \
     /gh/proj tg -process libil2cpp.so -noanalysis -scriptPath /gh -postScript Types.java
   podman run --rm -v $PWD/gh:/gh triglav-ghidra /opt/ghidra/support/analyzeHeadless \
     /gh/proj tg -process libil2cpp.so -noanalysis -scriptPath /gh -postScript NoRet.java 233ace8 233a970 233a968
   ```
4. 反編譯：`gh/dec.sh out.c 'SmokymonkeyS.Triglav.Judgement*'`（整個 namespace 約 80 秒）
5. 閱讀：`python3 gh/show.py gh/out.c 'Judgement$$mathDamage'`

`Types.java` 在每個方法位址只建 4 bytes 的 stub function，所以反編譯器自己追流程；呼叫名稱正確，但不能在 Ghidra 內做全函式掃描。
