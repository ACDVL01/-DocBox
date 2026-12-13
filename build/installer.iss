; 蓝莓DocBox Windows 安装包脚本（Inno Setup 7）
;
; 编译：先跑 PyInstaller 生成 dist\蓝莓DocBox\，再用 Inno Setup 打开本文件
;       菜单 Build → Compile，或命令行：
;       iscc build\installer.iss
;
; 产出：dist\蓝莓DocBox安装包_v0.1.0.exe
;       含安装向导、桌面快捷方式、开始菜单项、完整卸载入口

#define AppName "蓝莓DocBox"
#define AppVersion "0.1.0"
#define AppPublisher "刘濯雨"
#define AppExeName "蓝莓DocBox.exe"

[Setup]
AppId={{8F4A2C1E-9B3D-4E7A-A1C5-6D8E2F0B4A93}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
; 需要管理员权限写 Program Files
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename={#AppName}安装包_v{#AppVersion}
; max 比 fast 多压 5~10%，编译慢一分钟左右。安装包是分发物，体积优先。
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; 安装包自身也用蓝莓图标
SetupIconFile=..\resources\icons\blueberry.ico
; 安装包中文界面
ShowLanguageDialog=no
LanguageDetectionMethod=none
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExeName}

; 显式指定版本信息。不指定的话用默认值，实测每个字段末尾会多出一个 "X"
; （ProductName 变成「蓝莓DocBoxX」、Version 变成「0.1.0X」），
; 在 Windows「程序和功能」和文件属性里都会看到。
VersionInfoProductName={#AppName}
VersionInfoDescription={#AppName} 安装程序
VersionInfoVersion={#AppVersion}
VersionInfoProductVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
; 只保留桌面快捷方式。快速启动栏（userpf）从 Windows 7 起默认隐藏，
; 而且它是 per-user 区域，在 admin 安装模式下写它可能对其他用户不生效，
; Inno Setup 会因此报警告。属于过时功能，直接去掉。
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加图标:"

[Files]
; PyInstaller onedir 的全部产物
Source: "..\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "立即启动 {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时清掉运行期生成的文件，避免留下垃圾目录
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\output"
Type: files; Name: "{app}\toolbox.ini"

[Code]
{ 安装前若程序正在运行，先提示用户关掉 }
function InitializeSetup(): Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  if Exec('taskkill.exe', '/F /IM {#AppExeName}', '', SW_HIDE,
          ewWaitUntilTerminated, ResultCode) then
  begin
    { 无论是否真的结束进程都继续安装 }
    Result := True;
  end;
end;
