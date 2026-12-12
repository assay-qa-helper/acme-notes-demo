@echo off
rem Build AcmeNotesSender.exe next to this file with the C# compiler that ships with Windows (.NET Framework 4).
setlocal
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
  echo No C# compiler found under %WINDIR%\Microsoft.NET: turn on ".NET Framework 4.8 Advanced Services" in Windows Features.
  exit /b 1
)
"%CSC%" /nologo /target:winexe /optimize /out:AcmeNotesSender.exe /r:System.Net.Http.dll /r:System.Web.Extensions.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll AcmeNotesSender.cs
if errorlevel 1 exit /b 1
echo built %CD%\AcmeNotesSender.exe
