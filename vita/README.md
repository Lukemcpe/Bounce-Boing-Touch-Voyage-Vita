# PlayStation Vita

All tracked Vita changes live here. Windows, Linux and Android keep their
existing build commands and dependencies. No Vita SDK or patches are loaded
by those builds. This integration starts at Murad101012 master 16acb86.

## Working together

Keep cross-platform fixes in the existing shared sources. A Vita build reads
the checkout's current harness and GLES renderer and applies the two patches
under vita/patches to private copies in build/vita/runtime. Generated ARM
code is also adapted on private copies. Never edit the generated copies.

After updating the shared branch, run `python3 vita/prepare.py --check`
from the root. It needs Git and Python 3.10+ only. If a patch no longer fits,
the Vita build stops. The Vita maintainer updates that patch and tests on
hardware. Other platforms can ship independently. A clean patch application
does not guarantee unchanged semantics. Verify input, saves, frame timing,
menu rendering and both campaigns after runtime changes.

Changes to the lifter, seeds or game inputs require regenerating the portable
C and rebuilding objects. Desktop-specific texture overrides and menu options
are not automatically packaged. Review asset changes separately in touch_pack.py
and the loader. Promote a portable optimization to shared code in a separate
review, then remove the corresponding Vita patch hunk.

## Build from the repository root
Run on Linux or WSL with Bash, Python 3, the VitaSDK hard-float toolchain
and its zlib, math-neon, vitaShaRK, SceShaccCgExt and taiHEN development
packages. The tested compiler was arm-vita-eabi-gcc 15.2.0. The tested
FluxGL revision is `v1.2.0-beta-test`
(`2f7faaa1be16845b3f42d87e174d96d9c85572c1`). Build FluxGL
in place and point `FLUXGL` at the directory containing `libvitaGL.a` and
`source/vitaGL.h`.

The Vita build starts at the portable C output of the existing desktop
recompiler. It does not run the desktop build or install the desktop asset
overrides. The build machine needs the following inputs from the same
release.

- `game.n-gage` and its embedded `build/ngage-parts/part3_Game.sis`
- `build/nrenderer-rebased.dll` at 0x11000000
- `build/recomp/game/` with code*.c, entries.c, recomp.h, functions.h,
  image.txt, imports.tsv, text.bin and data.bin
- `build/recomp/nrenderer/` with the renderer-prefixed code*.c, entries-nr.c,
  recomp.h, functions.h and imports.tsv

Use the following commands at the repository root. The regression test
also needs a host C compiler and zlib development headers. The first build
of the Cyrillic font strips requires pkg-config, Cairo development files
and DejaVu Sans Bold on the host.

```sh
export VITASDK=/usr/local/vitasdk
export PATH="$VITASDK/bin:$PATH"
export FLUXGL="$HOME/FluxGL"
# In a clean checkout of the tag above
make -C "$FLUXGL" -B -j4 LEGACY_SHARK=1 FLUX_PROFILER=1 VGL_REVISION=2f7faaa
python3 vita/tools/test_vita.py
JOBS=4 vita/build.sh
```

The build regenerates the index and native runtime each time. It reuses
unchanged translation units under build/recomp/vita-obj and vita-obj-nr.
Use `REBUILD=1` when switching compilers or flags. The package is written to `build/vita/`.

On a clean Linux checkout, the existing `bash tools/build_linux.sh` pipeline
can generate the portable inputs first. It also builds the desktop version
and requires its dependencies. With those inputs available, only
`bash vita/build.sh` is needed. The default Touch pack also uses
`bounce_touch.sisx`. For profiling use `PROFILE=1 bash vita/build.sh`.

Host checks after generating desktop objects in build/recomp/obj and obj-nr
(or host-obj and host-obj-nr):

```sh
python3 vita/tools/test_isolation.py
python3 vita/tools/test_vita_overlay.py
python3 vita/tools/test_vita_profile.py
bash vita/tools/test_vita_menu.sh
bash vita/tools/test_vita_math.sh
```
