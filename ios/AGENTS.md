# ios/ — iPhone 版畫面擷取與操作

和 Android（Raspberry Pi）那套**完全分開**：不部署到裝置（`deploy.sh` 只打包 `bin triglav farms templates`），
不 import `triglav`，`triglav`/`farms` 也不 import 這裡。只在本機用 podman 跑。

## 連線方式

iPhone 用 USB 接在 macOS 主機上。主機跑 `usbmux-tcp`，把 usbmuxd socket 轉到 TCP 27015。
本機（Lima VM）與 container 裡都用：

    export USBMUXD_SOCKET_ADDRESS=192.168.5.2:27015   # Lima host gateway (host.lima.internal)

- 不要在本機/container 啟動 usbmuxd；用的是主機的 usbmuxd 與它的配對紀錄
- 裝置：iPhone 13（`iPhone14,5`），iOS 27.2.1，開發者模式已開
- iOS 17+ 的 `idevicescreenshot`（libimobiledevice 的 screenshotr）**不能用**（`Invalid service`）。
  要用 pymobiledevice3：免 root 的 userspace RSD tunnel + personalized Developer Disk Image + DVT screenshot
- DDI 在手機重開機後會消失；`screen.py` 每次建立連線都會自動掛載（已掛載就略過），
  DDI 快取在 named volume `pmd3-home`（`/root/.local/share/pymobiledevice3`）
- 一開始想用 AirPlay 接收端（UxPlay）截圖，但本機是 Lima VM（user-mode NAT，`eth0` 192.168.5.15），
  iPhone 的 mDNS/AirPlay 到不了，所以改走 USB

## 檔案

```
ios/Containerfile   python:3.12-slim + pymobiledevice3（版本固定，升級前先驗證）
ios/screen.py       shot（單張截圖）/ serve（保持 tunnel 與 WDA，HTTP 提供截圖、tap、swipe、path、錄製）
ios/device.py       刷法用：screenshot（換成 720x1522）、tap/hold/swipe、tap_ui（Android 720x1522 座標）
ios/login.py        重新登入：共用的 triglav/login.py + tap_ui（與 Android 同一份點位與等待）
ios/remote.html     網頁遙控（serve 的 GET /）：看畫面、點擊/拖曳、錄製路徑
ios/route.py        重播網頁遙控錄的路徑檔（只用標準函式庫，本機直接跑）
ios/esp32.py        觸發 ESP32 藍牙輸入（iPhone「切換控制」錄的腳本）
ios/one_chest.py    只看一個寶箱物品的刷法（1f、2f）共用的一輪：登入 → ESP32 腳本 → 截圖等物品資訊、等靜止 → triglav/one_chest.read
ios/want.py         想要的物品清單（iPhone 帳號專用；判斷規則在 triglav/wanted.py，經 TRIGLAV_WANT 載入）
ios/farms/1f/       1F 寶箱刷法（ESP32 走路 + 截圖 OCR，只找 Leather Vest of Ved'miak）
ios/farms/2f/       2F 寶箱刷法（同 1f，只找 Bearded Axe of Ved'miak）
ios/farms/14f/      14F 兩個寶箱找 UHA 戒指零件等（ESP32 腳本 a 去、b 回 15F 存檔；a/b 已改錄成 uw7，要重錄）
ios/farms/uw7/      uw7（ESP32 腳本 a 去、b 回；其餘直接跑 Android 的 farms/uw7）
ios/farms/gl1/      gl1（不用 ESP32：走路都是寫死的按住，直接跑 Android 的 farms/gl1）
ios/wda-mac.md      Mac 端安裝 WebDriverAgent 的交接文件（免費帳號每 7 天要在 Mac 重簽）
ios/kube.yaml       podman kube play 用的 Pod（triglav-ios），127.0.0.1:8090
ios/pod.sh          建 image + kube play；shot / tap / swipe / get / play / logs / stop
```

## 使用

    ./ios/pod.sh                  # podman build + podman kube play --replace ios/kube.yaml
    ./ios/pod.sh shot out.png     # = curl -o out.png http://127.0.0.1:8090/screen.png
    ./ios/pod.sh tap X Y [ms]     # 按住 ms（預設 50）
    ./ios/pod.sh swipe X1 Y1 X2 Y2 [ms]   # 拖曳（預設 300 ms）
    ./ios/pod.sh get NAME         # 網頁遙控錄的路徑 -> ios/routes/NAME.route（並列出內容）
    ./ios/pod.sh play NAME [FIRST [LAST]]   # 重播（= python3 -m ios.route play ...）
    ./ios/pod.sh logs [行數]
    ./ios/pod.sh stop             # podman kube down

- `GET /screen.png`：目前畫面 PNG（直向 1170x2532、16-bit RGB；`cv2.imread` 預設會轉成 8-bit BGR）。
  第一張要建 tunnel 約 0.6 s，之後約 0.25 s。失敗時會重連一次，還是失敗回 503（內容是錯誤訊息）
- `GET /tap?x=&y=[&ms=]`、`GET /swipe?x1=&y1=&x2=&y2=[&ms=]`：座標是**截圖像素**（1170x2532），
  程式依 WDA 視窗大小（390x844 points）自動換算（3 px/point）。用 WDA 的 W3C actions（touch pointer），
  Unity 畫面也有效（已驗證：點暫停鈕 (1095, 165) 出現暫停選單，點 Resume (585, 1305) 回到遊戲）。
  第一次操作要啟動 WDA runner 約 3 s，之後一次約 0.45 s。參數錯回 400
- WDA runner（`WDA_RUNNER`，在 [kube.yaml](kube.yaml)）由 pod 以 XCUITest 啟動並一直開著，不需要 Mac 跑 `xcodebuild test`
- `GET /path?p=MS,X,Y;MS,X,Y;...`：單指依序經過各點（MS 是從按下起算）。WDA 處理每個點約多 50 ms，
  推測是播放前的前處理（手勢本身時間不變），所以點不要太密（網頁遙控每 80 ms 取一點）
- **WDA 只用在固定點位的點擊**（登入、選單、暫停這類單下、彼此間隔夠的操作）。**不能拿來重播錄製路徑**
  （2026-12-24/25 試過把 Android 的錄製換算過來播，已放棄，程式已刪；之後改用 ESP32 藍牙輸入，在 iPhone 上用「切換控制」錄製腳本）。原因（實測）：
  - 一下一個 request：每下慢 0.5–1 s 而且不固定（收下點到泡泡、第二個寶箱沒開）；request 之間的延遲在寶箱旁可能讓角色死掉
  - 包成一個 request：**WDA 只在有手指按著時保留時間**，手指都離開的空檔會被擠掉（3.5 s 的點擊 0.75 s 播完；
    舊的 `/wda/touch/perform` 這版沒有，404）。用另一根手指按住愛心填空檔可以在 14F 跑通，但很脆弱：
    手指放開好幾秒後再按下只按在第一個點、不滑動；放開 50 ms 就按下一下會被當成同一個觸控（點寶箱變成滑動）；
    暫停選單時按下的愛心在 Resume 後變成「往愛心走」；兩根手指同時按下時，遊戲有時把愛心當成走路的觸控
  - **不能按在螢幕邊緣**：按住上緣會拉下通知中心、右上角（有其他手指按著時連點一下也會）拉出控制中心
- **不要自動點擊保持喚醒（keepalive）**：它的點擊會打亂正在進行的操作（回程與開寶箱曾每輪失敗，關掉就正常），已刪除。
  手機 30 秒自動鎖定（公司機不能改），**使用者自己解鎖、確認遊戲在前景後才跑**；自動解鎖（密碼）也已刪除
- 截圖（DVT）與觸控（WDA）分兩把鎖：觸控進行中照樣約 0.16 s 一張，不會互相擋住
- `GET /health`：`ok`
- `GET /state`：`screen_on`、前景 App、錄製中的觸控數
- 重開 pod（`./ios/pod.sh`）後連線 + 啟動 WDA 約 2–3 s
- 不開 pod 只拍一張：`podman run --rm -e USBMUXD_SOCKET_ADDRESS=192.168.5.2:27015 -v pmd3-home:/root -v /tmp:/out localhost/triglav-ios python -m ios.screen shot /out/ios.png`
- 改了 `screen.py` 要重跑 `./ios/pod.sh`（程式是 COPY 進 image 的）

## 與 Android 共用（720x1522 版面）

Android 設成 `wm size 720x1522`（使用者要求，還原：`wm size reset` = 720x1920）後，畫面長寬比與 iPhone 扣掉
Top Screen Margin（58 px）的區域相同，量到：

- **UI**：iPhone = Android × 1170/720，y 再 +58（上下 UI、選單、對話框、存檔列表都 ±1 px）→ `ios.device.ui()` / `tap_ui()`
- **遊戲世界**：同樣 × 1170/720，y +135（兩邊角色站同一處時再精確量一次）

所以共用的程式（例如 [triglav/login.py](../triglav/login.py)）只寫 Android 720x1522 座標，iPhone 版 import 它並傳入 `tap_ui`。
`ios.device.screenshot()` 把 iPhone 截圖切掉上方 58 px 再縮成 720x1522，`triglav/vision` 直接用（物品資訊用
`item_info.ANDROID_1522`，OCR 已驗證）；原尺寸用 `raw_screenshot()`。

重新登入（[triglav/login.py](../triglav/login.py)，任何樓層都一樣）兩邊共用同一份：`./ios/run.sh ios.login [SLOT]`（已驗證：存檔 2 回到 1F、關掉活動彈出框）。
兩邊都要有兩個存檔，存檔列表的排法才一樣。iPhone 目前（2026-12-25）存檔 1「Lock30」在 30F，存檔 2「Lock30Kills0」在 15F（14f 用這個）。
刷法放 `ios/farms/<刷法>/`，走路用 ESP32（下一節）。

想要的物品清單和 Android 分開（兩個帳號角色不同）：[ios/want.py](want.py)，`./ios/run.sh` 設 `TRIGLAV_WANT=ios.want` 讓 [triglav/wanted.py](../triglav/wanted.py) 用它。

## ESP32 藍牙輸入與刷法

在 iPhone 上用「切換控制」錄製腳本，ESP32 以藍牙觸發。[esp32.py](esp32.py)：`esp32.once("a")`
POST `once a` 到 `http://192.168.1.125/api/cmd`（`ESP32_URL` 可改），立刻回 `sent a`，腳本接著在 iPhone 上播。
Basic auth 從 `ESP32_AUTH=user:password` 或 `ios/esp32.auth`（一行 `user:password`，已加入 .gitignore，不要 commit）讀。
單獨觸發：`python3 -m ios.esp32 a`。

- 腳本 `a` 原本是 1F（走到寶箱、開寶箱、點開物品資訊、關掉、暫停；+8.6–9.2 s 物品資訊開著約 0.3 s、+10 s 暫停），
  **2026-12-25 已改錄成 14F**（下面），所以 1f 刷法（`SCRIPT = "a"`）要重錄 1F 腳本、換字母才能再跑
- 腳本 `a`（14F）：從登入後的 15F 起點 → 14F（+1.9 s）→ 兩個寶箱各點泡泡、物品資訊、收下 → 暫停（約 +20.2 s）。
  錢的泡泡（金幣）約 +16.6、+18.8 s 出現，約 0.6 s 後點掉；物品資訊只開約 0.4 s（約 2 張截圖）
- 腳本 `b`（14F 回程）：從 `a` 結束的狀態（暫停）Resume → 走回 15F（約 +9.7 s，遊戲在 15F 存檔）。結尾**不暫停**
- **2026-12-26 `a`、`b` 已改錄成 uw7**（下面），所以 14f 刷法（`WALK = "a"`、`EXIT = "b"`）也要重錄、換字母才能再跑
- **2026-12-26 `a` 已改錄成 2F**（2f 刷法用；uw7 的 `a` 要重錄、換字母才能再跑）：存檔 2 登入後 → 走到 2F 寶箱、開寶箱、點開物品資訊、關掉、暫停（同 1f 的 `a`）
- 腳本 `a`（uw7 去程，舊）：uw7 入口 → 繞過法陣到房間後面金幣堆（+0.4 s 開始走，約 +6–7 s 停下）
- 腳本 `b`（uw7 回程）：金幣堆下方 → 繞開法陣走出去、再進入 uw7 回到入口（約 +9.3 s 停下）
- 刷法 [farms/uw7](farms/uw7/__main__.py)：`./ios/run.sh uw7 [N]`（`--slot S` 可給但不用：**不登入**，登入不會在 uw7 附近）。
  起始/結束：遊戲中、站在 uw7 入口（不是暫停選單）。直接跑 [Android uw7](../farms/uw7/AGENTS.md) 的程式（`farms.uw7.__main__.run`），
  只把它和 `triglav.actions`/`triglav.loot` 的裝置操作換成 iPhone（`screenshot`、`tap_ui`/`hold_ui`/`swipe_ui`；
  錄製路徑換成 ESP32 `a`/`b`，觸發後等鏡頭先動、再連續 2 s 不動（`actions.camera_shift`）才算播完），範本路徑改絕對路徑，
  遊戲世界的座標（`actions.CHAR`、`CHEST_ROI`、`ENTRANCE_AT`、`PILE_HOME`）y +46（`WORLD_DY`，用入口範本量：iPhone (100, 476)、Android (100, 430)；
  走回金幣堆停在 pile (277–280, 475–477)，與換算的 (281, 474) 相符）。任何錯誤（還有物品欄滿）：存 `uw7_fail.png`、按暫停、停止。
  `touch ios/out/uw7.stop` 跑完這輪停止。2026-12-26 驗證：連續 3 輪成功（boss 約 1.5–2 分鐘死、每輪開 3–5 個寶箱、Kills 0、`b` 回到入口 0.90–0.91）
- 刷法 [farms/gl1](farms/gl1/__main__.py)：`./ios/run.sh gl1 [N] [--kills-ok] [--xp XP]`（存檔 1 的 Lock30 有 Kills，要加 `--kills-ok`：照樣讀 Kills 但不會因此停止；它能打 3 藍 1 紅，用 `--xp 368`），起始/結束與流程同 [Android gl1](../farms/gl1/AGENTS.md)（Gilbeez 的交易畫面開著）。
  gl1 沒有錄製路徑（走路都是寫死的按住，WDA 一個 request 按住整段，沒有空檔的問題），所以不用 ESP32：直接跑 `farms.gl1.__main__.main`，
  把它和 `triglav.actions`/`shop`/`potion` 的裝置操作換成 iPhone（`screenshot`、`check`、`tap_ui`/`hold_ui`/`swipe_ui`），範本路徑改絕對路徑，
  遊戲世界的座標同 uw7 y +46（`WORLD_DY`：`actions.CHAR`、`CHEST_ROI`；按住 Gilbeez (600, 297)、回屋 (210, 511)；
  出門 (218, 1049) 保持從角色出發的方向、y 不往下移以免靠近愛心那排）。物品欄格子、細節、賣出、上鎖這些 UI 座標不變。
  失敗與 Android 一樣只存 `gl1_fail.png` 停止（不按暫停）。`touch ios/out/gl1.stop` 賣完這輪停止。
  2026-12-26：截圖判斷已驗證（交易畫面、11 格佔用 / 3 格沒上鎖）；走路的點位還沒在 iPhone 上跑過
- 刷法 [farms/14f](farms/14f/__main__.py)：`./ios/run.sh 14f [N] [--slot S] [--exit-test]`（S 預設 2），目標與限制同
  [Android 14f](../farms/14f/AGENTS.md)（UHA 零件數量與圖示比對在 [triglav/uha.py](../triglav/uha.py)，兩邊共用）。起始：暫停選單開著。
  每輪共用登入只做到選存檔（`login.relogin(..., start=False)`：暫停選單 → Quit → OK → 存檔 S）→ 觸發 `a`
  （**2026-12-26 起 `a` 的錄製包含按 Start 與點掉每日活動**，之後才是 15F → 14F 開寶箱、暫停）→ 等 15 s（`SHOT_DELAY`，那時已在 14F；成功時 +8 s 就讀到 14）再一直截圖：
  每張數背包的 UHA 零件，取第一個物品資訊之前各零件看到的最多數量（存 `14f_inventory.png`），留下 `overlay_open` 的（間隔 > 1 s 算下一個寶箱）
  **選存檔後馬上觸發 `a` 常失敗**：活動彈出框比 `a` 錄的愛心晚出現，一直開著、把走路吃掉（`a` 結束後才關掉，還在 15F 暫停）。
  原因還不確定。2026-12-26 試過：`a` 期間完全不截圖、關掉 WDA runner 與 tunnel 都還是會失敗；WDA runner 剛啟動時 4/4 失敗；
  選存檔後在角色畫面等 15 s 再觸發也沒用（先是 4 輪都成功，之後又變成上一輪成功（在 14F 暫停）→ 失敗、上一輪失敗（在 15F 暫停）→ 成功，交替出現），已拿掉。
  所以第一張截圖左上還讀到 15 就算 `a` 失敗（存 `14f_walkfail.png`），等 `a` 播完暫停（約 +19.4 s）再重來這一輪（不停止、不算進 N；留在 15F 重來不影響任何東西）
  → 畫面靜止 1 s（+15 s 之後；2026-12-26 量到（從觸發 `a` 起）泡泡 +16.2、+18.0、暫停 +19.0–19.3，那幾輪兩個寶箱都是錢，
  還沒量到物品資訊的時間；不到兩個物品資訊時把 +14 s 之後的截圖存成 `14f_win<+秒>.jpg`）→ 只有名稱是已知物品（`items.type_of`）的才算物品資訊（15F→14F 的載入畫面、切換控制的灰色圓圈畫面
  都會被 `overlay_open` 誤判，存成 `14f_skipN.png`），OCR → `uha.wanted`（只要 UHA 零件與 Darkthorn）就觸發 `b`，等左上讀到 15、2 s 存檔、點暫停。
  數到的加上這輪存下的零件各 2 個就停止。不到兩個物品資訊就記 `14f gold?`。2026-12-25 驗證：找到 "UHA" Ring Jewel、`b` 回 15F 存檔，下一輪背包數到 JEWEL 1
- 刷法 [farms/1f](farms/1f/__main__.py)：`./ios/run.sh 1f [N] [--slot S]`（S 預設 2）。起始/結束：暫停選單開著。
  每輪共用登入（`paused=True`）→ 觸發 `a` → 一直截圖（約 0.2 s 一張）直到 `item_info.overlay_open`（存 `1f_chest.png`），
  再等畫面靜止 1 s（暫停選單的畫面差 0.0；站著不動 0.1–0.2）→ OCR → 是 Leather Vest of Ved'miak（[farms/1f](../farms/1f/AGENTS.md) 的 `want`，不用 wanted.py）就停止。
  15 s 內沒看到物品資訊記 `1f gold?`。`touch ios/out/1f.stop` 跑完這輪停止。2026-12-25 驗證：第 1 輪就找到 Leather Vest of Ved'miak
- 第一次測試時，觸發後約 4 s 截圖連線（DVT + WDA）斷掉，約 85 s 後才重連（當時同時有一個 `/state` 卡了 110 s），之後沒有再發生。
  刷法遇到截圖失敗會記錄並繼續截，25 s 內畫面沒靜止就停止並存 `1f_fail.png`
- 1f、2f 共用 [one_chest.py](one_chest.py)（+ [triglav/one_chest.py](../triglav/one_chest.py)），只差腳本字母與物品判斷
- 刷法 [farms/2f](farms/2f/__main__.py)：`./ios/run.sh 2f [N] [--slot S]`（S 預設 2），流程同 1f（腳本 `a`、檔名 `2f.*`），
  只找 Bearded Axe of Ved'miak（[farms/2f](../farms/2f/AGENTS.md) 的 `want`，不用 wanted.py）。
  2026-12-26 量到（觸發後、`screenshot()` 回傳時間）：泡泡 +8.97、物品資訊 +9.07–9.23（開著不到 0.4 s，只截到 1 張）、暫停 +10.0；
  走路中 `overlay_open` 也會誤判（+3.4、+3.7、+6.5，切換控制的灰色圓圈），所以每個刷法給物品資訊的時間窗 `ITEM_AT`
  （2f `(8.0, 10.5)`、1f `(7.5, 10.5)`），窗外的不算；窗內再挑名稱是已知物品的。被打時畫面閃紅，名稱讀不出來，改用
  `item_info.flashed`（最暗通道 Otsu）再讀一次（用閃紅的截圖離線驗證）。都沒有就記 `2f gold?`，時間窗內的截圖存成 `2f_win<+秒>.png`
  （可能是錢，也可能物品資訊剛好落在兩張截圖之間）。2026-12-26 驗證 9 輪：每輪物品資訊都在 +9.04–9.10 截到（Leather Vest of Ved'miak、Bearded Axe of Volos、Small Shield、Dagger of Volos…）；
  `gold?` 2 輪，其中一輪看 `2f_win*` 是寶箱根本沒開（沒有泡泡），不是截圖錯過
`ios/run.sh` 一定要 `--restart no`：加入 pod 的 container 會繼承 pod 的 restartPolicy Always，跑完會一直重跑（曾因此連續重新登入、多個測試同時操作）。
臨時的測試程式也一律用 `./ios/run.sh 模組`（例如把 `x.py` 放在 `ios/out/`，`./ios/run.sh x`），**不要**直接 `podman run --pod triglav-ios`（2026-12-25 因此一直重複點暫停、愛心）。

## 網頁遙控與錄製（備用）

瀏覽器開 `http://127.0.0.1:8090/`（Lima 會把 VM 的 127.0.0.1 port 轉到 Mac）。畫面一直更新（每張約 0.25 s），
在畫面上點擊/拖曳，**放開滑鼠後**整個手勢才送到 iPhone（WDA 一次播放整個手勢，不能邊拖邊送）。

- 錄製：「start recording」→ 操作 →「stop + save」（名稱）存到 pod 的 `/root/routes/NAME.route`（`pmd3-home` volume），
  再 `./ios/pod.sh get NAME` 拿回 `ios/routes/`。透過 HTTP 送的 tap/swipe/path 都會錄
- 格式：一行一個觸控 `SECONDS MS,X,Y;...`（SECONDS 是從開始錄製到 pod 收到這個觸控）。
  重播照同樣的時間點送出，所以錄製與重播的延遲一致
- 錄製時的時間包含「放開才送出」的延遲：重播的是 iPhone 上實際發生的，不是滑鼠的時間

## 尚未處理

- 遊戲 bundle id `com.SmokymonkeyS.Triglav`
