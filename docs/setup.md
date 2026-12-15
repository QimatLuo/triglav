# 新 VM 設定（給 agent 照做）

在新的本機 VM `git clone` 本 repo 之後，照下面步驟把環境設定好。
**帳號密碼、金鑰一律用 ask_user 請使用者提供，不要寫進 git、不要印出來。** 每一步做完都要驗證。

## 0. 先問使用者

用一個 ask_user 表單一次問完（都可以略過，略過的步驟就跳過）：

| 欄位 | 用途 |
|---|---|
| ESP32 帳密（`user:password`） | iPhone 走路（`ios/esp32.py`）；寫進 `ios/esp32.auth` |
| SSH 金鑰怎麼處理：「使用者自己把舊金鑰複製到 `~/.ssh/`」或「產生新金鑰，再由使用者加到 Pi」 | 連 Raspberry Pi（`root@192.168.1.200`） |
| git `user.name` / `user.email` | commit、`guide/publish.sh` 推 gh-pages |
| 這台是不是 Mac 上的 Lima VM（是 → usbmuxd 位址 `192.168.5.2:27015`；不是 → 請使用者給 Mac 的 IP） | iPhone 截圖 |
| 要不要 guide 網站資料 | 見步驟 5 |

## 1. 工具

需要 `git`、`ssh`、`curl`、`python3`（只用標準函式庫，`ios/route.py` 在本機直接跑）、`podman`（iPhone 與逆向工具都在 container 裡跑）。
缺的用系統套件管理員裝（需要密碼就用 `sudo -A`）。

## 2. 連 Raspberry Pi（Android）

- 舊金鑰：等使用者放好 `~/.ssh/id_ed25519`，`chmod 600`
- 新金鑰：`ssh-keygen -t ed25519 -N '' -f ~/.ssh/id_ed25519`，把 `~/.ssh/id_ed25519.pub` 的內容給使用者，
  請他從舊 VM（或任何已能登入的機器）加到 Pi 的 `/data/ssh/authorized_keys`（`sshd_config` 的 `AuthorizedKeysFile`）：
  `ssh root@192.168.1.200 'cat >> /data/ssh/authorized_keys' < id_ed25519.pub`
- 驗證：`timeout 15 ssh -o StrictHostKeyChecking=accept-new root@192.168.1.200 id < /dev/null` 要印出 `uid=0`
- 裝置上的程式不用搬；之後第一次 `./android/run.sh <刷法>` 會自動部署。裝置重開機或要用網頁就跑 `./android/web.sh`，
  驗證 `curl -sf http://192.168.1.200:8080/ >/dev/null`

## 3. git

```sh
git config --global user.name  "<name>"
git config --global user.email "<email>"
```

推送權限（`git push` 到 `QimatLuo/triglav`）依使用者選的方式設定（SSH 金鑰加到 GitHub，或 `gh auth login`）。
驗證：`git ls-remote origin >/dev/null`；要推 gh-pages 的話再請使用者確認 push 權限。

## 4. iPhone（見 [ios/AGENTS.md](../ios/AGENTS.md)）

1. ESP32 帳密：`printf '%s\n' '<user:password>' > ios/esp32.auth && chmod 600 ios/esp32.auth`（已在 `.gitignore`）
2. 不是 Lima VM 的話，把 [ios/kube.yaml](../ios/kube.yaml) 的 `USBMUXD_SOCKET_ADDRESS` 改成使用者給的位址
   （ios/AGENTS.md 裡的範例指令也一起改）；Mac 上要先跑 `usbmux-tcp`（轉到 TCP 27015）與 WebDriverAgent（[ios/wda-mac.md](../ios/wda-mac.md)）
3. `./ios/pod.sh`：建 image `localhost/triglav-ios` 並啟動 pod；named volume `pmd3-home` 會自動建立（DDI 快取第一次連線時下載）
4. 驗證：`./ios/pod.sh shot /tmp/ios.png` 有產生截圖（失敗看 `./ios/pod.sh logs`）；
   ESP32 只驗證連得到：`curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 http://192.168.1.125/`。
   **不要**用 `python3 -m ios.esp32 <腳本>` 測試，會讓角色走動
5. 跑刷法前先照 AGENTS.md 慣例告訴使用者需要的起始位置，確認後才跑

## 5. guide 網站（選用，見 [guide/AGENTS.md](../guide/AGENTS.md)）

`guide/data.json` 與 `guide/img/` 不在 main。只要看/重新發佈現有資料，從 gh-pages 取回：

```sh
git fetch origin gh-pages
git archive origin/gh-pages data.json img | tar -x -C guide
```

要重新從 APK 擷取（換版本）才需要逆向工作目錄 `<RE>` 與相關 image（`triglav-re`、`triglav-ghidra` 等），
照 guide/AGENTS.md 從 Pi 拉 APK 重建；或請使用者從舊 VM 複製 `<RE>` 目錄過來。

## 6. 完成

回報每一步的驗證結果，以及被略過、需要使用者自己處理的項目。
