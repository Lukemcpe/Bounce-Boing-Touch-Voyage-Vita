#!/usr/bin/env python3
"""Exercise the actual capture/export code with deterministic Vita API stubs."""
from pathlib import Path
import subprocess
import tempfile
from analyze_vita_profile import read_capture

ROOT = Path(__file__).resolve().parents[2]
HEADERS = {
    "psp2/kernel/processmgr.h": """
#include <stdint.h>
uint64_t sceKernelGetProcessTimeWide(void);
""",
    "psp2/kernel/threadmgr.h": """
#include <stdint.h>
typedef struct { unsigned size; uint64_t runClocks; } SceKernelThreadInfo;
int sceKernelGetThreadId(void);
int sceKernelGetThreadInfo(int, SceKernelThreadInfo *);
""",
    "psp2/display.h": "int sceDisplayGetVcount(void);\n",
    "psp2/io/stat.h": """typedef struct {int dummy;} SceIoStat;
int sceIoGetstat(const char *, SceIoStat *);
""",
    "vitaGL.h": """
#include <stdint.h>
#define VGL_MEM_VRAM 1
typedef struct { uint32_t interval_us,draw_calls,indices,layout_hits,layout_misses,
 skipped_programs,skipped_textures,skipped_streams,shader_compiles; } VglFrameProfile;
uint32_t vglMemTotal(int); uint32_t vglMemFree(int);
int vglGetFrameProfile(VglFrameProfile *);
""",
}
TEST = r'''
#include "profile.h"
#include "ngage.h"
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <unistd.h>
#include <sys/stat.h>
#include <psp2/kernel/threadmgr.h>
#include <psp2/io/stat.h>
#include <vitaGL.h>
static uint64_t tick;
uint64_t sceKernelGetProcessTimeWide(void) { return tick; }
int sceKernelGetThreadId(void) { return 1; }
int sceKernelGetThreadInfo(int id,SceKernelThreadInfo *i) { (void)id; i->runClocks=tick*2; return 0; }
int sceDisplayGetVcount(void) { return (int)(tick/16); }
int sceIoGetstat(const char *path,SceIoStat *s) { (void)s; return access(path,F_OK); }
uint32_t vglMemTotal(int k) { (void)k; return 128u<<20; }
uint32_t vglMemFree(int k) { (void)k; return 76u<<20; }
int vglGetFrameProfile(VglFrameProfile *v) { v->draw_calls=12; v->indices=900; return 1; }
int vita_replace_file(const char *a,const char *b) { return rename(a,b); }
static void frame(void) { bbv_prof_frame(0xf1234,1,0,100,300,2,2,960,544); }
int main(void) {
    mkdir("ux0:data",0700); mkdir(NGA_ROOT,0700);
    bbv_prof_asset("skybean_level01.hgr",100);
    bbv_prof_request(); frame(); assert(bbv_prof_active);
    extern unsigned bbv_zero_calls; bbv_zero_calls=1234;
    tick+=10;
    { BBV_SCOPE(BBV_GEOMETRY); tick+=20;
      { BBV_SCOPE(BBV_TEXTURE); tick+=30; }
      tick+=40; }
    for (unsigned i=0;i<256;i++) BBV_DISPATCH(0x11012344);
    extern unsigned bbv_vertex_reuses, bbv_fast_tris;
    bbv_vertex_reuses=78; bbv_fast_tris=39;
    BBV_UPLOAD_BYTES(64); BBV_WORKER_US(20); BBV_AUDIO_MISSING(3);
    tick+=50; frame(); assert(access(NGA_ROOT "/profile-0001.csv",F_OK)!=0);
    bbv_prof_pause(); tick+=3000000; frame();
    bbv_prof_request(); tick+=100; frame(); assert(!bbv_prof_active);
    assert(access(NGA_ROOT "/profile-0001.csv",F_OK)==0);
    bbv_prof_request(); frame(); assert(bbv_prof_active);
    for (int i=0;i<600;i++) {tick+=33334; frame();}
    assert(!bbv_prof_active);
    assert(access(NGA_ROOT "/profile-0002.csv",F_OK)==0);
    assert(!bbv_prof_should_tick());
    return 0;
}
'''
def main():
    (ROOT / "tmp").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"tmp") as td:
        d=Path(td)
        for name, content in HEADERS.items():
            p=d/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(content)
        (d/"test.c").write_text(TEST)
        subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-DNGA_PROFILE",
                        "-I",str(d),"-I",str(ROOT/"vita"),str(ROOT/"vita/profile.c"),
                        str(d/"test.c"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],cwd=d,check=True)
        a, hot=read_capture(d/"ux0:data/bounce/profile-0001.csv")
        assert len(a)==2 and a[0]["frame_us"]==150 and a[1]["frame_us"]==100
        assert [r["zero_calls"] for r in a]==[1234,0]
        assert not any(r["cpu_mhz"] or r["gpu_mhz"] for r in a)
        assert a[0]["geometry_us"]==60 and a[0]["texture_us"]==30 and a[0]["guest_other_us"]==60
        assert a[0]["vertex_reuses"]==78 and a[0]["fast_tris"]==39
        assert a[0]["upload_bytes"]==64 and a[0]["audio_missing_samples"]==3 and a[0]["worker_sum_us"]==20
        assert a[0]["level"]=="skybean_level01.hgr" and hot[0x11012344]==1
        b, _=read_capture(d/"ux0:data/bounce/profile-0002.csv")
        assert all(r["fast_tris"]==r["vertex_reuses"]==0 for r in b)
        assert len(b)==600 and all(r["frame_us"]==33334 for r in b)
        print("PASS: exact exclusive times, nested scopes, pause exclusion, dispatch, audio, manual and automatic export")
if __name__=="__main__":
    main()
