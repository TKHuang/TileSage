# TileSage

Screen-driven puzzle game solver prototype. The project uses `ok-script` for window capture and input control, then layers puzzle-specific vision, layout detection, solving, and click planning on top.

## Start GUI

```powershell
uv run python .\main_debug.py
```

In the Start page, use **Choose Window** to select the target game window. Use **Refresh** to rescan visible windows, then filter by title or exe name if needed.

## Solve Sliding Puzzle

The solver supports sliding/N-puzzle style games. Solving is **interactive** and needs no tile recognition, so it works for any sliding puzzle — not just one specific game.

### Flow

1. **Frame the board.** A window shows the screenshot — drag a box around the puzzle. The grid (rows × columns) is detected automatically and drawn as green lines. **If the lines don't match the real tiles, fix the Rows/Columns steppers**, then **Accept**. (Grid count is ambiguous on some boards, so this confirmation keeps it reliable — there are no grid settings to manage.)
2. **Arrange & solve.** A second window shows the actual tiles in their current positions. **Click the empty slot** to mark the blank (turns red), **drag tiles** to build the solved layout, then **Solve** (A* finds the moves and shows the count; unreachable arrangements report a parity error so you can adjust).
3. Press **Run** to perform the clicks on the game.

Because you place the tiles yourself, the current state is read directly from positions — there is no template matching or goal image, so it works for any sliding puzzle.

### Config fields

- `Click Delay` — seconds to wait after each click. Increase if the game can't keep up and tiles are still sliding (try 0.4–0.8).
- `Max Expansions` / `Timeout Seconds` / `Heuristic Weight` — solver limits (raise for bigger boards; weight 1.0 = optimal A*).
- `Stable Timeout Seconds` — wait for the screen to settle before capturing.

The grid and puzzle box are chosen interactively each run (step 1), so they are not settings.

The input method (how clicks reach the game) is chosen in the Start page — `Genshin` (real cursor + message) by default; switch to `Pynput`/`PyDirect` if a game needs it.

## Build & Release (exe)

Packaging uses [PyInstaller](https://pyinstaller.org/) — it bundles Python, the code and every dependency into a **self-contained app** ([TileSage.spec](TileSage.spec)). No Python install or internet is needed on the target machine.

### Local build

```powershell
.\build.ps1
```

Runs the tests, then PyInstaller. Output is a "onedir" bundle at `dist\TileSage\` (`TileSage.exe` + an `_internal\` folder). It keeps a console window so the solve/click logs are visible. Distribute by zipping the whole `dist\TileSage` folder (~800 MB — PySide6/OpenCV are large).

### GitHub Actions

`.github/workflows/build.yml` builds the same bundle on every version tag, zips it, and attaches `TileSage-windows-x64.zip` to a GitHub Release:

```powershell
git tag v0.1.0
git push origin v0.1.0
```

## Tests

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s tests
```
