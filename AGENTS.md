# AGENTS.md

本專案在 Raspberry Pi 5 上的 LineageOS 跑自動化腳本：擷取 Android 畫面，用 OpenCV/OCR 判斷，再依結果操作裝置。
目標 App 是 **Triglav**（`com.SmokymonkeyS.Triglav`，Unity 遊戲）。

## 先讀哪份文件

這份只放環境與慣例。依工作內容**先讀對應的文件**：

| 工作內容 | 文件 |
|---|---|
| 截圖判斷、共用動作、寶箱/物品資訊畫面、通用開箱流程、**物品清單**（[triglav/wanted.py](triglav/wanted.py)；清單 Android/iPhone 各一份：[android/want.py](android/want.py)、[ios/want.py](ios/want.py)） | [triglav/AGENTS.md](triglav/AGENTS.md) |
| gl1（Gilbeez 屋外刷寶箱） | [farms/gl1/AGENTS.md](farms/gl1/AGENTS.md) |
| 14f（共用登入 + 錄製路徑，14F 兩個寶箱；重新登入後數背包的 UHA 戒指零件，各 2 個就停止；寶箱只要 UHA 零件與 Darkthorn（不用 wanted.py），找到就跑離開路徑回 15F 存檔） | [farms/14f/AGENTS.md](farms/14f/AGENTS.md) |
| 1f（錄製路徑，1F 寶箱只找 Leather Vest of Ved'miak，不用 wanted.py） | [farms/1f/AGENTS.md](farms/1f/AGENTS.md) |
| 2f（同 1f，2F 寶箱只找 Bearded Axe of Ved'miak；iPhone 用 ESP32 腳本 `a`、存檔 2，`./ios/run.sh 2f`） | [farms/2f/AGENTS.md](farms/2f/AGENTS.md) |
| uw7（錄製路徑繞過法陣，DR 反彈殺怪後開寶箱，找 Damage Reflection 裝備） | [farms/uw7/AGENTS.md](farms/uw7/AGENTS.md) |
| 26f（25F → 26F 引怪，畫面靜止後開寶箱，Kills 0 才回 25F，否則重新登入；背包空格（藥水算空格）≤ 1 且有 Gift Box 就重新登入 + 左邊傳送一路到 10F，一個一個跟 NPC 換寶箱，換完回 25F，香蕉（含 Crunchy Skeleton Cookie、Roast Leg with Bone）跟 25F 的猴子 NPC 換寶箱，再繼續刷；撿到的藥水在 HP < 50% 時喝、背包滿時喝來騰位置） | [farms/26f/AGENTS.md](farms/26f/AGENTS.md) |
| gl4（Hollow Village 藥水商人 → 錄製路徑到戰場，畫面靜止後開身邊寶箱 → 錄製路徑回商人賣、買藥水；HP < 50% 先喝藥水，第二次或 Kills 不是 0 就重新登入） | [farms/gl4/AGENTS.md](farms/gl4/AGENTS.md) |
| comet（Gilbeez 屋外：程式控制走路（截圖定位，不用錄製路徑）到橋邊引怪、退回門口打；換場景會存檔，離開前一定確認 Kills 0；紅色（Char the Red Comet）和藍色不能一起打，一起來就往左離開回血；打死紅色（XP +200）後開寶箱、確認 Kills 0 就離開再進來；都要滿血才引怪；背包滿時打到 Lunatic Ticket 就刪掉 Disk #7 換成 Ticket、Ticket 和 Disk #8 上鎖；背包已有 Push Button 就停止，沒有才走進 Gilbeez 屋裡（錄製路徑）開商店、改跑 gl1） | [farms/comet/AGENTS.md](farms/comet/AGENTS.md) |
| 新 VM 設定（clone 後：SSH 金鑰、ESP32 帳密、git、iPhone pod、guide 資料） | [docs/setup.md](docs/setup.md) |
| 安裝/修復 Termux 套件 | [docs/termux.md](docs/termux.md) |
| 攻略查詢網站（從 APK 擷取樓層/怪物/掉落/旗標） | [guide/AGENTS.md](guide/AGENTS.md) |
| iPhone 版（本機 podman，經 Mac 轉出的 usbmuxd 截圖；與 Android 那套分開；走路用 ESP32 藍牙觸發「切換控制」腳本，`./ios/run.sh 14f`、`./ios/run.sh uw7`、`./ios/run.sh gl1`） | [ios/AGENTS.md](ios/AGENTS.md) |

## 目標裝置

| 項目 | 值 |
|---|---|
| 連線 | `ssh root@192.168.1.200`（已設定金鑰免密碼；`uid=0`，SELinux context 為 `u:r:sshd:s0`） |
| 硬體 | Raspberry Pi 5 Model B Rev 1.1，`arm64-v8a` |
| 系統 | LineageOS，Android 16，`aosp_rpi5-userdebug`，SELinux **Permissive** |
| Shell | `/vendor/bin/sh`（mksh）+ toybox。系統本身**沒有** bash、python、tesseract（這些只在 Termux 裡） |
| 畫面 | `wm size 720x1522`（覆寫，與 iPhone 共用版面；實體 720x1920，`wm size reset` 還原），density 180（覆寫值，實體為 240），`user_rotation=2`（旋轉 180°，`am stack list` 可看到 `mDisplayRotation=ROTATION_180`） |
| 目標 App | `com.SmokymonkeyS.Triglav/com.unity3d.player.UnityPlayerActivity` |
| 其他 | Termux 已安裝（`com.termux`，uid `10127`）；adb over TCP 已開啟（port 5555）；40-pin 排針 pin 2/4/6 已被占用，pin 40（GPIO21）/ 34（GND）接蜂鳴器。LineageOS 原版 SD 卡 `config.txt` 用 GPIO21 選開機模式（低電位 → recovery 且不載入顯示驅動：沒畫面、沒 ssh），蜂鳴器會把它拉低，所以已改成固定正常開機、不看 GPIO21 |

## Android 指令（透過 ssh 時）

可用：`screencap`、`input tap X Y`、`input swipe X1 Y1 X2 Y2 [ms]`、`input text`、`input keyevent`、`am start -n <activity>`、`am force-stop <pkg>`、`am stack list`（查前景 App，取代 dumpsys）、`cmd`、`pm`、`settings`、`wm`、`service list`

不可用或有問題：
- `dumpsys` 在 sshd context 下**會卡住或沒有輸出**。一定要加 `timeout`，或改用 `am stack list`
- `uiautomator dump` 不會產生檔案；Unity 畫面本來就沒有 view hierarchy，只能用影像判斷
- `su` 是 AOSP 版本：`su <uid>[,<gid>,...] <command...>`，**不支援 `-c`**
- Termux 也有一支 `am`，在 Python 裡呼叫系統指令一律用絕對路徑（`/system/bin/...`）

## 程式結構與執行方式

```
triglav/          共用（兩個平台都用）：log、檔案、截圖判斷（vision）、物品清單、重新登入（login.py）……
farms/<刷法>/     各刷法的共用迴圈：__main__.py 是 Android 入口，AGENTS.md 是該刷法的知識
templates/        共用範本（chest.png）；刷法專屬範本放 farms/<刷法>/templates/
android/          Android（Raspberry Pi）專屬
  bin/tg          裝置端唯一的 shell：設好 Termux 環境，以 root 執行 python -m ...；跑刷法時前後開關蜂鳴器（android/buzzer.py）
  want.py         想要的物品清單（Android 帳號專用；規則在 triglav/wanted.py，bin/tg 設 TRIGLAV_WANT=android.want）
  device.py       screencap / input；macro.py 錄製與重播觸控；finger.py 按住並移動手指（程式控制走路）；touch2input.py；buzzer.py；web.py
  run.sh          本機：部署後背景啟動刷法並看 log（./android/run.sh <刷法>）；同時只能跑一個，./android/run.sh stop|abort 停止正在跑的；./android/run.sh log [刷法] [行數] 只看 log
  buzzer.sh       本機：蜂鳴器音量（./android/buzzer.sh 0-100）、頻率（./android/buzzer.sh hz 100-5000）、測試（./android/buzzer.sh beep [秒]）、查詢（./android/buzzer.sh status）、關掉（./android/buzzer.sh 或 ./android/buzzer.sh quiet）
  deploy.sh       本機：部署到裝置（android triglav farms templates）
  web.sh          本機：（重新）啟動裝置上的網頁 http://192.168.1.200:8080/（android/web.py：關蜂鳴器、調音量/頻率、螢幕亮度（0/1/35 %）、看 log、執行（不部署，跑裝置上現有的程式；預設最後跑的刷法）/停止/中斷刷法、截圖）；./android/web.sh stop|status。./android/run.sh 部署後會自動重啟它；裝置重開機後要再跑一次
  brightness.sh   本機：調整裝置螢幕亮度
ios/              iPhone 專屬（本機 podman，不部署到裝置）：./ios/pod.sh（截圖、固定點位點擊）、./ios/run.sh <模組>，見 ios/AGENTS.md
guide/            本機：攻略查詢網站（不部署到裝置）
```

- 裝置上的部署目錄 `D=/data/data/com.termux/files/home/triglav`。修改後用 `./android/deploy.sh` 部署（tar.gz 切成 32 KB 分段經 ssh 上傳、每段失敗重試，比對 md5 後才解開，再 `chown -R 10127:10127`；`./android/run.sh` 部署失敗就不啟動）；刪掉的檔案不會在裝置上刪除
- 執行一律透過 `sh $D/android/bin/tg <刷法|模組> [參數]`，例如 `sh $D/android/bin/tg gl1 5`、`sh $D/android/bin/tg triglav.vision.floor`
- Python 以 **root** 執行（`input`、`screencap` 需要 root），用的是 Termux 的 Python 3.13 + OpenCV + numpy + tesseract（`eng`）
  - `android/bin/tg` 設定 `PYTHONDONTWRITEBYTECODE=1`：root 不能在 Termux 目錄留下 `.pyc`，否則 Termux 之後 `pkg upgrade` 無法覆蓋
  - 腳本寫的檔案（log、pid、截圖）一律透過 `triglav/files.py`，新檔會 chown 給 Termux 使用者，Termux App 裡也讀得到
  - 安裝套件則相反，要用 Termux 使用者，見 [docs/termux.md](docs/termux.md)
- **刷法只能 import `triglav`（與 Android 入口用的 `android`），不能 import 其他刷法**。兩個刷法需要同一段邏輯時，把它搬到 `triglav/`；只有一個刷法用到的留在該刷法目錄
- `triglav/` 不 import `android`/`ios`；需要操作裝置的共用邏輯把操作當參數傳入（例如 `login.relogin(tap, slot)`）。
  刷法用 `DEVICE`（tap、play、screenshot…）集中裝置相關的部分。還沒改版的模組（actions、chests、loot、potion、shop）
  仍直接用 `android.device`，而且是 720x1920 的座標：**全部刷法都要改成 720x1522，還沒改的不能跑**（目前 1f、14f、26f、gl1、gl4 改好）
- 新刷法：建立 `farms/<名稱>/`（`__init__.py`、`__main__.py`、`AGENTS.md`），並在上面的表格加一行

## 座標

- 座標以 **720x1522** 直向截圖為準，與 `input tap` 同一座標系（iPhone 由 `ios.device` 換算）。`wm size` 或旋轉設定改變時要重新校正。
  720x1522 的畫面在觸控面板（720x1920）上置中，面板原始座標要再減 (1920-1522)/2 = 199（`android.touch2input`/`macro show` 還沒改）
- 使用者給的座標是**手指觸控時「指標位置」顯示的數字**，那是觸控面板的原始座標（旋轉 0°），和 `input`/`screencap` 不同。目前 `ROTATION_180`，所以使用者說「按住 (630, 474)」，實際要按 `input` 座標 (90, 1446)
  - 用 `input` 注入的事件，「指標位置」顯示的就是 `input` 座標本身（已驗證）
  - 換算：`sh $D/android/bin/tg android.touch2input X Y`。0°/180° 已確認，90°/270° 依 Android 慣例推算、未驗證
  - 拿到使用者提供的座標時，一律先換算再寫進程式

## 慣例

- 從本機下 ssh 指令都要加 `timeout`；不需要 stdin 的加上 `< /dev/null`
- ssh 會印出 post-quantum key exchange 的 WARNING，是 stderr 雜訊，可忽略
- 經 ssh stdin **上傳**偶爾會卡住，越大越容易（實測 192 KB 就可能卡住，320 KB 有時又正常）；從裝置下載正常。卡住的上傳就算本機 `timeout` 砍掉了，裝置端可能幾分鐘後還在把舊資料寫進去，所以不要直接 `tar xf -` 到部署目錄。上傳一律切成小段（見 `deploy.sh`），截圖一律在裝置上直接分析，範本盡量小
- 不要修改裝置的系統設定（rotation、density、SELinux 等），也不要安裝或移除套件，除非使用者明確要求
- 驗證會移動角色的流程前，先告訴使用者需要的起始位置/狀態，確認後才跑
