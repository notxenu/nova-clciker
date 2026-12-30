# NOVA CLICK

Windows 10/11 x64 desktop autoclicker built with Python 3.11, PySide6 and pynput.

## Build a standalone EXE

The GitHub Actions workflow builds a single-file GUI executable on a Windows runner.

1. Open the **Actions** tab.
2. Select **Build NOVA CLICK for Windows**.
3. Run the workflow with **Run workflow**, or push changes to the main branch.
4. Download the `NOVA-CLICK-Windows-x64` artifact from the completed workflow run.
5. Extract the ZIP and open `NOVA CLICK.exe`.

The executable does not require Python or a console window at runtime.

## Local build

On Windows with Python 3.11 x64 installed, run `BUILD_EXE.bat`. This is only needed to build the executable; the resulting EXE is standalone.

## Notes

- Intended only for applications and game servers where input automation is allowed.
- Sends normal Windows input events; it does not bypass anti-cheat systems.
- The configured rate is a target. Windows and the target application may process fewer events than requested.
