# Termux 環境與套件

只有要安裝或修復 Termux 套件時才需要讀這份。平常執行腳本請用 `android/bin/tg`（見根目錄 AGENTS.md）。

裝置上的 Termux（`com.termux`，uid `10127` / `u0_a127`）提供 **Python 3.13**、**tesseract 5.5.2**（只有 `eng` 語言資料，在 `$PREFIX/share/tessdata`，使用者表示不需要中文）、**OpenCV 4.13.0**、**numpy 2.4.4**。

## 以 Termux 使用者執行（安裝套件時）

裝套件、用 pip 一定要用 Termux 使用者，不要用 root（否則 Termux 目錄裡會出現 root 擁有的檔案，之後 Termux 無法更新它們）。必須帶上補充群組 3003(inet)，否則沒有網路（DNS 失敗，pkg/pip 無法下載）：

```sh
T=/data/data/com.termux/files
su 10127,10127,3003,9997,20127,50127 /system/bin/env HOME=$T/home PREFIX=$T/usr \
  PATH=$T/usr/bin:/system/bin LD_PRELOAD=$T/usr/lib/libtermux-exec.so \
  TMPDIR=$T/usr/tmp LANG=en_US.UTF-8 \
  $T/usr/bin/bash -c '<command>'
```

- AOSP 的 `su` 語法是 `su <uid>[,<gid>,<group>...] <command...>`，**不支援 `-c`**
- 安裝套件前要先徵求使用者同意。`pkg install` 建議加上 `-y -o Dpkg::Options::=--force-confold`，避免互動式提示

## 套件庫的注意事項

裝置上的 Termux 是 **Google Play 版**（`googleplay.2026.10.09`，`targetSdk=37`，套件庫 `termux.net` / `x11-packages.termux.net`，keyring 只有 `termux-packages.gpg`）：

- **不要**把套件來源換成官方 F-Droid 版鏡像（`packages-cf.termux.dev` 等）：簽章金鑰不同、套件不相容
- 已啟用 `x11-repo`（OpenCV 在這裡）。這個套件庫有幾個打包問題，安裝 OpenCV 時已手動繞過：
  - `qt6-qt5compat` 依賴的 `qt6-shadertools` 不在套件索引中，已安裝本地空殼套件 `qt6-shadertools 6.11.1+dummy`（無檔案）；上游發佈 `qt6-qtshadertools` 後可直接被取代
  - `qt6-qtbase` 漏列 `dbus` 相依，已手動安裝 `dbus`
  - `xdg-utils` 的 postinst 會用 `cpan` 安裝 `File::MimeInfo`，但在 Play 版下 CPAN 會把 `cpan` 當成 perl 而失敗；已用 `perl $PREFIX/bin/cpan -Ti ...` 手動裝好 `File::MimeInfo` 等 Perl 模組。另外安裝了 `gzip`（toybox 版 gzip 會讓 CPAN 解壓失敗）
  - `python-opencv-python`（`opencv-python` 的 Recommends）的 postinst 會用 pip 從原始碼編譯 `opencv-contrib-python`（數小時），已移除並以 `$PREFIX/etc/apt/preferences.d/no-python-opencv-python`（Pin-Priority -1）禁止再安裝；`cv2` 由 `opencv-python` deb 提供，不需要它
- 用 `apt-get install -f` / `dpkg --configure -a` 前留意是否會觸發上述 postinst
- 備案：也可以在本機執行 OCR/影像辨識，用 `ssh root@192.168.1.200 screencap -p > shot.png` 把截圖傳回來處理（本機目前沒有 tesseract/OpenCV）
