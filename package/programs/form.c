/* Archive search for formulas of x and y that fit 64 given points. Everything random follows from one seed.
   A formula is a prefix list: op[], val[]. One unit = one formula on 16 points; a complete candidate costs 4 units. */
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#define N 64
#define L 64                      /* largest formula */
#define KINDS 7                   /* subtree point constant grow shrink cross call */
#define CELLS 2048
enum { C, X, Y, ADD, SUB, MUL, DIV, MAX, MIN, SIN, EXP, ABS, SQ, SQRT, OPS, ARG = 100 };
static int ar(int o){ return o < ADD || o >= ARG ? 0 : o <= MIN ? 2 : 1; }
typedef struct { int n; int op[L]; double v[L]; double part, full; } F;
typedef struct { uint64_t s; } R;
static uint64_t nx(R *r){ uint64_t z = (r->s += 0x9E3779B97F4A7C15ULL); z = (z ^ z >> 30) * 0xBF58476D1CE4E5B9ULL; z = (z ^ z >> 27) * 0x94D049BB133111EBULL; return z ^ z >> 31; }
static double U(R *r){ return (nx(r) >> 11) * 0x1p-53; }
static int I(R *r, int n){ return (int)(U(r) * n); }
static double G(R *r){ double u = 0; for(int i = 0; i < 12; i++) u += U(r); return u - 6; }
static int end(const int *op, int i){ int need = 1; while(need){ need += ar(op[i]) - 1; i++; } return i; }

/* values of a formula at points a..b */
void values(const int *op, const double *v, int n, const double *x, const double *y, int a, int b, double *out){
  static _Thread_local double st[L + 1][N]; int k = 0;
  for(int i = n - 1; i >= 0; i--){ double *p, *q;
#define P0(e) { p = st[k++]; for(int j = a; j < b; j++) p[j] = (e); } break
#define P2(e) { p = st[k - 1]; q = st[k - 2]; for(int j = a; j < b; j++) q[j] = (e); k--; } break
#define P1(e) { p = st[k - 1]; for(int j = a; j < b; j++) p[j] = (e); } break
    switch(op[i]){ case C: P0(v[i]); case X: P0(x[j]); case Y: P0(y[j]);
      case ADD: P2(p[j] + q[j]); case SUB: P2(p[j] - q[j]); case MUL: P2(p[j] * q[j]); case DIV: P2(fabs(q[j]) < 1e-6 ? p[j] : p[j] / q[j]); case MAX: P2(p[j] > q[j] ? p[j] : q[j]); case MIN: P2(p[j] < q[j] ? p[j] : q[j]);
      case SIN: P1(sin(p[j])); case EXP: P1(exp(p[j] > 20 ? 20 : p[j])); case ABS: P1(fabs(p[j])); case SQ: P1(p[j] * p[j]); case SQRT: P1(sqrt(fabs(p[j]))); } }
  memcpy(out + a, st[0] + a, (b - a) * sizeof(double)); }

/* error left after the best straight line t = c0 + c1 f, as a share of the variance of t. 1 when the formula is useless or not finite. */
double fit(const double *f, const double *t, int n, double *c0, double *c1){
  double mf = 0, mt = 0, ff = 0, ft = 0, tt = 0; for(int i = 0; i < n; i++){ mf += f[i]; mt += t[i]; } mf /= n; mt /= n;
  for(int i = 0; i < n; i++){ double a = f[i] - mf, b = t[i] - mt; ff += a * a; ft += a * b; tt += b * b; }
  *c0 = mt; *c1 = 0; if(!isfinite(ff) || !isfinite(ft) || ff < 1e-12 || tt < 1e-12) return 1;
  *c1 = ft / ff; *c0 = mt - *c1 * mf; double e = 1 - ft * ft / (ff * tt); return e < 0 ? 0 : e; }

/* The foreign problem: online packing. x = 3 item/bin, y = 3 gap left/bin; the open bin (or a new one) with the highest value takes the item, equal values: the fullest.
   A constant formula is therefore "best fit". Error = bins used / smallest possible number - 1. Costs are the points evaluated, and one per item, each / 16. */
#define CAP 60
typedef struct { const int *item; int n, half; } Pack;
static int bins(const int *op, const double *v, int n, const int *item, int m, double T[CAP + 1][N], char *have){
  int open[CAP + 1] = {0}, used = 0;
  for(int i = 0; i < m; i++){ int s = item[i], b = -1; double top = 0;
    if(!have[s]){ double x[N], y[N]; for(int j = 0; j <= CAP - s; j++){ x[j] = 3. * s / CAP; y[j] = 3. * j / CAP; } values(op, v, n, x, y, 0, CAP - s + 1, T[s]); for(int j = 0; j <= CAP - s; j++) if(isnan(T[s][j])) T[s][j] = -INFINITY; have[s] = 1; }
    for(int j = 0; j <= CAP - s; j++) if((open[j + s] || j + s == CAP) && (b < 0 || T[s][j] > top)){ b = j; top = T[s][j]; }
    if(b + s == CAP) used++; else open[b + s]--;
    if(b) open[b]++; }
  return used; }
static double waste(int used, const int *item, int m){ long sum = 0; for(int i = 0; i < m; i++) sum += item[i]; return (double)used / ((sum + CAP - 1) / CAP) - 1; }
static int price(const Pack *k, int a, int b, char *have){ int p = (b - a + 15) / 16; for(int i = a; i < b; i++) if(!have[k->item[i]]){ have[k->item[i]] = 1; p += (CAP - k->item[i] + 16) / 16; } return p; }
double packed(const int *op, const double *v, int n, const int *item, int m){ double T[CAP + 1][N]; char have[CAP + 1] = {0}; return waste(bins(op, v, n, item, m, T, have), item, m); }

typedef struct { double w[KINDS], number, depth, sigma, steps, late, credit, press, elite, sizes, shapes, stop; int moves; double mw[4]; int mn[4], mk[4][4]; } Policy;
typedef struct { int n, args; int op[L]; double v[L]; } Prim;

static double number(R *r){ return U(r) < .7 ? U(r) * 4 - 2 : U(r) * 20 - 10; }
static void leaf(R *r, F *f, double num){ if(f->n >= L) { f->n++; return; } if(U(r) < num){ f->op[f->n] = C; f->v[f->n++] = number(r); } else { f->op[f->n] = X + I(r, 2); f->v[f->n++] = 0; } }
static void tree(R *r, F *f, int d, double num){
  if(f->n >= L){ f->n++; return; }
  if(d <= 0 || U(r) < .2){ leaf(r, f, num); return; }
  if(U(r) < .75){ f->op[f->n] = ADD + I(r, 6); f->v[f->n++] = 0; tree(r, f, d - 1, num); tree(r, f, d - 1, num); }
  else { f->op[f->n] = SIN + I(r, 5); f->v[f->n++] = 0; tree(r, f, d - 1, num); } }
/* f with the part at..to replaced by g. 0 when too large. */
static int put(F *f, int at, int to, const F *g){ int n = f->n - (to - at) + g->n; if(g->n > L || n > L || n < 1) return 0; F o = *f;
  memcpy(f->op + at, g->op, g->n * sizeof(int)); memcpy(f->v + at, g->v, g->n * sizeof(double));
  memcpy(f->op + at + g->n, o.op + to, (o.n - to) * sizeof(int)); memcpy(f->v + at + g->n, o.v + to, (o.n - to) * sizeof(double)); f->n = n; return 1; }
static void copy(F *g, const F *f, int a, int b){ for(int i = a; i < b && g->n < L; i++){ g->op[g->n] = f->op[i]; g->v[g->n++] = f->v[i]; } }
static int change(R *r, F *f, int k, const Policy *P, const F *mate, const Prim *lib, int nlib){
  int at = I(r, f->n), to = end(f->op, at), d = (int)(P->depth + U(r)); F g; g.n = 0;
  if(k == 0) tree(r, &g, d - 1, P->number);
  else if(k == 1){ int a = ar(f->op[at]); if(a == 2) f->op[at] = ADD + I(r, 6); else if(a == 1) f->op[at] = SIN + I(r, 5); else { leaf(r, &g, P->number); f->op[at] = g.op[0]; f->v[at] = g.v[0]; } return 1; }
  else if(k == 2){ int c[L], n = 0; for(int i = 0; i < f->n; i++) if(f->op[i] == C) c[n++] = i;
    if(n){ int i = c[I(r, n)]; f->v[i] += G(r) * P->sigma * (fabs(f->v[i]) + .1); return 1; }
    g.op[0] = MUL; g.v[0] = 0; g.op[1] = C; g.v[1] = 1 + G(r) * P->sigma; g.n = 2; copy(&g, f, at, to); if(g.n != 2 + to - at) return 0; }
  else if(k == 3){ F t; t.n = 0; tree(r, &t, 1, P->number); g.op[0] = ADD + I(r, 6); g.v[0] = 0; g.n = 1; if(t.n + to - at + 1 > L) return 0; if(U(r) < .5){ copy(&g, f, at, to); copy(&g, &t, 0, t.n); } else { copy(&g, &t, 0, t.n); copy(&g, f, at, to); } }
  else if(k == 4){ if(!ar(f->op[at])) return 1; int a = at + 1; if(ar(f->op[at]) == 2 && U(r) < .5) a = end(f->op, a); copy(&g, f, a, end(f->op, a)); }
  else if(k == 5){ int a = I(r, mate->n); copy(&g, mate, a, end(mate->op, a)); }
  else { const Prim *p = lib + I(r, nlib); F a[3]; for(int i = 0; i < p->args; i++){ a[i].n = 0; if(U(r) < .6){ int q = at + I(r, to - at); copy(&a[i], f, q, end(f->op, q)); } else { tree(r, &a[i], 1, P->number); if(a[i].n > L) return 0; } }
    for(int i = 0; i < p->n; i++){ if(p->op[i] >= ARG){ F *q = &a[p->op[i] - ARG]; if(g.n + q->n > L) return 0; copy(&g, q, 0, q->n); } else { if(g.n >= L) return 0; g.op[g.n] = p->op[i]; g.v[g.n++] = p->v[i]; } } }
  return put(f, at, to, &g); }
static uint64_t hash(const F *f){ uint64_t h = 1469598103934665603ULL; for(int i = 0; i < f->n; i++){ uint64_t b; memcpy(&b, &f->v[i], 8); h = (h ^ (uint64_t)f->op[i]) * 1099511628211ULL; h = (h ^ b ^ h >> 29) * 1099511628211ULL; } return h ? h : 1; }

/* pol: KINDS weights, 11 numbers, number of moves, then 4 x (weight, length, 4 kinds). Returns the units used, or -1.
   marks: units at which the best formula is noted. outop/outv/outn: best at each mark, then at the end, then the top `ntop` of the archive. tried: KINDS+4 pairs. */
long search(const double *x, const double *y, const double *t, long units, uint64_t seed, const double *pol, const int *lop, const double *lv, const int *ln, const int *largs, int nlib,
            const int *gop, const double *gv, const int *gn, int ngiven, const long *marks, int nmarks, int ntop, int *outop, double *outv, int *outn, double *outs, long *tried, const int *item, int items){
  Pack pk = { item, items, items / 2 }; char paid[CAP + 1] = {0}; int c1st = item ? price(&pk, 0, pk.half, paid) : 1, c2nd = item ? 4 + price(&pk, pk.half, items, paid) : 3;
  Policy P; memcpy(P.w, pol, KINDS * 8); const double *q = pol + KINDS; P.number = q[0]; P.depth = q[1]; P.sigma = q[2]; P.steps = q[3]; P.late = q[4]; P.credit = q[5]; P.press = q[6]; P.elite = q[7]; P.sizes = q[8]; P.shapes = q[9]; P.stop = q[10]; P.moves = (int)q[11]; q += 12;
  for(int i = 0; i < 4; i++, q += 6){ P.mw[i] = q[0]; P.mn[i] = (int)q[1]; for(int j = 0; j < 4; j++) P.mk[i][j] = (int)q[2 + j]; }
  Prim lib[24]; if(nlib > 24) return -1; for(int i = 0, o = 0; i < nlib; i++){ lib[i].n = ln[i]; lib[i].args = largs[i]; memcpy(lib[i].op, lop + o, ln[i] * sizeof(int)); memcpy(lib[i].v, lv + o, ln[i] * 8); o += ln[i]; }
  long cap = 1024; while(cap < units) cap *= 2; uint64_t *seen = calloc(cap, 8); F *cell = malloc(CELLS * sizeof(F)); if(!seen || !cell){ free(seen); free(cell); return -1; }
  int slot[CELLS], order[CELLS], no = 0; memset(slot, -1, sizeof slot); R r = { seed }; F best, a; best.n = 0; best.full = 2; long used = 0, tr[KINDS + 4][2] = {{0}}, cnt = 0, idle = 0; int m = 0, W = KINDS + P.moves;
  double w[KINDS + 4], learned[KINDS + 4], val[N], c0, c1, mx = 0, xx = 0; for(int i = 0; i < W; i++) learned[i] = 1; for(int i = 0; i < N; i++) mx += x[i] / N; for(int i = 0; i < N; i++) xx += (x[i] - mx) * (x[i] - mx);
#define BASE(i) ((i) < KINDS ? ((i) == 6 && !nlib ? 0 : P.w[i]) : P.mw[(i) - KINDS])
  for(int i = 0; i < W; i++) w[i] = BASE(i);
  int start = 0, off = 0, from = -1;
  while(used + c1st + c2nd <= units && idle < 20000){
    while(m < nmarks && used >= marks[m]){ outn[m] = best.n; outs[m] = best.full; memcpy(outop + m * L, best.op, best.n * sizeof(int)); memcpy(outv + m * L, best.v, best.n * 8); m++; }
    double limit = 1e9; from = -1;
    if(start == 0){ a.n = 1; a.op[0] = X; a.v[0] = 0; start++; }
    else if(start <= ngiven){ a.n = gn[start - 1]; memcpy(a.op, gop + off, a.n * sizeof(int)); memcpy(a.v, gv + off, a.n * 8); off += a.n; start++; }
    else { const F *p, *mate;
#define CHOOSE(dst) { if(P.elite > 0 && U(&r) < P.elite) dst = &best; else { int k = (int)(P.press + U(&r)); dst = &cell[order[I(&r, no)]]; for(int i = 1; i < k; i++){ const F *o = &cell[order[I(&r, no)]]; if(o->full < dst->full) dst = o; } } }
      CHOOSE(p); CHOOSE(mate); a = *p; limit = p->part; int steps = (int)P.steps + (U(&r) < P.steps - (int)P.steps), ok = 1; idle++;
      for(int s = 0; s < steps && ok; s++){ double sum = 0; for(int i = 0; i < W; i++) sum += w[i]; double u = U(&r) * sum; int k = 0; while(k < W - 1 && u >= w[k]){ u -= w[k]; k++; } if(k == 6 && !nlib) k = 0; from = k;
        if(k < KINDS) ok = change(&r, &a, k, &P, mate, lib, nlib); else for(int j = 0; j < P.mn[k - KINDS] && ok; j++){ int kk = P.mk[k - KINDS][j]; if(kk == 6 && !nlib) kk = 0; ok = change(&r, &a, kk, &P, mate, lib, nlib); } }
      if(!ok) continue; }
    uint64_t h = hash(&a); long i = h & (cap - 1); while(seen[i] && seen[i] != h) i = (i + 1) & (cap - 1); if(seen[i]) continue; seen[i] = h; idle = 0; cnt++;
    int good = 0; double T[CAP + 1][N]; char have[CAP + 1]; used += c1st;
    if(item){ memset(have, 0, sizeof have); a.part = waste(bins(a.op, a.v, a.n, item, pk.half, T, have), item, pk.half); }
    else { values(a.op, a.v, a.n, x, y, 0, 16, val); a.part = fit(val, t, 16, &c0, &c1); }
    if(from < 0 || a.part <= limit * (1 + P.stop) + 1e-9){ values(a.op, a.v, a.n, x, y, item ? 0 : 16, N, val); used += c2nd;
      a.full = item ? (a.part + waste(bins(a.op, a.v, a.n, item + pk.half, items - pk.half, T, have), item + pk.half, items - pk.half)) / 2 : fit(val, t, N, &c0, &c1);
      double xf = 0, mf = 0, ff = 0; for(int j = 0; j < N; j++) mf += val[j] / N; for(int j = 0; j < N; j++){ xf += (val[j] - mf) * (x[j] - mx); ff += (val[j] - mf) * (val[j] - mf); } double cor = ff > 1e-12 && isfinite(ff) && isfinite(xf) ? fabs(xf) / sqrt(ff * xx) : 0; if(cor > 1) cor = 1;
      int s1 = (int)(a.n / P.sizes), s2 = (int)(cor * P.shapes); if(s1 > 63) s1 = 63; if(s2 > 31) s2 = 31; int k = s1 * 32 + s2; if(slot[k] < 0){ slot[k] = 1; order[no++] = k; cell[k] = a; good = 1; } else if(a.full < cell[k].full || (a.full == cell[k].full && a.n < cell[k].n)){ cell[k] = a; good = 1; }
      if(a.full < best.full || (a.full == best.full && a.n < best.n)) best = a; }
    if(from >= 0){ tr[from][0]++; tr[from][1] += good;
      if(cnt % 25 == 0 && (P.credit > 0 || P.late != 0)){ double mean = 0; for(int j = 0; j < W; j++) mean += (tr[j][1] + 1.) / (tr[j][0] + 10.) / W; for(int j = 0; j < W; j++){ learned[j] = pow((tr[j][1] + 1.) / (tr[j][0] + 10.) / mean, P.credit); w[j] = BASE(j) * learned[j]; } w[2] *= exp(P.late * used / units); } } }
  while(m <= nmarks){ outn[m] = best.n; outs[m] = best.full; memcpy(outop + m * L, best.op, best.n * sizeof(int)); memcpy(outv + m * L, best.v, best.n * 8); m++; }
  for(int k = 0; k < ntop; k++, m++){ int b = -1; for(int i = 0; i < no; i++) if(slot[order[i]] == 1 && (b < 0 || cell[order[i]].full < cell[b].full)) b = order[i]; if(b < 0){ outn[m] = 0; continue; } slot[b] = 2; F *f = &cell[b]; outn[m] = f->n; outs[m] = f->full; memcpy(outop + m * L, f->op, f->n * sizeof(int)); memcpy(outv + m * L, f->v, f->n * 8); }
  for(int i = 0; i < KINDS + 4; i++){ tried[2 * i] = tr[i][0]; tried[2 * i + 1] = tr[i][1]; } free(seen); free(cell); return used; }
