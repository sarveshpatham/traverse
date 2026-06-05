# traverse

`traverse` provides the `trav` terminal command for keyboard-driven directory browsing.

## Usage

Run `trav` from any directory:

```powershell
trav
```

Controls:

- Arrow keys or `W` / `A` / `S` / `D`: move the highlight around the current directory entries
- `Enter`: open the highlighted directory
- `Space`: move to the parent directory
- `q`, `Esc`, or `Ctrl+C`: exit

Files are displayed with directories, but `Enter` only opens directories.

When you exit with `q`, `Esc`, or `Ctrl+C`, your terminal stays in the directory currently open inside `trav`.

## Install

On this machine, `C:\Users\sarpat02\.local\bin` is already on `PATH`. The install shim at:

```text
C:\Users\sarpat02\.local\bin\trav.cmd
```

points to this project.

A documented copy of that Command Prompt shim lives at:

```text
C:\Users\sarpat02\projects\traverse\docs\trav.cmd
```
