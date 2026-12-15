# triglav（共用工具）

各刷法共用的 Python package。改這裡的程式、或新增刷法要用到截圖判斷/共用動作時讀這份。根目錄 [AGENTS.md](../AGENTS.md) 有執行方式與慣例。

## 模組

| 模組 | 內容 |
|---|---|
| [device.py](../android/device.py) | `screenshot()`（raw `screencap`，約 0.2 s；PNG 要 0.5 s）、`tap`、`hold`（`input swipe` 同點）、`swipe`、`pause`、`check(what, fn)`（截圖 → `fn(img)` → 記錄結果）、`save_screenshot` |
| [log.py](log.py) | `set_file`、`step`、`log`：`HH:MM:SS.mmm [步驟] 動作` 輸出到 stderr 和 log 檔 |
| [files.py](files.py) | 寫檔一律走這裡，新檔會 chown 給 Termux 使用者；`items_log()` 附加到 `items.log` |
| [loop.py](loop.py) | 長時間迴圈用：`pidfile`、`stop_requested`、`catch_signals`（HUP/INT/TERM 變成 `Interrupted` 例外，正在跑的 `input` 會被砍掉） |
| [actions.py](actions.py) | 共用座標與動作：`nearest_chest`、`leave_shop`、`open_stats`/`close_stats`（側邊資訊欄）、`read_xp`（開面板讀到連續兩次相同的 XP 再關）、`wait_xp`（面板開著等 XP 連續 2 次 ≥ 目標再關，逾時回 None、面板留著（逾時那一刻剛讀到目標的話，照樣再讀到確認為止）；超過 `most`（怪物全死的 XP）的讀值當誤讀不算，曾把 963 讀成 9263）：uw7、gl1 用 XP 增加量判斷怪物死光；`read_kills`（26f 下樓前用）、`check_no_kills`（Kills 不是 0 就 `PanelError`、面板留著；uw7 用）；`wait_still`（每 1 s 比一次 `motion.changed`，連續 5 次 ≤ `still`（預設 `motion.STILL`）；`on_frame(img)` 每張截圖都呼叫，26f/gl4 用來看血量）：26f、gl4 判斷沒有怪物在動；`chests`（畫面上所有寶箱，離角色近的在前） |
| [loot.py](loot.py) | 開寶箱並處理物品（uw7、26f、gl4、gl1、comet）：`open_chest`（按住寶箱 1000 ms → 等圓框 → `handle_item`）、`handle_item`（想要的或讀不到名稱**收下並馬上上鎖**（長按新出現的那格，[slots.py](slots.py)）；沒空格時 `delete_for_room`：從最後一格往前找沒上鎖的格子（藥水圖示的格子不開），細節的名稱讀得到、不是藥水、不是想要的（`judge(名稱, 說明)`）、不是 `protect` 的就刪掉，再點圓框重新打開同一個物品收下；都刪不了才 `InventoryFull`（`.name` 是物品名稱，物品資訊留著）。其他丟掉、丟不掉留著；`keep_others=True` 時其他物品有空格就收下（之後賣掉），沒有就丟掉——**不再留最後一格**給想要的物品。`judge` 可換掉 `wanted.judge`（comet `--ticket-any`）；`protect(name)`：刷法自己要用的物品，不上鎖也不刪（26f 給 NPC 的 Gift Box、香蕉類：上鎖的可能換不了）；`delete=False`：不刪（comet：Ticket 要遇到背包滿才會換掉 Disk #7）。gl1 用 `handle_item(keep_others=True)`，2027-01-02 實測背包滿時 Push Button 刪掉 Fatty Championship Ticket 後收下、上鎖）、`free_slots`；`open_chests`（26f、gl4：重複「等畫面靜止 → 開最近的寶箱」到沒有寶箱；`wait_still` 逾時還在動時，HP ≥ `HP_FULL`（98%）就當作靜止繼續，不滿就點愛心（`login.HEART`）再等一次逾時，無限重複；`HpWatch` 當 `on_frame`，血量連續低於門檻丟 `LowHp`；`max_dist` 只開離起點多少 px 內的寶箱，起點現在在畫面哪裡用 `actions.camera_offset`（phaseCorrelate 比對第一張截圖）算；每開一個前從截圖重新數物品欄空格，不靠加減：錢不佔格、途中喝掉的藥水會空出一格；每次等到靜止後 log 那張截圖看到的所有寶箱：`chests (start at (x, y), max N px): (x, y) 分數 距離px in|out ...`，沒有就 `none`；`make_room(img)` 在有寶箱要開但沒空格時呼叫，回傳 True 就重數，gl4、26f 用來喝藥水騰位置；`spare(img)` 回傳還能騰出的格數，傳給 `handle_item`，也傳給 `open_chest`：不是 `keep_others` 時，有 spare 就不會因為最後一格被填滿而丟 `InventoryFull`、停止開寶箱） |
| [potion.py](potion.py) | 物品欄的回血藥水（gl4、26f；gl1 只用 `drink_for_room`）：`slots(img)` 找 Potion（回 100）、Greater Potion（回 200），用 `inventory.icon_slots` 比對 guide 圖示 [templates/potion.png](../templates/potion.png)（`guide/img/x01_144.png`）、[templates/greater_potion.png](../templates/greater_potion.png)（`x01_143.png`）。實測真的 Potion 格：形狀 0.84、顏色差 2；同一格 Greater Potion 圖示 0.37 / 22、Poison（`x01_145`，絕對不能喝）0.65 / 46，靠顏色排除（Greater Potion 還沒在真的格子實測過）。`Watch` 是 `open_chests` 的 `on_frame`（取代 `loot.HpWatch`）：HP 低於門檻馬上喝（先喝 Greater Potion），`max_drinks` 限制一輪幾瓶，`cooldown` 秒內不再喝（只 log），沒有藥水時連續 `reads` 次才丟 `LowHp`；items.log `<tag> HP N%: potion`。`drink_for_room` / `MakeRoom` 喝一瓶（先喝 Potion）騰出一格，2 s 內那格沒空就回傳 False；items.log `<tag> inventory full: potion` |
| [shop.py](shop.py) | 商店賣東西（gl1、gl4）：`sell(tag, keep=None)` 等交易畫面（最多 5 s）→ 沒上鎖的每格開細節，想要的上鎖、其他賣掉、讀不到名稱不賣；名稱有 Potion 的不上鎖也不賣（上鎖的藥水不能喝）；`keep(img)` 回傳的格子不碰（gl1、gl4 的藥水，`potion.slots`），回傳（賣出數, 空格數） |
| [login.py](login.py) | 寫死點位與間隔的重新登入（不截圖），Android 與 iPhone 共用：`relogin(tap, slot)`；暫停 → Quit → OK → 存檔 `SLOTS[slot]`（兩邊都有兩個存檔，列表排法才一樣）→ Start → 等 4.6 s → 點愛心（有活動彈窗就關掉，沒有也不會動）。座標是 **Android `wm size 720x1522`** 的 input 座標；iPhone 用 `ios.device.tap_ui` 換算。`sh android/bin/tg android.login [SLOT]`、`./ios/run.sh ios.login [SLOT]` |
| [one_chest.py](one_chest.py) | 只看一個寶箱物品的刷法（1f、2f）共用迴圈：`read(img, farm, want)`（物品資訊沒開記 `<刷法> gold?`，否則 OCR、記 `<刷法> seen`，`want(name, desc)` 為真就回傳名稱）、`play_round`（Android：重新登入 → 播錄製路徑，`chests` 指定的觸控放開後截圖）、`run`、`main(farm, round_, ...)`（`[N] [--slot S]`、`<刷法>.stop/.log/.pid`）；`read(..., flash=True)` 用 `item_info.flashed`（被打閃紅的畫面：最暗通道 Otsu 讀名稱與說明）；iPhone 版的一輪在 [ios/one_chest.py](../ios/one_chest.py) |
| [chests.py](chests.py) | 通用開箱流程（OCR 名稱 + 共用物品清單） |
| [wanted.py](wanted.py) | 所有刷法共用的物品判斷 `judge(name, desc)` → `(要不要, 原因, 讀不出)`（`wanted(name, desc)` 只回傳要不要）、`note_unreadable(...)`；清單 Android、iPhone 各一份（[android/want.py](../android/want.py)、[ios/want.py](../ios/want.py)），見下面「想要的物品」 |
| [slots.py](slots.py) | 背包格子的細節畫面（長按格子；地圖上也能開，寶箱物品資訊開著時也行）：`Slots(hold, tap, screenshot, save, tag)` 的 `open`（名稱、鎖）、`lock`、`delete`（上鎖的要 `unlock=True`）、`delete_unless(slot, keep)`、`close`。鎖、垃圾桶、關閉都先確認細節開著、名稱對才按（細節沒開時會讓角色走動、垃圾桶旁是閃電鈕）。comet（Ticket 換 Disk #7）、`loot.handle_item`（想要的上鎖、沒空格時刪沒上鎖的）用。量測見 [comet](../farms/comet/AGENTS.md)「背包格子的細節畫面」 |
| [uha.py](uha.py) | 14F 的 UHA 戒指零件（Android 14f、iPhone 14f 共用）：`count(img)` 用 `inventory.icon_slots` 數背包裡的 [templates/ring_base.png](../templates/ring_base.png)（4 種 Base 共用）、[templates/uha_jewel.png](../templates/uha_jewel.png)，`NEED` 各 2 個；`wanted(name)`：14f 只要的物品（`WANT_NAMES`：UHA、DARKTHORN，不用 wanted.py）；`have_enough_of(name, have)`；`readable(img, layout)` / `readable_frame(frames, layout)` 挑名稱讀得出來的物品資訊截圖（被打時畫面閃紅讀不出來）。iPhone 實測：背包 1 個 UHA Jewel 數到 1 |
| [items.py](items.py) | 物品名稱（OCR）→ 類型（Axe、Sword、Dagger、Shield、Armor…）：`type_of(name)`，查 [item_types.tsv](item_types.tsv)（約 1500 個名稱，每個名稱只對應一種類型）；開頭的類別圖示雜字（`X Katar`）會略過。`label(color, name)` 是 `items.log` 統一的物品格式 `[顏色] (類型) 名稱`（查不到是 `?`），名稱用 `clean(name)` 去掉圖示雜字（`4 Portal` → `Portal`；查不到的名稱原樣保留），只影響 log，判斷 `wanted` 仍用 OCR 原文。所有 `items.log` 的物品行都是 `<刷法> <動作> [顏色] (類型) 名稱`，動作：`take`、`discard`、`left`（留在寶箱）、`full, left`、`seen`（14f/1f 錄製路徑只看不操作）、`lock`、`sell`。表從攻略資料產生：`python3 triglav/items.py build guide/data.json`（本機，`guide/extract.py` 之後）。數值型的類型是旗標組合（例如 `Butter Knife` = NoStorage + Dagger），依 `guide/app.js` 的 `ITEM_FLAGS` 解 |
| [touch2input.py](../android/touch2input.py) | 觸控面板座標 → `input` 座標 |
| [buzzer.py](../android/buzzer.py) | 蜂鳴器（**被動式**：直流只會在開關時「滴」一下，要用方波驅動；+ 接 pin 40 = GPIO21、− 接 pin 34 = GND；sysfs `/sys/class/gpio`，編號 = `pinctrl-rp1` 的 base 569 + 21 = 590）。軟體 PWM，頻率 100–5000 Hz 存在 `buzzer.hz`（預設 1 kHz；1–4 kHz 都聽得到），音量 0–100 = 占空比 0–50 %，存在 `buzzer.volume`（響著時每秒重讀這兩個）。`android/bin/tg` 跑刷法前 `off`、刷法結束（任何原因）後 `on`：背景程序（`buzzer.pid`）一直響，直到下個刷法開始或 `./android/buzzer.sh quiet`。`sh android/bin/tg android.buzzer on\|off\|test [秒]\|volume [0-100]`；失敗只印到 stderr，不影響刷法。直接接 GPIO 電流不夠（接上後讀回 0），聲音偏小，要大聲得加 NPN 電晶體 |
| [macro.py](../android/macro.py) | 錄製/重播使用者的觸控：直接讀寫觸控面板的 `/dev/input/eventN`（Goodix，目前 event2），時間、滑動、多指都照原樣；面板原始座標，不用換算旋轉。`record FILE`（Ctrl+C 停）、`play FILE [FIRST [LAST]]`（只播第 FIRST–LAST 次觸控）、`show FILE`（列出每次觸控與 `input` 座標）；`play(on_release={編號: fn})` 在該次觸控放開時於背景執行 fn（例如截圖）；中斷時會放開還按著的手指。檔案每行 `秒 type code value` |
| [web.py](../android/web.py) | 裝置上的網頁（`http://192.168.1.200:8080/`，Python 標準函式庫 `http.server`，root 執行，**沒有認證**）：蜂鳴器關閉/測試/音量/頻率、螢幕亮度（只有 0 / 1 / 35 % 三個按鈕，`BRIGHTNESS_LEVELS`；同 `brightness.sh`，`cmd display set-brightness --unit percentage`）、選 log 每 2 s 更新（`/api/log?name=&n=`）、執行刷法（`sh android/bin/tg <刷法>` 背景啟動，**不部署**；選單預設最近寫過 log 的刷法；已有刷法在跑就拒絕）、本輪後停止（建 `<刷法>.stop`）/ 立即中斷（TERM）、截圖（`/screen.png`）。由 `./android/web.sh` 背景啟動（`web.pid`、輸出到 `web.out`） |
| [vision/](vision/) | 截圖判斷，函式輸入 BGR 圖（720x1920）回傳結果 |

每個 vision 模組都能單獨執行來測試（`--image F` 改分析檔案）：`sh android/bin/tg triglav.vision.floor`

## 影像辨識原則

- 範本比對：`cv2.matchTemplate(..., TM_CCOEFF_NORMED)` + 抑制鄰近點（NMS）。範本必須從同解析度的 `screencap` 截圖裁出；純色/低變化區域不適合當範本。共用範本放 `templates/`，刷法專屬的放 `farms/<刷法>/templates/`
- 開發者選項的「指標位置」是開著的：畫面頂端有座標列、觸控會畫軌跡線，範本不要裁到這些區域
- OCR 一律先裁 ROI 並二值化成白底黑字；整片大範圍、有雜訊的區域丟給 tesseract 曾經卡住（`vision.ocr` 有 30 s timeout）
- 文字有顏色（白、稀有度淺藍、黃/紅數值）時用 BGR 最大通道二值化，不要用灰階

## vision 模組與量測值

- [template.py](vision/template.py)：`find(img, tpl, threshold, max_matches, roi, skip_red, nearest)` → `[(x, y, score)]`（中心點，可直接 tap）。CLI 參數和舊版 `find_template.py` 相同
  - `templates/chest.png`（48x42）：藍綠色關閉的寶箱，被角色擋住的也要算。完整寶箱 0.77–1.0、被擋住約 0.6、背景最高約 0.34；打開的寶箱不會命中。門檻 0.5
  - `skip_red`：寶箱下方是紅底（29F 的鑰匙寶箱）就略過。紅色比例：紅底約 0.30、其他 ≤ 0.04，門檻 0.15
- [floor.py](vision/floor.py)：左上角樓層（ROI y 30–100、x 10–110，只允許數字）→ int；換樓層途中短暫讀不到（None）。數字是白色，用最暗通道門檻 200 二值化，讀不到再用 180（最亮通道會讓背景混進來：15F 登入點數字後的金色柱頭讓 "15" 讀成 "5"；10F 數字背後的木板在 150 會變雜訊）
- [hp.py](vision/hp.py)：血條（物品欄上方、y 1226–1238 的紅條（720x1522））紅色像素比例 → %。滿血量到 99%
- [inventory.py](vision/inventory.py)：12 格物品欄中有物品的格子 `occupied_slots`、沒上鎖的格子 `unlocked_slots`，都回傳 `[(x, y)]`。空格 std ≤ 約 10、有物品 ≥ 約 63；鎖頭角落白點：上鎖約 340、物品圖案 ≤ 約 94。`vendor_open`：交易畫面下方有黃色 Gold 欄。`icon_slots(img, load_icon(遊戲圖示))`：顯示某個遊戲圖示（guide/img 的 32x32，格子裡放大 3 倍）的格子，形狀 + 中心顏色都要符合（量測見 [14f](../farms/14f/AGENTS.md)）；畫面變暗（暫停選單）時不準。720x1522 傳 `rows=ROWS_1522`（物品欄貼齊下緣，比 1920 高 398 px；CLI `--1522`），其他函式還是 1920 的 `ROWS`
- [stats.py](vision/stats.py)：側邊資訊欄（左緣 `|||` 把手往右滑開：`actions.open_stats`，`input swipe 15 701 500 701 100`（720x1522，把手 y 668–735）；放開不會收回，點面板 (360, 950) 才收回：`actions.close_stats`，角色不會走過去）。開著時即時更新。`value(img, "XP"|"Gold"|"Kills")` 整列 OCR（`XP 428`，y 998 / 1060 / 1122，720x1522；面板 y 1230 以下是物品欄），讀得到就代表面板開著（`is_open`）；滑開後 0.3 s 淡入中就讀得到。剛進樓層還在 loading 時滑動會被忽略；`open_stats` 沒開時用 `camera_shift`（phaseCorrelate 比較滑動前後的地圖，靜止約 0.5 px、別的畫面 inf）確認角色沒走動才重滑，最多 3 次
- [hp_bars.py](vision/hp_bars.py)：戰鬥中怪物頭上的血條，看整個遊戲區域（y 150–1450、全寬）同一列連續的長度。紅色或黃色（骷髏圖示）填色 ≥ 60 px 算有血條（`bool`）；灰色（空的部分）≥ 30 px 另外看 `grey_bar`，只有確定地圖沒有灰色的刷法才用。gl1 量測：沒有怪物時紅/黃 ≤ 約 10、灰 0；打鬥動畫會讓血條忽隱忽現。填色會隨血量變短，`measure` 在剩不到 60 px 時就看不到；要等血條「完全」消失用 `find`（填色後緊接灰色、合計 ≥ 80 px，或填色 ≥ 60 px，連續 ≥ 3 列）→ `[(x, y, 填色, 總寬)]`，量測見 [uw7](../farms/uw7/AGENTS.md)
- [motion.py](vision/motion.py)：`changed(a, b)` 兩張截圖之間地圖區域（720x1522：y 150–1050、x 60–720，扣掉角色 (290–420, 581–691) 的待機動畫）縮小 4 倍、模糊後亮度差 > 25 的比例。1 s 比一次 ≤ `STILL`（0.003）算靜止（`actions.wait_still`）。量測見 [26f](../farms/26f/AGENTS.md)；gl4 戰場有水面，用 0.007；`ignore` 可再排除畫面區域（gl4 排除打不死的怪物，見 [gl4](../farms/gl4/AGENTS.md)）；`sh android/bin/tg triglav.vision.motion [秒數 [間隔]]` 連續印出
- [loot_popup.py](vision/loot_popup.py)：下方內容物圓框 (360, 1135) 是否出現（720x1522）。上半弧亮度：圓框 254、物品資訊畫面約 90、地圖 ≤ 約 40，門檻 200。`icon` / `icon_differs`：比較圓框內圖示（同圖示約 0、鑰匙 vs Disk 約 77，門檻 20）
- [item_info.py](vision/item_info.py)：物品資訊畫面。`overlay_open` 先確認「收下」白色圓框（半徑 49–52）在、內容物圓框不在，才 OCR（地圖白線會被讀成亂碼；鑰匙的垃圾桶是灰的，不能用紅框判斷）。背包滿時「收下」圓框不是白的，所以內容物圓框被畫面均勻變暗成 80–110（1f、26f、uw7 實測 90–98；圓框 254；地圖 2–196 都有，Gilbeez 屋外 75–176，舊門檻 60–200 會把屋外地圖當成開著）也算開著。`rings` 回傳這些量測值（CLI 讀不到名稱時印出）。`name` 門檻 150、`description` 門檻 120。已驗證：`Disk #1`–`#9`、`29th Floor Key`（含說明）、`Deepblue Armor`（淺藍名稱 + 5 行屬性）
  - `name_color`：名稱顏色 = 稀有度，取名稱亮點（> 150）的 HSV 中位數：白色（普通）S 約 9；藍色（稀有）H 約 98、S 約 129；紫色（獨特）還沒量到，H 120–165 是猜的。其他顏色回傳 `?H/S`，看到就拿來校正。寶箱物品資訊畫面和交易畫面的細節都能用

## 寶箱與物品資訊畫面（遊戲行為）

- 鏡頭跟著角色，角色固定在畫面約 (360, 641)（`actions.CHAR`，720x1522；720x1920 時 (360, 840)），找寶箱直接以這點為中心
- 只找 ROI (60, 120)–(660, 1050) 內的寶箱：點最左邊（x≈30，`|||` 把手）遊戲不會反應，上下有 HUD
- 點寶箱，角色會走過去打開；約 3–4 秒後畫面下方 (360, 1135) 出現內容物圓框。圓框還沒出現就點 (360, 1135) 會變成點地圖讓角色走過去
- 點內容物顯示**物品資訊**畫面（背景變暗）：上方圖示（y 70–225）、名稱（y 245–320，開頭有類別圖示）、說明或屬性。下方按鈕：收下 (360, 1180)、丟掉 (613, 1180)，鑰匙這類不能丟的物品垃圾桶是灰的，點了沒反應
  - **注意**：(613, 1180) 在一般畫面是**閃電技能按鈕**，誤點會開啟技能（按鈕變大、左緣從 x≈609 變 x≈574），影響移動；再點 (660, 1580)（720x1920 量的）可關閉。只能在確認物品資訊畫面開著時才點垃圾桶
  - 不收也不丟：點空白處 (360, 800)（720x1522，`actions.EMPTY`，還沒實測）關閉畫面。`loot.close_info` 點之前會再截圖確認還開著（已經關了還點，角色會走過去；沒關時存 `<tag>_noclose.png`），物品留在寶箱裡（之後點已開的寶箱不會再出現）。內容物圓框不會消失，開下一個寶箱後圓框內圖示直接換成新內容物
  - **不要**用返回鍵（`keyevent 4`）關畫面：會跳出「Are you sure you want to quit?」，要點 Cancel (360, 1117)
- 開出錢時沒有物品資訊畫面，圓框直接消失；之後多點一下「收下」沒影響
- 賣東西（交易畫面開著時）：每格長按 1000 ms 開細節 → 點賣出 (360, 1175)，不用等就接下一格；800 ms 太短，細節還沒開就點賣出會關掉交易畫面。最後一格後等 0.2 s 再點返回 (52, 80)
  - 細節畫面：上方圖示、右邊鎖 (506, 200)、名稱和寶箱的物品資訊畫面同位置（y 245–320）。點鎖切換上鎖/解鎖，物品欄右下角的小鎖同步出現/消失；上鎖的物品賣出鍵是灰的。點 Gold 欄的「Gold」字 (100, 1188) 關閉細節（720x1522 商品列表一路到 Gold 欄，沒有空白處），交易畫面還開著
  - `item_info.detail_lock`：鎖身白點（細節開著約 800–875、關閉 84）判斷細節是否開著，鎖環右側白點（上鎖約 45、解鎖 0）判斷是否上鎖。`detail_name`：名稱 OCR，開頭類別圖示可能讀成雜字（`4 Puppet of Kupula`）。測試：`sh android/bin/tg triglav.vision.item_info --detail`

## 通用開箱流程 chests.py

`sh android/bin/tg triglav.chests [MAX，預設 20]`：找最近寶箱 → 點擊 → 等圓框（最多 12 秒）→ 點內容物 → OCR 名稱與說明 → 想要的收下、其他丟掉 → 確認畫面關閉，重複到畫面上沒有寶箱或達到上限。開始時若已有內容物在等，會先處理它。只處理畫面上看得到的寶箱，不會移動鏡頭

- 每個物品輸出 `take|discard|skip [顏色] <名稱>`（錢是 `gold`）到 stdout；`items.log` 記 `chests take|discard|left [顏色] (類型) <名稱>`（錢是 `chests gold`）；進度在 stderr
- 用共用的 [wanted.py](wanted.py) 決定：想要的收下，其他丟掉（舊的 `discard.txt` 已棄用）。垃圾桶沒反應（鑰匙）就改成 skip，留在寶箱裡
- 在 29F 會自動略過紅底的鑰匙寶箱
- 連續 3 次點寶箱都沒出現內容物、辨識不到名稱、或按鈕後畫面沒關就停止並 exit 1，截圖存成 `last_fail.png`

## 想要的物品 wanted.py

所有刷法（uw7、26f、gl1、gl4、`triglav.chests`；1f 例外，只要 Leather Vest of Ved'miak，見 [farms/1f](../farms/1f/AGENTS.md)；14f 例外，只要 UHA 零件與 Darkthorn，見 [uha.py](uha.py)；2f 例外，只要 Bearded Axe of Ved'miak，見 [farms/2f](../farms/2f/AGENTS.md)）都用 [wanted.py](wanted.py) 決定物品要不要。清單（`BEST`、`WANT_NAMES`、`HAVE_NAMES`、`UNUSABLE`）**每個平台一份**，兩邊帳號的角色不同、已經打到的東西也不同：
Android 用 [android/want.py](../android/want.py)（改完 `./android/deploy.sh`，之後啟動的刷法生效），iPhone 用 [ios/want.py](../ios/want.py)。
`triglav` 不 import `android`/`ios`：清單模組由環境變數 `TRIGLAV_WANT` 指定（`android/bin/tg` 設 `android.want`、`./ios/run.sh` 設 `ios.want`），第一次呼叫 `wanted()` 才載入（只用 `words()` 的不需要），沒設就報錯。
同一平台的所有刷法共用那一份，刷法裡不要再放自己的清單。各刷法對「想要」的處理不同（uw7、26f 收下、其他丟；gl1 上鎖不賣；gl4 收下、賣的時候上鎖），見各自的 AGENTS.md

- 裝備看部位與屬性值：`BEST` 是各部位（物品類型：Axe、Armor、Helm、Gloves、Boots、Mantle、Ring…）目前身上最好的屬性，例如 `{"Axe": {"Damage Reflection": 70}}`；**所有**屬性都**嚴格**比它好（數字：大於；`("<", n)`：小於，用在越低越好的屬性）才要，不看名稱。沒列的部位不靠屬性收。拿到更好的要自己改數字（戒指可戴兩個，也是自己決定什麼時候改）
- 名稱規則：`WANT_NAMES` 是「名稱的單字或連續單字 → 屬性條件」，`{}` = 名稱符合就要（非裝備：Ticket、Banana、Puppet…），有屬性 = 名稱符合且屬性都比它好才要（例如 `"STINGER TAIL": {"Damage Reflection": 50}`）
- `HAVE_NAMES`（比對方式同 `WANT_NAMES`）只擋名稱規則，不擋 `BEST`：同名但屬性更好的裝備還是要。物品類型在 `UNUSABLE`（Sword、Dagger、Shield：角色是斧頭專精）一律不要
- 屬性從說明逐行讀：`<屬性> <數值>[ %| sec]`（`Damage Reflection 80 %`、`Special Attack -2 sec`），範圍 `Attack Damage 28~38` 取上限；屬性名稱要整行開頭完全相同（`Vitality` 不會讀到 `Vitality on Hit 3`，句子裡提到的 Damage Reflection 也不算）。沒有那一行 = 沒有該屬性（不要）
- **讀不出**：需要的屬性那一行在但數值讀不出（`Damage Reflection ieee: 40:0,`、`T~8`）、說明整段空白、或名稱查不到類型而說明有數字 → 當成不要，但記 log、items.log（`<刷法> unreadable ...`）並存截圖 `unreadable/<時間>_<刷法>.png`（不覆蓋，留著改善 OCR 用）。名稱讀不出則同以前，當成想要
- 比對前標點變空格、轉大寫（`Ved'miak` = `VED MIAK`），開頭類別圖示雜字（`4 Splendid Helm`）不影響
- 類型用名稱查遊戲資料（[items.py](items.py)），名稱不一定看得出類型：`Katar`、`Chilanum`、`Butterfly Sword` 是 Dagger，`Claymore`、`Spatha` 是 Sword，`Frying Pan` 是 Shield；查不到的名稱才看名稱裡有沒有 sword/dagger/shield
- 測試：`sh $D/android/bin/tg triglav.wanted "名稱" ["說明"]`（iPhone：`./ios/run.sh triglav.wanted "名稱" ["說明"]`；說明裡的 `\n` 當換行）印出 True/False、類型和原因（例如 `False Axe Axe: Damage Reflection 65 <= 70`）
