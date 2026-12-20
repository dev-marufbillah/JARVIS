#define AppName "JARVIS Desktop Assistant"
#define AppVersion "0.5.1"
#define AppPublisher "JARVIS"
#define AppExeName "JARVIS.exe"
#ifndef AppIdGuid
#define AppIdGuid "BC252755-CE47-48A6-9201-2678D22F74E1"
#endif

[Setup]
AppId={{{#AppIdGuid}}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\JARVIS
DefaultGroupName=JARVIS
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=..\dist\installer
OutputBaseFilename=JARVIS-Setup-{#AppVersion}
SetupIconFile=..\assets\jarvis.ico
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64os
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Tasks]
Name: "desktopicon"; Description: "Create a JARVIS desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce
Name: "startup"; Description: "Start JARVIS when I sign in (microphone stays off unless separately enabled)"; GroupDescription: "Optional startup:"; Flags: unchecked

[Files]
Source: "..\dist\JARVIS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\JARVIS"; Filename: "{app}\{#AppExeName}"; Parameters: "--desktop"
Name: "{autodesktop}\JARVIS"; Filename: "{app}\{#AppExeName}"; Parameters: "--desktop"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JARVIS"; ValueData: """{app}\{#AppExeName}"" --desktop --background"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExeName}"; Parameters: "--desktop"; Description: "Launch JARVIS"; Flags: postinstall nowait skipifsilent

[Code]
const
  TH32CS_SNAPPROCESS = $00000002;
  PROCESS_QUERY_LIMITED_INFORMATION = $1000;
  EVENT_MODIFY_STATE = $0002;
  INVALID_HANDLE_VALUE = -1;
  ShutdownTimeoutMs = 60000;

type
  TProcessEntry32 = record
    dwSize: DWORD;
    cntUsage: DWORD;
    th32ProcessID: DWORD;
    th32DefaultHeapID: DWORD;
    th32ModuleID: DWORD;
    cntThreads: DWORD;
    th32ParentProcessID: DWORD;
    pcPriClassBase: LongInt;
    dwFlags: DWORD;
    szExeFile: array[0..259] of Char;
  end;

function CreateToolhelp32Snapshot(dwFlags, th32ProcessID: DWORD): THandle;
  external 'CreateToolhelp32Snapshot@kernel32.dll stdcall';
function Process32First(hSnapshot: THandle; var lppe: TProcessEntry32): BOOL;
  external 'Process32FirstW@kernel32.dll stdcall';
function Process32Next(hSnapshot: THandle; var lppe: TProcessEntry32): BOOL;
  external 'Process32NextW@kernel32.dll stdcall';
function OpenProcess(dwDesiredAccess: DWORD; bInheritHandle: BOOL; dwProcessId: DWORD): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function QueryFullProcessImageName(hProcess: THandle; dwFlags: DWORD;
  lpExeName: string; var lpdwSize: DWORD): BOOL;
  external 'QueryFullProcessImageNameW@kernel32.dll stdcall';
function GetLongPathName(lpShortPath: string; lpBuffer: string;
  cchBuffer: DWORD): DWORD;
  external 'GetLongPathNameW@kernel32.dll stdcall';
function OpenEvent(dwDesiredAccess: DWORD; bInheritHandle: BOOL; lpName: string): THandle;
  external 'OpenEventW@kernel32.dll stdcall';
function SetEvent(hEvent: THandle): BOOL;
  external 'SetEvent@kernel32.dll stdcall';
function GetTickCount: DWORD;
  external 'GetTickCount@kernel32.dll stdcall';
procedure Sleep(dwMilliseconds: DWORD);
  external 'Sleep@kernel32.dll stdcall';
function KernelCloseHandle(hObject: THandle): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';

function NormalizeProcessPath(Path: string): string;
var
  Buffer: string;
  BufferLength: DWORD;
begin
  SetLength(Buffer, 32768);
  BufferLength := GetLongPathName(Path, Buffer, Length(Buffer));
  if BufferLength > 0 then
  begin
    SetLength(Buffer, BufferLength);
    Result := ExpandFileName(Buffer);
  end
  else
    Result := ExpandFileName(Path);
end;

function InstalledJarvisIsRunning(ExecutablePath: string): Boolean;
var
  Snapshot: THandle;
  ProcessEntry: TProcessEntry32;
  ProcessHandle: THandle;
  ImagePath: string;
  ImagePathLength: DWORD;
  NormalizedImagePath: string;
  NormalizedExecutablePath: string;
begin
  Result := False;
  NormalizedExecutablePath := NormalizeProcessPath(ExecutablePath);
  Snapshot := CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
  if Snapshot = INVALID_HANDLE_VALUE then
    Exit;
  try
    ProcessEntry.dwSize := SizeOf(ProcessEntry);
    if Process32First(Snapshot, ProcessEntry) then
    begin
      repeat
        ProcessHandle := OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,
          False, ProcessEntry.th32ProcessID);
        if ProcessHandle <> 0 then
        begin
          ImagePathLength := 32767;
          SetLength(ImagePath, ImagePathLength);
          if QueryFullProcessImageName(ProcessHandle, 0, ImagePath, ImagePathLength) then
          begin
            SetLength(ImagePath, ImagePathLength);
            NormalizedImagePath := NormalizeProcessPath(ImagePath);
            if CompareText(ExtractFileName(NormalizedImagePath), '{#AppExeName}') = 0 then
              Log('JARVIS process candidate: ' + NormalizedImagePath +
                '; expected: ' + NormalizedExecutablePath);
            if CompareText(NormalizedImagePath, NormalizedExecutablePath) = 0 then
            begin
              Log('Found JARVIS process at ' + NormalizedImagePath);
              Result := True;
              KernelCloseHandle(ProcessHandle);
              Exit;
            end;
          end;
          KernelCloseHandle(ProcessHandle);
        end;
      until not Process32Next(Snapshot, ProcessEntry);
    end;
  finally
    KernelCloseHandle(Snapshot);
  end;
end;

function StopRunningJarvis(ExecutablePath: string; AllowAutomaticShutdown: Boolean): string;
var
  EventHandle: THandle;
  StartedAt: DWORD;
begin
  Result := '';
  if not InstalledJarvisIsRunning(ExecutablePath) then
    Exit;

  if not CheckForMutexes('Local\JARVIS.Desktop.v1.Running') then
  begin
    Result := 'JARVIS is running from the installation folder. Save your work, exit JARVIS from its system tray, then choose Retry.';
    MsgBox(Result, mbInformation, MB_OK);
    Exit;
  end;

  if (not AllowAutomaticShutdown) and
    (MsgBox('JARVIS is running, possibly minimized to the system tray.' + #13#10 + #13#10 +
      'Close JARVIS safely now so setup can upgrade its files?',
      mbConfirmation, MB_YESNO) <> IDYES) then
  begin
    Result := 'Close JARVIS before continuing the upgrade.';
    Exit;
  end;

  EventHandle := OpenEvent(EVENT_MODIFY_STATE, False,
    'Local\JARVIS.Desktop.v1.Shutdown');
  if EventHandle = 0 then
  begin
    Result := 'JARVIS is running, but its shutdown signal is unavailable. Exit JARVIS from the system tray and retry.';
    MsgBox(Result, mbError, MB_OK);
    Exit;
  end;
  try
    if not SetEvent(EventHandle) then
    begin
      Result := 'Windows could not request JARVIS to shut down. Exit it from the system tray and retry.';
      MsgBox(Result, mbError, MB_OK);
      Exit;
    end;
  finally
    KernelCloseHandle(EventHandle);
  end;

  StartedAt := GetTickCount;
  while InstalledJarvisIsRunning(ExecutablePath) do
  begin
    if (GetTickCount - StartedAt) >= ShutdownTimeoutMs then
    begin
      Result := 'JARVIS did not finish shutting down within 60 seconds. Close it from the system tray and retry; no installed files were changed.';
      MsgBox(Result, mbError, MB_OK);
      Exit;
    end;
    Sleep(200);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): string;
begin
  Log('Checking for a running JARVIS process before installation.');
  Result := StopRunningJarvis(ExpandConstant('{app}\{#AppExeName}'), WizardSilent);
end;

function InitializeUninstall: Boolean;
var
  ShutdownError: string;
begin
  ShutdownError := StopRunningJarvis(
    ExpandConstant('{app}\{#AppExeName}'), UninstallSilent);
  Result := ShutdownError = '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  StartupCommand: String;
  InstalledCommand: String;
begin
  if CurUninstallStep = usUninstall then
  begin
    InstalledCommand := '"' + ExpandConstant('{app}\{#AppExeName}') + '" --desktop --background';
    if RegQueryStringValue(HKEY_CURRENT_USER,
      'Software\Microsoft\Windows\CurrentVersion\Run', 'JARVIS', StartupCommand) and
      (CompareText(StartupCommand, InstalledCommand) = 0) then
      RegDeleteValue(HKEY_CURRENT_USER,
        'Software\Microsoft\Windows\CurrentVersion\Run', 'JARVIS');
  end;
end;
