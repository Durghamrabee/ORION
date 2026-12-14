#define AppVersion "1.1.0"
[Setup]
AppId={{AD9E9F60-AD0E-46F7-A3C7-C661CDB184CF}
AppName=ORION
AppVersion={#AppVersion} Alpha 1
AppVerName=ORION 1.1.0 Alpha 1
AppPublisher=ORION
DefaultDirName={localappdata}\Programs\ORION
DefaultGroupName=ORION
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0.17763
UninstallDisplayIcon={app}\orion_desktop.exe
OutputDir=output
OutputBaseFilename=ORION-Setup-1.1.0-alpha1-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
VersionInfoVersion=1.1.0.0
VersionInfoDescription=ORION Personal Intelligence System
SetupLogging=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "stage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ORION"; Filename: "{app}\orion_desktop.exe"; WorkingDir: "{app}"
Name: "{autoprograms}\ORION (Full Mode)"; Filename: "{app}\orion_desktop.exe"; Parameters: "--full"; WorkingDir: "{app}"
Name: "{autoprograms}\Uninstall ORION"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ORION"; Filename: "{app}\orion_desktop.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\orion_desktop.exe"; Description: "Launch ORION"; Flags: nowait postinstall skipifsilent

; User database and models live outside {app}. No UninstallDelete rule.
