#!/bin/zsh
# Auto-recovery helper for Synaptics 06cb:00df cold-boot USB SetConfiguration race on macOS Sequoia.
# When ridgekeyd races IOUSBHostInterface@0 creation at boot (libusb error -5), restarting ridgekeyd
# once IOUSBHostInterface@0 is published immediately claims the sensor cleanly.

export PATH="/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

check_and_recover() {
  if /usr/sbin/ioreg -p IOUSB -l -w0 2>/dev/null | /usr/bin/grep -q '"idVendor" = 1739'; then
    if /usr/local/bin/ridgekeyctl status 2>/dev/null | /usr/bin/grep -q 'sensor:   none found'; then
      /bin/launchctl kickstart -k system/io.github.labrouss.ridgekey >/dev/null 2>&1 || true
      return 0
    fi
  fi
  return 1
}

# Fast check loop during early boot (first ~16 seconds), single check on periodic runs
UPTIME_SEC=$(( $(/bin/date +%s) - $(/usr/sbin/sysctl -n kern.boottime | /usr/bin/awk '{print $4}' | /usr/bin/tr -d ',') ))
if (( UPTIME_SEC < 45 )); then
  for i in 1 2 3 4 5 6 7 8; do
    check_and_recover && sleep 2
    if /usr/local/bin/ridgekeyctl status 2>/dev/null | /usr/bin/grep -qv 'sensor:   none found'; then
      exit 0
    fi
    sleep 2
  done
else
  check_and_recover || true
fi
exit 0
