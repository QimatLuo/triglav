# 1f（錄製路徑，1F 寶箱只找 Leather Vest of Ved'miak）

程式：[\_\_main\_\_.py](__main__.py)。架構和 [14f](../14f/AGENTS.md) 相同：錄下使用者的實際操作再重播（[android/macro.py](../../android/macro.py)），只開 1 個寶箱。共用工具見 [triglav/AGENTS.md](../../triglav/AGENTS.md)。

> **2026-12-24 改版**：Android 改用 `wm size 720x1522`（與 iPhone 共用版面），重新登入改成共用的
> [triglav/login.py](../../triglav/login.py)（寫死點位），路徑只錄登入後的部分 `walk.ev`。下面「錄製路徑」「流程」
> 中提到 `route.ev`／`#8` 的是舊版（720x1920），`route.ev` 已不使用。
>
> - 入口：`sh android/bin/tg 1f [N] [--slot S]`（S 預設 1）。起始/結束：暫停選單開著
> - 每輪：`login.relogin(tap, S, paused=True)` → 播 [walk.ev](walk.ev)：#1 走到寶箱（**等角色停在寶箱旁**才放開）、
>   #2 點寶箱、#3 點物品泡泡（放開後 0.08 s 截圖 `1f_chest.png`）、#4 關掉物品資訊、#5 暫停 → OCR（`item_info.ANDROID_1522`）
> - 錄 walk.ev：先用 `sh android/bin/tg android.login S` 進到 1F 起點，再
>   `ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro record farms/1f/walk.ev'`

## 執行

- 入口：`sh $D/android/bin/tg 1f [N]`（N = 最多幾輪，不給就跑到找到目標物品為止），log 附加到 `$D/1f.log`；平常用 `./android/run.sh 1f`、`./android/run.sh stop`（跑完這一輪再停）、`./android/run.sh abort`（立刻停，放開還按著的手指）
- 找到時輸出 `found <名稱>`；每輪的物品記到 `items.log`（`1f seen [顏色] (類型) <名稱>`）

## 錄製路徑

1. 打開暫停選單（起始狀態）
2. 本機執行（要 `-t`，Ctrl+C 才會送到裝置）：
   `ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro record farms/1f/route.ev'`
3. 在螢幕上照平常操作走完一輪：Quit → 重新登入 → 走到寶箱 → 開寶箱 → 點開物品資訊 → 再點一下關掉物品資訊（開著時按不到暫停）→ 點右上暫停，最後一下放開後按 Ctrl+C。從第一下觸控開始計時，開始前的等待不會錄進去
4. 下載回 repo（之後 `./android/deploy.sh` 會用 repo 裡的版本覆蓋裝置上的）：
   `ssh root@192.168.1.200 cat /data/data/com.termux/files/home/triglav/farms/1f/route.ev > farms/1f/route.ev`
5. 用 `sh $D/android/bin/tg android.macro show farms/1f/route.ev` 找出「點開物品資訊」那一下的編號，填進 `CHESTS`（重錄後編號會變）
6. 單獨試播：`sh $D/android/bin/tg android.macro play farms/1f/route.ev`

## 起始（與結束）狀態

**暫停選單開著**。一輪結束時在 1F 寶箱旁、暫停選單開著。

## 目標

- 只要 **Leather Vest of Ved'miak**（`TARGET` in [\_\_init\_\_.py](__init__.py)，OCR 名稱的整串單字 `LEATHER VEST OF VED MIAK`），**不用**共用清單 [triglav/wanted.py](../../triglav/wanted.py)（使用者指定寫死這一個）。iPhone 版（[ios/farms/1f](../../ios/farms/1f/__main__.py)）也用這個 `want`
- 物品資訊開著時遊戲不會暫停，所以截圖在背景拍、照錄製節奏播完，暫停後才 OCR

## 流程

1. **[錄製]** 播放整個 [route.ev](route.ev)：暫停選單 Quit → 重新登入 → 走到寶箱、開寶箱 → #8 點開物品資訊 → #9 關掉物品資訊（物品資訊開著時按不到暫停）→ #10 點右上暫停
   - #8 放開後 0.08 s 在背景截圖存成 `1f_chest.png`（物品資訊在 #8→#9 之間只開約 0.17 s）。重錄後編號會變，用 `show` 確認
2. **[圖像]** 確認物品資訊開著（`item_info.overlay_open`）→ OCR 名稱與說明；是目標就停止，否則下一輪。物品資訊沒開記成 `1f gold?`
