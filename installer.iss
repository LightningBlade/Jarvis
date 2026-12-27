; The release workflow and BUILD SETUP button pass these with /D.
; The values below are used only when they are not passed.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef OutputBaseFilename
  #define OutputBaseFilename "Jarvis-Setup"
#endif

[Setup]
AppName=Jarvis
AppVersion={#AppVersion}
AppPublisher=LightningBlade
DefaultDirName={localappdata}\Jarvis
DefaultGroupName=Jarvis
OutputBaseFilename={#OutputBaseFilename}
UninstallDisplayIcon={app}\Jarvis.exe
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
CloseApplications=yes

[Files]
Source: "dist\Jarvis.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Jarvis"; Filename: "{app}\Jarvis.exe"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\Jarvis.exe"

[Run]
Filename: "{app}\Jarvis.exe"; Description: "Launch Jarvis"; Flags: nowait postinstall skipifsilent
