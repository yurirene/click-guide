; Instalador do Click Guide (Inno Setup). Use scripts\installer.bat para gerar.
;
; O programa grava configuracoes, musicas, playlists e logs ao lado do executavel.
; Por isso a instalacao e por usuario, em uma pasta com permissao de escrita.

#ifndef AppVersion
  #error Informe a versao: ISCC /DAppVersion=1.0.0 click_guide.iss
#endif

#define AppName "Click Guide"
#define AppExe "ClickGuide.exe"
#define Source "..\dist\ClickGuide"

[Setup]
; Nao altere o AppId: ele faz uma versao nova atualizar a anterior.
AppId={{6F0B7C52-3E0B-4C1F-9B6E-5D2A8E41C7A3}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
DefaultDirName={autopf}\{#AppName}
PrivilegesRequired=lowest
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=ClickGuide-Setup-{#AppVersion}
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Remove bibliotecas da versao anterior antes de copiar as novas.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Source}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
; Dados do usuario: nunca sobrescritos na atualizacao nem apagados na desinstalacao.
Source: "{#Source}\audios\*"; DestDir: "{app}\audios"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs
Source: "{#Source}\configuracoes\*"; DestDir: "{app}\configuracoes"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs
Source: "{#Source}\musicas\*"; DestDir: "{app}\musicas"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs
Source: "{#Source}\playlists\*"; DestDir: "{app}\playlists"; Flags: onlyifdoesntexist uninsneveruninstall recursesubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\logs"
