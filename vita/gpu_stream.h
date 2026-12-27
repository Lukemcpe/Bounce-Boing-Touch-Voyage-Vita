/* Indirect N3D triangle -> three existing FluxGL shader inputs.
 * Each vertex record needs only one guest-page translation. Keep positions
 * in view space and UVs and smooth colours in shader units. Nothing is
 * submitted until the whole triangle passes the perspective checks. */
typedef struct {
    float ox, oy, oz, bias, y_scale, y_cut;
    int lit, rgb;
} BbvStream;

static inline int bbv_emit_textured(Context *ctx, const uint32_t va[3],
        const BbvStream *s, GlesVert *out, float *max_y) {
    const uint8_t *vertices[3];
    float depth[3];
    for (unsigned k=0; k<3; ++k) {
        const uint8_t *p=mem_read_span(ctx, va[k], 32);
        if (UNLIKELY(!p)) return 0;
        float z=(float)(int32_t)load32(p+28)+s->oz;
        if (UNLIKELY(z<=1.0f)) return 0;
        vertices[k]=p;
        depth[k]=z;
    }
    int above=0;
    for (unsigned k=0; k<3; ++k) {
        const uint8_t *p=vertices[k];
        GlesVert *v=out+k;
        v->x=(float)(int32_t)load32(p+20)+s->ox;
        v->y=(float)(int32_t)load32(p+24)+s->oy;
        v->z=depth[k]+s->bias;
        v->w=depth[k];
        above |= v->y*s->y_scale >= s->y_cut*depth[k];
        uint32_t uv=load32(p+4);
        v->u=(float)(int16_t)(uv>>16);
        v->v=(float)(int16_t)uv;
        if (s->lit) {
            uint32_t col=load32(p+12);
            v->g=(float)((col>>8)&255u);
            v->r=s->rgb ? (float)((col>>16)&255u) : v->g;
            v->b=s->rgb ? (float)(col&255u) : v->g;
            v->a=-1.0f;
        } else {
            v->r=v->g=v->b=1.0f;
            v->a=0.0f;
        }
    }
    if (above) *max_y=1.0f;
    return 1;
}
