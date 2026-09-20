; GenoPhe3D 的 Inno Setup 安装脚本
; 生成：dist\GenoPhe3D-<版本>-win64-setup.exe
;
; 平时由 packaging/build_windows.py 调用，路径通过 /D 传进来（不依赖当前工作目录）：
;   ISCC.exe /DMyAppVersion=1.0.0 /DMySourceDir=<abs> /DMyOutputDir=<abs>
;            /DMyIconFile=<abs> /DMyLicenseFile=<abs> installer_windows.iss
;
; 也可以直接在本目录下执行 "ISCC.exe installer_windows.iss"：
; 这时用下面 #ifndef 里的默认值（相对本脚本所在目录）。

#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#ifndef MySourceDir
  #define MySourceDir "..\dist\GenoPhe3D"
#endif
#ifndef MyOutputDir
  #define MyOutputDir "..\dist"
#endif
#ifndef MyIconFile
  #define MyIconFile "..\build\assets\GenoPhe3D.ico"
#endif
#ifndef MyLicenseFile
  #define MyLicenseFile "..\docs\安装说明.txt"
#endif

#define MyAppName "GenoPhe3D"
#define MyAppPublisher "GenoPhe3D"
#define MyAppExeName "GenoPhe3D.exe"

[Setup]
AppId={{8F2B6A54-3C41-4E6E-9C0B-5A7E1D9C4B10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#MyOutputDir}
OutputBaseFilename={#MyAppName}-{#MyAppVersion}-win64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile={#MyIconFile}
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile={#MyLicenseFile}

; 安装界面语言：Inno Setup 自带英文。若已安装中文语言包
; （将 ChineseSimplified.isl 放入 Inno Setup 的 Languages 目录），
; 可改为下面这行以获得中文安装向导：
;   Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; 卸载时连数据目录一起删除，做到「删除安装目录 = 完全卸载」。
; 数据目录里只有随软件安装的内置数据与示例照片（项目文件夹在用户主目录下，
; 不受影响，需要自己按需删除）。
[UninstallDelete]
Type: filesandordirs; Name: "{app}\{#MyAppName}-Data"
Type: filesandordirs; Name: "{app}\config"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; 安装时就地在安装目录下生成内置数据与示例数据（首次运行也会自动补齐）
Filename: "{app}\{#MyAppExeName}"; Parameters: "--install-data"; Flags: runhidden waituntilterminated; StatusMsg: "正在准备内置数据与示例数据…"
Filename: "{app}\{#MyAppExeName}"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent
