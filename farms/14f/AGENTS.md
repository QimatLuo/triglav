# 14f（共用登入 + 錄製路徑，14F 兩個寶箱只找 UHA 戒指零件與 Darkthorn）

程式：[\_\_main\_\_.py](__main__.py)。架構同 [1f](../1f/AGENTS.md)：重新登入用共用的 [triglav/login.py](../../triglav/login.py)（寫死點位），
路徑只錄登入後的部分，錄下使用者的實際操作再重播（[android/macro.py](../../android/macro.py)）。共用工具見 [triglav/AGENTS.md](../../triglav/AGENTS.md)。

> **2026-12-24 改版**：改用 `wm size 720x1522`（與 iPhone 共用版面）。舊的 720x1920 錄製 `route.ev`（含登入）已刪除，
> exit.ev 重錄。迴圈用 `DEVICE`（tap、route、exit、play、screenshot、save_screenshot、burst）。

`--exit-test`：每輪都當成找到，用來測回程（會存檔）。iPhone 版（用 WDA 換算這裡的錄製來播）試過後放棄，見 [ios/AGENTS.md](../../ios/AGENTS.md)。

## 執行

- 入口：`sh $D/android/bin/tg 14f [N] [--slot S]`（N = 最多幾輪，不給就跑到存檔裡 UHA 戒指零件都湊齊為止；S = 存檔，預設 1），
  log 附加到 `$D/14f.log`；平常用 `./android/run.sh 14f`、`./android/run.sh stop`（跑完這一輪再停）、`./android/run.sh abort`（立刻停，放開還按著的手指）
- 找到時輸出 `found <名稱>`，湊齊時輸出 `done:`（截圖 `14f_inventory.png`）；每個寶箱的物品逐件記到 `items.log`（`14f seen [顏色] (類型) <名稱>`，錢記 `14f gold?`）

## 錄製路徑

1. 從遊戲畫面（沒暫停）重新登入到 15F 起點：`sh $D/android/bin/tg android.login S`
2. 錄 [walk.ev](walk.ev)（本機執行，要 `-t`，Ctrl+C 才會送到裝置）：
   `ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro record farms/14f/walk.ev'`
   15F → 14F → 開兩個寶箱，各點物品泡泡、點收下 → 點右上暫停，最後一下放開後按 Ctrl+C。走路**等角色停在目標旁才放開再點**
3. 錄 [exit.ev](exit.ev)：從 walk.ev 結束的狀態（14F 寶箱旁、暫停選單開著）開始，檔名換成 `farms/14f/exit.ev`：Resume → 走回 15F（遊戲在 15F 存檔）就停止錄製，
   **不要錄暫停**（暫停鍵貼著螢幕邊緣，可能錄成滑動）。暫停由程式做：等左上角讀到 15F、再等 `SAVE_WAIT`（2 s）存檔，點 `login.PAUSE`
4. 下載回 repo（之後 `./android/deploy.sh` 會用 repo 裡的版本覆蓋裝置上的）：
   `ssh root@192.168.1.200 cat /data/data/com.termux/files/home/triglav/farms/14f/walk.ev > farms/14f/walk.ev`（exit.ev 同樣）
5. `sh $D/android/bin/tg android.macro show farms/14f/walk.ev` 找出點物品泡泡的編號填進 `CHESTS`（重錄後會變）。
   `show` 還沒改成 1522：印的 y 要減 199 才是 `input` 座標（物品泡泡 y ≈ 1135）

目前的 walk.ev（2026-12-25 重錄）：#1–#2 走到 14F 寶箱旁、#3 點銀寶箱（按住 1.1 s）、#4 物品泡泡、#5 收下、#6 點金寶箱、#7 物品泡泡、
#8 收下、#9 暫停（約 18.3 s）。exit.ev：#1 Resume、#2 走回 15F（約 10.9 s）。Android 已驗證（走路、開箱、物品資訊、收下、回程）。

## 起始（與結束）狀態

**暫停選單開著**（任何樓層都可以）。一輪結束時在 14F 寶箱旁、暫停選單開著；找到想要的則在 15F、暫停選單開著。

## 目標與限制

- 目標：**只有** UHA 戒指零件與 Darkthorn（[triglav/uha.py](../../triglav/uha.py) 的 `WANT_NAMES`、`wanted(name)`：OCR 名稱有整個字 `UHA` 或 `DARKTHORN`；**不用**共用清單 [triglav/wanted.py](../../triglav/wanted.py)，其他物品都不要），找到就跑 exit.ev 回 15F 存檔，再繼續下一輪（沒有 exit.ev 就停止）
- UHA 戒指零件各要 `NEED`（2）個：`"UHA" Ring Base`（圖示 ring02_010）、`"UHA" Ring Jewel`（ring02_002）。每輪重新登入後在 15F 數存檔背包裡的圖示（[triglav/uha.py](../../triglav/uha.py) 的 `PARTS`，iPhone 版共用；範本在 [templates/](../../templates/)），兩種都夠就停止；某一種已經夠了，寶箱開到它就不算想要的。4 種 Base **共用 ring02_010 圖示**，背包裡任何 Base 都算成 UHA Base（存檔時另一個寶箱的物品也會一起存進去，例如 GMA Base）
- 背包圖示比對：`inventory.icon_slots`（遊戲圖示 32x32 放大 3 倍 = 格子裡的 96x96；形狀 ≥ 0.6 且中心平均顏色差 ≤ 20）。4 種 Jewel 只差寶石顏色：UHA Jewel 格子形狀 0.80、顏色差 4，其他 Jewel 圖示形狀 0.80–0.94 但顏色差 ≥ 40；Base 圖示對其他戒指圖示 ≤ 0.20（Base 還沒在實際背包驗證過）。暫停選單/對話框開著時背包變暗，顏色差會超過門檻，所以只在 15F 沒變暗時數。測試：`sh $D/android/bin/tg triglav.vision.inventory --1522 --icon templates/uha_jewel.png`（720x1522 的格子位置已驗證；圖示比對還沒在背包裡真的有零件時驗證）
- 寶箱物品用 OCR 名稱判斷，不用圖示比對。14F 的兩個寶箱（銀、金）都可能掉錢、4 種 Base、4 種 Jewel 或其他裝備（例如 Ring of Tao）（[guide](../../guide/AGENTS.md) 的 `chests`）
- 4 種 Base（UHU/UHA/GMA/UMA）**共用同一個圖示**，只能看物品資訊的名稱分辨
- **物品資訊開著時遊戲不會暫停**，寶箱旁怪物很多，停留幾秒角色就會差點死掉。所以寶箱旁不能等截圖/OCR：整段 walk.ev（含點開物品資訊、按暫停）都照錄製節奏播完，截圖在背景拍，暫停後才 OCR
- 暫停選單開著時看不到物品名稱

## 流程

1. **[圖像]** `login.relogin(tap, S, paused=True)` 重新登入，站在 15F 起點截圖數背包（`inventory.ROWS_1522`，log `floor 15, inventory: UHA RING BASE n, UHA RING JEWEL n`），都夠就停止
2. **[錄製]** 播放 [walk.ev](walk.ev)：15F → 14F → 開兩個寶箱並點開物品資訊（路徑點了收下）→ 點右上暫停
   - `CHESTS` 指定的觸控（點物品泡泡那下，目前 #4、#7）放開後在背景連續截圖 `DEVICE.burst`（0.6 s），存成 `14f_chest1.png`、`14f_chest2.png`，不延遲播放；
     每張連拍另存 `14f_chestN_I.jpg`（暫停後才寫，只留最後一輪），用來確認「gold?」真的是錢
3. **[圖像]** 對兩組截圖：取第一張物品資訊開著、名稱讀得出來的（`item_info.overlay_open(img, ANDROID_1522)`；被打時畫面閃紅，名稱顏色變 `?`、讀不出來，曾因此漏掉 UHA Ring Base）→ OCR 名稱與說明；`uha.wanted`（UHA 零件或 Darkthorn，扣掉已經夠的戒指零件）就 4.，否則下一輪。
   都沒開記 `14f gold?`：開到錢時泡泡是金幣，點了直接撿起、不開物品資訊（已驗證：物品資訊在泡泡放開後第一張截圖（約 0.01 s）就開著，收下那下關掉；錢的泡泡是金幣圖示，數字飄走、不開物品資訊）
4. **[錄製 + 圖像]** 播放 [exit.ev](exit.ev) 回 15F → 等左上角讀到 15（最多 `EXIT_WAIT` 20 s，讀不到就失敗停止）→ 等 2 s 存檔 → 點暫停，下一輪重新登入後就會數到新拿到的零件。沒有 exit.ev 時找到就停止
