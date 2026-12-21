# Credits

vorma is glue around other people's work. Nothing below is bundled in this repo - the two
engines are installed separately - but the skills, scripts and scenes here are built on them.

## dream-house - floor-plan skill (`skills/image-to-3d`, `scripts/layout.py`, `spec_to_plan.py`, `furnish.py`, `draw_plan.py`)

Upstream: https://github.com/ranahaani/dream-house - MIT licence.
Adapted: the Blender build and film stages are replaced by forma + Vork; the plan validator was
rewritten for this repo's plan format (`scripts/validate_plan_port.py`).

```
MIT License

Copyright (c) 2026 dream-house contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

dream-house itself carries a second notice for code from the `blueprint` skill (MIT, Nyxera0x
and whaleyxbt), kept in its `LICENSE.blueprint`; none of that code is copied here.

## forma - the modelling engine

Upstream: https://github.com/wrong-nebula/forma - **GPL-3.0**.
Not bundled here; install it yourself (see the README). It is run as a separate program
(CLI / MCP server), not linked into this repo's code.

## Vork - the renderer

Upstream: https://github.com/voyager-so/vork - **Vork Preview License** (source-available;
free to use during the research preview, *not* an open-source licence). Its `NOTICE` file lists
the third-party dependencies.
Not bundled here; install it from GitHub Releases (see the README).

## Poly Haven - models and textures

https://polyhaven.com - **CC0**. Downloaded at setup with `scripts/pack_ph.py`, never committed.
