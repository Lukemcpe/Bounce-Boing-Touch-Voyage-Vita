"""Specialize only verified sections in Vita's private generated C copies."""
from hashlib import sha256
from pathlib import Path
import re
import sys

# These guest routines make frequent soft-float calls. Keep the exact
# operation order of fast_math.c, the dirty-register spill and guest budget.
SECTIONS = {
    '1D85C':'029ca29674e00445', '1E9D0':'70ba3797457becbf',
    '1EEF8':'f3f38a202c3f8364', '1FA68':'f33e1e02cd0997fc',
    '20098':'474f81151ceea6b2',
}
OPS={'4DC':'x+y','4F4':'x*y','4FC':'y-x','50C':'x-y'}
SITE=re.compile(r'(    reg14_ = (0x[0-9A-F]{8}u); reg15_ = 0x000CC(4DC|4F4|4FC|50C)u;\n(?:#.*\n)*)'
                r'(    CALL\(f_000CC\3\);\n    RETURNED\(\2\);)')

def inline(m):
    return m[1]+'''    if (LIKELY(budget_ >= 1 && !ctx->thumb && !ctx->exit &&
               ctx->depth < RECOMP_DEPTH_LIMIT)) {
        float x,y;
        memcpy(&x,&reg0_,4); memcpy(&y,&reg1_,4);
        float result = '''+OPS[m[3]]+''';
        memcpy(&reg0_,&result,4);
        --budget_;
        reg15_=reg14_;
        SYNC_OUT();
        ctx->r[0]=reg0_; ctx->r[15]=reg15_;
    } else {
'''+m[4]+'''
    }'''

def replace(text, key, end, signature, edit):
    a=text.find(key)
    b=text.find(end,a)
    if a<0 or b<0 or sha256(text[a:b].encode()).hexdigest()[:16]!=signature:
        print('Vita: retained changed ARM section',key.strip(),file=sys.stderr)
        return text
    return text[:a]+edit(text[a:b])+text[b:]

def triangle(block):
    return '''    if (bbv_triangle_args(ctx,reg4_,reg13_,&reg12_,&reg3_,
            &reg6_,&reg7_,&reg8_,&reg9_,&reg10_,&reg11_)) {
        reg0_=reg4_; reg1_=reg4_+4; reg2_=reg12_;
    } else {
'''+block+'''    }
'''

def transform(src):
    text=src.read_text()
    if src.name=='code003.c':
        for fn,signature in SECTIONS.items():
            text=replace(text,'void f_000'+fn+'(', '\n}',signature,
                         lambda body:SITE.sub(inline,body))
    elif src.name=='code027.c':
        text=replace(text,'    /* 000A3708 ','    /* 000A3790 ',
                     '8b84e9f0cbf5f0c2',triangle)
        text='#include "recomp.h"\n#include "wave16.h"\n'+text
    else:
        raise ValueError(src)
    return text

if __name__=='__main__':
    src,dst=map(Path,sys.argv[1:])
    dst.write_text(transform(src))
