# ORION Installer

Build prerequisites: Windows x64, Flutter release output, Visual Studio 2022 with
C++/MSVC redistributables, Python 3.14.11 x64, Inno Setup 6.3+ and internet access
at build time. Run build.ps1 and then test_install.ps1 on a disposable Windows
CI machine. Output is an unsigned EXE and SHA256SUMS.txt in installer/output.
End-user installation does not fetch Python or Flutter. See
[installation guide](../docs/01-getting-started/INSTALLER.md).
