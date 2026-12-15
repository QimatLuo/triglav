# Mac 端工作：安裝 WebDriverAgent 到 iPhone

給能操作這台 Mac 的 agent。目的是讓 Linux VM（Lima，透過 Mac 轉出的 usbmuxd）用 WebDriverAgent（WDA）
點擊 / 滑動 iPhone 上的遊戲。

**只有「編譯 + 簽章 + 安裝」要在 Mac 上做**（需要 Xcode 與 Apple ID 簽章）。啟動 runner、送 tap/swipe
都由 VM 端用 pymobiledevice3 處理（`pymobiledevice3 developer wda ... --xctrunner <bundle id>`），
Mac 這邊**不用**讓 `xcodebuild test` 一直跑著。

**已完成（2026-12-24）**：runner `com.luoq.WebDriverAgentRunner.xctrunner` 已安裝，VM 端驗證可用。
過期時只要在 Mac 跑重簽腳本，bundle id 不要改（VM 的 `ios/kube.yaml` 寫死了它）。

## 現況（不要改動）

- iPhone 13（`iPhone14,5`），iOS 27.2.1，UDID `00008110-00016DA434D0401E`，USB 接在這台 Mac，開發者模式已開
- Mac 上跑著 `usbmux-tcp`，把 usbmuxd 轉到 TCP 27015 給 Lima VM 用。**不要停掉、不要重啟 usbmuxd**，
  也不要刪除 `/var/db/lockdown` 的配對紀錄
- 目標遊戲：`com.SmokymonkeyS.Triglav`（Unity），已安裝

## 步驟

1. **Xcode**：要有支援 iOS 27.2 的 Xcode（`xcodebuild -version`；`xcrun devicectl list devices` 看得到這支 iPhone
   且狀態可用）。版本不夠就更新 Xcode，裝好後跑一次 `sudo xcodebuild -runFirstLaunch`
2. **Apple ID**：Xcode → Settings → Accounts 登入。記下 Team ID（`security find-identity -v -p codesigning`
   或 Xcode 帳號頁），並確認是**免費帳號（Personal Team）還是付費開發者帳號**
3. **取得 WDA**：
   ```sh
   git clone --depth 1 https://github.com/appium/WebDriverAgent.git ~/WebDriverAgent
   ```
4. **改 bundle id 並簽章**：免費帳號不能用 `com.facebook.*`，要改成自己的唯一前綴，例如
   `<反向網域>.WebDriverAgentRunner`（以下用 `$BID` 代表）。用 xcodebuild 參數覆寫即可，不必改專案檔：
   ```sh
   cd ~/WebDriverAgent
   xcodebuild build-for-testing \
     -project WebDriverAgent.xcodeproj -scheme WebDriverAgentRunner \
     -destination 'id=00008110-00016DA434D0401E' \
     -derivedDataPath ~/WebDriverAgent/build \
     -allowProvisioningUpdates \
     DEVELOPMENT_TEAM=<TEAM_ID> CODE_SIGN_STYLE=Automatic \
     PRODUCT_BUNDLE_IDENTIFIER=$BID
   ```
   簽章錯誤時，可以用 Xcode 打開專案，在 WebDriverAgentRunner / WebDriverAgentLib target 的
   Signing & Capabilities 選 Team、改 bundle id，讓 Xcode 自動產生 provisioning profile 後再跑一次
5. **安裝**：
   ```sh
   xcrun devicectl device install app --device 00008110-00016DA434D0401E \
     ~/WebDriverAgent/build/Build/Products/Debug-iphoneos/WebDriverAgentRunner-Runner.app
   ```
6. **信任開發者**（免費帳號第一次需要，要人在 iPhone 上按）：設定 → 一般 → VPN 與裝置管理 →
   開發者 App → 信任。請使用者操作
7. **確認 WDA 能跑起來**（確認完就停掉）：
   ```sh
   xcodebuild test-without-building \
     -xctestrun ~/WebDriverAgent/build/Build/Products/*.xctestrun \
     -destination 'id=00008110-00016DA434D0401E'
   ```
   log 出現 `ServerURLHere->http://<ip>:8100<-ServerURLHere` 就是成功；Ctrl-C 結束
8. **runner 的實際 bundle id**：
   ```sh
   xcrun devicectl device info apps --device 00008110-00016DA434D0401E | grep -i webdriver
   ```
   通常是 `$BID.xctrunner`

## 重簽腳本（免費帳號每 7 天過期）

把步驟 4、5 寫成 `~/WebDriverAgent/resign.sh`（固定 Team ID 與 `$BID`，結束時印出 profile 到期日），
之後過期只要跑它一次。付費帳號是一年。

## 完成後回報給 VM 端

- runner bundle id（例如 `xxx.WebDriverAgentRunner.xctrunner`）
- 免費或付費帳號，以及 provisioning profile 的到期日
- Xcode 版本
- `resign.sh` 的路徑
- 遇到的問題（例如需要使用者在 iPhone 上按的地方）

VM 端會用下面的指令驗證（不需要在 Mac 上跑）：
```sh
pymobiledevice3 developer wda status --xctrunner <runner bundle id>
```
