/*
 * lzo_sdf_native.c
 * Zero-dependency native library for Far Cry 3 Greek Localization:
 *   1. LZO1x-1 compressor & decompressor (100% Dunia 2 FAT2 & oasisstrings compatible)
 *   2. Exact 2D Euclidean Signed Distance Field (Felzenszwalb-Huttenlocher O(N) EDT)
 *   3. Optimal DXT5 (BC3) white-RGB + SDF-Alpha texture block encoder
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

/* =========================================================================
 * 1. LZO1x-1 DECOMPRESSOR
 * ========================================================================= */
EXPORT int lzo1x_decompress_safe(const uint8_t *src, int src_len, uint8_t *dst, int dst_cap) {
    const uint8_t *ip = src;
    const uint8_t *ip_end = src + src_len;
    uint8_t *op = dst;
    uint8_t *op_end = dst + dst_cap;
    uint32_t t;
    const uint8_t *m_pos;

    if (src_len <= 0) return -1;

    if (*ip > 17) {
        t = *ip++ - 17;
        if (t < 4) goto match_next;
        if (op + t > op_end || ip + t > ip_end) return -2;
        do { *op++ = *ip++; } while (--t > 0);
        goto first_literal_run;
    }

    for (;;) {
        if (ip >= ip_end) return -3;
        t = *ip++;
        if (t >= 16) goto match;
        if (t == 0) {
            while (ip < ip_end && *ip == 0) { t += 255; ip++; }
            if (ip >= ip_end) return -3;
            t += 15 + *ip++;
        }
        t += 3;
        if (op + t > op_end || ip + t > ip_end) return -2;
        do { *op++ = *ip++; } while (--t > 0);

    first_literal_run:
        if (ip >= ip_end) return -3;
        t = *ip++;
        if (t >= 16) goto match;
        if (ip >= ip_end) return -3;
        m_pos = op - (1 + 0x0800);
        m_pos -= t >> 2;
        m_pos -= (*ip++) << 2;
        if (m_pos < dst || op + 3 > op_end) return -4;
        *op++ = *m_pos++;
        *op++ = *m_pos++;
        *op++ = *m_pos++;
        goto match_done;

    match:
        for (;;) {
            if (t >= 64) {
                if (ip >= ip_end) return -3;
                m_pos = op - 1;
                m_pos -= (t >> 2) & 7;
                m_pos -= (*ip++) << 3;
                t = (t >> 5) - 1 + 2;
                if (m_pos < dst || op + t > op_end) return -4;
                do { *op++ = *m_pos++; } while (--t > 0);
            } else if (t >= 32) {
                t &= 31;
                if (t == 0) {
                    while (ip < ip_end && *ip == 0) { t += 255; ip++; }
                    if (ip >= ip_end) return -3;
                    t += 31 + *ip++;
                }
                if (ip + 2 > ip_end) return -3;
                m_pos = op - 1;
                m_pos -= (ip[0] >> 2) + (ip[1] << 6);
                ip += 2;
                t += 2;
                if (m_pos < dst || op + t > op_end) return -4;
                do { *op++ = *m_pos++; } while (--t > 0);
            } else if (t >= 16) {
                m_pos = op;
                m_pos -= (t & 8) << 11;
                t &= 7;
                if (t == 0) {
                    while (ip < ip_end && *ip == 0) { t += 255; ip++; }
                    if (ip >= ip_end) return -3;
                    t += 7 + *ip++;
                }
                if (ip + 2 > ip_end) return -3;
                m_pos -= (ip[0] >> 2) + (ip[1] << 6);
                ip += 2;
                if (m_pos == op) {
                    return (int)(op - dst);
                }
                m_pos -= 0x4000;
                t += 2;
                if (m_pos < dst || op + t > op_end) return -4;
                do { *op++ = *m_pos++; } while (--t > 0);
            } else {
                if (ip >= ip_end) return -3;
                m_pos = op - 1;
                m_pos -= t >> 2;
                m_pos -= (*ip++) << 2;
                if (m_pos < dst || op + 2 > op_end) return -4;
                *op++ = *m_pos++;
                *op++ = *m_pos++;
            }

        match_done:
            t = ip[-2] & 3;
            if (t == 0) break;
        match_next:
            if (op + t > op_end || ip + t > ip_end) return -2;
            do { *op++ = *ip++; } while (--t > 0);
            if (ip >= ip_end) return -3;
            t = *ip++;
        }
    }
}

/* =========================================================================
 * 2. LZO1x-1 COMPRESSOR (100% spec-compliant, fast hash-table matcher)
 * ========================================================================= */
#define LZO_HASH_BITS 14
#define LZO_HASH_SIZE (1 << LZO_HASH_BITS)
#define M2_MAX_OFFSET 0x0800
#define M3_MAX_OFFSET 0x4000
#define M4_MAX_OFFSET 0xbfff
#define M2_MAX_LEN 8
#define M3_MAX_LEN 33
#define M4_MAX_LEN 9

static inline uint32_t lzo_hash4(const uint8_t *p) {
    uint32_t v = (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
    return ((v * 0x1824429du) >> (32 - LZO_HASH_BITS)) & (LZO_HASH_SIZE - 1);
}

static uint8_t *emit_literal_run(uint8_t *op, const uint8_t *ii, uint32_t t, int is_start) {
    if (is_start && t <= 238) {
        *op++ = (uint8_t)(17 + t);
    } else if (t <= 3) {
        /* Handled via trailing 2 bits of previous match token */
        op[-2] |= (uint8_t)t;
    } else {
        if (t <= 18) {
            *op++ = (uint8_t)(t - 3);
        } else {
            uint32_t tt = t - 18;
            *op++ = 0;
            while (tt > 255) { tt -= 255; *op++ = 0; }
            *op++ = (uint8_t)tt;
        }
    }
    memcpy(op, ii, t);
    return op + t;
}

EXPORT int lzo1x_compress(const uint8_t *src, int src_len, uint8_t *dst) {
    uint8_t *op = dst;
    if (src_len <= 0) {
        *op++ = 17; *op++ = 0; *op++ = 0;
        return (int)(op - dst);
    }
    if (src_len <= 13) {
        /* Tiny input: pure literal run + EOF */
        *op++ = (uint8_t)(17 + src_len);
        memcpy(op, src, src_len);
        op += src_len;
        *op++ = 17; *op++ = 0; *op++ = 0;
        return (int)(op - dst);
    }

    int *dict = (int *)malloc(LZO_HASH_SIZE * sizeof(int));
    if (!dict) return -1;
    memset(dict, -1, LZO_HASH_SIZE * sizeof(int));

    const uint8_t *ip = src;
    const uint8_t *ii = src;
    const uint8_t *in_end = src + src_len;
    const uint8_t *ip_end = in_end - 12;
    int first_emit = 1;

    /* Put first 4 bytes into dict and advance */
    dict[lzo_hash4(ip)] = 0;
    ip++;

    while (ip < ip_end) {
        uint32_t h = lzo_hash4(ip);
        int m_idx = dict[h];
        dict[h] = (int)(ip - src);

        if (m_idx < 0) { ip++; continue; }
        const uint8_t *m_pos = src + m_idx;
        uint32_t m_off = (uint32_t)(ip - m_pos);
        if (m_off == 0 || m_off > M4_MAX_OFFSET) { ip++; continue; }

        /* Require at least 3-byte match (4-byte if m_off > M2_MAX_OFFSET) */
        if (m_pos[0] != ip[0] || m_pos[1] != ip[1] || m_pos[2] != ip[2]) {
            ip++; continue;
        }
        if (m_off > M2_MAX_OFFSET && m_pos[3] != ip[3]) {
            ip++; continue;
        }

        /* Emit pending literals */
        uint32_t lit = (uint32_t)(ip - ii);
        if (first_emit) {
            if (lit == 0) {
                /* Cannot emit 0 literals before first match if first byte >= 16?
                   Actually in lzo1x_decompress, if *src <= 17 and t>=16? No, if *src <= 17
                   it enters loop -> if t>=16 goto match! Only >17 triggers start literal run!
                   Wait: if first match opcode > 17 (e.g. M2 >= 64 or M3 >= 32), *src > 17 WOULD
                   be misparsed as a start literal run!
                   So we MUST ensure lit >= 1 at start (guaranteed since ip starts at src+1)! */
            }
            if (lit <= 238) {
                *op++ = (uint8_t)(17 + lit);
                memcpy(op, ii, lit);
                op += lit;
            } else {
                uint32_t tt = lit - 18;
                *op++ = 0;
                while (tt > 255) { tt -= 255; *op++ = 0; }
                *op++ = (uint8_t)tt;
                memcpy(op, ii, lit);
                op += lit;
            }
            first_emit = 0;
        } else if (lit > 0) {
            op = emit_literal_run(op, ii, lit, 0);
        }

        /* Extend match length */
        uint32_t m_len = 3;
        while (ip + m_len < in_end && m_pos[m_len] == ip[m_len]) {
            m_len++;
        }

        /* Encode match (M2 / M3 / M4) */
        if (m_off <= M2_MAX_OFFSET && m_len <= M2_MAX_LEN) {
            uint32_t off1 = m_off - 1;
            *op++ = (uint8_t)(((m_len - 1) << 5) | ((off1 & 7) << 2));
            *op++ = (uint8_t)(off1 >> 3);
        } else if (m_off <= M3_MAX_OFFSET) {
            uint32_t off1 = m_off - 1;
            if (m_len <= M3_MAX_LEN) {
                *op++ = (uint8_t)(32 | (m_len - 2));
            } else {
                uint32_t rem = m_len - M3_MAX_LEN;
                *op++ = 32;
                while (rem > 255) { rem -= 255; *op++ = 0; }
                *op++ = (uint8_t)rem;
            }
            *op++ = (uint8_t)((off1 & 63) << 2);
            *op++ = (uint8_t)(off1 >> 6);
        } else {
            uint32_t off4 = m_off - M3_MAX_OFFSET;
            uint8_t tag = (uint8_t)(16 | ((off4 & 0x4000) >> 11));
            if (m_len <= M4_MAX_LEN) {
                *op++ = (uint8_t)(tag | (m_len - 2));
            } else {
                uint32_t rem = m_len - M4_MAX_LEN;
                *op++ = tag;
                while (rem > 255) { rem -= 255; *op++ = 0; }
                *op++ = (uint8_t)rem;
            }
            *op++ = (uint8_t)((off4 & 63) << 2);
            *op++ = (uint8_t)((off4 >> 6) & 0xFF);
        }

        /* Update hash for positions inside/after match minimally and advance */
        ip += m_len;
        ii = ip;
        if (ip < ip_end) {
            dict[lzo_hash4(ip - 2)] = (int)(ip - 2 - src);
            dict[lzo_hash4(ip - 1)] = (int)(ip - 1 - src);
        }
    }

    /* Emit remaining trailing literals */
    uint32_t rem_lit = (uint32_t)(in_end - ii);
    if (first_emit) {
        if (rem_lit <= 238) {
            *op++ = (uint8_t)(17 + rem_lit);
        } else {
            uint32_t tt = rem_lit - 18;
            *op++ = 0;
            while (tt > 255) { tt -= 255; *op++ = 0; }
            *op++ = (uint8_t)tt;
        }
        memcpy(op, ii, rem_lit);
        op += rem_lit;
    } else if (rem_lit > 0) {
        op = emit_literal_run(op, ii, rem_lit, 0);
    }

    /* EOF marker */
    *op++ = 17;
    *op++ = 0;
    *op++ = 0;

    free(dict);
    return (int)(op - dst);
}

/* =========================================================================
 * 3. EXACT 2D EUCLIDEAN SIGNED DISTANCE FIELD (Felzenszwalb-Huttenlocher)
 * ========================================================================= */
#define INF_DIST 1e20f

static void edt_1d(const float *f, float *d, int n, int *v, float *z) {
    int k = 0;
    v[0] = 0;
    z[0] = -INF_DIST;
    z[1] = INF_DIST;
    for (int q = 1; q < n; q++) {
        float s;
        for (;;) {
            int r = v[k];
            s = ((f[q] + (float)(q * q)) - (f[r] + (float)(r * r))) / (2.0f * (float)(q - r));
            if (s <= z[k]) {
                k--;
            } else {
                break;
            }
        }
        k++;
        v[k] = q;
        z[k] = s;
        z[k + 1] = INF_DIST;
    }
    k = 0;
    for (int q = 0; q < n; q++) {
        while (z[k + 1] < (float)q) k++;
        int r = v[k];
        float diff = (float)(q - r);
        d[q] = diff * diff + f[r];
    }
}

static void edt_2d(float *grid, int w, int h) {
    int maxdim = w > h ? w : h;
    float *f = (float *)malloc(maxdim * sizeof(float));
    float *d = (float *)malloc(maxdim * sizeof(float));
    int *v = (int *)malloc(maxdim * sizeof(int));
    float *z = (float *)malloc((maxdim + 1) * sizeof(float));

    /* Transform columns */
    for (int x = 0; x < w; x++) {
        for (int y = 0; y < h; y++) f[y] = grid[y * w + x];
        edt_1d(f, d, h, v, z);
        for (int y = 0; y < h; y++) grid[y * w + x] = d[y];
    }
    /* Transform rows */
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) f[x] = grid[y * w + x];
        edt_1d(f, d, w, v, z);
        for (int x = 0; x < w; x++) grid[y * w + x] = d[x];
    }

    free(f); free(d); free(v); free(z);
}

/*
 * Computes SDF from a supersampled grayscale bitmap (hi_w x hi_h, where hi_w = out_w * scale, hi_h = out_h * scale)
 * and downsamples at cell centers into out_sdf (out_w x out_h, uint8 0..255 with edge at 128).
 * spread_px is in output atlas pixels (e.g., 3.0f for Far Cry 3 FireUI fonts).
 */
EXPORT void compute_sdf_supersampled(
    const uint8_t *hi_img, int hi_w, int hi_h,
    int out_w, int out_h, int scale, float spread_px,
    uint8_t *out_sdf
) {
    int n = hi_w * hi_h;
    float *g_out = (float *)malloc(n * sizeof(float));
    float *g_in  = (float *)malloc(n * sizeof(float));

    for (int i = 0; i < n; i++) {
        if (hi_img[i] >= 128) {
            g_out[i] = 0.0f;
            g_in[i]  = INF_DIST;
        } else {
            g_out[i] = INF_DIST;
            g_in[i]  = 0.0f;
        }
    }

    edt_2d(g_out, hi_w, hi_h);
    edt_2d(g_in,  hi_w, hi_h);

    float spread_hi = spread_px * (float)scale;
    int half = scale / 2;

    for (int y = 0; y < out_h; y++) {
        int hy = y * scale + half;
        if (hy >= hi_h) hy = hi_h - 1;
        for (int x = 0; x < out_w; x++) {
            int hx = x * scale + half;
            if (hx >= hi_w) hx = hi_w - 1;
            int idx = hy * hi_w + hx;
            /* Subpixel-centered signed distance: positive inside, negative outside */
            float d_in = sqrtf(g_in[idx]);
            float d_out = sqrtf(g_out[idx]);
            float sd;
            if (hi_img[idx] >= 128) {
                sd = d_in - 0.5f;
            } else {
                sd = -(d_out - 0.5f);
            }
            float norm = 128.0f + (sd / spread_hi) * 127.0f;
            int val = (int)lroundf(norm);
            if (val < 0) val = 0;
            if (val > 255) val = 255;
            out_sdf[y * out_w + x] = (uint8_t)val;
        }
    }

    free(g_out);
    free(g_in);
}

/* =========================================================================
 * 4. OPTIMAL DXT5 (BC3) WHITE-RGB + ALPHA ENCODER
 * ========================================================================= */
static void encode_alpha_block_mode(const uint8_t px[16], uint8_t a0, uint8_t a1, uint8_t out8[8], int *out_err) {
    uint8_t pal[8];
    pal[0] = a0;
    pal[1] = a1;
    if (a0 > a1) {
        for (int k = 1; k <= 6; k++)
            pal[k + 1] = (uint8_t)(((7 - k) * (int)a0 + k * (int)a1) / 7);
    } else {
        for (int k = 1; k <= 4; k++)
            pal[k + 1] = (uint8_t)(((5 - k) * (int)a0 + k * (int)a1) / 5);
        pal[6] = 0;
        pal[7] = 255;
    }

    uint64_t bits = 0;
    int total_err = 0;
    for (int i = 0; i < 16; i++) {
        int best_k = 0;
        int best_e = 999999;
        int v = px[i];
        for (int k = 0; k < 8; k++) {
            int d = v - (int)pal[k];
            int e = d * d;
            if (e < best_e) { best_e = e; best_k = k; }
        }
        total_err += best_e;
        bits |= ((uint64_t)best_k) << (i * 3);
    }
    out8[0] = a0;
    out8[1] = a1;
    for (int i = 0; i < 6; i++) {
        out8[2 + i] = (uint8_t)((bits >> (i * 8)) & 0xFF);
    }
    *out_err = total_err;
}

EXPORT void encode_dxt5_alpha_white(const uint8_t *alpha, int width, int height, uint8_t *out_dxt5) {
    int bw = width / 4;
    int bh = height / 4;
    uint8_t *dst = out_dxt5;

    for (int by = 0; by < bh; by++) {
        for (int bx = 0; bx < bw; bx++) {
            uint8_t px[16];
            uint8_t mn = 255, mx = 0;
            uint8_t mn_mid = 255, mx_mid = 0;
            int has_mid = 0;
            for (int y = 0; y < 4; y++) {
                for (int x = 0; x < 4; x++) {
                    uint8_t v = alpha[(by * 4 + y) * width + (bx * 4 + x)];
                    px[y * 4 + x] = v;
                    if (v < mn) mn = v;
                    if (v > mx) mx = v;
                    if (v > 0 && v < 255) {
                        has_mid = 1;
                        if (v < mn_mid) mn_mid = v;
                        if (v > mx_mid) mx_mid = v;
                    }
                }
            }

            uint8_t blk1[8], blk2[8];
            int err1 = 0x7fffffff, err2 = 0x7fffffff;

            if (mn == mx) {
                blk1[0] = mn; blk1[1] = mn;
                memset(blk1 + 2, 0, 6);
                err1 = 0;
            } else {
                /* Mode 1: 6-step interpolation (a0 > a1) */
                encode_alpha_block_mode(px, mx, mn, blk1, &err1);
                /* Mode 2: 4-step interpolation + 0 and 255 (a0 <= a1) */
                if (has_mid) {
                    encode_alpha_block_mode(px, mn_mid, mx_mid, blk2, &err2);
                } else {
                    encode_alpha_block_mode(px, 0, 0, blk2, &err2);
                }
            }

            if (err2 < err1) {
                memcpy(dst, blk2, 8);
            } else {
                memcpy(dst, blk1, 8);
            }
            /* Pure white RGB block: c0 = 0xFFFF, c1 = 0xFFFF, idx = 0 */
            dst[8]  = 0xFF; dst[9]  = 0xFF;
            dst[10] = 0xFF; dst[11] = 0xFF;
            dst[12] = 0x00; dst[13] = 0x00;
            dst[14] = 0x00; dst[15] = 0x00;
            dst += 16;
        }
    }
}
