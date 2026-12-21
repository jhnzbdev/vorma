"""Paths for vorma. Every one can be overridden by an environment variable.

Nothing here points at a machine of ours: the defaults are inside the repo (or on PATH),
and the big inputs (assets, textures, the house shell) live in assets/ which is gitignored.

    VORMA_ASSETS        packed .glb assets           default assets/
    VORMA_TEX           texture dirs, os.pathsep    default assets/tex
    VORMA_SHELL         house.glb + shell textures   default assets/shell
    VORMA_OUT           output dir                  default output/
    VORMA_RUNNER        runner texture sidecar       default <tex>/runner.json
    VORK_EXE            the vork executable         default: vork on PATH
    FORMA_EXE           the forma executable        default: forma on PATH
"""
import os
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))


def _path(env, default):
    return os.path.abspath(os.environ.get(env) or os.path.join(ROOT, default))


def _dirs(env, default):
    raw = os.environ.get(env) or os.path.join(ROOT, default)
    return [os.path.abspath(p) for p in raw.split(os.pathsep) if p]


VORK = os.environ.get("VORK_EXE") or shutil.which("vork") or "vork"
FORMA = os.environ.get("FORMA_EXE") or shutil.which("forma") or "forma"

ASSETS = _path("VORMA_ASSETS", "assets")
TEX = _dirs("VORMA_TEX", os.path.join("assets", "tex"))
SHELL = _path("VORMA_SHELL", os.path.join("assets", "shell"))
OUT = _path("VORMA_OUT", "output")
SCENES = os.path.join(ROOT, "scenes")
EXAMPLES = os.path.join(ROOT, "examples")
RUNNER = os.environ.get("VORMA_RUNNER") or os.path.join(TEX[0], "runner.json")
