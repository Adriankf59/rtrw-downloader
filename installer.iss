; ============================================================
; Inno Setup Script — RTR Online Downloader
; Buat installer: buka file ini di Inno Setup lalu klik Compile
; Download Inno Setup: https://jrsoftware.org/isdl.php
; ============================================================

#define AppName      "RTR Online Downloader"
#define AppVersion   "1.0.0"
#define AppPublisher "Kementerian ATR/BPN - GISTARU"
#define AppExeName   "RTR_Online_Downloader.exe"
#define AppURL       "https://gistaru.atrbpn.go.id/rtronline"

[Setup]
AppId={{A3F8C2D1-4E7B-4A9F-8C3D-2F1E5A6B7C8D}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
LicenseFile=
; Output
OutputDir=Output
OutputBaseFilename=RTR_Online_Downloader_Setup
SetupIconFile=app.ico
; Kompresi maksimal
Compression=lzma2/ultra64
SolidCompression=yes
CompressionThreads=auto
; Tampilan
WizardStyle=modern
; Minimum Windows 7 SP1
MinVersion=6.1sp1
; 64-bit
ArchitecturesInstallIn64BitMode=x64
ArchitecturesAllowed=x64

[Languages]
Name: "english";   MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Buat shortcut di Desktop"; GroupDescription: "Ikon tambahan:"
Name: "startmenu";   Description: "Buat shortcut di Start Menu"; GroupDescription: "Ikon tambahan:"

[Files]
Source: "dist\RTR_Online_Downloader\*"; \
  DestDir: "{app}"; \
  Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}";         Filename: "{app}\{#AppExeName}";  Tasks: startmenu
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}";         Tasks: startmenu
Name: "{commondesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}";  Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; \
  Description: "Jalankan {#AppName} sekarang"; \
  Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
// Tampilkan peringatan jika versi lama masih ada
function InitializeSetup(): Boolean;
begin
  Result := True;
end;
