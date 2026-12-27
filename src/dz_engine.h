// GreasyCratez Drumz: the drummer's side: which recording answers a hit, and the voices that play it. SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// A hit has a sound (Art) and a strength. The strength becomes a loudness; of the recordings closest to that loudness one is picked,
// never the one just heard, and turned to exactly that loudness. It plays three layers together: close microphone, overheads, room.
// A hit can also be told to come late (strike): it then waits in a short list until its moment. Never early: nobody knows the future.
// No allocation, locks or files here.
#pragma once
#include "dz_kit.h"

namespace dz {

constexpr int VOICES = 40, LATER = 64;
constexpr int laneOf[ARTS] = { LN_KICK, LN_SNARE, LN_SNARE, LN_SNARE, LN_SNARE, LN_TOMS, LN_TOMS, LN_TOMS, LN_HAT, LN_HAT, LN_HAT, LN_HAT, LN_CRASH, LN_CRASH, LN_RIDE, LN_RIDE, LN_CRASH };
constexpr int groupOf[ARTS] = { GK, GS, GS, GS, GS, GA, GB, GC, GH, GH, GH, GH, GX, GX, GR, GR, GX };
constexpr int pieceOf[ARTS] = { P_KICK, P_SNARE, P_SNARE, P_SNARE, P_SNARE, P_TOMHI, P_TOMMID, P_TOMLOW, P_HAT, P_HAT, P_HAT, P_PEDAL, P_CRASHL, P_CRASHR, P_RIDE, P_RIDE, P_CHINA };
constexpr int together[ARTS] = { 2, 4, 3, 3, 4, 3, 3, 3, 3, 3, 2, 2, 3, 3, 4, 3, 3 };                    // how many of one sound may overlap
constexpr float seat[ARTS] = { 0, -0.12f, -0.12f, -0.14f, -0.12f, -0.25f, 0.20f, 0.36f, -0.5f, -0.5f, -0.5f, -0.5f, -0.4f, 0.4f, 0.5f, 0.5f, 0.6f };      // where its close microphone sits, left to right
constexpr float kWet[GROUPS] = { 0.30f, 1.0f, 0.45f, 0.95f, 0.95f, 0.85f, 0.6f, 0.5f };                    // how much of a drum goes to the reverb
inline bool cymbal(int art) { return (art >= HAT_HALF && art <= HAT_OPEN) || art >= CRASH_L; }

struct Set {                                      // the knobs, once a block
    float level[GROUPS], tune[GROUPS], damp[GROUPS], pan[GROUPS];
    float mic[LAYERS] = { 1, 1, 1 }, rlen = 1, tuneAll = 0, dampAll = 0;
    float dyn = 1, human = 0.3f, hard = 0, sr = 44100;
    bool audience = false, choke = true;
    float kickEq[2] = {}, snareEq[2] = {};        // click, weight; crack, body: decibels
    float late[LANES] = {}, drunk = 0, sway = 0;  // samples; 0..1
};

struct Voice {
    const Hit* hit = nullptr;
    Kit* kit = nullptr;
    int art = 0;
    unsigned born = 0;
    int64_t at = 0;                               // 32.32 fixed point, frames
    float gain = 0, env = 1, roomEnv = 1, fade = 0;      // fade: how fast it is being stopped (0 = not)
    int age = 0;
    float g[9] = {};                              // the gains it ended the last stretch with: close; overheads L<l L<r R<l R<r; room, the same four
    bool fresh = true;
};

struct Engine {
    Voice voice[VOICES];
    Set set;
    Kit* kit = nullptr;
    Rng rng;
    unsigned clock = 0;
    int last[ARTS], before[ARTS];
    unsigned struck[PIECES] = {};                 // counts hits, for the lamps
    float strength[PIECES] = {};
    float bus[2][TICK] = {}, panNow[2][2] = {};
    Biquad eq[2][2];
    float eqSeen[2][2] = { { 99, 99 }, { 99, 99 } }, eqNow[2][2] = {};
    int sounding = 0;
    // hits on their way
    struct Later { int art; float vel; int64_t at; } later[LATER];
    int waiting = 0;
    int64_t now = 0, lastAt[LANES] = {};
    Rng tipsy;                                    // a chance of its own: `rng` must give 0.1.0's projects what it always gave them

    void reset()
    {
        waiting = 0; now = 0;
        for (auto& a : lastAt) a = 0;
        for (auto& v : voice) drop(v);
        for (int a = 0; a < ARTS; ++a) last[a] = before[a] = -1;
        for (auto& e : eq) for (auto& b : e) b.clear();
        for (auto& e : eqSeen) e[0] = e[1] = 99;
        for (int q = 0; q < 2; ++q) { eqNow[q][0] = q ? set.snareEq[0] : set.kickEq[0]; eqNow[q][1] = q ? set.snareEq[1] : set.kickEq[1]; }
        panOf(GK, KICK, panNow[0]); panOf(GS, SNARE, panNow[1]);
        sounding = 0;
    }
    void drop(Voice& v)
    {
        if (v.hit && v.kit) v.kit->users.fetch_sub(1, std::memory_order_acq_rel);
        v.hit = nullptr; v.kit = nullptr;
    }

    // ---- late hits -----------------------------------------------------------------------------------------------------------
    float drift(int lane) const                   // 0..1, slowly: about eight seconds there and back, every limb a little on its own
    {
        const float t = (float)std::fmod((double)now / set.sr, 1000.0);
        return 0.5f - 0.32f * std::cos(2 * kPi * 0.12f * t) - 0.18f * std::cos(2 * kPi * 0.31f * t + 0.9f * (float)lane);
    }
    void strike(int art, float vel)               // what a pad or a finger asks for: now, or a little later
    {
        const int lane = laneOf[art];
        float wait = set.late[lane];
        if (set.drunk > 0) { const float u = tipsy.uni(); wait += set.drunk * 0.085f * set.sr * u * std::sqrt(u); }      // mostly a little, now and then a lot
        if (set.sway > 0) wait += set.sway * 0.060f * set.sr * drift(lane);
        // the same limb never overtakes itself: an open hat and the closed one after it stay in that order
        const int64_t at = std::max(now + (int64_t)wait, lastAt[lane]);
        if (at <= now || waiting >= LATER) { play(art, vel); return; }
        lastAt[lane] = at;
        later[waiting++] = { art, vel, at };
    }
    void arrive()                                 // plays what is due, the earliest first
    {
        while (waiting > 0)
        {
            int k = 0;
            for (int i = 1; i < waiting; ++i) if (later[i].at < later[k].at) k = i;
            if (later[k].at > now) return;
            const Later h = later[k];
            for (int i = k + 1; i < waiting; ++i) later[i - 1] = later[i];
            --waiting;
            play(h.art, h.vel);
        }
    }
    int until(int n) const                        // at most n samples: up to the next one that is due
    {
        for (int i = 0; i < waiting; ++i) if (later[i].at - now < n) n = std::max(1, (int)(later[i].at - now));
        return n;
    }

    // ---- a hit ---------------------------------------------------------------------------------------------------------------
    void play(int art, float vel)
    {
        const int piece = pieceOf[art];
        ++struck[piece]; strength[piece] = vel;
        if (!kit || kit->count[art] < 1) return;
        vel = clampf(vel, 1.0f / 127, 1.0f);
        const float loose = set.human * (rng.uni() + rng.uni() - 1.0f);                                    // a triangle, -human .. human
        const float want = kit->top[art] + std::max(-42.0f, 40.0f * std::log10(vel) * set.dyn) + 3.5f * loose - 1.2f * set.human * (1 - vel);
        const int n = kit->count[art], first = kit->first[art];
        const float look = want + set.hard + 2.0f * set.human * rng.bi();
        // the closest four; of those within 2.5 dB of the closest any may play, but not the two heard last if there is a choice
        int cand[4]; float off[4]; int m = 0;
        for (int i = 0; i < n; ++i)
        {
            const float d = std::fabs(kit->hits[(size_t)(first + i)].level - look);
            int k = m < 4 ? m++ : 4;
            if (k == 4) { if (d >= off[3]) continue; k = 3; }
            while (k > 0 && off[k - 1] > d) { cand[k] = cand[k - 1]; off[k] = off[k - 1]; --k; }
            cand[k] = i; off[k] = d;
        }
        int good = 1;
        while (good < m && off[good] < off[0] + 2.5f) ++good;
        if (good < 2 && m > 1 && off[1] < off[0] + 9.0f) good = 2;
        int pool[4], p = 0;
        for (int k = 0; k < good; ++k) if (cand[k] != last[art] && cand[k] != before[art]) pool[p++] = cand[k];
        if (!p) for (int k = 0; k < good; ++k) if (cand[k] != last[art]) pool[p++] = cand[k];
        if (!p) pool[p++] = cand[0];
        const int pick = pool[std::min(p - 1, (int)(rng.uni() * (float)p))];
        before[art] = last[art]; last[art] = pick;

        if (set.choke && groupOf[art] == GH)
            for (auto& v : voice)
                if (v.hit && groupOf[v.art] == GH && v.art != HAT_FOOT)
                    stop(v, art == HAT_OPEN ? 0.09f : art == HAT_HALF ? 0.045f : 0.018f);
        int same = 0;
        Voice* oldest = nullptr;
        for (auto& v : voice)
            if (v.hit && v.art == art && v.fade == 0.0f) { ++same; if (!oldest || (int)(v.born - oldest->born) < 0) oldest = &v; }
        if (same >= together[art] && oldest) stop(*oldest, 0.030f);
        Voice* to = nullptr;
        for (auto& v : voice) if (!v.hit) { to = &v; break; }
        if (!to)                                  // all busy: the one that is quietest by now
        {
            float least = 1e9f;
            for (auto& v : voice) { const float s = v.gain * v.env * (v.fade > 0 ? 0.2f : 1.0f) / (1.0f + (float)v.age / set.sr); if (s < least) { least = s; to = &v; } }
            drop(*to);
        }
        *to = Voice();
        to->hit = &kit->hits[(size_t)(first + pick)];
        to->kit = kit; to->art = art; to->born = clock++;
        kit->users.fetch_add(1, std::memory_order_acq_rel);
        to->gain = dB(clampf(want - to->hit->level, -40.0f, 10.0f));
    }
    void stop(Voice& v, float seconds) { const float r = 1.0f / (seconds * set.sr); if (r > v.fade) v.fade = r; }
    void stopAll(float seconds) { for (auto& v : voice) if (v.hit) stop(v, seconds); }
    void grab(int art)                            // a hand on the cymbal
    {
        for (auto& v : voice)
            if (v.hit && cymbal(v.art) && groupOf[v.art] == groupOf[art] && (groupOf[art] != GX || v.art == art) && v.age > (int)(0.25f * set.sr)) stop(v, 0.055f);
    }

    // ---- sound ---------------------------------------------------------------------------------------------------------------
    static float damping(float d, bool metal)     // seconds
    {
        return metal ? 3.0f * std::pow(0.018f, d) : 1.1f * std::pow(0.026f, d);
    }
    void panOf(int g, int art, float* out) const
    {
        float p = clampf(seat[art] + set.pan[g], -1, 1);
        if (set.audience) p = -p;
        const float a = (p + 1) * 0.25f * kPi;
        out[0] = 1.41421f * std::cos(a); out[1] = 1.41421f * std::sin(a);
    }

    // one layer of one voice into two outputs; g -> t are the gains at the start and the end of the stretch
    template <bool STEREO>
    static void add(const Layer& y, int64_t at, int64_t step, int n, float* L, float* R, const float* g, const float* t)
    {
        const int i0 = (int)(at >> 32);
        if (i0 >= y.frames - 4) return;
        const float k = 1.0f / (float)n;
        float a = g[0], b = g[1], c = g[2], d = g[3];
        const float da = (t[0] - a) * k, db_ = (t[1] - b) * k, dc = (t[2] - c) * k, dd = (t[3] - d) * k;
        const int16_t* l = y.l; const int16_t* r = y.r;
        if (step == ((int64_t)1 << 32) && (at & 0xFFFFFFFF) == 0)
        {
            const int m = std::min(n, y.frames - i0);
            l += i0; r += i0;
            for (int i = 0; i < m; ++i)
            {
                const float f = (float)i, x = (float)l[i];
                if (STEREO) { const float z = (float)r[i]; L[i] += (a + f * da) * x + (b + f * db_) * z; R[i] += (c + f * dc) * x + (d + f * dd) * z; }
                else { L[i] += (a + f * da) * x; (void)R; }
            }
            return;
        }
        for (int i = 0; i < n; ++i)
        {
            const int j = (int)(at >> 32);
            if (j >= y.frames - 3) return;
            const float f = (float)(uint32_t)(at & 0xFFFFFFFF) * (1.0f / 4294967296.0f);
            at += step;
            const int p = j > 0 ? j - 1 : 0;
            const float w0 = f * (-0.5f + f * (1.0f - 0.5f * f)), w1 = 1.0f + f * f * (-2.5f + 1.5f * f), w2 = f * (0.5f + f * (2.0f - 1.5f * f)), w3 = f * f * (-0.5f + 0.5f * f);
            const float x = w0 * (float)l[p] + w1 * (float)l[j] + w2 * (float)l[j + 1] + w3 * (float)l[j + 2];
            if (STEREO)
            {
                const float z = w0 * (float)r[p] + w1 * (float)r[j] + w2 * (float)r[j + 1] + w3 * (float)r[j + 2];
                L[i] += a * x + b * z; R[i] += c * x + d * z;
                b += db_; c += dc; d += dd;
            }
            else L[i] += a * x;
            a += da;
        }
    }

    // n <= TICK samples: the kit in stereo, and what goes to the reverb
    void render(float* L, float* R, float* S, int n)
    {
        std::memset(L, 0, sizeof(float) * (size_t)n); std::memset(R, 0, sizeof(float) * (size_t)n); std::memset(S, 0, sizeof(float) * (size_t)n);
        std::memset(bus, 0, sizeof bus);
        float mono[TICK] = {}, none[TICK] = {};
        sounding = 0;
        now += n;
        const float natural = 44100.0f / set.sr, dt = (float)n / set.sr;
        for (auto& v : voice)
        {
            if (!v.hit) continue;
            const int g = groupOf[v.art];
            const float cents = set.tune[g] + set.tuneAll;
            const double ratio = (double)natural * (std::fabs(cents) < 0.005f ? 1.0 : std::exp2((double)cents / 12.0));
            const int64_t step = (int64_t)(ratio * 4294967296.0 + 0.5);
            if (!v.fresh)                         // the first stretch is at full level
            {
                if (v.fade > 0) v.env *= std::exp(-(float)n * v.fade);
                const float d = 1 - (1 - set.damp[g]) * (1 - set.dampAll);
                if (d > 0.004f) v.env *= std::exp(-dt / damping(d, cymbal(v.art) || v.art == HAT_SHUT));
                if (set.rlen < 0.995f && (float)v.age > (0.05f + 0.75f * set.rlen * set.rlen) * set.sr) v.roomEnv *= std::exp(-dt / 0.022f);
            }
            const float e = v.gain * v.env * set.level[g];
            float t[9], p[2];
            const Hit& h = *v.hit;
            panOf(g, v.art, p);
            const bool own = g == GK || g == GS;
            const float cl = e * set.mic[0] * h.layer[0].gain;
            // the overheads and the room: 0 leaves the picture as recorded, the knob leans it over
            const float q = set.pan[g], keepL = std::min(1.0f, 1 - q), keepR = std::min(1.0f, 1 + q), toR = 0.75f * std::max(0.0f, q), toL = 0.75f * std::max(0.0f, -q);
            float mx[4] = { keepL, toL, toR, keepR };                      // L from l, L from r, R from l, R from r
            if (set.audience) { std::swap(mx[0], mx[2]); std::swap(mx[1], mx[3]); }
            const float ov = e * set.mic[1] * h.layer[1].gain, rm = e * v.roomEnv * set.mic[2] * h.layer[2].gain;
            t[0] = cl;
            for (int i = 0; i < 4; ++i) { t[1 + i] = ov * mx[i]; t[5 + i] = rm * mx[i]; }
            if (v.fresh) { for (int i = 0; i < 9; ++i) v.g[i] = t[i]; v.fresh = false; }
            if (h.layer[0].frames > 0)
            {
                std::memset(mono, 0, sizeof mono);
                const float from[4] = { v.g[0], 0, 0, 0 }, to[4] = { t[0], 0, 0, 0 };
                add<false>(h.layer[0], v.at, step, n, mono, none, from, to);
                if (own) { float* b = bus[g == GS]; for (int i = 0; i < n; ++i) b[i] += mono[i]; }
                else for (int i = 0; i < n; ++i) { L[i] += p[0] * mono[i]; R[i] += p[1] * mono[i]; }
                const float w = kWet[g];
                for (int i = 0; i < n; ++i) S[i] += w * mono[i];
            }
            if (h.layer[1].frames > 0)
            {
                add<true>(h.layer[1], v.at, step, n, L, R, v.g + 1, t + 1);
                const float send[4] = { 0.8f * kWet[g] * h.layer[1].gain * v.gain * v.env * set.level[g], 0, 0, 0 };      // the reverb hears a hit however far down the overheads are
                add<false>(h.layer[1], v.at, step, n, S, none, send, send);
            }
            if (h.layer[2].frames > 0) add<true>(h.layer[2], v.at, step, n, L, R, v.g + 5, t + 5);
            for (int i = 0; i < 9; ++i) v.g[i] = t[i];
            v.at += step * n;
            v.age += n;
            ++sounding;
            if ((int)(v.at >> 32) >= h.length - 4 || v.env < 2e-4f) drop(v);
        }
        for (int q = 0; q < 2; ++q)               // the kick's and the snare's own microphones have an equaliser each
        {
            const float to[2] = { q ? set.snareEq[0] : set.kickEq[0], q ? set.snareEq[1] : set.kickEq[1] };
            static const float hz[2][2] = { { 3600, 58 }, { 4600, 205 } }, wide[2][2] = { { 0.8f, 0.9f }, { 0.7f, 0.9f } };
            float pan[2];
            panOf(q ? GS : GK, q ? SNARE : KICK, pan);
            for (int b = 0; b < 2; ++b)
            {
                eqNow[q][b] += (to[b] - eqNow[q][b]) * std::min(1.0f, dt / 0.03f);
                if (std::fabs(eqNow[q][b] - to[b]) < 0.02f) eqNow[q][b] = to[b];
                if (eqNow[q][b] != eqSeen[q][b]) { eqSeen[q][b] = eqNow[q][b]; eq[q][b].peak(hz[q][b], wide[q][b], eqNow[q][b], set.sr); }
                if (eqNow[q][b] != 0.0f) for (int i = 0; i < n; ++i) bus[q][i] = eq[q][b].run(bus[q][i]);
                else eq[q][b].clear();
            }
            const float a = std::min(1.0f, dt / 0.02f), k = 1.0f / (float)n;
            const float l0 = panNow[q][0], r0 = panNow[q][1];
            for (int c = 0; c < 2; ++c) panNow[q][c] += (pan[c] - panNow[q][c]) * a;
            const float dl = (panNow[q][0] - l0) * k, dr = (panNow[q][1] - r0) * k;
            for (int i = 0; i < n; ++i) { L[i] += (l0 + dl * (float)i) * bus[q][i]; R[i] += (r0 + dr * (float)i) * bus[q][i]; }
        }
    }
};

}  // namespace dz
