# vorma

A small, agent-native 3D builder and renderer: **[forma](https://github.com/wrong-nebula/forma)**
builds exact, watertight geometry from code, and **[Vork](https://github.com/voyager-so/vork)**
renders it on the GPU. vorma is the glue - two agent skills, a set of runnable scripts and
example scenes that take a house from an image (or a room list) to renders and a walkthrough.

| Skill | What it does |
|---|---|
| [`skills/builder`](skills/builder/SKILL.md) | The general one: model with forma (Forma-Pipe), render with Vork. Knows the traps. |
| [`skills/image-to-3d`](skills/image-to-3d/SKILL.md) | The floor-plan subset: an image or room list -> spec -> layout -> validate -> draw the plan back over the sketch, then hand off to `builder`. |

Floor plans are a *subset*, not the point: `image-to-3d` is just the skill that starts from a 2D
drawing. Anything you build with forma + Vork works without it.

## What is in here

```
config.py                  paths and executables (all overridable by env vars)
skills/builder/            forma + Vork skill, references (Vork rendering, openings, ...)
skills/image-to-3d/        floor-plan skill (adapted from dream-house, MIT)
scripts/                   plan tooling, room builds, asset packing, scene resolving
scenes/                    Vork scenes (text; $PLACEHOLDER paths, no machine paths)
examples/                  a room-list spec, its plan and its wall rects
```

## Prerequisites

- **Python 3.10+**. `numpy` and `pillow` for the drawing scripts:
  `pip install numpy pillow`
- **forma** - the modelling engine (GPL-3.0).
- **Vork** - the renderer (source-available, free during the research preview; see
  [its licence](https://github.com/voyager-so/vork/blob/main/LICENSE)). It needs a **Vulkan GPU**
  (ray queries + storage buffer arrays). This pipeline was tested on **Windows 11, RTX 4060
  Laptop**. Vork's own docs cover macOS (Apple Silicon, macOS 15+) and Linux.

## Install forma

From forma's README - either zero-install via npm, or build the native binary:

```bash
# zero install (WASM, cross-platform)
npx -y forma-3d eval --strict --out flange.glb script.forma

# or build the native binary (~1.7-1.8 MB)
git clone https://github.com/wrong-nebula/forma.git
cd forma
cargo build --release
./target/release/forma eval --strict --out flange.glb --render flange.png script.forma
```

Put `forma` on `PATH` (or set `FORMA_EXE`). Its MCP server is `forma-mcp`
(`npx -p forma-3d forma-3d-mcp`) if your agent speaks MCP.

## Install Vork

From Vork's README - download an installer from
[GitHub Releases](https://github.com/voyager-so/vork/releases) and keep the runtime files
together. Windows:

```powershell
$installer = Join-Path $env:TEMP 'vork-install.ps1'
Invoke-WebRequest -UseBasicParsing https://github.com/voyager-so/vork/releases/latest/download/install.ps1 -OutFile $installer
powershell -NoProfile -ExecutionPolicy Bypass -File $installer
$env:Path = "$env:LOCALAPPDATA\Programs\vork;$env:Path"
```

macOS / Linux:

```bash
curl -fL https://github.com/voyager-so/vork/releases/latest/download/install.sh -o /tmp/vork-install.sh
sh /tmp/vork-install.sh
export PATH="$HOME/.local/bin:$PATH"
```

For video output install FFmpeg (`winget install Gyan.FFmpeg` on Windows). Check it with
`vork --help`, then:

```bash
vork init my-shot
cd my-shot
vork render scene.json --profile std/previs --out preview.png
```

Put `vork` on `PATH` (or set `VORK_EXE` to the executable).

## Get the repo and point it at your machine

```bash
git clone https://github.com/<you>/vorma.git
cd vorma
python -c "import config; print(config.VORK, config.ASSETS, config.OUT)"
```

Nothing in the repo hardcodes a machine path. `config.py` reads:

| Variable | Meaning | Default |
|---|---|---|
| `VORK_EXE` | the vork executable | `vork` on `PATH` |
| `FORMA_EXE` | the forma executable | `forma` on `PATH` |
| `VORMA_ASSETS` | packed `.glb` assets | `assets/` |
| `VORMA_TEX` | texture dirs, separated by the OS path separator | `assets/tex` |
| `VORMA_SHELL` | the house shell (`house.glb`, shell textures) | `assets/shell` |
| `VORMA_OUT` | output dir for built scenes | `output/` |
| `VORMA_RUNNER` | runner texture sidecar (hall) | `<tex>/runner.json` |

## Assets (optional, and never committed)

Furniture models and textures are Poly Haven **CC0** and are downloaded, not stored here
(`assets/`, `output/`, `renders/` are gitignored):

```bash
python scripts/pack_ph.py Sofa_01 assets        # gltf + bin + textures -> one .glb
```

## Run the pipeline end to end

**1. Image (or room list) -> spec.** Use `skills/image-to-3d` with your agent: it reads the
drawing into `spec.json` (format: `skills/image-to-3d/references/spec.md`). A ready example is
`examples/roomlist_spec.json`.

**2. Spec -> plan (rooms, walls, doors, furniture).**

```bash
python scripts/spec_to_plan.py examples/roomlist_spec.json --out output/plan
# -> output/plan/plan.json, output/plan/walls.json
```

**3. Validate the plan** (exit 1 on errors):

```bash
python scripts/validate_plan_port.py output/plan/plan.json
python scripts/validate_plan_port.py --selftest          # 15 checks on a synthetic plan
```

**4. Draw the plan back over the sketch** (self-check; `--sketch` adds the overlay + score):

```bash
python scripts/draw_plan.py output/plan/plan.json output/plan/walls.json --out output/plan/plan.png [--sketch sketch.jpg]
```

**5. Build the 3D.** Model with forma (`skills/builder/SKILL.md`), place furniture with the room
builds (each one gates its plan before it writes a scene):

```bash
python scripts/build_kitchen.py
python scripts/build_bedroom.py
python scripts/build_hall.py
```

**6. Render with Vork.** Resolve the scene's `$PLACEHOLDER` paths, then render:

```bash
python scripts/resolve_scene.py scenes/scn_kitchen.json -o output/scn_kitchen.json
vork render output/scn_kitchen.json --profile std/previs --out output/kitchen.png
```

Use `std/previs` for look-dev, `std/final` only for delivery.

## Licences and credits

This repo's own code is MIT (`LICENSE`). It builds on others' work; every one is credited with
its licence in [`CREDITS.md`](CREDITS.md): dream-house (MIT), forma (GPL-3.0),
Vork (source-available, preview licence), Poly Haven assets (CC0).
