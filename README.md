# PythonParticleSwarmTerminal

**Web version:** https://particleswarm.three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-lightgrey)

> A glowing particle field forms a word, drifts like smoke, and scatters under the pointer, drawn with 24-bit terminal half blocks.

PythonParticleSwarmTerminal is the terminal twin of ThreeJSParticleSwarm. It moves a seeded particle sample with the page's flow, word spring, pointer brush, damping and position update. A truecolor upper-half-block renderer draws the field without dependencies.

## Overview

`particleswarm.py` ports the page's seeded target assignment and frame uniforms, plus its GLSL simplex-noise/curl field and per-particle velocity and position equations. The browser uses `GPUComputationRenderer` for up to 1,048,576 particles. The terminal updates a smaller CPU sample because standard-library Python cannot run the browser's million-particle GPU workload at interactive frame rates. The page's word raster uses its Unbounded browser font; the terminal uses a built-in bitmap face.

## Features

- Blue, violet and cyan additive particle glow over the page's `#04050a` background.
- Curl-noise drift, word attraction, pointer push and swirl, velocity damping, and frame-capped integration.
- Word entry with the page's 14-character limit; defaults to `swarm`.
- Page settings for particle texture size, Flow, Pull, Brush and Size.
- A two-line status display, 24-bit upper-half blocks, and plain-text `--at` frames.
- Seeded initial positions and target assignment for repeatable checks.

## Usage

```sh
python3 -B particleswarm.py
```

The scene follows terminal size. Quit with `Q`, `Esc` or `Ctrl-C`; the terminal is restored on exit.

## Keys

- `I`: enter word mode; type letters, then `Enter` to apply. `Backspace` deletes; word mode ends on `Enter`; `Q` and `Esc` still quit. `Tab` toggles the settings panel.
- `Up` / `Down`: Flow +/- 0.05, clamped to 0..2.
- `Right` / `Left`: Pull +/- 0.5, clamped to 1..20.
- `[` / `]`: Brush +/- 0.05, clamped to 0.3..3.
- `+` / `-`: Size +/- 0.1, clamped to 0.5..3.
- `1` / `2`: select the page's 512 or 1024 texture size.
- SGR mouse movement or click: move the brush through the particles. Wheel events are ignored.
- `Space`: pause or resume.
- `Q` or `Esc`: quit.

## Options

- `--seed N`: set the initial random seed.
- `--word TEXT`: initial word, up to 14 characters; empty string gives smoke.
- `--flow F`, `--pull P`, `--brush B`, `--point-size S`: initial panel values.
- `--size 512|1024`: page particle texture setting.
- `--at T`: print one plain-text frame at T seconds. `COLUMNS` and `LINES` set its dimensions.
- `--selftest`, `--selftest-control`: known-answer checks; the control intentionally exits 1.
- `--dump-frames N`, `--dump-targets`: JSON output for the page twin.
- Hidden: `--bench N` measures simulation and renderer speed.

## Requirements

- Python 3, standard library only.
- POSIX terminal for keyboard and SGR mouse controls; other systems can use snapshot mode.
- A terminal with 24-bit color for the live view.

## How It Works

- **Page math.** `fillTargets` is extracted from the page by `checks/js-twin.mjs`. The page's own `frame` function runs against renderer/GPU stubs for every twin frame. The shader sections are read from the source and their force/update markers checked.
- **CPU scene.** Each sample starts with the page's random position ranges, then evaluates curl noise, the smoke-centering force, word spring, mouse brush, damping, and position integration in the page's operation order.
- **Word.** Canvas rasterization depends on the browser and loaded Unbounded font. The terminal substitutes a compact 5x7 bitmap, while target distribution follows `fillTargets` exactly for the supplied pixel set.
- **Drawing.** The terminal projects sample positions through the page's 45-degree camera and approximates its circular point sprites and additive blue/violet/cyan shader with a soft pixel footprint. It does not reproduce GPU rasterization or browser font coverage.
- **Speed.** `python3 -B particleswarm.py --bench 90` measured 137.2 simulation fps and 705.4 render fps at 120 × 40 with 128 CPU samples.

## Checks

```sh
python3 -B particleswarm.py --selftest
python3 -B particleswarm.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B particleswarm.py --at 3
COLUMNS=30 LINES=10 python3 -B particleswarm.py --at 1
COLUMNS=120 LINES=40 python3 -B particleswarm.py --bench 90
```

The twin reads `../../ThreeJS/ThreeJSParticleSwarm/index.html` and exits 2 if the page functions or shader sections are missing.

## Tech Stack

- **Language**: Python 3, standard library only.
- **Rendering**: 24-bit ANSI color and upper-half-block `▀` cells.
- **Input**: `termios`, `tty`, SGR mouse reports, and an escape-sequence-aware key reader.
- **Maths**: seeded random, scalar simplex noise, curl field, spring and brush forces, damping, and perspective projection.
- **Build**: none.

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE).

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
