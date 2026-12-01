#!/bin/bash
# Ensure Core Audio registers TGLDmic.driver if early-boot trustd/DSP init raced coreaudiod on Sequoia.
for _ in $(seq 1 30); do
    if /usr/sbin/ioreg -r -c TGLDmic -d 1 -w0 2>/dev/null | /usr/bin/grep -q '"BootResult" = "OK'; then
        break
    fi
    /bin/sleep 1
done

if ! /usr/sbin/system_profiler SPAudioDataType 2>/dev/null | /usr/bin/grep -q "Internal Microphone (TGLDmic)"; then
    /bin/launchctl kickstart -k system/com.apple.audio.coreaudiod 2>/dev/null || /usr/bin/killall coreaudiod 2>/dev/null || true
fi
exit 0
