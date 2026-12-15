# 26f（25F → 26F 引怪，DR 反彈殺怪後開寶箱）

> **2026-12-24 改版**：改用 `wm size 720x1522`（與 iPhone 共用版面）。route.ev、exit.ev 重錄；重新登入改成共用的
> [triglav/login.py](../../triglav/login.py)（寫死點位，`--slot S`，預設 1）再等讀到樓層；其餘寫死的地圖座標由 720x1920 減 199 換算（地圖置中，見
> [triglav/actions.py](../../triglav/actions.py)）。下面的座標都是 720x1522 的 `input` 座標。
> 已實測：一輪（route → 開寶箱 → Kills → exit）、重新登入回起點；背包沒有東西可換時走過換香蕉/換禮物的路線（點 NPC → 走到寶箱位置 → 樓梯到 26F／傳送圈 25F→20F→15F→10F→15F→20F→25F），
> 每個樓層都讀得到、角色都走到 NPC 旁。真的換到東西（背包少一個、寶箱位置）還沒在 1522 實測。

程式：[\_\_main\_\_.py](__main__.py)。上下樓梯用錄製的觸控（[android/macro.py](../../android/macro.py)，作法同 [14f](../14f/AGENTS.md)），其餘用影像判斷。物品處理同 [uw7](../uw7/AGENTS.md)（[triglav/loot.py](../../triglav/loot.py)）。共用工具見 [triglav/AGENTS.md](../../triglav/AGENTS.md)。

## 整體流程

在 26F 刷，想要的物品（含 Gift Box、香蕉、藥水）收下 → 每輪開始（25F 起點）空格只剩 1 格（快滿了；藥水隨時能喝掉，算空格）、背包有 Gift Box 或香蕉就先去換（不等背包滿；2026-12-26 改）；背包滿時回 25F 也一樣把 Gift Box（10F）和香蕉（25F）都換成寶箱，寶箱的物品一樣照清單收或丟 → 背包還有空格（或藥水）就回去刷（開寶箱沒位置時才喝藥水騰一格） → 直到背包滿了而且沒有 Gift Box、香蕉、藥水才停止（蜂鳴器響）

## 執行

- 入口：`sh $D/android/bin/tg 26f [N] [--slot S]`（N = 最多幾輪，不給就跑到物品欄滿為止；S = 存檔，預設 1），log 附加到 `$D/26f.log`；平常用 `./android/run.sh 26f`、`./android/run.sh stop`（跑完這一輪再停）、`./android/run.sh abort`（立刻停）
- 目標：共用清單 [triglav/wanted.py](../../triglav/wanted.py) 的 `wanted`，收下並繼續，輸出 `found <名稱>: <說明>`（截圖 `26f_found.png`）；不是目標的丟掉，丟不掉的（鑰匙）留在寶箱裡。讀不到名稱也收下
- 物品欄滿了、還有寶箱要開：有藥水就先喝一瓶騰出一格繼續開（見下面「藥水」）
- 物品欄滿了而且沒有藥水（`26f_full.png`）：剩下的寶箱不開，照常做完這一輪（檢查 Kills → exit.ev 回 25F；Kills 不是 0 就重新登入繼續刷）。回到 25F 後看背包有沒有 Gift Box、香蕉：Gift Box 就往 10F 都換成寶箱、再回到 25F 起點；接著香蕉在 25F 跟猴子 NPC 換（見下面「背包滿：往 10F 換禮物」「背包滿：25F 換香蕉」），換完繼續刷。兩種都沒有就喝一瓶藥水（騰出一格）繼續刷；連藥水都沒有（或喝了那格沒空）才停止（exit 0，蜂鳴器會響）。`items.log` 記 `26f inventory full: N Gift Box(es), N Banana(s), N potion(s)`
- 每輪開始（25F 起點）先數空格，**藥水格也算空格**（隨時能喝掉騰位置，`room()`）：0 格同上（當作背包滿）；只剩 1 格而且背包有 Gift Box 或香蕉，就先照下面兩節去換（`swap_all`），換完再開始這一輪。真正的空格是 0 但有藥水時照常刷，開寶箱需要位置時才喝（`potion.MakeRoom`）。`items.log` 記 `26f N free slot(s) (with potions): N Gift Box(es), N Banana(s)`
- 每件物品記到 `items.log`：`26f take|discard|left [顏色] (類型) <名稱>`、`26f gold`、`26f opened N chest(s)`
- 失敗時截圖存成 `26f_fail.png`、exit 1

## 起始（與結束）狀態

**在 25F、從 26F 走樓梯上來會出現的位置**（`route.ev` 開始的位置）。每輪結束時 `exit.ev` 走樓梯回到 25F 的同一個位置。

## 錄製路徑

| 檔案 | 起點 → 終點 | 內容 |
|---|---|---|
| [route.ev](route.ev) | 25F 起點 → 26F 往前一點 | #1 按住 (221, 475) 0.47 s（走樓梯到 26F），#2 滑動 (515, 251) → (244, 788)（往前引怪） |
| [exit.ev](exit.ev) | 26F 開完寶箱的位置 → 25F 起點 | #1 3.05 s 滑動 (200, 251) → (289, 329)（走回樓梯到 25F） |

2026-12-24 以 720x1522 重錄（表中是 720x1522 的 `input` 座標；`macro show` 還沒改成 1522，印的 y 要減 199）。其餘寫死的座標（重新登入、傳送圈、NPC、寶箱）還是 720x1920，改完才能跑。

- 錄製（本機，要 `-t`；最後一下放開後 Ctrl+C）：`ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro record farms/26f/<檔名>.ev'`
- 下載回 repo：`timeout 30 ssh root@192.168.1.200 cat /data/data/com.termux/files/home/triglav/farms/26f/<檔名>.ev < /dev/null > farms/26f/<檔名>.ev`
- 試播：`ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro play farms/26f/<檔名>.ev'`
- 開寶箱時角色會走到寶箱旁邊，所以 `exit.ev` 的起點每輪差一點（寶箱都在角色附近）；滑動只看方向，偏一點通常沒關係

## 地圖與遊戲行為（第一次量測）

- route 播完約 5–9 s 就有 2 隻怪死掉、掉 2 個寶箱在角色下方；之後陸續有觸手狀的怪物從畫面下方慢慢走上來（route 後約 55 s、135 s），死後再多一個寶箱。怪物死在哪裡寶箱就在哪裡，預期都在角色附近
- 角色 0 殺：怪物靠 DR 反彈打死，不算 Kills，下樓前 Kills 必須還是 0；不是 0 就重新登入（回到 25F）而不走樓梯

## 每輪流程

1. **[錄製]** 播放 [route.ev](route.ev)
2. **[圖像]** 重複（`loot.open_chests`）：等畫面靜止 → 按住離角色最近的寶箱（`actions.nearest_chest`，按住 1000 ms）→ 等內容物圓框（最多 8 s，沒出現算一次失敗，連續 3 次就不開了）→ 處理物品（`loot.handle_item`：想要的收下並上鎖、沒空格時刪掉沒上鎖的不要的物品騰位置；給 NPC 的 Gift Box、香蕉類（`trade_item`）不上鎖也不刪，`protect`）。畫面上沒有寶箱就結束
   - 畫面靜止（`actions.wait_still`）：每 1 s 截圖，和上一張比 `motion.changed`，連續 5 次 ≤ `motion.STILL` 才算沒有怪物在動。角色走向寶箱時鏡頭在動，也會等它停下。100 s（`STILL_WAIT`）還在動：HP 滿（≥ 98%，`loot.HP_FULL`）就當作會動的東西不會傷到角色，繼續開寶箱；不滿就點愛心（`login.HEART`），再等 100 s，一直重複到靜止或滿血
   - 等的同時每張截圖都看血量（`potion.Watch`，`vision/hp.py`）：低於 50%（`HP_MIN`）有藥水就馬上喝（見下面「藥水」）；沒有藥水時第一次（`HP_LOW_READS` = 1；原本連續 2 次，實測第 2 次時已從 47% 掉到 44%）讀到低於 50% 就截圖 `26f_hp.png`、`items.log` 記 `26f HP N%: relogin`，重新登入（見下面）重來
   - 有寶箱要開但物品欄沒有空格：有藥水就喝一瓶騰出一格（`potion.MakeRoom`），沒有就照舊（不開了，見上面「物品欄滿了」）
3. **[圖像]** 打開側邊資訊欄讀 Kills 到連續兩次相同（`actions.read_kills`；讀不到就失敗）
4. - Kills 是 0：關掉資訊欄，**[錄製]** 播放 [exit.ev](exit.ev)（回 25F），等 4 s（`ENTER_WAIT`）
   - Kills 不是 0：截圖 `26f_kills.png`、`items.log` 記 `26f Kills N: relogin`，關掉資訊欄，重新登入（`relogin`，見下面），繼續下一輪

## 藥水

打怪時寶箱可能掉 Potion（回 100）或 Greater Potion（回 200），共用清單本來就收下（`POTION`）。辨識與喝的方式見 [triglav/potion.py](../../triglav/potion.py)（gl4 也用）。Poison 也會收下，但不會被當成藥水喝。

- **HP 危險**：開寶箱等畫面靜止時讀到 HP < 50% 就馬上點藥水格喝（先喝 Greater Potion），`items.log` 記 `26f HP N%: potion`；喝完 2 s（`POTION_COOLDOWN`）內再讀到低血量只 log、不再喝（HP 要一下子才回上來，gl4 實測 10% → 1 s 後 46%；2 s 是推估、未實測）；之後還低就再喝下一瓶，藥水用完才照舊（讀到一次就重新登入）。不限一輪幾瓶（gl4 限 1 瓶）
- **背包不夠**：
  - 開寶箱時有寶箱要開、沒有空格：喝一瓶（先喝 Potion）騰出一格再開，`items.log` 記 `26f inventory full: potion`；2 s 內藥水格沒空就當作沒喝到。最後一格被填滿時，有藥水就不算背包滿、繼續開（`open_chest` 的 `spare`）
  - 回 25F 背包滿（空格加藥水是 0，所以這時沒有藥水）：換 Gift Box、香蕉（換完可能就有空格）；都沒有就停止。有藥水時不會走到這裡：照常刷，開寶箱需要時才喝，藥水留著越久越能保命
- 滿血時點藥水會不會喝還沒實測（同 gl4）；回 25F 才喝的那瓶是在滿血時喝，喝不掉就停止

## 背包滿：往 10F 換禮物

回到 25F、背包滿時（或每輪開始空格（含藥水）只剩 1 格時），用 `inventory.icon_slots` 比對 Gift Box 圖示（[templates/gift_box.png](templates/gift_box.png) = `guide/img/x00_240.png`；實測 Gift Box 格子形狀 0.85、顏色差 ≤ 7，其他格子形狀 ≤ 0.25）。`items.log` 記 `26f inventory full: N Gift Box(es)`，有的話：

1. 25F、20F、15F 各做一次：重新登入（`log_in(n)`：`triglav/login.py`，等讀到該樓層）→ 角色在樓層中間 → 點左邊的傳送圈 (75, 681)（`TELEPORTER`；圈中心約 (45, 681)，但 x < 60 是資訊欄把手）→ 等讀到下 5 層（最多 8 s；實測約 2 s）→ 等 2 s 讓遊戲存檔
2. 在 10F（從 15F 左邊傳送圈過來的位置，每次畫面相同，座標都寫死）重複到 Gift Box 用完：
   - 點換禮物的 NPC（頭上有禮物泡泡）旁邊 (265, 564)（`GIFT_NPC`）→ 角色走過去，背包少一個 Gift Box（最多等 8 s，約 1 s）、地上多一個寶箱 (268, 676)（`GIFT_CHEST`）（2026-12-26 依使用者在 720x1522 實點的位置更新，原本 (220, 501)/(237, 653) 換禮物有時失敗）→ 等 3 s（`GIFT_CHEST_WAIT`；1.2 s 在新點位實測太快，寶箱還沒好，按了沒反應）→ `loot.open_chest` 開它，物品照共用清單收下或丟掉。`items.log` 記 `26f gave a Gift Box (N left)`
   - 一次只能換一個：還有 Gift Box 就點右下往 15F 的傳送圈 (615, 831)（`TO_15F`，開完寶箱後的位置）→ 等讀到 15、2 s 存檔 → 重新登入 15F → 點左邊傳送圈 → 等讀到 10、2 s，再換下一個
3. 換完回 25F：點 `TO_15F` 到 15F（等 2 s 存檔）→ 15F、20F 各做一次「重新登入（角色在中間）→ 點右邊傳送圈 (655, 681)（`TELEPORTER_UP`，中心約 (665, 681)）→ 等讀到上 5 層、2 s」→ 25F 用本刷法的 `relogin()`（重新登入 + 走到右門前 = 起點）。`items.log` 記 `26f gave N Gift Box(es), back on 25F`，接著繼續刷下一輪（N 輪上限照算）
- 實測 4 個：Snowman Doll、Banana、Snowman Doll、Splendid Sword，一個約 25 s
- 25F/20F/15F 重新登入後的位置和傳送圈位置都一樣（2026-12 實測）
- 10F 左上角的樓層數字背後是亮的木板，`floor.floor` 門檻 150 讀不到，所以讀不到時再用 200 讀一次

## 背包滿：25F 換香蕉

「香蕉」指遊戲裡同一類（`k: Banana`）的三種物品，猴子 NPC 都收（`BANANAS`）：Banana（[templates/banana.png](templates/banana.png) = `guide/img/x01_122.png`；實測香蕉格子形狀 0.87、顏色差 4，其他 ≤ 0.22）、Crunchy Skeleton Cookie（[templates/skeleton_cookie.png](templates/skeleton_cookie.png) = `guide/img/x00_105.png`）、Roast Leg with Bone（[templates/roast_leg.png](templates/roast_leg.png) = `guide/img/x00_254.png`）。

Gift Box 換完回到 25F 後（或只有香蕉時）再數一次背包的香蕉（三種加總），每個：

1. 在起點（右門前）點猴子 NPC 左邊的地板 (600, 601)（`BANANA_NPC`）：角色走到 NPC 旁就自動換掉一根香蕉，地上多一個寶箱 (385, 679)（`BANANA_CHEST`）。直接點 NPC (680, 571)（畫面右緣）角色不會動
2. 等香蕉（三種加總）少一個（最多 8 s）→ 等 1.2 s → `loot.open_chest` 開寶箱，照共用清單處理。`items.log` 記 `26f gave a Banana (N left)`
3. **不能直接重新登入**：撿到的物品要經過換樓層才會存檔。所以回到樓梯前、走進 26F 再重新登入（`stairs_to_26f`）：
   - 寫死：開完寶箱後點樓梯前 (98, 715)（`STAIRS_FRONT`，起點；實測停在起點上方約 37 px），等 3 s → 播 route.ev 第 1 下（走樓梯）→ 等讀到 26（最多 6 s，否則失敗）
   - 直接點門口 (85, 631) 或繞過柱子的路線角色會卡住、只走一點點
4. 本刷法的 `relogin()` 回 25F 起點，再換下一根
- 實測 1 根：Grand Monkey's Puppet

## 重新登入（Kills 不是 0、或血量低於 50% 又沒有藥水時，寫死）

1. 共用的 [triglav/login.py](../../triglav/login.py)（1f、14f 也用）：暫停 → Quit → OK → 存檔 `--slot S`（存檔 `Lock30Kill0`，在 25F）→ Start → 點愛心關掉活動彈窗，全部寫死不截圖
2. 等左上角讀到該樓層（`log_in(n)`，最多 15 s，`FLOOR_WAIT`，否則失敗）
3. 只在 25F 起點（`relogin()`）：登入後角色在 exit.ev 終點的左下方：點 (530, 591) 走到右邊門口前（門在角色左上方），等 3 s。點 (470, 571) 角度太陡會卡住

## 畫面靜止的量測（vision/motion.py）

- `motion.changed(a, b)`：地圖區域（y 150–1050、x 60–720，720x1522），扣掉角色 (290–420, 581–691)（待機動畫），縮小 4 倍、模糊後亮度差 > 25 的比例
- 以下是 720x1920 時量的（地圖區域 y 150–1450），1522 還沒重新量：26F 沒有怪物時：每 1 s 比一次 ≤ 0.0016；0.2 s 比一次 ≤ 0.002，偶爾 0.006。觸手怪物慢慢走：0.2 s 比一次就有 0.004–0.009。門檻 `STILL` = 0.003（1 s 比一次）
- 重新量：`sh $D/android/bin/tg triglav.vision.motion [秒數 [間隔]]`
