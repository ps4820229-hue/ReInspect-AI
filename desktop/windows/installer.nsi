Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "ReInspect"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\ReInspect"
InstallDirRegKey HKCU "Software\ReInspect\Installer" "InstallPath"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "ReInspect"
VIProductVersion "2.0.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "ReInspect"
VIAddVersionKey /LANG=1033 "FileDescription" "ReInspect Windows installation"
VIAddVersionKey /LANG=1033 "FileVersion" "2.0.0"
VIAddVersionKey /LANG=1033 "ProductVersion" "2.0.0"
VIAddVersionKey /LANG=1033 "LegalCopyright" "ReInspect contributors"
!define MUI_ICON "reinspect.ico"
!define MUI_UNICON "reinspect.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "Install ReInspect for your Windows account.$\r$\n$\r$\nConnect securely to the existing ReInspect application server on your authorized local network. Sign in with your existing administrator, manager, resident or worker account.$\r$\n$\r$\nThe server remains on the application laptop. This installer does not start robot services or change hardware controls."
!define MUI_FINISHPAGE_RUN "$INSTDIR\ReInspect.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open ReInspect connection settings"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "ReInspect requires 64-bit Windows 10 or Windows 11."
    Abort
  ${EndIf}
  SetShellVarContext current
  FindWindow $0 "ReInspectRemoteDesktop2"
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "Close the ReInspect connection window before installing or updating. The backend server can stay running."
    Abort
  ${EndIf}
FunctionEnd

Section "ReInspect" SEC_MAIN
  SetRegView 64
  SetOutPath "$INSTDIR"
  File "${PAYLOAD}/ReInspect.exe"
  File "${PAYLOAD}/WINDOWS_GUIDE.txt"
  File "reinspect.ico"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\ReInspect"
  CreateShortcut "$SMPROGRAMS\ReInspect\ReInspect.lnk" "$INSTDIR\ReInspect.exe" "" "$INSTDIR\reinspect.ico"
  CreateShortcut "$SMPROGRAMS\ReInspect\Uninstall ReInspect.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\ReInspect.lnk" "$INSTDIR\ReInspect.exe" "" "$INSTDIR\reinspect.ico"
  WriteRegStr HKCU "Software\ReInspect\Installer" "InstallPath" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "DisplayName" "ReInspect"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "DisplayVersion" "2.0.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "Publisher" "ReInspect"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "DisplayIcon" "$INSTDIR\ReInspect.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect" "NoRepair" 1
SectionEnd

Function un.onInit
  SetShellVarContext current
  FindWindow $0 "ReInspectRemoteDesktop2"
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONEXCLAMATION "Close the ReInspect connection window before uninstalling."
    Abort
  ${EndIf}
FunctionEnd

Section "Uninstall"
  SetRegView 64
  Delete "$INSTDIR\ReInspect.exe"
  Delete "$INSTDIR\WINDOWS_GUIDE.txt"
  Delete "$INSTDIR\reinspect.ico"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$DESKTOP\ReInspect.lnk"
  Delete "$SMPROGRAMS\ReInspect\ReInspect.lnk"
  Delete "$SMPROGRAMS\ReInspect\Uninstall ReInspect.lnk"
  RMDir "$SMPROGRAMS\ReInspect"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\ReInspect\Installer"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ReInspect"
  ; Preserve the user's non-secret server settings and all browser sessions.
  ; No backend, database, robot, TLS or SSH service is changed by uninstall.
SectionEnd
