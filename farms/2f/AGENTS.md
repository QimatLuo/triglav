# 2f（錄製路徑，2F 寶箱只找 Bearded Axe of Ved'miak）

和 [1f](../1f/AGENTS.md) 做一樣的事：每輪重新登入 → 走到寶箱 → 開寶箱、點開物品資訊 → 關掉 → 暫停 → OCR，找到就停止。
共用迴圈在 [triglav/one_chest.py](../../triglav/one_chest.py)（iPhone 的一輪在 [ios/one_chest.py](../../ios/one_chest.py)）。

## 目標

只要 **Bearded Axe of Ved'miak**（`TARGET` in [\_\_init\_\_.py](__init__.py)，OCR 名稱的整串單字 `BEARDED AXE OF VED MIAK`），
**不用**共用清單 [triglav/wanted.py](../../triglav/wanted.py)（使用者指定只找這一個）。每輪的物品照樣記到 `items.log`（`2f seen ...`、`2f gold?`）。

## iPhone

`./ios/run.sh 2f [N] [--slot S]`（S 預設 2：存檔 2 登入後在 2F 起點）。ESP32 腳本 `a`（2026-12-26 錄成 2F，見
[ios/AGENTS.md](../../ios/AGENTS.md)）。起始/結束：暫停選單開著。`touch ios/out/2f.stop` 跑完這輪停止；log `ios/out/2f.log`、截圖 `ios/out/2f_chest.png`。

## Android

`sh $D/android/bin/tg 2f [N] [--slot S]`（S 預設 1）、`./android/run.sh 2f`。**還沒錄 [walk.ev](walk.ev)，沒有就不跑**。錄法同 1f：
用 `sh android/bin/tg android.login S` 進到 2F 起點，再
`ssh -t root@192.168.1.200 'cd /data/data/com.termux/files/home/triglav && sh android/bin/tg android.macro record farms/2f/walk.ev'`，
#1 走到寶箱（等角色停在寶箱旁才放開）、#2 點寶箱、#3 點物品泡泡、#4 關掉物品資訊、#5 暫停；Ctrl+C 後下載回 `farms/2f/walk.ev`，
用 `android.macro show` 確認點開物品資訊是第幾下，填進 `__main__.py` 的 `CHESTS`（預設 `{3: 0.08}`）。
