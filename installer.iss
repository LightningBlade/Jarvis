; Inno Setup script for Cloud Jarvis (Rust Edition)
[Setup]
AppName=Cloud Jarvis
AppVersion=0.1.0
DefaultDirName={autopf}\CloudJarvis
DefaultGroupName=Cloud Jarvis
OutputBaseFilename=CloudJarvis-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\target\release\jarvis-app.exe"; DestDir: "{app}"; DestName: "jarvis.exe"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Cloud Jarvis"; Filename: "{app}\jarvis.exe"
