# PythonParticleSwarmTerminal Repository Instructions

## Scope

PythonParticleSwarmTerminal is a single Python 3 script, `particleswarm.py`, that draws a particle field with terminal truecolor half blocks. It uses the standard library only and has no build step. `checks/js-twin.mjs` extracts page functions and shader sections from the read-only ThreeJSParticleSwarm source. Do not add third-party packages, a framework, curses, a backend or analytics unless the owner asks.

## Behavior contracts

- Python 3 standard library only. `termios` and `tty` are optional; without them, snapshots still work.
- Keep page constants aligned with `../../ThreeJS/ThreeJSParticleSwarm/index.html` and keep their source-line comments current.
- `fill_targets` preserves the page `fillTargets` random draw order and floating-point expression order. Do not use `sum()` inside page-math ports.
- The page owns the `frame` function and GLSL shaders. Never edit the ThreeJS repository to make checks pass. The twin extracts `fillTargets`, `frame`, `velShader` and `posShader` from the page on each run.
- The web page uses `GPUComputationRenderer`; the terminal CPU scene uses a bounded sample. Keep the page's force order: curl flow, centering, word spring, pointer brush, acceleration, exponential damping, then position integration.
- Browser canvas text rasterization and WebGL point rasterization are approximated by a built-in bitmap font and a soft terminal pixel footprint.
- Live output uses two status rows and a 24-bit upper-half-block renderer. Restore cbreak mode, mouse reporting, cursor visibility and alternate screen on every exit.
- Read CSI and SS3 sequences for up to `ESC_WAIT = 0.25` seconds so split escape sequences and function keys do not become quit events. Ignore mouse wheel reports.
- The live frame cap is 30 fps. Rebuild view dimensions after terminal resize. Below 40 × 16, show `Make the terminal at least 40x16.`
- `--at T` is plain text, emits two status lines and a frame sized by `COLUMNS`/`LINES`, has no escape bytes, and exits 0.
- Keep controls aligned with README. Space pauses; Q, Esc and Ctrl-C quit.
- Do not leave files from other projects or their scene names in this repository.

## Verification

```sh
python3 -B particleswarm.py --selftest
python3 -B particleswarm.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B particleswarm.py --at 3
COLUMNS=30 LINES=10 python3 -B particleswarm.py --at 1
COLUMNS=120 LINES=40 python3 -B particleswarm.py --bench 90
```

Do not create `__pycache__` in the repository. Use `python3 -B` for runs. A separate PTY exercise should cover mouse, mapped keys, Space, Home, End, F-keys, Shift+arrows, split sequences, resize and terminal restoration.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- Visibility is not decided yet. Treat everything committed here as if it will be world-readable.
- Do not add GitHub Actions workflows.
