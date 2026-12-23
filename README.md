# HP EliteBook 830 G8 — OpenCore Hackintosh (macOS Sequoia)

Konfigurasi EFI **OpenCore 1.0.8** dan panduan *post-install* untuk **HP EliteBook 830 G8** (Intel Generasi ke-11 Tiger Lake-LP) pada **macOS Sequoia 15.8.3**.

---

## Spesifikasi Hardware

| Komponen | Detail / Model |
| --- | --- |
| **Laptop** | HP EliteBook 830 G8 |
| **Prosesor (CPU)** | Intel Core i5-1145G7 (Tiger Lake-LP, 4 Core / 8 Thread, hingga 4.4 GHz) |
| **Grafis (iGPU)** | Intel Iris Xe Graphics (`8086:9A49`, 80 EU, 1536 MB VRAM, Metal 2) |
| **Layar** | 13.3" FHD IPS 1920×1080 @ 60 Hz (eDP, 30-Bit Color) |
| **Audio** | Realtek ALC285 (`layout-id = 21`) + Intel Smart Sound DSP (`8086:A0C8` 4-Mic PDM Array) |
| **Wi-Fi & Bluetooth** | Intel Wi-Fi 6 AX201 CNVi (`8086:A0F0` / `8087:0026`) |
| **Kamera (Webcam)** | HP HD Camera + IR (`04F2:B6BF`, Chicony UVC 1.50) |
| **Sensor Sidik Jari** | Synaptics Prometheus Match-in-Sensor (`06CB:00DF`) |
| **SSD NVMe** | KIOXIA KXG6AZNV256G 256 GB PCIe Gen3 x4 (TRIM Aktif) |
| **Port** | 2× Thunderbolt 4 / USB4 Type-C, 2× USB-A 3.2 Gen 1, 1× HDMI 2.0, Jack Audio Kombo 3.5 mm |
| **SMBIOS** | `MacBookPro16,2` |

---

## Fitur yang Berfungsi

- **Akselerasi Grafis Penuh (Metal 2, OpenGL & OpenCL)**: QE/CI berjalan mulus menggunakan [`XePlus 0.0.5`](https://github.com/tsuchinaka/XePlus) (fork `WhateverXe` dengan `-wex-tgl-edp-keep` untuk transisi eDP saat boot dan manajemen daya/fence Tiger Lake) + [`WhateverXe-Graphics 0.4.6`](https://github.com/b00t0x/WhateverXe-Graphics) + [`AMFIAnchor 0.1.2`](https://github.com/b00t0x/AMFIAnchor).
- **Hardware Video Decoding (H.264 & HEVC)**: Pemutaran video 1080p60 lancar melalui `AppleIntelTGLGraphicsVADriver.bundle`.
- **Speaker Internal & Jack Headset 3.5 mm**: Output stereo bersih tanpa duplikasi perangkat + *auto-switch* ke headphone/mic melalui `AppleALC` (`layout-id = 21`).
- **Mikrofon Internal (4-Mic Array)**: Berfungsi jernih melalui [`TGLDmic 0.5.0`](https://github.com/labrouss/TGLDmic) (firmware Intel Smart Sound Technology SOF DSP + *plug-in* Core Audio HAL).
- **Sensor Fingerprint (Ala Touch ID)**: Buka Lock Screen, persetujuan dialog Admin macOS, dan otorisasi `sudo` Terminal menggunakan [`RidgeKey 1.1.1`](https://github.com/labrouss/RidgeKey) (`06CB:00DF`, aman berdampingan dengan Windows Hello).
- **Modern Standby Sleep (`S0ix` Deep Idle)**: Residensi hemat daya `PC10` & `SLP_S0` mencapai ~98–99% melalui [`S0ixStandby 0.10.14`](https://github.com/labrouss/S0ixStandby) (`-s0ixd3 -s0ixishpm s0ixishdelay=240 -s0ixhdapm s0ixhdapg=0 -s0ixacnortc`) + `SSDT-DEEPIDLE.aml` (bangun menggunakan tombol Power).
- **Wi-Fi Native & Bluetooth**: Menu Wi-Fi bawaan macOS (mendukung WPA3 & deteksi Hotspot iPhone) dan Bluetooth LE melalui [`ForbiddenItlwm 0.7.0-beta.4`](https://github.com/retropineaple/ForbiddenItlwm) + `IntelBluetoothFirmware 2.5.0` + `BlueToolFixup 2.7.3`.
- **Kamera Internal UVC 1.50**: Berfungsi normal di FaceTime, Photo Booth, Zoom, dan browser menggunakan `RealtekUVCFix 0.1.3`.
- **Thunderbolt 4 / USB4 Type-C (Kedua Port)**: Mendukung *hot-plug* & *cold-plug* PCIe tunneling (termasuk adaptor LAN 2.5G/10G & dock) serta USB3/USB2 melalui `SSDT-TBT4.aml` + `USBMap.kext`.
- **Manajemen Daya & Suhu CPU**: Dikonfigurasi menggunakan `CPUFriendDataProvider.kext` (*idle floor* `400 MHz`, profil EPP seimbang) + `CpuTscSync 1.1.2`.
- **Keyboard, Tombol Brightness, Trackpad Presisi & Indikator Baterai**: Seluruh gestur *multi-touch* macOS (`VoodooI2C` + `VoodooPS2`) dan pembacaan persentase/siklus baterai akurat (`ECEnabler` + `SMCBatteryManager`).

---

## Keterbatasan (*Known Issues*)

- **Display Output via USB-C (DP Alt Mode)**: Output HDMI/DisplayPort melalui port USB-C Type-C belum didukung oleh driver framebuffer Tiger Lake di macOS (gunakan port **HDMI bawaan** laptop untuk monitor eksternal).
- **Hardware Decoding VP9 & AV1**: `AppleIntelTGLGraphics` di `VideoToolbox` hanya mendukung akselerasi hardware **H.264** dan **HEVC**. Di Safari, YouTube otomatis berjalan di H.264 (maks 1080p); untuk resolusi 1440p/4K gunakan browser berbasis Chromium atau Firefox (decoding via CPU).
- **AirDrop**: Dinonaktifkan (`BTLEAdvFixup` & `-itlawdloff` dilepas) demi menjaga kecepatan maksimal Wi-Fi dan kestabilan audio Bluetooth.

---

## Pengaturan BIOS

Masuk ke menu HP BIOS Setup (tekan `F10` saat menyalakan laptop) dan sesuaikan pengaturan berikut:

1. **Security → Secure Boot Configuration**: **Disable** *Secure Boot*.
2. **Advanced → Boot Options**: **Disable** *Fast Boot*.
3. **Advanced → System Options**: **Enable** *Virtualization Technology (VTx)*, dan **Disable** *VTd* *(wajib Disable: menyalakan `VTd` di BIOS HP mengaktifkan Pre-boot DMA Protection pada IOMMU iGPU sehingga akselerasi Metal terblokir dan VRAM turun jadi 7 MB)*.
4. **Advanced → Built-In Device Options**: Atur *Video Memory Size* ke **64 MB**, **128 MB**, atau **256 MB** *(jangan pilih **512 MB** karena menggeser peta memori UEFI di bawah 4 GB dan memicu layar larangan `support.apple.com/mac/startup`)*.
5. **Advanced → Port Options**: Atur *Thunderbolt Security Level* ke **PCIe and DisplayPort - No Security**.

---

## Penting Sebelum Booting: Generate SMBIOS Sendiri!

Seluruh nomor seri pribadi pada bagian `PlatformInfo -> Generic` di `EFI/OC/config.plist` sudah dikosongkan menggunakan *placeholder*. Sebelum login ke iCloud / Apple ID, buat serial unik untuk model **`MacBookPro16,2`** menggunakan [GenSMBIOS](https://github.com/corpnewt/GenSMBIOS) atau [OCAuxiliaryTools](https://github.com/ic005k/OCAuxiliaryTools):

- `MLB` (*Board Serial*)
- `SystemSerialNumber` (*Serial Number*)
- `SystemUUID` (*SmUUID*)
- `ROM` (*6-byte MAC Address*)

> **Catatan:** Biarkan nilai `csr-active-config` tetap `03080000` (`0x803`) karena diperlukan agar paket `WhateverXe-Graphics` di `/Library/GPUBundles` dapat dimuat ke AuxKC.

---

## Langkah Post-Install (Wajib Setelah Instalasi macOS)

### 1. Instal Akselerasi Grafis Intel Iris Xe (`WhateverXe-Graphics`)
Unduh dan instal **`WhateverXe-Graphics-0.4.6.pkg`** dari halaman rilis [b00t0x/WhateverXe-Graphics](https://github.com/b00t0x/WhateverXe-Graphics/releases), kemudian **Restart** laptop.

### 2. Instal Plug-in Mikrofon Internal (`TGLDmic`)
1. Unduh dan instal **`TGLDmic-0.5.0.pkg`** dari rilis [labrouss/TGLDmic](https://github.com/labrouss/TGLDmic/releases/tag/v0.5.0).
2. Pasang skrip *boot-check* yang disertakan di folder `Tools/` agar `coreaudiod` selalu mendeteksi `TGLDmic.driver` secara otomatis setelah inisialisasi DSP 10 detik saat *cold boot* di macOS Sequoia:
   ```bash
   sudo cp Tools/tgldmic-bootcheck.sh /Library/Audio/Plug-Ins/HAL/tgldmic-bootcheck.sh
   sudo chown root:wheel /Library/Audio/Plug-Ins/HAL/tgldmic-bootcheck.sh
   sudo chmod 755 /Library/Audio/Plug-Ins/HAL/tgldmic-bootcheck.sh
   sudo cp Tools/com.labrouss.tgldmic.bootcheck.plist /Library/LaunchDaemons/com.labrouss.tgldmic.bootcheck.plist
   sudo chown root:wheel /Library/LaunchDaemons/com.labrouss.tgldmic.bootcheck.plist
   sudo chmod 644 /Library/LaunchDaemons/com.labrouss.tgldmic.bootcheck.plist
   sudo launchctl bootstrap system /Library/LaunchDaemons/com.labrouss.tgldmic.bootcheck.plist
   ```
3. Buka **System Settings → Sound → Input**, lalu pilih **Internal Microphone (TGLDmic)**.

### 3. Aktifkan Sensor Fingerprint Synaptics (`RidgeKey`)
1. Unduh dan instal **`RidgeKey-1.1.1.pkg`** (atau versi terbaru) dari halaman rilis [labrouss/RidgeKey](https://github.com/labrouss/RidgeKey/releases/latest).
2. Pasang skrip *auto-recovery* `ridgekey-bootcheck` di folder `Tools/` untuk mencegah balapan waktu (*race condition*) inisialisasi USB `06CB:00DF` saat *cold boot*:
   ```bash
   sudo cp Tools/ridgekey-bootcheck.sh /usr/local/ridgekey/bin/ridgekey-bootcheck.sh
   sudo chown root:wheel /usr/local/ridgekey/bin/ridgekey-bootcheck.sh
   sudo chmod 755 /usr/local/ridgekey/bin/ridgekey-bootcheck.sh
   sudo cp Tools/io.github.labrouss.ridgekey.bootcheck.plist /Library/LaunchDaemons/io.github.labrouss.ridgekey.bootcheck.plist
   sudo chown root:wheel /Library/LaunchDaemons/io.github.labrouss.ridgekey.bootcheck.plist
   sudo chmod 644 /Library/LaunchDaemons/io.github.labrouss.ridgekey.bootcheck.plist
   sudo launchctl bootstrap system /Library/LaunchDaemons/io.github.labrouss.ridgekey.bootcheck.plist
   ```
3. Buka aplikasi **RidgeKey** di `/Applications` → masuk ke menu **Fingerprints → Enroll…** dan daftarkan sidik jari (8 kali sentuhan).
4. Untuk fitur buka **Lock Screen**, simpan password login di tab **Lock Screen** pada aplikasi RidgeKey, lalu izinkan **RidgeKey Agent** di **System Settings → Privacy & Security → Accessibility**. Fitur persetujuan pop-up **Admin Dialogs** dan **`sudo` Terminal** juga bisa diaktifkan langsung dari aplikasi.

### 4. Pengaturan Daya (`pmset`) & Stabilitas Idle
Nonaktifkan *display-only sleep* (`displaysleep 0`) agar tugas *background* macOS yang menahan sistem tetap bangun tidak mematikan panel layar eDP sendirian tanpa masuk ke mode sleep `S0ix` penuh:
```bash
sudo pmset -a displaysleep 0 hibernatemode 0 standby 0 autopoweroff 0 powernap 0 proximitywake 0 tcpkeepalive 0 womp 0
sudo pmset -c sleep 0
sudo pmset -b sleep 15
```
Saat meninggalkan laptop, cukup **tutup layar (lid)** atau klik **Apple Menu → Sleep** untuk masuk ke mode hemat daya `S0ix` penuh (~99.6% residensi). Kamu juga bisa mengecek statistik `S0ix` kapan saja menggunakan skrip `bash Tools/s0ix-status.sh`.

### 5. Optimasi YouTube 1080p60 di Safari (Hardware H.264)
Nonaktifkan dekoder VP9 berbasis CPU di Safari agar YouTube otomatis menyajikan codec `avc1` (H.264) yang diakselerasi penuh oleh hardware iGPU:
```bash
SAFARI_PLIST="$HOME/Library/Containers/com.apple.Safari/Data/Library/Preferences/com.apple.Safari.plist"
defaults write "$SAFARI_PLIST" WebKitVP9DecoderEnabled -bool false
defaults write "$SAFARI_PLIST" WebKitAlternateWebMPlayerEnabled -bool false
defaults write "$SAFARI_PLIST" "WebKitPreferences.vp9DecoderEnabled" -bool false
```

### 6. Sinkronisasi Jam Dual-Boot dengan Windows (Opsional)
Jika menggunakan *dual-boot* dengan Windows, jalankan perintah ini satu kali di **Command Prompt Windows (Run as Administrator)** agar jam BIOS tidak selisih 7 jam saat berpindah OS:
```cmd
reg add "HKLM\System\CurrentControlSet\Control\TimeZoneInformation" /v RealTimeIsUniversal /t REG_DWORD /d 1 /f
```

### 7. Cek & Update Kext Otomatis (TUI)
Gunakan **`Tools/KextUpdater.command`** (atau jalankan `python3 Tools/kext-updater-tui.py`) untuk memilih folder EFI dan mengecek/memperbarui kext langsung dari rilis GitHub (backup otomatis disimpan di `~/EFI-Backups/`).

---

## Kredit & Terima Kasih

- [Acidanthera](https://github.com/acidanthera) — OpenCore, Lilu, VirtualSMC, AppleALC, VoodooPS2, CpuTscSync, NVMeFix, RestrictEvents
- [b00t0x](https://github.com/b00t0x) — WhateverXe, WhateverXe-Graphics, AMFIAnchor
- [tsuchinaka](https://github.com/tsuchinaka) — XePlus (fork WhateverXe)
- [labrouss](https://github.com/labrouss) — S0ixStandby, TGLDmic, RidgeKey, dan riset seri HP EliteBook G8 (`SSDT-TBT4`, `USBMap`)
- [VoodooI2C](https://github.com/VoodooI2C/VoodooI2C) — Dukungan Precision I2C Touchpad
- [OpenIntelWireless](https://github.com/OpenIntelWireless) & kontributor komunitas — Stack Wi-Fi & Bluetooth Intel
