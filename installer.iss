[Setup]
AppId={{C6DF0898-C55B-4BA3-B3B1-BE5D4A8FC1AA}
AppName=待办事项
AppVersion=1.0.0
AppPublisher=Richeng
DefaultDirName={autopf}\待办事项
DefaultGroupName=待办事项
DisableProgramGroupPage=yes
OutputDir=release
OutputBaseFilename=TodoSetup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Files]
Source: "release\todolist.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\待办事项"; Filename: "{app}\todolist.exe"
Name: "{autodesktop}\待办事项"; Filename: "{app}\todolist.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务:"

[Run]
Filename: "{app}\todolist.exe"; Description: "启动待办事项"; Flags: nowait postinstall skipifsilent
