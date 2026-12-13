# Desktop clients for Acme Notes

Two small native apps that sign in to a running Acme Notes server and send a note into one of your notebooks. They
exist so a test can start in a desktop app and finish on the website (the note shows up in the notebook), which
exercises Assay's desktop drivers, `secret fill` on a real login form, and runs across two apps.

| App | Platform | Build | Assay driver |
|---|---|---|---|
| `macos/` Acme Notes Sender (SwiftUI) | macOS 14+ | `./macos/build.sh` (Swift from Xcode or the Command Line Tools) | `peekaboo`, build = the full path of `Acme Notes Sender.app` |
| `windows/` Acme Notes Sender (WinForms) | Windows 10/11 | `windows\build.cmd` (Windows' own .NET Framework compiler, nothing to install) | `flaui`, build = the full path of `AcmeNotesSender.exe` |

Both show: Server (default `http://127.0.0.1:8765`), Email, Password, **Sign in**, Notebook, Title, Text,
**Send note**, and a Status line. Every field has an accessible name, so drivers see it by name; the Status line also exposes its text as its value, so a test can check it without a screenshot.

## A cross-app test

1. Start the server: `python3 server.py`.
2. In Assay: `assay app add sender --kind desktop --driver peekaboo` (or `flaui`), and set its build per
   environment with `assay env app-set <env> sender --build <full path>`.
3. Test steps, for example: in **sender**, sign in as `olivia@acme.test` (the password through `assay secret fill`),
   choose notebook *Q4 Planning*, send a note titled "From the desktop"; then in **web**, open *Q4 Planning* and check the
   note "From the desktop" is there.

The built apps (`macos/Acme Notes Sender.app`, `windows/AcmeNotesSender.exe`) are not committed.
