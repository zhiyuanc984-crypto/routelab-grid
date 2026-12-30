/* Independent reference for schedules and checks. Distances from the goal to every cell, unpadded maps, bounds checked.
 * Integer costs up to 1414: Dial's circular buckets. Four directions cost 1; with diagonals 1000 and 1414, no corner cutting. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define INF 2000000000
#define B 1415
static int *bk[B], bn[B], bc[B];
static void put(int b, int c) { if (bn[b] == bc[b]) { bc[b] = bc[b] ? 2 * bc[b] : 256; bk[b] = realloc(bk[b], bc[b] * sizeof(int)); } bk[b][bn[b]++] = c; }
int all_distances(const uint8_t *wall, int w, int h, int goal, int diagonal, int32_t *dist) {
    int n = w * h, left = 0, unit = diagonal ? 1000 : 1;
    for (int i = 0; i < n; i++) dist[i] = INF;
    for (int i = 0; i < B; i++) bn[i] = 0;
    if (wall[goal]) return 0;
    dist[goal] = 0; put(0, goal); left = 1; int reached = 0;
    for (int d = 0; left; d++) { int b = d % B;
        while (bn[b]) { int u = bk[b][--bn[b]]; left--; if (dist[u] != d) continue; reached++;
            int x = u % w, y = u / w;
            for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
                if (!dx && !dy) continue; if (dx && dy && !diagonal) continue;
                int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= w || Y >= h) continue;
                int v = Y * w + X; if (wall[v]) continue;
                if (dx && dy && (wall[y * w + X] || wall[Y * w + x])) continue;
                int e = d + (dx && dy ? 1414 : unit); if (e < dist[v]) { dist[v] = e; put(e % B, v); left++; } } } }
    return reached;
}
/* shortest length with exact diagonal cost sqrt(2), to compare with the lengths printed in the official scenario files */
typedef struct { double k; int c; } node;
double octile_length(const uint8_t *wall, int w, int h, int start, int goal) {
    int n = w * h, hn = 0, hc = 1 << 16; node *heap = malloc(hc * sizeof *heap); double *g = malloc(n * sizeof *g); for (int i = 0; i < n; i++) g[i] = 1e18;
#define PUSH(K, C) do { if (hn == hc) { hc *= 2; heap = realloc(heap, hc * sizeof *heap); } int i_ = hn++; while (i_) { int p_ = (i_ - 1) / 2; if (heap[p_].k <= (K)) break; heap[i_] = heap[p_]; i_ = p_; } heap[i_].k = (K); heap[i_].c = (C); } while (0)
    g[start] = 0; PUSH(0.0, start); double out = -1;
    while (hn) { node t = heap[0], z = heap[--hn]; int i = 0, c; while ((c = 2 * i + 1) < hn) { if (c + 1 < hn && heap[c + 1].k < heap[c].k) c++; if (heap[c].k >= z.k) break; heap[i] = heap[c]; i = c; } if (hn) heap[i] = z;
        int u = t.c; if (t.k > g[u]) continue; if (u == goal) { out = t.k; break; }
        int x = u % w, y = u / w;
        for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { if (!dx && !dy) continue;
            int X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= w || Y >= h) continue; int v = Y * w + X; if (wall[v]) continue;
            if (dx && dy && (wall[y * w + X] || wall[Y * w + x])) continue;
            double e = t.k + (dx && dy ? M_SQRT2 : 1.0); if (e < g[v] - 1e-12) { g[v] = e; PUSH(e, v); } } }
    free(heap); free(g); return out;
}
