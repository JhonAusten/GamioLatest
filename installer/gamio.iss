; Inno Setup 6.3 or newer.   Build with:  python installer\build_all.py   (it fills the "stage" folder first)
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#ifndef Stage
  #define Stage "build\stage"
#endif

[Setup]
AppId={{B6A2E4D4-7C0E-4F6B-9A39-6F6D7B5C2A11}
AppName=Gamio
AppVersion={#AppVersion}
AppPublisher=Gamio (BSIT capstone, Cebu Eastern College, Inc.)
DefaultDirName={autopf}\Gamio
DefaultGroupName=Gamio
DisableProgramGroupPage=yes
; Installs for the current user only: no administrator password needed.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/max
SolidCompression=yes
OutputDir=output
OutputBaseFilename=GamioSetup-{#AppVersion}
WizardStyle=modern
UninstallDisplayName=Gamio
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop icon"; GroupDescription: "Shortcuts:"

[Files]
; the dashboard (Gamio.exe)
Source: "{#Stage}\Gamio\*"; DestDir: "{app}\Gamio"; Flags: recursesubdirs createallsubdirs ignoreversion
; the game and the camera program (the camera settings file is kept if the teacher already edited it)
Source: "{#Stage}\Game\*"; DestDir: "{app}\Game"; Excludes: "camera_config.json"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Stage}\Game\python_camera\camera_config.json"; DestDir: "{app}\Game\python_camera"; Flags: onlyifdoesntexist
; the private database program (no XAMPP needed)
Source: "{#Stage}\mariadb\*"; DestDir: "{app}\mariadb"; Flags: recursesubdirs createallsubdirs ignoreversion skipifsourcedoesntexist
Source: "{#Stage}\README_TEACHER.txt"; DestDir: "{app}"; Flags: ignoreversion
; Microsoft's runtime, only copied when the PC does not have it yet
Source: "vendor\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall skipifsourcedoesntexist; Check: VCRedistNeeded

[Icons]
Name: "{autodesktop}\Gamio"; Filename: "{app}\Gamio\Gamio.exe"; WorkingDir: "{app}\Gamio"; Tasks: desktopicon
Name: "{autoprograms}\Gamio\Gamio"; Filename: "{app}\Gamio\Gamio.exe"; WorkingDir: "{app}\Gamio"
Name: "{autoprograms}\Gamio\Quick start guide"; Filename: "{app}\README_TEACHER.txt"
Name: "{autoprograms}\Gamio\Camera test (shows what the cameras see)"; Filename: "{app}\Game\python_camera\camera_bridge.exe"; Parameters: "--preview"; WorkingDir: "{app}\Game\python_camera"
Name: "{autoprograms}\Gamio\Camera settings (Notepad)"; Filename: "notepad.exe"; Parameters: """{app}\Game\python_camera\camera_config.json"""
Name: "{autoprograms}\Gamio\Open Gamio data and logs folder"; Filename: "{localappdata}\Gamio"
Name: "{autoprograms}\Gamio\Quit Gamio"; Filename: "{app}\Gamio\Gamio.exe"; Parameters: "--quit"; WorkingDir: "{app}\Gamio"
Name: "{autoprograms}\Gamio\Settings (API key, email - Notepad)"; Filename: "notepad.exe"; Parameters: """{localappdata}\Gamio\.env"""
Name: "{autoprograms}\Gamio\Uninstall Gamio"; Filename: "{uninstallexe}"

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /quiet /norestart"; StatusMsg: "Installing the Microsoft Visual C++ runtime..."; Flags: waituntilterminated skipifdoesntexist; Check: VCRedistNeeded
Filename: "{app}\Gamio\Gamio.exe"; WorkingDir: "{app}\Gamio"; Description: "Start Gamio now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Gamio.exe /F"; Flags: runhidden; RunOnceId: "StopGamio"
Filename: "{sys}\taskkill.exe"; Parameters: "/IM mariadbd.exe /F"; Flags: runhidden; RunOnceId: "StopMariaDB"
Filename: "{sys}\taskkill.exe"; Parameters: "/IM camera_bridge.exe /F"; Flags: runhidden; RunOnceId: "StopCamera"

[Code]
function VCRedistNeeded: Boolean;
var
  Installed: Cardinal;
begin
  Result := not (RegQueryDWordValue(HKLM64, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Installed', Installed) and (Installed = 1));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    { Quizzes, students and scores live in %LOCALAPPDATA%\Gamio so that updates never touch them. }
    if DirExists(ExpandConstant('{localappdata}\Gamio')) then
      if MsgBox('Do you also want to delete your Gamio data (quizzes, students, scores, settings)?' + #13#10 + #13#10 +
                'Choose No to keep it for a later reinstall.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(ExpandConstant('{localappdata}\Gamio'), True, True, True);
        DelTree(ExpandConstant('{userappdata}\Godot\app_userdata\Classroom Learning Game'), True, True, True);
      end;
  end;
end;
