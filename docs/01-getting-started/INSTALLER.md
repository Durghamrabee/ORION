# ORION Windows installer — Alpha 1

The installer is designed for Windows 10/11 x64, per-user installation in
%LOCALAPPDATA%\Programs\ORION, with Start menu and optional desktop shortcuts.
The full package contains Flutter release files, Python 3.14.11 embedded runtime
and the resolved Python dependencies. No global Python, Flutter, PATH edits,
administrator access or runtime dependency downloads are intended.

## التشغيل
قبل التحديث، انسخ قاعدة البيانات باستخدام الخيار `--backup`. يستخدم هذا الإصدار بنية v10.
اقرأ [دليل الإصدار التجريبي](INTELLIGENCE_AR.md) لاختيار قاعدة منفصلة وتجهيز الملفات والهاتف.

1. حمّل حزمة ORION-Windows-Installer من صفحة Actions بعد نجاح البناء والاختبار.
2. فك ضغط الحزمة وقارن بصمة EXE مع SHA256SUMS.txt.
3. افتح ORION-Setup-1.1.0-alpha1-x64.exe واتبع معالج التثبيت.
4. افتح ORION من قائمة Start. اختر ORION (Full Mode) لتفعيل الخيارات المحلية،
   وتبقى إجراءات الصوت والتقاط الشاشة وتشغيل التطبيقات بحاجة إلى موافقة.
5. يمكن إزالة التطبيق من Installed Apps أو Uninstall ORION. لا تحذف قاعدة
   البيانات تلقائياً؛ مكانها الافتراضي %USERPROFILE%\.orion.

هذه نسخة اختبار شخصية غير موقعة رقمياً. إذا ظهر تحذير Windows SmartScreen،
تحقق من المصدر والبصمة ولا تعطل حماية النظام.

The bundled Python is isolated; Tkinter is not included in the embedded
distribution. The source installation retains the Tk fallback. Vosk model
files and Tesseract/eng/ara data are not bundled. Set ORION_SPEECH_MODEL
to a trusted extracted model path if voice recognition is needed. Device
acceptance on the user's PC and GUI startup on physical Windows are still pending.
The CI install/reinstall/uninstall checks use a temporary destination and
test database, not the owner's data. This build is for private evaluation.
