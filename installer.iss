[Setup]
AppName=Jarvis
AppVersion=1.0.0
DefaultDirName={localappdata}\Jarvis
DefaultGroupName=Jarvis
OutputBaseFilename=Jarvis-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest

[Files]
Source: "dist\Jarvis.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Jarvis"; Filename: "{app}\Jarvis.exe"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\Jarvis.exe"

[Run]
Filename: "{app}\Jarvis.exe"; Description: "Launch Jarvis"; Flags: nowait postinstall skipifsilent
