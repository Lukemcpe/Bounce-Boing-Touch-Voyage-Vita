"""Instrument a private copy of the game code in profile builds only."""
import sys
from pathlib import Path

sites = "29F28 29F3C 29F70 29F8C 29FAC 29FC8 2A0A0 2A0E4 2A110 2A1E4 2A20C".split()
src = Path(sys.argv[1]).read_text()
start = src.index("void f_00029D5C(Context *ctx) {")
end = src.index("\n}", start)
body = src[start:end]
for site in sites:
    marker = "reg14_ = 0x000" + site + "u;"
    if body.count(marker) != 1:
        raise ValueError("Unexpected return site " + site)
    pos = body.index(marker)
    call = body.index("CALL(", pos)
    if not body.startswith("CALL(recomp_call);", call):
        raise ValueError("Expected indirect call at " + site)
    code = "{ BBV_SCOPE(BBV_LR_" + site + "); CALL(recomp_call); }"
    if site == "29FAC":
        # Keep pump boundaries, tracing, Thumb and partial budgets in the dispatcher.
        code = """{
#ifdef BBV_DIRECT_IMPORTS
        extern int bbv_try_zero_dispatch(void);
        if (reg15_==0x000D2914u && !ctx->thumb && budget_>=8 &&
            ctx->depth<RECOMP_DEPTH_LIMIT && !ctx->exit && bbv_try_zero_dispatch()) {
            budget_-=2;
            reg0_=0;
            reg15_=reg14_;
            ctx->r[15]=reg15_;
        } else
#endif
        """ + code + """
    }"""
    body = body[:call] + code + body[call+len("CALL(recomp_call);"):]
Path(sys.argv[2]).write_text('#include "profile.h"\n' + src[:start] + body + src[end:])
