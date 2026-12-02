#define AppName "X-Clip"
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{BA84D4C1-3BCE-46C9-BB2C-20E05C1BF825}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=X-Clip contributors
DefaultDirName={autopf}\X-Clip
DefaultGroupName=X-Clip
UninstallDisplayIcon={app}\X-Clip.exe
OutputDir=..\dist
OutputBaseFilename=X-Clip-{#AppVersion}-windows-x64-setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "..\dist\X-Clip\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\X-Clip"; Filename: "{app}\X-Clip.exe"
Name: "{autodesktop}\X-Clip"; Filename: "{app}\X-Clip.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\X-Clip.exe"; Description: "Launch X-Clip"; Flags: postinstall nowait skipifsilent
