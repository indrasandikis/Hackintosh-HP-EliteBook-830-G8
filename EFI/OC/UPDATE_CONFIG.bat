@echo off
echo Mengupdate config.plist OpenCore...
del /f /q "E:\EFI\OC\config.plist"
ren "E:\EFI\OC\config_new.plist" config.plist
echo.
echo ===========================================
echo Selesai! config.plist berhasil diperbarui!
echo ===========================================
pause
