// GreasyCratez Drumz: four recorded drum kits, the whole kit on the screen. SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// Signal flow (kit file src/dz_kit.h, hits and voices src/dz_engine.h, effects src/dz_fx.h):
//   pads / keys / fingers on the kit of PLAY -> a sound and a strength -> (late, drunk) -> the recording that fits, never the same twice running
//   -> close microphone (kick and snare with their own equaliser), overheads, room; per drum: level, tune, damp, pan
//   -> low cut -> punch and sustain -> drive -> tone -> squash -> tape -> + reverb -> width -> volume -> peak catcher
//
// Parameters (the list, order and ids live in tools/panel.py, which writes src/dz_params.h; never reorder them):
//   0 Volume (the MPC nudges parameter 0 on every load, so it is the harmless one), then the pages in order:
//     PLAY          which kit; tune, damp and room for all of it
//     DRUMS, TOMS   level, tune, damp and pan of the eight drums and cymbals
//     MICS          close, overheads, room length; the kick's and snare's own tone; reverb
//     TONE          punch, sustain, squash, drive; equaliser; tape; width
//     FEEL          the screen, the dynamics, the hi-hat, the pads
//   After the sound: X and Y of each piece's touch pad, and one lamp a piece (which struck picture shows).
//   Since 0.2.0, after all of that so that older projects keep every number (their page is BUILD):
//     Kick From ..   which kit each of eight parts comes from; As Kit = the one on PLAY
//     Kick Late ..   how late each of six limbs plays; Drunk = every hit by its own chance; Sway = a slow drift behind the beat
//   All of these start at "exactly as 0.1.0", and an older project or program puts them there (before()).
//   Last, the PADS page: Learn (which sound waits for a pad) and a read-out a sound. The pad map itself is map_: saved in the
//   project's state, and in pads.dat in the plugin folder so that a new Drumz track starts with the same pads.
//
// Threads: the worker reads and unpacks a kit (Content/Kits) and hands it over through pending_; the audio thread hands the old one
// back through retired_, and the worker frees it when no voice plays from it any more. process() never allocates, locks or reads.
// The worker keeps the eight parts of the newest kit (have_), so swapping one drum reads only that drum.
//
// The recordings: see Content/Kits/CREDITS.txt.
#include "dz_engine.h"
#include "dz_fx.h"
#include "dz_bank.h"
#include "gc_preset_report.h"

#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>
#if defined(__linux__)
#include <sys/resource.h>
#include <sys/syscall.h>
#include <unistd.h>
#endif

using namespace dz;

class Drumz : public mpc::Plugin {
    static constexpr float TRIM = 0.26f;          // the recordings' scale -> ours
    std::unique_ptr<Engine> engine;
    std::unique_ptr<Fx> fx;
    FxSet set_;
    std::atomic<bool> clear{true};
    float sr = 44100.0f;
    float mics[LAYERS] = {};
    // the fingers, one per piece's pad
    struct Finger { float x = 0, y = 0, gx = 0, gy = 0, px = 0, py = 0, way = 0; int wait = 0, waited = 0, quiet = 1 << 28, since = 0, piece = -1; bool down = false, lifts = false; } finger[PIECES];
    // the lamps
    unsigned seen[PIECES] = {};
    float age[PIECES] = {};
    int lampClock = 0, hush = 0;
    // the hi-hat's pedal (controller 4)
    float pedal = -1;
    // kits
    std::string folder;
    std::atomic<Kit*> pending_{nullptr}, retired_[4];
    std::atomic<int> loaded_{-1};                 // keyOf the newest kit
    Blocks have_;                                 // the worker's
    std::atomic<bool> letGo_{false}, stop_{false};
    std::thread worker_;
    std::mutex wakeMutex_;
    std::condition_variable wake_;
    bool waited_ = false;

    // the player's own pads: a note's sound; -1 = as built, ARTS = nothing
    std::atomic<signed char> map_[128];
    std::atomic<bool> keep_{false};              // the player changed it: the worker writes pads.dat
    int learnLeft = 0, learnFor = 0;

    static mpc::PluginInfo infoForHost() {
        mpc::PluginInfo i;
        i.name = "Drumz";
        i.vendor = "GreasyCratez";
        i.isInstrument = true;
        i.uniqueId = MPC_FOURCC('D', 'r', 'm', 'z');     // == "uid" in plugin.json
        i.version = 2000;                               // 0.2.0 = X*10000 + Y*1000 + Z*10
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 220500;
        return i;
    }
    static int pick(float x, int n) { return std::min(n - 1, std::max(0, int(x + 0.5f))); }
    static int whole(float x) { return int(std::floor(x + 0.5f)); }

    static int from(float choice, float kit) { const int c = pick(choice, kKits + 1); return c ? c - 1 : pick(kit, kKits); }
    Choice wanted() const {                                              // which kit file each part is to come from
        Choice c{};
        for (int k = 0; k < PARTS; k++) c[size_t(k)] = from(get(kMore + k), get(kkit));
        return c;
    }

    // ---- parameters -> settings, once a block ------------------------------------------------------------------
    void derive(const float* p, int frames, bool snap) {
        auto pc = [&](int k) { return p[k] * 0.01f; };
        Set& s = engine->set;
        FxSet& f = set_;
        s.sr = f.sr = sr;
        static_assert(kpank == klevk + 3 && klevs == klevk + 4 && klevr == klevk + 28, "the drums lie side by side");
        for (int g = 0; g < GROUPS; g++) {
            const int o = klevk + 4 * g;
            s.level[g] = p[o] <= -23.95f ? 0.0f : dB(p[o]) * TRIM;
            s.tune[g] = p[o + 1]; s.damp[g] = pc(o + 2); s.pan[g] = pc(o + 3);
        }
        const float want[LAYERS] = {sq(p[kclose] / 80), sq(p[kover] / 70), sq(p[kroom] / 50)};
        const float a = snap ? 1.0f : std::min(1.0f, float(frames) / (0.03f * sr));
        for (int i = 0; i < LAYERS; i++) { mics[i] += (want[i] - mics[i]) * a; s.mic[i] = mics[i]; }
        s.rlen = pc(krlen); s.tuneAll = p[ktune]; s.dampAll = pc(kdamp);
        s.dyn = pc(kdyn); s.human = pc(khuman); s.hard = 10 * pc(khard);
        static_assert(kfromchina == kMore + PARTS - 1 && klater == klatek + LANES - 1, "the parts and the limbs lie side by side");
        for (int k = 0; k < LANES; k++) s.late[k] = p[klatek + k] * 0.001f * sr;
        s.drunk = pc(kdrunk); s.sway = pc(ksway);
        s.audience = p[kview] > 0.5f; s.choke = p[khchoke] > 0.5f;
        s.kickEq[0] = 12 * pc(kclick); s.kickEq[1] = 9 * pc(kweight); s.snareEq[0] = 10 * pc(kcrack); s.snareEq[1] = 9 * pc(kbody);

        f.punch = pc(kpunch); f.sustain = pc(ksustain); f.squeeze = pc(ksquash); f.drive = pc(kdrive);
        f.bassDb = p[kbass]; f.midDb = p[kmid]; f.trebleDb = p[ktreble]; f.lowCut = p[klcut];
        f.lofi = pc(ktape); f.tape = 0.62f; f.hcut = p[khcut]; f.lcut = 45; f.wow = pc(kwow); f.hiss = pc(khiss);
        f.dust = 0; f.bits = 0; f.rate = 0; f.mono = 0.3f; f.hum = 0; f.alias = 0; f.pump = 0;
        f.flutter = 0.6f * f.wow; f.warp = 0.3f * f.wow; f.drops = 0.3f * f.wow;
        f.rMix = pc(krev); f.rSize = pc(krsize); f.rDamp = pc(krdamp); f.late = p[krpre] * 0.001f * sr;
        f.width = pc(kwidth); f.volume = dB(p[kvolume]);
    }
    static float sq(float x) { return x * x; }

    // ---- MIDI --------------------------------------------------------------------------------------------------
    // The sixteen pads A01..A16 are notes 36..51. Standard is the General MIDI drum map; Kit Order puts the kit in rows.
    // An MPC whose pads start lower (A01 = 29) sends 29..34 from its first six pads: those, and every note under them,
    // play a repeating run of six, so no pad down there is silent.
    // the sound a note has, before the hi-hat's pedal; asBuilt ignores the player's map
    int artAt(int note, bool kitOrder, bool asBuilt = false) const {
        const int own = asBuilt ? -1 : int(map_[note].load(std::memory_order_relaxed));
        if (own >= 0) return own < ARTS ? own : -1;
        static const signed char low[6] = {HAT_OPEN, TOM_MID, TOM_HI, CRASH_L, RIDE, CRASH_R};        // 29..34
        static const signed char standard[16] = {KICK, STICK, SNARE, GHOST, RIMSHOT, TOM_LOW, HAT_SHUT, TOM_LOW, HAT_FOOT, TOM_MID, HAT_OPEN, TOM_MID, TOM_HI, CRASH_L, TOM_HI, RIDE};
        static const signed char order[16] = {KICK, SNARE, HAT_SHUT, HAT_OPEN, STICK, RIMSHOT, HAT_FOOT, HAT_HALF, TOM_LOW, TOM_MID, TOM_HI, GHOST, CRASH_L, CRASH_R, RIDE, BELL};
        int a = -1;
        if (note >= 36 && note <= 51) a = (kitOrder ? order : standard)[note - 36];
        else if (note < 35) a = low[(note + 1) % 6];
        else switch (note) {
            case 35: a = KICK; break;
            case 52: case 58: a = CHINA; break;
            case 53: case 56: a = BELL; break;
            case 54: case 60: a = HAT_HALF; break;
            case 55: case 57: a = CRASH_R; break;
            case 59: a = RIDE; break;
            default: break;
        }
        return a;
    }
    int soundOf(int note, const float* p) const {
        int a = artAt(note, p[kmap] > 0.5f);
        if (a == HAT_SHUT) {
            const float open = std::max(p[khopen] * 0.01f, pedal);
            a = open < 0.25f ? HAT_SHUT : open < 0.72f ? HAT_HALF : HAT_OPEN;
        }
        return a;
    }
    // the pad the screen names for a sound: one the player chose, else the first that has it; 128 = none
    int padOf(int art, bool kitOrder) const {
        for (int n = 0; n < 128; n++) if (map_[n].load(std::memory_order_relaxed) == art) return n;
        for (int k = 0; k < 128; k++) { const int n = (k + 36) % 128; if (artAt(n, kitOrder) == art) return n; }
        return 128;
    }
    void give(int note, int art, bool kitOrder) {
        const bool same = artAt(note, kitOrder, true) == art;
        map_[note].store(static_cast<signed char>(same ? -1 : art < 0 ? int(ARTS) : art), std::memory_order_relaxed);
    }
    // the player hit a pad while a sound waits: that pad takes the sound, and the sound's old pad takes what this one had
    void learnt(int art, int note, bool kitOrder) {
        const int old = padOf(art, kitOrder), other = artAt(note, kitOrder);
        if (old == note) return;
        map_[note].store(static_cast<signed char>(art), std::memory_order_relaxed);
        if (old < 128) give(old, other, kitOrder);
        keep_.store(true, std::memory_order_release);
    }
    void turn(int j, int value) { if (whole(get(j)) != value) { set(j, float(value)); notifyHostParameterChanged(j); } }
    void stopLearning(float* p) { turn(klearn, 0); p[klearn] = 0; learnFor = 0; }
    void pads(float* p, int frames) {
        if (whole(p[klearn]) > ARTS) {                                   // Reset All
            for (auto& m : map_) m.store(-1, std::memory_order_relaxed);
            keep_.store(true, std::memory_order_release);
            stopLearning(p);
        }
        const int learn = whole(p[klearn]);
        if (learn != learnFor) { learnFor = learn; learnLeft = int(10 * sr); }
        else if (learnFor > 0 && (learnLeft -= frames) <= 0) stopLearning(p);       // forgotten: the next hit is just a hit
    }
    void showPads(const float* p) {
        for (int a = 0; a < ARTS; a++) turn(kpad0 + a, padOf(a, p[kmap] > 0.5f));
    }
    static float curved(float v, float c) { return std::pow(clampf(v, 0.008f, 1), std::exp2(c * 0.012f)); }
    void midi(const mpc::MidiEvent& e, float* p) {
        if (e.isNoteOn()) {
            if (const int learn = whole(p[klearn]); learn >= 1 && learn <= ARTS) {
                learnt(learn - 1, e.note() & 127, p[kmap] > 0.5f);
                stopLearning(p);
            }
            const int a = soundOf(e.note() & 127, p);
            if (a >= 0) engine->strike(a, curved(float(e.velocity()) / 127.0f, p[kcurve]));
            return;
        }
        if (e.status() == 0xA0) {
            const int a = soundOf(e.data[1] & 127, p);
            if (a >= 0 && e.data[2] >= 100 && p[kgrab] > 0.5f) engine->grab(a);
            return;
        }
        if (!e.isController()) return;
        const int cc = e.controller(), v = e.controllerValue();
        if (cc == 4) {                                                   // an electronic hi-hat's pedal: 127 = down
            const float was = pedal;
            pedal = 1.0f - float(v) / 127.0f;
            if (was > 0.3f && pedal < 0.08f) engine->strike(HAT_FOOT, 0.6f);
        }
        else if (cc == 121) pedal = -1;
        else if (cc == 120) { engine->waiting = 0; engine->stopAll(0.01f); }                      // (all notes off, 123, lets a cymbal ring out)
    }

    // ---- the screen --------------------------------------------------------------------------------------------
  public:
    // what a finger on a pixel of the kit's picture hits, and how hard: 0..1
    static int touched(float px, float py, float edge, bool brushes, int& piece, float& vel) {
        for (int go = 0; go < 2; go++)
            for (int k = 0; k < PIECES; k++) {
                const int n = front[k];
                const float* m = face[n].m;
                const float w = m[6] * px + m[7] * py + m[8];
                if (std::fabs(w) < 1e-9f) continue;
                const float u = (m[0] * px + m[1] * py + m[2]) / w, v = (m[3] * px + m[4] * py + m[5]) / w, r = std::sqrt(u * u + v * v);
                if (!(r <= (go ? 1.16f : 1.0f))) continue;
                piece = n;
                const float q = std::min(r, 1.0f);
                vel = 1;
                switch (n) {
                    case P_KICK: return KICK;
                    case P_PEDAL: return HAT_FOOT;
                    case P_SNARE:
                        if (r >= 0.80f) { if (v > 0) return RIMSHOT; return brushes ? GHOST : STICK; }
                        vel = 1 - 0.75f * edge * std::pow(q / 0.8f, 1.6f);
                        return SNARE;
                    case P_TOMHI: case P_TOMMID: case P_TOMLOW:
                        vel = 1 - 0.75f * edge * std::pow(q, 1.6f);
                        return n == P_TOMHI ? TOM_HI : n == P_TOMMID ? TOM_MID : TOM_LOW;
                    case P_HAT:
                        vel = 1 - 0.6f * edge * u * u;
                        return v < 0.12f ? HAT_SHUT : v < 0.58f ? HAT_HALF : HAT_OPEN;
                    case P_RIDE:
                        if (r < 0.28f) return BELL;
                        vel = 1 - 0.5f * edge * q * q;
                        return RIDE;
                    default:                                             // a crash is loudest at its edge
                        vel = 1 - 0.6f * edge * (1 - q);
                        return n == P_CRASHL ? CRASH_L : n == P_CRASHR ? CRASH_R : CHINA;
                }
            }
        piece = -1; vel = 0;
        return -1;
    }
  private:
    void tap(int art, float vel, const float* p) {
        vel = clampf(vel * p[ktlevel] * 0.01f, 0.02f, 1);
        engine->strike(art, vel);
        if (p[kckick] > 0.5f && (art == CRASH_L || art == CRASH_R || art == CHINA)) engine->strike(KICK, std::min(1.0f, vel * 1.05f));
    }
    // A pad writes X, then Y, sometimes a block apart; when the finger lifts both go back to 0 (ResetOnGestureEnd). Should an MPC not do
    // that, a rest of 0.13 s or a jump counts as a new tap until the first lift has been seen.
    void fingers(const float* p, int frames) {
        const bool brushes = from(p[kfromsnare], p[kkit]) == 3;
        for (int k = 0; k < PIECES; k++) {
            Finger& f = finger[k];
            const float x = p[kSound + 2 * k], y = p[kSound + 2 * k + 1];
            f.quiet = std::min(1 << 28, f.quiet + frames); f.since = std::min(1 << 28, f.since + frames);
            if (x != f.x || y != f.y) {
                const bool lift = x == 0 && y == 0;
                const float jump = std::fabs(x - f.x) * face[k].pad[2] + std::fabs(y - f.y) * face[k].pad[3];
                if (lift && f.down) {                                    // a tap shorter than the wait still counts, where it last was
                    f.lifts = true;
                    if (f.wait > 0 && f.piece < 0 && f.gx > 0) { f.x = f.gx; f.y = f.gy; land(k, p, brushes); }
                    f.down = false; f.wait = 0; f.piece = -1; f.gx = f.gy = 0;
                }
                else if (!lift) {
                    if (!f.down || (!f.lifts && (f.quiet > int(0.13f * sr) || jump > 24))) { f.down = true; f.piece = -1; }
                    if (f.wait <= 0) { f.wait = int(0.0055f * sr); f.waited = 0; }
                }
                f.x = x; f.y = y; f.quiet = 0;
                if (x > 0 && y > 0) { f.gx = x; f.gy = y; }
            }
            if (f.wait <= 0) continue;
            f.waited += frames;
            if ((f.wait -= frames) > 0) continue;
            if ((f.x == 0 || f.y == 0) && f.waited < int(0.016f * sr)) { f.wait = 1; continue; }        // only one of the two is in
            f.wait = 0;
            land(k, p, brushes);
        }
    }
    void land(int k, const float* p, bool brushes) {
        Finger& f = finger[k];
        const float px = face[k].pad[0] + f.x * face[k].pad[2], py = face[k].pad[1] + (1 - f.y) * face[k].pad[3];
        int piece = -1; float vel = 0;
        const int art = touched(px, py, p[ktedge] * 0.01f, brushes, piece, vel);
        if (art < 0) { f.piece = -1; f.px = px; f.py = py; return; }
        if (piece != f.piece) { f.piece = piece; f.way = 0; f.since = 0; tap(art, vel, p); }
        else if (brushes && piece == P_SNARE) {                          // stirring with the brush
            f.way += std::fabs(px - f.px) + std::fabs(py - f.py);
            if (f.way > 60 && f.since > int(0.10f * sr)) { tap(GHOST, clampf(0.25f + f.way * 0.05f / (float(f.since) / sr) * 0.01f, 0.3f, 0.85f), p); f.way = 0; f.since = 0; }
        }
        f.px = px; f.py = py;
    }
    void settle(const float* p) {                                        // after a load: where the pads stand is not a touch
        for (int k = 0; k < PIECES; k++) { const bool l = finger[k].lifts; finger[k] = Finger(); finger[k].lifts = l; finger[k].x = p[kSound + 2 * k]; finger[k].y = p[kSound + 2 * k + 1]; }
        hush = int(2 * sr);
    }

    void lamps(int frames, const float* p) {
        bool now = false;
        for (int k = 0; k < PIECES; k++) {
            if (engine->struck[k] != seen[k]) { seen[k] = engine->struck[k]; age[k] = 0; now = true; }
            else age[k] = std::min(10.0f, age[k] + float(frames) / sr);
        }
        if (hush > 0) { hush -= frames; return; }
        if ((lampClock -= frames) > 0 && !now) return;
        if (lampClock <= 0) lampClock = int(sr / 18);
        static constexpr int part[PIECES] = {PT_HAT, PT_SNARE, PT_KICK, PT_TOMS, PT_TOMS, PT_TOMS, PT_CRASH, PT_CRASH, PT_RIDE, PT_CHINA, -1};
        static_assert(P_HAT == 0 && P_SNARE == 1 && P_KICK == 2 && P_CRASHL == 6 && P_RIDE == 8 && P_CHINA == 9 && P_PEDAL == 10, "the order of part[]");
        int sent = 0;
        for (int i = 0; i < PIECES && sent < 5; i++) {
            const int k = (i + lampNext) % PIECES;
            const int kit = part[k] < 0 ? pick(p[kkit], kKits) : from(p[kMore + std::max(0, part[k])], p[kkit]);       // the struck picture in its own finish
            const int lv = age[k] < 0.075f ? 1 + 2 * kit : age[k] < 0.19f ? 2 + 2 * kit : 0;
            const int j = kSound + 2 * PIECES + k;
            if (whole(get(j)) == lv) continue;                           // the lamp itself, so one saved in mid flash goes out
            set(j, float(lv));
            notifyHostParameterChanged(j);
            sent++;
        }
        lampNext = (lampNext + 5) % PIECES;
    }
    int lampNext = 0;

    // ---- kits --------------------------------------------------------------------------------------------------
    std::atomic<Kit*>* freeSlot() { for (auto& r : retired_) if (!r.load(std::memory_order_acquire)) return &r; return nullptr; }
    void takeKit() {
        const bool go = letGo_.load(std::memory_order_acquire);
        if (!go && !pending_.load(std::memory_order_acquire)) return;
        std::atomic<Kit*>* slot = nullptr;
        if (engine->kit && !(slot = freeSlot())) return;
        Kit* old = engine->kit;
        engine->kit = go ? nullptr : pending_.exchange(nullptr, std::memory_order_acq_rel);
        if (go) { engine->stopAll(0.03f); letGo_.store(false, std::memory_order_release); }
        for (int a = 0; a < ARTS; a++) engine->last[a] = engine->before[a] = -1;
        if (old) slot->store(old, std::memory_order_release);
    }
    // kilobytes the system could still give, or -1 where that is not known
    static long memoryLeft() {
#if defined(__linux__)
        FILE* f = std::fopen("/proc/meminfo", "r");
        if (!f) return -1;
        char line[128]; long v = -1;
        while (std::fgets(line, sizeof line, f)) if (std::sscanf(line, "MemAvailable: %ld", &v) == 1) break;
        std::fclose(f);
        return v;
#else
        return -1;
#endif
    }
    void sweep() {
        for (auto& r : retired_)
            if (Kit* k = r.load(std::memory_order_acquire))
                if (k->users.load(std::memory_order_acquire) == 0) { r.store(nullptr, std::memory_order_release); delete k; }
    }
    void nap(int ms) { std::unique_lock<std::mutex> lk(wakeMutex_); wake_.wait_for(lk, std::chrono::milliseconds(ms), [this] { return stop_.load(); }); }
    // pads.dat: the 128 entries of map_, as they are
    void readPads() {
        FILE* f = std::fopen((folder + "/pads.dat").c_str(), "rb");
        if (!f) return;
        uint8_t b[129];
        if (std::fread(b, 1, sizeof b, f) == 128) loadExtraState(b, 128);
        std::fclose(f);
    }
    void writePads() {
        uint8_t b[128];
        for (int n = 0; n < 128; n++) b[n] = static_cast<uint8_t>(map_[n].load(std::memory_order_relaxed));
        const std::string to = folder + "/pads.dat", tmp = to + ".tmp";
        FILE* f = std::fopen(tmp.c_str(), "wb");
        if (!f) return;                                                  // a read-only drive: the project still has it
        const bool ok = std::fwrite(b, 1, sizeof b, f) == sizeof b;
        if (std::fclose(f) || !ok) { std::remove(tmp.c_str()); return; }
#if defined(_WIN32)
        std::remove(to.c_str());
#endif
        std::rename(tmp.c_str(), to.c_str());
    }
    void saveExtraState(std::vector<uint8_t>& out) override {
        for (auto& m : map_) out.push_back(static_cast<uint8_t>(m.load(std::memory_order_relaxed)));
    }
    void loadExtraState(const uint8_t* data, size_t size) override {
        if (size != 128) return;
        for (int n = 0; n < 128; n++) {
            const int v = static_cast<signed char>(data[n]);
            map_[n].store(static_cast<signed char>(v >= 0 && v <= ARTS ? v : -1), std::memory_order_relaxed);
        }
    }
    void workerLoop() {
#if defined(__linux__)
        setpriority(PRIO_PROCESS, (id_t)syscall(SYS_gettid), 10);
#endif
        int failed = -1;
        while (!stop_.load()) {
            sweep();
            if (keep_.exchange(false, std::memory_order_acq_rel)) writePads();
            const Choice parts = wanted();
            const int want = keyOf(parts);
            if (want != loaded_.load() && want != failed && !pending_.load(std::memory_order_acquire)) {
                // little memory: give the old kit back first (a second of silence) instead of holding two
                int other = 0;
                for (size_t k = 0; k < PARTS; k++) other += !have_[k] || have_[k]->from != parts[k];
                const long left = memoryLeft();
                if (loaded_.load() >= 0 && left >= 0 && left < (other > PARTS / 2 ? 400000 : 200000)) {
                    for (size_t k = 0; k < PARTS; k++) if (have_[k] && have_[k]->from != parts[k]) have_[k].reset();
                    letGo_.store(true, std::memory_order_release);
                    for (int i = 0; i < 40 && !stop_.load() && letGo_.load(); i++) nap(10);
                    for (int i = 0; i < 40 && !stop_.load(); i++) { sweep(); bool any = false; for (auto& r : retired_) any = any || r.load(); if (!any) break; nap(10); }
                }
                Kit* k = swapBlocks(folder, parts, stop_, have_) ? makeKit(have_) : nullptr;
                if (k) { failed = -1; delete pending_.exchange(k, std::memory_order_acq_rel); loaded_.store(want, std::memory_order_release); }
                else failed = want;
            }
            nap(20);
        }
    }

  public:
    Drumz() : mpc::Plugin(infoForHost()), engine(std::make_unique<Engine>()), fx(std::make_unique<Fx>()) {
        std::vector<float> seed;
        for (int j = 0; j < Count; j++) {
            auto d = descriptor(j);
            if ((j >= kSound && j < kMore) || j >= klearn) d.automatable = false;
            addParam(d);
            if (j < kSound) seed.push_back(d.def);
        }
        for (const auto& program : factoryBank) {
            std::vector<float> v = seed;                                 // a program ends before the screen's parameters
            for (int j = 0; j < program.count; j++) if (program.values[j].id < kSound) v[size_t(program.values[j].id)] = program.values[j].value;      // the rest: setMore
            addProgram(program.name, v);
        }
        for (auto& r : retired_) r.store(nullptr);
        for (auto& a : age) a = 10;
        folder = mpc::detail::computePluginFolder();                     // (not mpc::pluginFolder(): its static crashes at unload)
        for (auto& m : map_) m.store(-1);
        readPads();
        engine->reset(); fx->reset(sr);
    }
    ~Drumz() override {
        stopWorker();
        if (keep_.exchange(false)) writePads();
        delete pending_.exchange(nullptr);
        delete engine->kit;
        for (auto& r : retired_) delete r.exchange(nullptr);
    }
    void startWorker() { if (!worker_.joinable()) worker_ = std::thread([this] { workerLoop(); }); }
    void stopWorker() {
        { std::lock_guard<std::mutex> lk(wakeMutex_); stop_.store(true); }
        wake_.notify_all();
        if (worker_.joinable()) worker_.join();
    }

    bool formatValue(int index, float value, std::string& out) override {
        if (index >= Count) return false;
        if (index >= kSound && index < kMore) { out.clear(); return true; }               // the fingers and the lamps: no text
        char b[32];
        const int n = whole(value);
        auto say = [&](const char* s) { out = s; return true; };
        if (index >= kpad0 && index < kpad0 + ARTS) {
            if (n >= 128) return say("None");
            if (n >= 36 && n < 100) std::snprintf(b, sizeof b, "%c%02d", 'A' + (n - 36) / 16, 1 + (n - 36) % 16);
            else std::snprintf(b, sizeof b, "Note %d", n);
            return say(b);
        }
        auto two = [&](const char* lo, const char* hi, const char* mid) {
            if (n == 0) return say(mid);
            std::snprintf(b, sizeof b, "%s %d", n < 0 ? lo : hi, std::abs(n)); return say(b);
        };
        if (index >= klevk && index < klevk + 4 * GROUPS) {
            const int k = (index - klevk) % 4;
            if (k == 0 && value <= -23.95f) return say("Off");
            if (k == 3) return two("L", "R", "Stock");
        }
        switch (index) {
            case kclick: case kcrack: return two("Dull", "Sharp", "Stock");
            case kweight: case kbody: return two("Thin", "Fat", "Stock");
            case kpunch: return two("Soft", "Hard", "Stock");
            case ksustain: return two("Short", "Long", "Stock");
            case kcurve: return two("Light", "Heavy", "Even");
            case khard: return two("Soft", "Hard", "Stock");
            case krlen: if (value >= 99.5f) return say("Full"); break;
            case khopen: return say(n < 25 ? "Closed" : n < 72 ? "Half Open" : "Open");
            case klcut: if (value <= 21) return say("Off"); break;
            case klatek: case klates: case klateh: case klatet: case klatex: case klater: if (n == 0) return say("On Time"); break;
            case kdrunk: if (n == 0) return say("Sober"); break;
            case ksway: if (n == 0) return say("Steady"); break;
            default: break;
        }
        if (index == khcut || index == klcut) { if (value >= 1000) std::snprintf(b, sizeof b, "%.1f kHz", value * 0.001f); else std::snprintf(b, sizeof b, "%d Hz", n); return say(b); }
        const char* u = unitOf[index];
        if (!*u) return false;
        out = param(index).display(value) + " " + u;                     // the MPC shows only this text, so the unit goes in it
        return true;
    }
    void prepare(double, int) override {
        reset();
        // the host's own thread, once: a moment for the first kit to arrive, so a quick offline render is not silent
        if (!waited_ && worker_.joinable()) for (int k = 0; k < 80 && loaded_.load(std::memory_order_acquire) < 0; k++) std::this_thread::sleep_for(std::chrono::milliseconds(10));
        waited_ = true;
    }
    void reset() override { clear.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override {
        if (ctx.numOutputs < 1 || ctx.numFrames < 1) return;
        float p[Count];
        for (int j = 0; j < Count; j++) {
            const float x = get(j);
            p[j] = std::isfinite(x) ? x : param(j).def;
        }
        const float rate = ctx.sampleRate >= 16000 && ctx.sampleRate <= 192000 ? float(ctx.sampleRate) : 44100.0f;
        takeKit();
        const bool start = clear.exchange(false, std::memory_order_acq_rel) || sr != rate;
        if (start) sr = rate;
        derive(p, ctx.numFrames, start);
        if (start) {
            engine->reset(); fx->reset(sr);
            pedal = -1;
            for (int k = 0; k < PIECES; k++) { seen[k] = engine->struck[k]; age[k] = 10; }
        }
        if (start) settle(p);                                            // (a load resets, so it lands here too)
        pads(p, ctx.numFrames);
        fingers(p, ctx.numFrames);
        int event = 0, done = 0;
        while (done < ctx.numFrames) {
            while (event < ctx.numMidiEvents && ctx.midi[event].sampleOffset <= done) midi(ctx.midi[event++], p);
            engine->arrive();
            int n = std::min(TICK, ctx.numFrames - done);
            if (event < ctx.numMidiEvents) n = std::min(n, std::max(1, ctx.midi[event].sampleOffset - done));
            n = engine->until(n);
            float l[TICK], r[TICK], s[TICK];
            engine->render(l, r, s, n);
            fx->process(set_, l, r, s, n, engine->sounding > 0);
            for (int i = 0; i < n; i++) {
                ctx.outputs[0][done + i] = ctx.numOutputs > 1 ? l[i] : 0.5f * (l[i] + r[i]);
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = r[i];
            }
            done += n;
        }
        while (event < ctx.numMidiEvents) midi(ctx.midi[event++], p);
        showPads(p);
        lamps(ctx.numFrames, p);
    }

    // A program's list ends before the screen's parameters, so what lies behind them is set here: 0.1.0's value, or the program's own.
    void setMore(int program) {
        for (int j = kMore; j < Count; j++) set(j, param(j).def);
        if (program < 0) return;
        const BankProgram& b = factoryBank[program];
        for (int j = 0; j < b.count; j++) if (b.values[j].id >= kMore) set(b.values[j].id, b.values[j].value);
    }
    // Host's thread, before the SDK handles the opcode. A project of 0.1.0 does not say anything about the later parameters, and the SDK
    // would leave them as they happen to be: they go to 0.1.0's value first.
    void before(VstInt32 opcode, VstIntPtr value, const void* ptr) {
        if (opcode == effSetProgram && value >= 0 && value < numPrograms()) setMore(int(value));
        if (opcode == effSetChunk && ptr && value >= 12 && std::memcmp(ptr, "MPCP", 4) == 0) {
            for (auto& m : map_) m.store(-1, std::memory_order_relaxed);   // the project's own pads, or those as built
            const uint8_t* b = static_cast<const uint8_t*>(ptr) + 8;     // how many parameters it holds
            if ((b[0] | b[1] << 8 | b[2] << 16 | uint32_t(b[3]) << 24) < uint32_t(Count)) setMore(-1);
        }
    }

    // for the probe
    Engine& hands() { return *engine; }
    Fx& effects() { return *fx; }
    int kitLoaded() const { return engine->kit ? engine->kit->key : -1; }
    int kitWanted() const { return keyOf(wanted()); }
    void choose(int program) { before(effSetProgram, program, nullptr); setProgram(program); }
    void setFolder(const std::string& f) { folder = f; }
};

#ifndef DRUMZ_PROBE
// The entry: GC_PLUGIN_ENTRY's, plus the worker: started once the object is completely built, stopped on effClose before it goes.
namespace {
VstIntPtr drumzDispatcher(AEffect* e, VstInt32 opcode, VstInt32 index, VstIntPtr value, void* ptr, float opt)
{
    if (opcode == effClose && e != nullptr && e->object != nullptr) static_cast<Drumz*>(static_cast<mpc::Plugin*>(e->object))->stopWorker();
    else if (e != nullptr && e->object != nullptr) static_cast<Drumz*>(static_cast<mpc::Plugin*>(e->object))->before(opcode, value, ptr);
    return gc::PresetReporting<Drumz>::dispatcher(e, opcode, index, value, ptr, opt);
}
}  // namespace

extern "C" MPC_EXPORT AEffect* VSTPluginMain(audioMasterCallback host)
{
    AEffect* e = gc::PresetReporting<Drumz>::create(host);
    if (e == nullptr) return nullptr;
    e->dispatcher = &drumzDispatcher;
    if (e->object != nullptr) static_cast<Drumz*>(static_cast<mpc::Plugin*>(e->object))->startWorker();
    return e;
}
#if defined(__APPLE__)
extern "C" MPC_EXPORT AEffect* main_macho(audioMasterCallback host) { return VSTPluginMain(host); }
#endif
#endif
