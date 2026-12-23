#!/bin/zsh
# Auto-checker & updater untuk kext OpenCore di /Volumes/EFI-MAC/EFI/OC/Kexts
# Menggunakan GitHub redirect & expanded_assets agar tidak terkena rate limit API.
# Pemakaian:
#   ./update-kexts.sh           -> Cek & tanya sebelum update
#   ./update-kexts.sh --check   -> Hanya cek versi (dry-run)
#   ./update-kexts.sh --yes     -> Cek & langsung update otomatis jika ada versi baru

set -u
autoload -Uz is-at-least

KEXT_DIR="${KEXT_DIR:-/Volumes/EFI-MAC/EFI/OC/Kexts}"
BACKUP_ROOT="$HOME/EFI-Backups/Kexts-$(date +%Y%m%d-%H%M%S)"
MODE="prompt"

for arg in "$@"; do
  case "$arg" in
    --check|-c) MODE="check" ;;
    --yes|-y)   MODE="yes" ;;
  esac
done

if [[ ! -d "$KEXT_DIR" ]]; then
  echo "Error: Folder $KEXT_DIR tidak ditemukan. Pastikan partisi EFI-MAC sudah di-mount."
  exit 1
fi

# Format: "NamaKext.kext|owner/repo|pola_asset_zip"
KEXT_MAP=(
  "Lilu.kext|acidanthera/Lilu|Lilu-.*-RELEASE\.zip"
  "VirtualSMC.kext|acidanthera/VirtualSMC|VirtualSMC-.*-RELEASE\.zip"
  "SMCProcessor.kext|acidanthera/VirtualSMC|VirtualSMC-.*-RELEASE\.zip"
  "SMCBatteryManager.kext|acidanthera/VirtualSMC|VirtualSMC-.*-RELEASE\.zip"
  "AppleALC.kext|acidanthera/AppleALC|AppleALC-.*-RELEASE\.zip"
  "RestrictEvents.kext|acidanthera/RestrictEvents|RestrictEvents-.*-RELEASE\.zip"
  "NVMeFix.kext|acidanthera/NVMeFix|NVMeFix-.*-RELEASE\.zip"
  "BrightnessKeys.kext|acidanthera/BrightnessKeys|BrightnessKeys-.*-RELEASE\.zip"
  "CPUFriend.kext|acidanthera/CPUFriend|CPUFriend-.*-RELEASE\.zip"
  "CpuTscSync.kext|acidanthera/CpuTscSync|CpuTscSync-.*-RELEASE\.zip"
  "VoodooPS2Controller.kext|acidanthera/VoodooPS2|VoodooPS2Controller-.*-RELEASE\.zip"
  "BlueToolFixup.kext|acidanthera/BrcmPatchRAM|BrcmPatchRAM-.*-RELEASE\.zip"
  "VoodooI2C.kext|VoodooI2C/VoodooI2C|VoodooI2C-.*\.zip"
  "IntelBluetoothFirmware.kext|OpenIntelWireless/IntelBluetoothFirmware|IntelBluetoothFirmware-.*\.zip"
  "WhateverXe.kext|b00t0x/WhateverXe|WhateverXe-.*-RELEASE\.zip"
  "XePlus.kext|tsuchinaka/XePlus|XePlus-.*-RELEASE\.zip"
  "AMFIAnchor.kext|b00t0x/AMFIAnchor|AMFIAnchor-.*-Release\.zip"
  "S0ixStandby.kext|labrouss/S0ixStandby|S0ixStandby-.*-Release\.zip"
  "DeepIdleInputWake.kext|labrouss/S0ixStandby|DeepIdleInputWake-.*-Release\.zip"
  "TGLDmic.kext|labrouss/TGLDmic|TGLDmic-.*-Release\.zip"
  "SimpleHDA.kext|laobamac/SimpleHDA|SimpleHDA-.*-RELEASE\.zip"
  "RealtekUVCFix.kext|trungkiengrxer/RealtekUVCFix|RealtekUVCFix-.*-Release\.zip"
  "ForbiddenItlwm.kext|retropineaple/ForbiddenItlwm|ForbiddenItlwm.*\.zip"
)

typeset -A REPO_TAG_CACHE
typeset -a UPDATES_FOUND

normalize_ver() {
  local v="$1"
  v="${v#v}"
  v="${v%%-*}"
  echo "$v"
}

get_latest_tag() {
  local repo="$1"
  if [[ -n "${REPO_TAG_CACHE[$repo]+x}" ]]; then
    echo "${REPO_TAG_CACHE[$repo]}"
    return
  fi
  local loc
  loc=$(curl -sI -m 10 "https://github.com/$repo/releases/latest" | grep -i '^location:' | tr -d '\r')
  local tag="${loc##*/}"
  REPO_TAG_CACHE[$repo]="$tag"
  echo "$tag"
}

echo "Memeriksa kext di: $KEXT_DIR"
echo "------------------------------------------------------------"

for entry in "${KEXT_MAP[@]}"; do
  IFS='|' read -r kext repo pattern <<< "$entry"
  local_plist="$KEXT_DIR/$kext/Contents/Info.plist"
  if [[ ! -f "$local_plist" ]]; then
    continue
  fi

  local_ver=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$local_plist" 2>/dev/null || echo "0")
  latest_tag=$(get_latest_tag "$repo")
  if [[ -z "$latest_tag" || "$latest_tag" == "latest" ]]; then
    printf "%-30s local: %-8s | github: (tidak terbaca)\n" "$kext" "$local_ver"
    continue
  fi

  norm_local=$(normalize_ver "$local_ver")
  norm_latest=$(normalize_ver "$latest_tag")

  if is-at-least "$norm_latest" "$norm_local"; then
    printf "%-30s local: %-8s | latest: %-12s [OK]\n" "$kext" "$local_ver" "$latest_tag"
  else
    printf "%-30s local: %-8s | latest: %-12s [UPDATE TERSEDIA]\n" "$kext" "$local_ver" "$latest_tag"
    UPDATES_FOUND+=("$kext|$repo|$latest_tag|$pattern")
  fi
done

echo "------------------------------------------------------------"

if (( ${#UPDATES_FOUND[@]} == 0 )); then
  echo "Semua kext sudah versi terbaru (atau lebih baru dari rilis stabil)."
  exit 0
fi

echo "Ditemukan ${#UPDATES_FOUND[@]} kext dengan update tersedia."
if [[ "$MODE" == "check" ]]; then
  exit 0
fi

if [[ "$MODE" == "prompt" ]]; then
  read -q "REPLY?Lanjutkan update dan backup kext lama ke $BACKUP_ROOT? [y/N] "
  echo ""
  if [[ ! "$REPLY" =~ ^[Yy]$ ]]; then
    echo "Dibatalkan."
    exit 0
  fi
fi

WORK_DIR=$(mktemp -d /tmp/kext_updater.XXXXXX)
mkdir -p "$BACKUP_ROOT"

for item in "${UPDATES_FOUND[@]}"; do
  IFS='|' read -r kext repo tag pattern <<< "$item"
  echo "Memproses $kext ($tag)..."
  asset_path=$(curl -s -m 15 "https://github.com/$repo/releases/expanded_assets/$tag" \
    | grep -o 'href="[^"]*\.zip"' | sed 's/^href="//;s/"$//' | grep -E "$pattern" | head -n 1)

  if [[ -z "$asset_path" ]]; then
    echo "  [SKIP] Aset zip dengan pola '$pattern' tidak ditemukan di $repo ($tag)."
    continue
  fi

  zip_file="$WORK_DIR/${kext}.zip"
  extract_dir="$WORK_DIR/${kext}_ext"
  mkdir -p "$extract_dir"

  curl -sL -m 60 "https://github.com$asset_path" -o "$zip_file"
  if ! unzip -qo "$zip_file" -d "$extract_dir"; then
    echo "  [GAGAL] Tidak bisa ekstrak $zip_file"
    continue
  fi

  new_kext=$(find "$extract_dir" -maxdepth 4 -type d -name "$kext" | head -n 1)
  if [[ -z "$new_kext" ]]; then
    echo "  [GAGAL] $kext tidak ditemukan di dalam arsip."
    continue
  fi

  cp -R "$KEXT_DIR/$kext" "$BACKUP_ROOT/"
  rm -rf "$KEXT_DIR/$kext"
  cp -R "$new_kext" "$KEXT_DIR/"
  new_ver=$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$KEXT_DIR/$kext/Contents/Info.plist" 2>/dev/null)
  echo "  [SUKSES] $kext diperbarui ke versi $new_ver (backup di $BACKUP_ROOT)"
done

rm -rf "$WORK_DIR"
echo "Selesai. Silakan restart MacBook untuk memuat kext terbaru."
