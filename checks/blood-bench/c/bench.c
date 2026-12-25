#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define NOINLINE __attribute__((noinline))
typedef struct { float x, y, z; } P3;
typedef struct { float m[12]; } M34;
typedef struct { uint64_t key; uint32_t half; } Slot;
#define NONE 0xffffffffu

static uint64_t now_ns(void) {
    LARGE_INTEGER c, f; QueryPerformanceCounter(&c); QueryPerformanceFrequency(&f);
    return (uint64_t)((double)c.QuadPart * 1e9 / (double)f.QuadPart);
}
static uint64_t mix(uint64_t h, uint64_t v) { return (h ^ v) * 0x100000001b3ull; }
static uint64_t next(uint64_t s) { uint64_t a = s ^ (s << 13), b = a ^ (a >> 7); return b ^ (b << 17); }

/* fork-join pool: chunks claimed with an atomic counter */
typedef void (*ChunkFn)(void *ctx, size_t chunk);
static HANDLE go_ev[64], done_ev[64]; static int nthreads;
static ChunkFn job_fn; static void *job_ctx; static size_t job_n; static volatile LONG64 job_next;
static void drain(void) { for (;;) { size_t c = (size_t)InterlockedIncrement64(&job_next) - 1; if (c >= job_n) return; job_fn(job_ctx, c); } }
static DWORD WINAPI worker(void *a) { int i = (int)(intptr_t)a; for (;;) { WaitForSingleObject(go_ev[i], INFINITE); drain(); SetEvent(done_ev[i]); } }
static void pool_init(void) {
    SYSTEM_INFO si; GetSystemInfo(&si); nthreads = (int)si.dwNumberOfProcessors - 1;
    for (int i = 0; i < nthreads; i++) { go_ev[i] = CreateEvent(0, 0, 0, 0); done_ev[i] = CreateEvent(0, 0, 0, 0); CreateThread(0, 0, worker, (void *)(intptr_t)i, 0, 0); }
}
static void par_chunks(size_t n, ChunkFn f, void *ctx) {
    job_fn = f; job_ctx = ctx; job_n = n; job_next = 0;
    for (int i = 0; i < nthreads; i++) SetEvent(go_ev[i]);
    drain(); WaitForMultipleObjects(nthreads, done_ev, TRUE, INFINITE);
}

static inline P3 xf(const M34 *m, P3 p) {
    P3 r = { m->m[0] * p.x + m->m[1] * p.y + m->m[2] * p.z + m->m[3],
             m->m[4] * p.x + m->m[5] * p.y + m->m[6] * p.z + m->m[7],
             m->m[8] * p.x + m->m[9] * p.y + m->m[10] * p.z + m->m[11] };
    return r;
}
NOINLINE static void transform(const M34 *m, const P3 *restrict src, P3 *restrict dst, size_t n) { for (size_t i = 0; i < n; i++) dst[i] = xf(m, src[i]); }
typedef struct { const M34 *m; const P3 *src; P3 *dst; size_t n; } TCtx;
static void tchunk(void *c_, size_t c) { TCtx *t = c_; size_t b = c * 65536, e = b + 65536; if (e > t->n) e = t->n; transform(t->m, t->src + b, t->dst + b, e - b); }

static uint64_t hash_points(const P3 *p, size_t n) {
    uint64_t h = 14695981039346656037ull; const uint32_t *u = (const uint32_t *)p;
    for (size_t i = 0; i < n * 3; i++) { uint32_t v; memcpy(&v, u + i, 4); h = mix(h, v); } return h;
}
static uint64_t hash_u32(const uint32_t *x, size_t n) { uint64_t h = 14695981039346656037ull; for (size_t i = 0; i < n; i++) h = mix(h, x[i]); return h; }

static uint32_t *grid(uint64_t w, uint64_t h) {
    uint64_t nv = (w + 1) * (h + 1), nt = w * h * 2, s = 88172645463325252ull;
    uint32_t *perm = malloc(nv * 4), *order = malloc(nt * 4), *out = malloc(nt * 12);
    for (uint64_t i = 0; i < nv; i++) perm[i] = (uint32_t)i;
    for (uint64_t k = 1; k < nv; k++) { uint64_t i = nv - k; s = next(s); uint64_t j = s % (i + 1); uint32_t t = perm[i]; perm[i] = perm[j]; perm[j] = t; }
    for (uint64_t i = 0; i < nt; i++) order[i] = (uint32_t)i;
    for (uint64_t k = 1; k < nt; k++) { uint64_t i = nt - k; s = next(s); uint64_t j = s % (i + 1); uint32_t t = order[i]; order[i] = order[j]; order[j] = t; }
    for (uint64_t t = 0; t < nt; t++) {
        uint64_t o = order[t], q = o / 2, x = q % w, y = q / w, a = y * (w + 1) + x, c = a + w + 1;
        uint64_t i0 = o % 2 ? a + 1 : a, i1 = o % 2 ? c + 1 : a + 1;
        out[t * 3] = perm[i0]; out[t * 3 + 1] = perm[i1]; out[t * 3 + 2] = perm[c];
    }
    free(perm); free(order); return out;
}
NOINLINE static uint32_t *adjacency(const uint32_t *tris, size_t n) {
    size_t cap = 1; while (cap < n * 2) cap *= 2;
    size_t mask = cap - 1; Slot *table = calloc(cap, sizeof(Slot)); uint32_t *twin = malloc(n * 4); memset(twin, 0xff, n * 4);
    for (size_t h = 0; h < n; h++) {
        size_t nh = h % 3 == 2 ? h - 2 : h + 1; uint64_t a = (uint64_t)tris[h] + 1, b = (uint64_t)tris[nh] + 1;
        uint64_t key = a < b ? (a << 32) | b : (b << 32) | a; size_t i = ((key * 0x9e3779b97f4a7c15ull) >> 32) & mask;
        for (;;) {
            Slot e = table[i];
            if (e.key == 0) { table[i] = (Slot){ key, (uint32_t)h }; break; }
            if (e.key == key) { twin[h] = e.half; twin[e.half] = (uint32_t)h; break; }
            i = (i + 1) & mask;
        }
    }
    free(table); return twin;
}
static inline uint32_t escape(uint64_t ix, uint64_t w, uint64_t h) {
    float cx = (float)(ix % w) / (float)w * 3.0f - 2.25f, cy = (float)(ix / w) / (float)h * 2.5f - 1.25f, x = 0, y = 0; uint32_t n = 0;
    while (n < 256) { float xx = x * x, yy = y * y; if (xx + yy > 4.0f) break; y = 2.0f * x * y + cy; x = xx - yy + cx; n++; }
    return n;
}
typedef struct { uint64_t w, h; uint32_t *out; } ECtx;
static void echunk(void *c_, size_t c) { ECtx *e = c_; size_t b = c * 4096, z = b + 4096; if (z > e->w * e->h) z = e->w * e->h; for (size_t i = b; i < z; i++) e->out[i] = escape(i, e->w, e->h); }
NOINLINE static void escapes_serial(uint64_t w, uint64_t h, uint32_t *out) { for (uint64_t i = 0; i < w * h; i++) out[i] = escape(i, w, h); }
typedef struct { uint64_t wall, cpu; } Mark;
static uint64_t cycles(void) { ULONG64 c = 0; QueryProcessCycleTime(GetCurrentProcess(), &c); return c; }
static Mark mark(void) { Mark m = { now_ns(), cycles() }; return m; }
static void say(const char *n, Mark m, uint64_t h) {
    uint64_t cpu = (cycles() - m.cpu) / 1000000, us = (now_ns() - m.wall) / 1000;
    fprintf(stderr, "%s %llu %llu %llu\n", n, (unsigned long long)us, (unsigned long long)cpu, (unsigned long long)h);
}
#define CHECK(c) do { if (!(c)) { fprintf(stderr, "mismatch line %d\n", __LINE__); return 1; } } while (0)

int main(void) {
    pool_init(); size_t n = 5000000, side = 1024, nh = 3000000; P3 *src = malloc(n * 12), *dst = calloc(n, 12);
    for (size_t i = 0; i < n; i++) src[i] = (P3){ (float)(i % 1000) * 0.01f, (float)(i % 777) * 0.02f, (float)(i % 333) * 0.03f };
    M34 m = { { 0.8f, -0.6f, 0, 1.5f, 0.6f, 0.8f, 0, -2.5f, 0, 0, 1.1f, 0.25f } };
    uint32_t *tris = grid(1000, 500), *img = calloc(side * side, 4);
    TCtx tc = { &m, src, dst, n }; ECtx ec = { side, side, img }; size_t tchunks = (n + 65535) / 65536;
    par_chunks(tchunks, tchunk, &tc);
    for (int r = 0; r < 2; r++) {
        Mark t = mark(); transform(&m, src, dst, n); say("transform", t, 0); uint64_t h1 = hash_points(dst, n);
        t = mark(); par_chunks(tchunks, tchunk, &tc); say("transform_par", t, h1); CHECK(hash_points(dst, n) == h1);
        t = mark(); uint32_t *tw = adjacency(tris, nh); say("adjacency", t, 0); uint64_t h2 = hash_u32(tw, nh); free(tw); fprintf(stderr, "adjacency_std 0 0 %llu\n", (unsigned long long)h2);
        t = mark(); escapes_serial(side, side, img); say("escape", t, 0); uint64_t h3 = hash_u32(img, side * side);
        t = mark(); par_chunks(side * side / 4096, echunk, &ec); say("escape_par", t, h3); CHECK(hash_u32(img, side * side) == h3);
    }
    return 0;
}
