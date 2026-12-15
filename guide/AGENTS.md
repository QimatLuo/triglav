# guide：攻略查詢網站

從 APK 擷取資料，做成本機瀏覽的靜態網站：樓層 → 怪物（出現條件）→ 掉落清單 → 物品，另有旗標索引與搜尋。
介面為英文，顯示的都是程式碼關鍵字（`standard012`、`QUEST_disc seller`、`F50.b0`…），方便回頭查程式碼。

## 檔案

| 檔案 | 用途 |
|---|---|
| `extract.py` | 產生 `data.json`（在 podman 容器內跑） |
| `layout.py` | 依 Il2CppDumper 的 `dump.cs` 還原 Unity 序列化格式，解析 MonoBehaviour |
| `index.html`、`app.js`、`style.css` | 前端，hash 路由，無建置步驟 |
| `qa.js` | Q&A（遊戲機制）內容：手寫，依反編譯結果，每題附 `refs`（方法名） |
| `publish.sh` | 發佈到 GitHub Pages（`gh-pages` 分支） |
| `data.json` | 產物（約 8 MB），含解密的遊戲資料，**不進 git** |
| `img/` | 產物：物品圖示（`iconName`，32×32 Sprite，約 670 個）與 `img/mob/` 怪物圖（`CharacterAnimationController` 的 idle 動畫中最不透明的一格；idle 不到最清楚姿勢的 50% 時（幽靈類）改用 move/attack 動畫，約 190 個），以及 `img/floor/` 樓層地圖（場景中名稱為 `三位數字_` 的最大 Sprite，例如 `012_grooveyard_lunatic`；一般 `floorNN` 沒有時找同編號的圖，例如 `005_bg`；存成 1024px JPEG 與 192px 縮圖 `_t.jpg`，約 17 MB），`extract.py` 寫在 `data.json` 旁邊，**不進 git** |

## 產生資料

需要一個逆向工作目錄 `<RE>`（APK 解包與 Il2CppDumper 的產物），內含：

- `out/base/`：解開的 APK（`assets/bin/Data/data.unity3d`、`Managed/Metadata/global-metadata.dat`）
- `out/lib/libil2cpp.so`
- `out/dump/`：`dump.cs`、`script.json`（Il2CppDumper，metadata v39 要用 `igromanru/Il2CppDumper_v39`）
- `out/define.json`：`GatekeeperDefineDataSet` 解出來的金鑰（不要放進 repo）
- `apk/base.apk`：用來讀版本（`versionName`/`versionCode`）與 sha256，寫進 `data.json` 的 `meta`，網站每頁頁首、頁尾都會顯示

```sh
podman run --rm -v <RE>:/re -v "$PWD/guide":/g -w /re triglav-re python3 /g/extract.py /re /g/data.json
```

`triglav-re` 映像：python3.12 + UnityPy 1.25.4 + pycryptodome + binutils（樓層名稱要用 `objdump`/`readelf`）。

## 瀏覽

```sh
python3 -m http.server -d guide 8765   # 開 http://127.0.0.1:8765/
```

## 發佈到 GitHub Pages

網址：<https://qimatluo.github.io/triglav/>（公開）。重新產生 `data.json` 或改了前端之後執行：

```sh
guide/publish.sh
```

它把 `index.html`、`app.js`、`qa.js`、`style.css`、`data.json`、`img/` 強制推到孤立的 `gh-pages` 分支，main 不會有 `data.json`。推完約一分鐘後生效。

## 擷取規則（改程式前先看）

- **解析**：UnityPy 的 TypeTreeGenerator 不支援 metadata v39，所以 `layout.py` 自己依 `dump.cs` 的欄位、`[Serializable]`、`[SerializeField]`、繼承鏈解析。bool/byte 之後對齊 4 bytes。所有相關類別（`EnemyController`、`Spawner`、`FlagCheckToAction`…）都驗證過會剛好讀完整個物件
  - 同名型別（`UnityEngine.UI.Image` vs `UIElements.Image`）優先選可序列化的那個；遇到不支援的型別（`AnimationCurve`）保留之前讀到的欄位（`UIEventCardController` 靠這個）
- **怪物**：有 `EnemyController` 的 GameObject。同名但數值/掉落不同的變體以 `name~2` 區分
- **掉落**（已對照 `EnemyController.doDrop`、`CustomItemDropperFor*.doCustonDrop`、`ItemDropController.dropRoll`）：有 `CustomItemDropperFor*` 就擲它的清單；否則 `isFixedDrop` 用固定物品；否則擲該樓層 `StageRoot` 的共用清單
  - 每擲一次 P(物品) = Σ 清單權重/總權重 × min(notEmpty,100)/100 × 該物品在清單中的數量/清單長度
  - dropper 有 `isUseCommonDrop`（`drop.common`）時，自己那次沒掉東西就再擲樓層共用清單：P = P_自己 + P(自己沒掉) × P_共用。約 320 隻怪有這個旗標，多數自己的清單 notEmpty 很低，所以實際上大部分擊殺是擲樓層共用清單；前端一律用 `enemyProbs`/`commonShare` 計算
  - `CustomItemDropperForBoss`：`CheckFlags(...) == isLogicInvert` 時給 `fixedItemID`（`drop.bossFixed`，例如第一次擊殺給鑰匙）
  - 季節加碼（`data.seasonal`）：任何一次擲出空的，若當前事件是季節事件，再擲 `UIEventCardController.seasonalItemDrops` 中同 eventID 的清單。季節事件只看日期，不在每日日曆裡。前端的機率不含這一段
  - 43c 迴圈樓層（`floors[s].external`）：`MultiFloorLoopController.setupItemDropList` 執行時會換掉共用清單，網站只有場景預設值
- **出現位置**：場景中直接擺放的怪物，加上 `Spawner`、`PrefabRandomSetter`、`PrefabSetter`、`FlagAction_Instantiate*` 引用的怪物（含 prefab 裡的怪物）。權重來自 `PrefabWithWeight`
- **條件（gate chain）**：找出所有「啟用」該出現點或其祖先物件的元件：UnityEvent 呼叫，或 `targets`/`prefabs` 之類欄位。再往上追誰觸發這些元件，最多 3 層、60 個節點
  - 前端徽章取每條分支最近的條件元件。`SetActive(False)`、`flagUnmatching`、`m_ElseActions` 會翻轉成 NOT
  - 同一出現點的多條分支可能是「任一觸發即可」，精確邏輯要展開 gate chain 看
  - 樓層頁依徽章組合把出現點分組（無條件 → 有條件 → `_Debug/` 或「`(off)` 且找不到觸發者」），每組列出怪物與該條件下可掉的物品。被其他怪物身上的元件觸發的出現點（`EnemyVitalityDecreaseToAction` 受傷時召喚、`EnemyController` 等，觸發者路徑 = 某個直接擺放的怪物路徑）歸到觸發者那一組，並標示 summoned by。floor common drop 整層只有一張，顯示一次（在分組上方，附 rolled by）；各組的物品表已把它算進去。`(off)` = 場景中預設不啟用；找不到觸發者的可能是程式碼啟用（例如 maze 圖樣），不一定打不到
  - 徽章裡的旗標若在 `FLAG_LABELS` 有意義會附註（`=0` 時加 `not`）
- **物品名稱**：`itemNameAry`/`itemName` 這類檢查比對的是 ItemLib 的 `name`（內部名稱），不是 ID。同名物品都會被接受，例如 Fatman Soap 和 Disk #7 都叫 `Disk7`
- **旗標**：`F12.b14` 是存檔旗標，`WF12.b14` 是 work 旗標（離開樓層就重置）。已驗證的意義寫在 `extract.py` 的 `FLAG_LABELS`
- 只看得到場景與 prefab 裡的靜態設定；純程式碼產生的東西（事件、交換）不在怪物/樓層頁
- **交換/NPC 結果**（`itemUses[].res`、`gates`）：從收物品的元件（`TriggerToItemAndFlagAndAction` 等）往後追 UnityEvent（最多 3 層）：`SetActive(True)` 的物件底下「跟著啟用」的子物件（scene 中 `(off)` 的子物件要另外觸發，不算）裡的 `TreasuryBoxController`（`itemID` 固定物品，否則 `TreasuryBoxSelfDropper` 清單）、`ShopperController`、怪物、`FloorJump`；`FlagAction_FlagSet` 記成 set
  - 商店：交換後打開名稱含 `shop` 的 popup（`QUEST_Popup_shop`）時，結果是該 NPC 底下的 `ShopperController`。popup 上的 `setOpen` 呼叫 target 是空的，實際上是 `PlayerController.npcProc` 對玩家碰到的 NPC `GetComponent<ShopperController>().doOpenShop()`
  - `img`：NPC 的樣子（存在 `img/mob/`）：交換物件底下最淺的 live `SpriteAnimation` 最不透明的一格，沒有就用 `SpriteRenderer`；略過 `_`、`effect`、`QUEST_` 開頭的子物件（特效、popup）。交換元件本身沒有圖時往上找父物件（最多 2 層，到 `Characters`/`FloorParts` 為止）
  - `gates` 是讓該 NPC 出現的條件（略過 NPC 自己身上的元件）。結界地的 `vendor_random` 由 `FlagAction_MFL_PhaseRangeToAction` 在 loop phase 0–3 關掉（`min <= MultiFloorLoopController.phase <= max`，含兩端），`ShufflePosition` 只打亂位置；場景裡 `(off)` 又找不到觸發者的 NPC 看起來不會出現（前端標 inactive，程式碼仍可能啟用）
- **商店**（`shops`、`shopItems`）：`ShopperController.shopParams` + TextAsset `quack_items`（`ItemLiblary.csvToShopPriceDataSetList`，tab 分隔：ID、Marketing、Necessary、itemID、名稱、ItemType、sellPrice、priceMultiplier、rank、salePriceMultiplier）
  - `getShopItems`：rank 在 `rankL..rankH` 且 `ItemType & itemTypes` 的 Necessary 列一定賣；Marketing（非 Necessary）列是隨機池，最多抽 `randomItemCount` 個（抽到型別不符會浪費一次，可能少於 N）。兩個都不是的列不賣
  - 價格 = sellPrice × priceMultiplier，`isSalePrice` 的商店再 × salePriceMultiplier（`UIShopPanelController.setItemValue`）
- **物品數值與效果**：`items[id].s` 依職業（common/sword/axe/dagger）存非零數值與 `addonName_equip`；`addons` 是 addon prefab 上 `ItemAddon*` 元件的參數（含巢狀 `subProc`）。前端 `explainAddon` 把參數翻成文字，規則對應 `qa.js` 的說明

## Q&A 的來源與查證方式

`qa.js` 的每個答案都來自反編譯，不是猜的。目前查證的版本記在 `QA_VERSION`（1.8.926）；換 APK 後要重查答案再改這個值，否則 Q&A 頁會顯示版本不符的警告。改內容前先重查：

- 用 Ghidra headless 反編譯 `libil2cpp.so`（映像 `triglav-ghidra`：Ghidra 12.2 + JDK 25，decompiler 從原始碼編成 arm64）。步驟與腳本在 [ghidra/](ghidra/README.md)
  - 匯入時用 `-noanalysis`，再套 Il2CppDumper 的方法名、`il2cpp.h` 縮減後的 struct 型別與函式簽章，輸出才看得懂
  - Ghidra 顯示的 `field_0x..` 是相對 `fields` 的位移，實際位移要再加 0x10
- 重要結論都對過組語（`objdump`），例如：
  - Vitality 上限下限 0.1：`CommonStats.init`，`0x24aed18`
  - Luck 減值條件誤用 `reflect`：`ItemController.doEquip`，offset 0x134 vs 0x178
  - Double attack 擊殺不給 EXP：`ItemAddonSubProc_MoreAttack.doSubProc` 只呼叫 `Judgement.Judge`
- 常數：Special 秒數 = 值 × 0.0416（`0xdd5200`）；死亡懲罰 10%（`0xdd5288`）；fixed timestep 1/60 s → `dTriglavSpeed` = 30

## 遊戲更新時

1. 在裝置上用 Aurora Store 更新（`am start -n com.aurora.store/.DeepLinkConfirmActivity -a android.intent.action.VIEW -d market://details?id=com.SmokymonkeyS.Triglav`），更新前先停掉正在跑的刷法
2. 從裝置拉 APK：`pm path com.SmokymonkeyS.Triglav` 列出的 `base.apk`、`split_config.arm64_v8a.apk`（ssh 下載正常），比對裝置上的檔案大小
3. 建新的工作目錄：解 `base.apk` 的 `assets/`，從 split 取出 `lib/arm64-v8a/libil2cpp.so`
4. 比對 `libil2cpp.so` 與 `global-metadata.dat`：
   - 都沒變：程式碼沒改，直接沿用舊的 `out/dump/` 與 `out/define.json`，Q&A 公式也仍成立（只需檢查 Q&A 引用的物品與效果數值），改 `QA_VERSION`
   - 有變：重跑 Il2CppDumper 與金鑰解密，Q&A 要重新查證
5. 跑 `extract.py` 輸出到新檔，和舊的 `data.json` 比對（物品、addon、掉落清單、怪物、出現點、寶箱），再覆蓋 `guide/data.json` 並 `publish.sh`
