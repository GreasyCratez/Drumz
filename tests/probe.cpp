// Drumz probe: runs the real plugin class with no host.   build/probe [kits|swap|late|sounds0..3|spectra0..3|touch|pads|knobs0..3|bank0..3|stress|speed] [--wav]
// kits: every kit file unpacks, how long that takes.  sounds: every sound of a kit: louder when hit harder, no two hits alike, peaks,
// the hi-hat on the left.  spectra: octave bands.  touch: the map against tools/stage.py's own answers (build/touch.txt), taps, lifts, two hands, a brush stirring.
// pads: the note maps, choking, grabbing, the pedal.  knobs: every knob does something.  bank: every program audible, bounded and ends;
// writes build/levels0..3.txt.  stress: kits swapped while playing, odd rates and blocks.  speed.
#define DRUMZ_PROBE
#include "../src/Drumz.cpp"
#include <cstdlib>
using E = mpc::MidiEvent;
using Clock = std::chrono::steady_clock;

static int fails = 0;
static void check(bool ok, const std::string& label) { if (!ok) { std::printf("FAIL %s\n", label.c_str()); std::fflush(stdout); fails++; } }
static Drumz* plugin;
static float L[512], R[512], *out[] = {L, R};
static double rate = 44100, spent = 0;
static long rendered = 0;
static std::vector<float> tape;
static bool record = false;
static float top = 0;

static void block(int n, std::initializer_list<E> events = {}) {
    mpc::ProcessContext c;
    c.outputs = out; c.numOutputs = 2; c.numFrames = n;
    c.midi = events.begin(); c.numMidiEvents = int(events.size());
    c.sampleRate = rate;
    auto start = Clock::now();
    plugin->process(c);
    spent += std::chrono::duration<double>(Clock::now() - start).count();
    rendered += n;
    for (int j = 0; j < n; j++) {
        if (!std::isfinite(L[j]) || !std::isfinite(R[j]) || std::fabs(L[j]) > 1.0f || std::fabs(R[j]) > 1.0f) { check(false, "finite and bounded"); break; }
        top = std::max(top, std::max(std::fabs(L[j]), std::fabs(R[j])));
        if (record) { tape.push_back(L[j]); tape.push_back(R[j]); }
    }
}
static void run(double seconds) { for (int s = 0; s < int(seconds * rate); s += 128) block(128); }
static void setp(int id, float v) { plugin->set(id, v); }
static bool waitKit() {
    const int want = plugin->kitWanted();
    for (int i = 0; i < 1500; i++) { block(64); if (plugin->kitLoaded() == want) return true; std::this_thread::sleep_for(std::chrono::milliseconds(4)); }
    return false;
}
static void fresh(int program) {
    if (!plugin) { plugin = new Drumz(); plugin->setFolder("."); plugin->startWorker(); }
    plugin->prepare(rate, 512);
    for (int j = kSound; j < Count; j++) setp(j, plugin->param(j).def);
    plugin->choose(program);
    plugin->reset();
    check(waitKit(), "the kit arrives");
    plugin->reset(); block(64);
    top = 0;
}
// a bare kit: no effects, no chance, straight dynamics
static void bare(int kit) {
    fresh(0);
    for (int j = 0; j < kSound; j++) setp(j, plugin->param(j).def);
    for (int j = kMore; j < Count; j++) setp(j, plugin->param(j).def);
    for (int k : {khuman, ksquash, krev}) setp(k, 0);
    setp(kdyn, 100); setp(kkit, float(kit));
    check(waitKit(), "the kit arrives");
    plugin->reset(); block(64); top = 0;
}
struct Take { std::vector<float> l, r; double e = 0, peak = 0, lean = 0; };
static Take take(double seconds, std::initializer_list<E> events = {}) {
    Take t; double a = 1e-15, b = 1e-15; bool first = true;
    for (int s = 0; s < int(seconds * rate); s += 128) {
        if (first) block(128, events); else block(128);
        first = false;
        for (int i = 0; i < 128; i++) { t.l.push_back(L[i]); t.r.push_back(R[i]); a += double(L[i]) * L[i]; b += double(R[i]) * R[i]; t.peak = std::max(t.peak, double(std::max(std::fabs(L[i]), std::fabs(R[i])))); }
    }
    t.e = 10 * std::log10((a + b) / 2 / (0.1 * rate)); t.lean = 10 * std::log10(b / a);
    return t;
}
static void hit(int art, float vel) { plugin->hands().play(art, vel); }
static const char* ANAME[ARTS] = {"kick", "snare", "rimshot", "stick", "ghost", "tom hi", "tom mid", "tom low", "hat shut", "hat half", "hat open", "hat foot", "crash l", "crash r", "ride", "bell", "china"};

static void wav(const char* path) {
    FILE* f = std::fopen(path, "wb");
    if (!f) return;
    uint32_t bytes = uint32_t(tape.size() * 2), sr = uint32_t(rate);
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 4, 1, f); u32(36 + bytes); std::fwrite("WAVEfmt ", 8, 1, f); u32(16); u16(1); u16(2);
    u32(sr); u32(sr * 4); u16(4); u16(16); std::fwrite("data", 4, 1, f); u32(bytes);
    for (float s : tape) { int16_t v = int16_t(std::lround(clampf(s, -1, 1) * 32767)); std::fwrite(&v, 2, 1, f); }
    std::fclose(f);
}

static Choice all(int k) { Choice c; c.fill(k); return c; }
static Kit* loadKit(const std::string& folder, const Choice& c, const std::atomic<bool>& stop) { Blocks b; return swapBlocks(folder, c, stop, b) ? makeKit(b) : nullptr; }
static double megabytes(const Kit& kit) { size_t n = 0; for (auto& h : kit.hits) for (auto& y : h.layer) n += size_t(y.frames) * (y.l == y.r ? 1 : 2); return double(n) * 2 / 1e6; }

static void kits() {
    std::atomic<bool> no{false};
    for (int k = 0; k < kKits; k++) {
        auto a = Clock::now();
        std::unique_ptr<Kit> kit(loadKit(".", all(k), no));
        const double s = std::chrono::duration<double>(Clock::now() - a).count();
        check(kit != nullptr, "kit file " + std::to_string(k));
        if (!kit) continue;
        size_t n = 0; int loudest = 0;
        for (auto& h : kit->hits) for (auto& y : h.layer) { n += size_t(y.frames) * (y.l == y.r ? 1 : 2); for (int i = 0; i < y.frames; i++) loudest = std::max(loudest, std::max(std::abs(int(y.l[i])), std::abs(int(y.r[i])))); }
        for (int q = 0; q < ARTS; q++) check(kit->count[q] >= 4, std::string("at least four hits of ") + ANAME[q]);
        std::printf("kit %d: %zu hits, %.1f MB, unpacked in %.2f s (%.1f ns a sample), loudest number %d\n", k, kit->hits.size(), n * 2 / 1e6, s, s * 1e9 / n, loudest);
        check(loudest >= 29000 && loudest <= 30001, "unpacked numbers reach exactly what was packed");
    }
    std::unique_ptr<Kit> none(loadKit("nowhere", all(0), no));
    check(!none, "a missing file is not a kit");
}

// parts of several kits in one: each sound comes from the kit it was asked from, what stays is not read again
static void swap() {
    std::atomic<bool> no{false};
    std::unique_ptr<Kit> pure[kKits];
    for (int k = 0; k < kKits; k++) { pure[k].reset(loadKit(".", all(k), no)); check(pure[k] != nullptr, "kit"); if (!pure[k]) return; }
    auto same = [&](const Kit& a, const Kit& b, int art) {
        if (a.count[art] != b.count[art] || a.top[art] != b.top[art]) return false;
        for (int i = 0; i < a.count[art]; i++) {
            const Hit &x = a.hits[size_t(a.first[art] + i)], &y = b.hits[size_t(b.first[art] + i)];
            if (x.level != y.level || x.length != y.length) return false;
            for (int l = 0; l < LAYERS; l++) if (x.layer[l].frames != y.layer[l].frames || x.layer[l].gain != y.layer[l].gain || (x.layer[l].frames && (std::memcmp(x.layer[l].l, y.layer[l].l, size_t(x.layer[l].frames) * 2) || std::memcmp(x.layer[l].r, y.layer[l].r, size_t(x.layer[l].frames) * 2)))) return false;
        }
        return true;
    };
    Rng r; r.s = 4242;
    Blocks b; double most = 0, slow = 0;
    for (int i = 0; i < 40; i++) {
        Choice c;
        if (i == 0) c = all(0); else { for (int p = 0; p < PARTS; p++) c[size_t(p)] = b[size_t(p)]->from; c[size_t(r.uni() * PARTS)] = int(r.uni() * kKits); }
        if (i % 7 == 3) for (int& p : c) p = int(r.uni() * kKits);
        const Blocks was = b;
        auto t = Clock::now();
        check(swapBlocks(".", c, no, b), "a swap");
        if (i % 7 != 3 && i) slow = std::max(slow, std::chrono::duration<double>(Clock::now() - t).count());
        for (int p = 0; p < PARTS; p++) if (was[size_t(p)] && was[size_t(p)]->from == c[size_t(p)]) check(was[size_t(p)] == b[size_t(p)], "a part that stays is shared");
        std::unique_ptr<Kit> kit(makeKit(b));
        check(kit && kit->key == keyOf(c), "its key");
        for (int a = 0; a < ARTS; a++) check(same(*kit, *pure[c[size_t(partOf[a])]], a), std::string(ANAME[a]) + " is the one of its kit");
        most = std::max(most, megabytes(*kit));
    }
    double worst = 0;
    for (int p = 0; p < PARTS; p++) { double m = 0; for (auto& k : pure) { double s = 0; for (auto& h : k->hits) if (partOf[h.art] == p) for (auto& y : h.layer) s += double(y.frames) * (y.l == y.r ? 1 : 2) * 2 / 1e6; m = std::max(m, s); } worst += m; }
    std::printf("swap: 40 mixes, the largest %.1f MB (the largest possible %.1f MB), one part read in at most %.2f s\n", most, worst, slow);
    check(worst < 90, "a mix is no larger than a kit");
    // through the plugin: Kit moves what follows it, and only that
    bare(0); setp(kfromsnare, 3); setp(kkit, 1); check(waitKit(), "the mix arrives");
    Choice c = all(1); c[PT_SNARE] = 2; check(plugin->kitLoaded() == keyOf(c), "As Kit follows Kit, a swapped part does not");
    // the struck picture is the part's own
    run(2.1); hit(SNARE, 0.8f); hit(KICK, 0.8f); block(64); block(64);
    check(plugin->getInt(klsnare) == 5 && plugin->getInt(klkick) == 3, "a struck drum shows its own finish");
    // an older project, and an older program, over an instance that is set to something new
    setp(kdrunk, 80); setp(klates, 60);
    std::vector<uint8_t> old = plugin->internalSaveState(); old[8] = uint8_t(kMore);
    plugin->before(effSetChunk, VstIntPtr(old.size()), old.data());
    for (int j = kMore; j < Count; j++) check(plugin->get(j) == plugin->param(j).def, "an older project starts the new knobs where 0.1.0 was");
    setp(kdrunk, 80); setp(kfromkick, 2); plugin->choose(3);
    for (int j = kMore; j < Count; j++) check(plugin->get(j) == plugin->param(j).def, "so does an older program");
}

// when hits land: exactly on time with everything off, exactly late, by chance, and never out of order
static unsigned total();
static void late() {
    fresh(0);
    Engine& e = plugin->hands();
    auto land = [&](int note, int offset) {                          // samples from the pad to the hit
        const int piece = pieceOf[note == 36 ? KICK : note == 38 ? SNARE : HAT_SHUT];
        const unsigned was = e.struck[piece]; int at = 0;
        E ev = E::noteOn(0, note, 100); ev.sampleOffset = offset;
        block(64, {ev});
        if (e.struck[piece] != was) return 0;
        const int64_t due = e.waiting ? e.later[e.waiting - 1].at : -1, now = e.now;
        while (e.struck[piece] == was && at < 40000) { block(1); at++; }
        check(e.now - 1 == due || e.now == due, "a late hit plays on its own sample");
        return int(due - (now - 64 + offset));
    };
    bare(0);
    for (int i = 0; i < 20; i++) check(land(36, i) == 0 && e.waiting == 0, "all off: at once");
    setp(klatek, 50); check(land(36, 10) == 2205, "kick 50 ms late"); check(land(38, 10) == 0, "the snare is not");
    setp(klatek, 0); setp(kdrunk, 100);
    double sum = 0; int most = 0, n = 300;
    for (int i = 0; i < n; i++) { const int d = land(38, 5); sum += d; most = std::max(most, d); check(d >= 0 && d <= int(0.0851 * rate), "drunk stays within its reach"); }
    std::printf("late: drunk 100: %.1f ms on average, at most %.1f ms\n", sum / n * 1000 / rate, most * 1000 / rate);
    check(sum / n > 0.02 * rate && most > 0.07 * rate, "drunk is drunk");
    setp(kdrunk, 0); setp(ksway, 100); plugin->reset(); block(64);
    int lo = 1 << 30, hi = 0; for (int i = 0; i < 100; i++) { const int d = land(36, 0); lo = std::min(lo, d); hi = std::max(hi, d); run(0.1); }
    std::printf("late: sway 100: %.1f to %.1f ms\n", lo * 1000.0 / rate, hi * 1000.0 / rate);
    check(lo >= 0 && lo < 0.015 * rate && hi > 0.045 * rate && hi <= 0.0601 * rate, "sway goes there and back");
    // an open hat and the closed one right after it stay in that order
    setp(ksway, 0); setp(kdrunk, 100); bool order = true;
    for (int i = 0; i < 100; i++) { e.last[HAT_OPEN] = e.last[HAT_SHUT] = -1; block(64, {E::noteOn(0, 46, 100)}); block(64, {E::noteOn(0, 42, 100)}); while (e.waiting) { block(16); if (e.last[HAT_SHUT] >= 0 && e.last[HAT_OPEN] < 0) order = false; } }
    check(order, "the hat keeps its order");
    // more hits than the list holds: none is lost, and a stop forgets them
    unsigned was = total(); setp(klatek, 120); setp(kdrunk, 0); for (int i = 0; i < 100; i++) block(2, {E::noteOn(0, 36, 90)}); run(0.3); check(total() == was + 100, "no hit is lost");
    block(64, {E::noteOn(0, 36, 90)}); E off; off.size = 3; off.data[0] = 0xB0; off.data[1] = 120; off.data[2] = 0; was = total(); block(64, {off}); run(0.3); check(total() == was, "sound off forgets what was coming");
}

static void sounds(int kit) {
    bare(kit);
    std::printf("kit %d            v=30   v=80   v=127 dB   peak   lean right dB\n", kit);
    double hat = 0, ride = 0;
    for (int a = 0; a < ARTS; a++) {
        double e[3], peak = 0, lean = 0;
        const int vs[3] = {30, 80, 127};
        for (int i = 0; i < 3; i++) {
            double sum = 0;
            for (int k = 0; k < 3; k++) { plugin->reset(); block(64); hit(a, vs[i] / 127.0f); Take t = take(0.5); sum += t.e; if (i == 2) { peak = std::max(peak, t.peak); lean += t.lean / 3; } }
            e[i] = sum / 3;
        }
        std::printf("  %-9s %6.1f %6.1f %6.1f   %5.2f  %+5.1f\n", ANAME[a], e[0], e[1], e[2], peak, lean);
        check(e[1] > e[0] + 5 && e[2] > e[1] + (a == GHOST ? 2 : 3), std::string(ANAME[a]) + " gets louder when hit harder");
        check(e[2] > -50, std::string(ANAME[a]) + " is audible");
        check(peak < 0.985, std::string(ANAME[a]) + " alone does not reach the ceiling");
        if (a == HAT_SHUT || a == HAT_OPEN) hat += lean;
        if (a == RIDE || a == CRASH_R) ride += lean;
        // the same strength eight times: never the same recording twice running
        int before = -1; bool twice = false;
        for (int i = 0; i < 12; i++) { hit(a, 0.7f); const int now = plugin->hands().last[a]; if (now == before) twice = true; before = now; }
        check(!twice, std::string(ANAME[a]) + ": two hits running differ");
    }
    check(hat < -1 && ride > 1, "the hi-hat is on the left, ride and right crash on the right");
}

// level of each sound in octave bands (dB, loudest band = 0), first 0.4 s at velocity 110
static void spectra(int kit) {
    bare(kit);
    std::printf("kit %d        45   63   90  125  180  250  355  500  710   1k 1.4k   2k 2.8k   4k 5.6k   8k  11k  16k Hz\n", kit);
    for (int a = 0; a < ARTS; a++) {
        double band[18] = {};
        for (int rep = 0; rep < 3; rep++) {
            plugin->reset(); block(64); hit(a, 110 / 127.0f); Take t = take(0.4);
            for (int b = 0; b < 18; b++) {
                Biquad q[2]; const float hz = 45.0f * std::exp2(b * 0.5f), w = 2 * kPi * hz / 44100, al = std::sin(w) / (2 * 2.0f), n = 1 / (1 + al);
                for (auto& f : q) { f.b0 = al * n; f.b1 = 0; f.b2 = -al * n; f.a1 = -2 * std::cos(w) * n; f.a2 = (1 - al) * n; }
                for (size_t i = 0; i < t.l.size(); i++) { const float y = q[0].run(t.l[i] + t.r[i]); band[b] += y * y; }
            }
        }
        double m = 0; for (double b : band) m = std::max(m, b);
        std::printf("  %-9s", ANAME[a]);
        for (double b : band) std::printf(" %4.0f", 10 * std::log10(b / m + 1e-9));
        std::printf("\n");
        const double low = std::max(band[0], std::max(band[1], band[2])), snap = std::max(band[12], band[13]);
        if (a == KICK) check(low >= 0.99 * m && 10 * std::log10(snap / m) > -36, "the kick has a low end and a click");
        if (a == SNARE) check(10 * std::log10(snap / m) > -18, "the snare has a crack");
    }
}

// ---- the screen ------------------------------------------------------------------------------------------------------------------
static int X(int k) { return kSound + 2 * k; }
static unsigned total() { unsigned n = 0; for (unsigned s : plugin->hands().struck) n += s; return n; }
static void put(int k, float px, float py, bool split) {         // finger on pixel px, py through pad k
    setp(X(k), clampf((px - face[k].pad[0]) / face[k].pad[2], 0, 1));
    if (split) block(64);
    setp(X(k) + 1, clampf(1 - (py - face[k].pad[1]) / face[k].pad[3], 0, 1));
}
static void lift(int k, bool split) { setp(X(k), 0); if (split) block(64); setp(X(k) + 1, 0); }
static void touch() {
    FILE* f = std::fopen("build/touch.txt", "r");
    check(f != nullptr, "build/touch.txt (tools/build_probe.py writes it)");
    if (f) {
        int x, y, want, n = 0, wrong = 0;
        while (std::fscanf(f, "%d %d %d", &x, &y, &want) == 3) { int piece; float v; Drumz::touched(float(x), float(y), 0.6f, false, piece, v); n++; if (piece != want) wrong++; if (piece >= 0) check(v > 0.1f && v <= 1, "a touch has a strength"); }
        std::fclose(f);
        std::printf("touch map: %d points, %d differ from stage.py\n", n, wrong);
        check(n > 1000 && wrong <= n / 500, "the engine hits what the picture shows");
    }
    fresh(0); run(2.1);
    auto& e = plugin->hands();
    // the middle of every piece, through its own pad; the first half of the taps arrive in two blocks
    for (int k = 0; k < PIECES; k++) {
        // its centre: invert the face matrix at (0, 0)
        const float* m = face[k].m;
        const double d = double(m[0]) * m[4] - double(m[1]) * m[3], cx = (double(m[1]) * m[5] - double(m[2]) * m[4]) / d, cy = (double(m[2]) * m[3] - double(m[0]) * m[5]) / d;
        for (int i = 0; i < 4; i++) {
            const unsigned was = e.struck[k], all = total();
            put(k, float(cx), float(cy) + 6, i & 1); run(0.05); lift(k, i & 1); run(0.05);
            check(e.struck[k] == was + 1 && total() == all + 1, "piece " + std::to_string(k) + ": one tap, one hit");
        }
        const unsigned was = e.struck[k];
        put(k, float(cx), float(cy) + 6, false); run(0.25);
        check(plugin->getInt(kSound + 2 * PIECES + k) == 0 , "the lamp goes out again");
        lift(k, false); run(0.05);
        check(e.struck[k] == was + 1, "a finger that stays does not repeat");
    }
    // the lamp lights at once
    put(P_SNARE, 337, 451, false); block(256); block(256); block(256);
    check(plugin->getInt(kSound + 2 * PIECES + P_SNARE) == 1, "a struck drum shows its struck picture");
    lift(P_SNARE, false); run(0.3);
    // two hands
    unsigned a = e.struck[P_HAT], b = e.struck[P_SNARE], c = total();
    put(P_HAT, 142, 340, false); put(P_SNARE, 337, 451, false); run(0.05); lift(P_HAT, false); lift(P_SNARE, false); run(0.05);
    check(e.struck[P_HAT] == a + 1 && e.struck[P_SNARE] == b + 1 && total() == c + 2, "two hands at once");
    // sliding from the snare to the kick and back: each once
    a = e.struck[P_KICK]; b = e.struck[P_SNARE];
    for (int i = 0; i <= 20; i++) { setp(X(P_SNARE), clampf((330 + i * 5.0f - face[P_SNARE].pad[0]) / face[P_SNARE].pad[2], 0, 1)); setp(X(P_SNARE) + 1, 0.55f); block(256); }
    lift(P_SNARE, false); run(0.05);
    check(e.struck[P_SNARE] == b + 1 && e.struck[P_KICK] <= a + 1, "sliding over a drum hits it once");
    // zones
    struct Z { float x, y; int art; const char* what; };
    auto play = [&](int k, float x, float y) { int piece; float v; (void)k; return Drumz::touched(x, y, 0.6f, false, piece, v); };
    check(play(0, 337, 451) == SNARE && play(0, 337, 356) == RIMSHOT && play(0, 337, 556) == STICK, "snare: head, far rim, near rim");
    check(play(0, 142, 390) == HAT_SHUT && play(0, 142, 262) == HAT_OPEN && play(0, 960, 292) == BELL && play(0, 900, 330) == RIDE, "hat near and far, bell and ride");
    // an MPC that never sends the lift: a rest makes a new tap
    { Drumz* keep = plugin; plugin = nullptr; fresh(0); run(2.1);
      auto& q = plugin->hands(); unsigned s = q.struck[P_TOMHI];
      put(P_TOMHI, 451, 211, false); run(0.2); put(P_TOMHI, 453, 213, false); run(0.2); put(P_TOMHI, 451, 211, false); run(0.02); put(P_TOMHI, 400, 200, false); run(0.05);
      check(q.struck[P_TOMHI] == s + 4, "without lifts: a rest or a jump is a new tap");
      delete plugin; plugin = keep; }
    // crash + kick
    setp(kckick, 1); a = e.struck[P_KICK]; put(P_CRASHL, 262, 150, false); run(0.05); lift(P_CRASHL, false); run(0.05);
    check(e.struck[P_KICK] == a + 1, "a crash brings the kick");
    // stirring with the brush
    fresh(21); check(plugin->getInt(kkit) == 3, "program 21 has the brushes"); run(2.1);
    b = e.struck[P_SNARE];
    for (int i = 0; i < 160; i++) { const double t = i * 0.08; setp(X(P_SNARE), clampf(float((337 + 60 * std::cos(t) - face[P_SNARE].pad[0]) / face[P_SNARE].pad[2]), 0, 1)); setp(X(P_SNARE) + 1, clampf(float(1 - (451 + 50 * std::sin(t) - face[P_SNARE].pad[1]) / face[P_SNARE].pad[3]), 0, 1)); block(441); }
    lift(P_SNARE, false); run(0.05);
    std::printf("stirring for 1.6 s: %u strokes\n", e.struck[P_SNARE] - b);
    check(e.struck[P_SNARE] - b >= 6 && e.struck[P_SNARE] - b <= 16, "stirring with the brush");
    // a load with a finger still down is not a touch
    fresh(0); setp(X(P_KICK), 0.5f); setp(X(P_KICK) + 1, 0.5f); plugin->reset(); c = total(); run(0.3); lift(P_KICK, false); run(0.1);
    check(total() == c, "a load is not a touch");
}

// the PADS page: a sound waits, the next hit gives it that pad and swaps; it lasts over programs, state and a new instance
static void remap() {
#if defined(_WIN32)
    _putenv_s("MPC_PLUGIN_FOLDER", ".");
#else
    setenv("MPC_PLUGIN_FOLDER", ".", 1);
#endif
    std::remove("./pads.dat");
    bare(0);
    auto pad = [&](int art) { return int(std::floor(plugin->get(kpad0 + art) + 0.5f)); };
    auto sounds = [&](int note, int art) { auto& e = plugin->hands(); for (auto& l : e.last) l = -1; block(128, {E::noteOn(0, note, 100)}); block(128); return e.last[art] >= 0; };
    block(128);
    check(pad(KICK) == 36 && pad(SNARE) == 38, "the read-outs start as built");
    setp(klearn, float(KICK + 1)); block(128); block(128, {E::noteOn(0, 38, 100)}); block(128);
    check(int(plugin->get(klearn) + 0.5f) == 0, "learning ends on the hit");
    check(pad(KICK) == 38 && pad(SNARE) == 36, "kick and snare swapped on the screen");
    check(sounds(38, KICK) && sounds(36, SNARE), "and in the sound");
    plugin->choose(3); block(128); check(waitKit(), "kit"); check(pad(KICK) == 38 && sounds(38, KICK), "a program keeps the pads");
    bare(0); block(128); check(pad(KICK) == 38, "and so does the next one");
    // a pad from the far end, then back again
    setp(klearn, float(CHINA + 1)); block(128); block(128, {E::noteOn(0, 29, 100)}); block(128);
    check(pad(CHINA) == 29 && sounds(29, CHINA), "a low pad");
    // (the whole project chunk, as the host saves it)
    std::vector<uint8_t> state = plugin->internalSaveState();
    setp(klearn, float(ARTS + 1)); block(128); block(128);
    check(pad(KICK) == 36 && pad(CHINA) == 52 && sounds(36, KICK), "Reset All");
    plugin->before(effSetChunk, VstIntPtr(state.size()), state.data()); plugin->internalLoadState(state.data(), state.size()); plugin->reset(); block(128); check(waitKit(), "kit"); block(128);
    check(pad(KICK) == 38 && pad(CHINA) == 29, "a project brings its pads back");
    setp(klearn, float(RIDE + 1)); run(10.5);
    check(int(plugin->get(klearn) + 0.5f) == 0, "a forgotten wait ends");
    setp(klearn, float(KICK + 1)); block(128); block(128, {E::noteOn(0, 37, 100)}); run(0.3);
    delete plugin; plugin = nullptr; fresh(0); block(128);
    check(pad(KICK) == 37, "a new Drumz starts with the player's pads");
    std::remove("./pads.dat");
}

static void pads() {
    fresh(0);
    const float* p = nullptr; (void)p;
    auto& e = plugin->hands();
    for (int map = 0; map < 2; map++) {
        setp(kmap, float(map));
        std::vector<int> used(PIECES);
        for (int n = 36; n <= 51; n++) { const unsigned was = total(); std::vector<unsigned> s(e.struck, e.struck + PIECES); block(128, {E::noteOn(0, n, 100)}); check(total() == was + 1, "pad " + std::to_string(n) + " plays"); for (int k = 0; k < PIECES; k++) if (e.struck[k] != s[size_t(k)]) used[size_t(k)]++; }
        int n = 0; for (int u : used) n += u > 0;
        std::printf("pad order %d: sixteen pads reach %d of the 11 pieces\n", map, n);
        check(n >= 9, "the pads reach the whole kit");
    }
    // a closed hat stops an open one; a pressed cymbal stops
    auto ring = [&](int second, bool choke) { bare(0); setp(khchoke, choke); block(128, {E::noteOn(0, 46, 110)}); run(0.15); if (second >= 0) block(128, {E::noteOn(0, second, 30)}); run(0.35); return take(0.3).e; };
    const double open = ring(-1, true), shut = ring(42, true), free_ = ring(42, false);
    std::printf("open hat after 0.5 s: %.1f dB, closed after 0.15 s: %.1f dB, choke off: %.1f dB\n", open, shut, free_);
    check(shut < open - 15 && free_ > open - 3, "hi-hat choke");
    auto crash = [&](bool press) { bare(0); block(128, {E::noteOn(0, 49, 120)}); run(0.4); E a; a.size = 3; a.data[0] = 0xA0; a.data[1] = 49; a.data[2] = 120; if (press) block(128, {a}); run(0.3); return take(0.3).e; };
    const double let = crash(false), held = crash(true);
    std::printf("crash after 0.7 s: %.1f dB, pressed: %.1f dB\n", let, held);
    check(held < let - 20, "press to mute");
    bare(0);
    E cc; cc.size = 3; cc.data[0] = 0xB0; cc.data[1] = 4; cc.data[2] = 0;
    block(128, {cc}); e.last[HAT_OPEN] = -1; block(128, {E::noteOn(0, 42, 100)}); check(e.last[HAT_OPEN] >= 0, "pedal up: the closed pad plays open");
    cc.data[2] = 127; unsigned foot = e.struck[P_PEDAL]; block(128, {cc}); check(e.struck[P_PEDAL] == foot + 1, "stepping on the pedal is heard");
    // sixteen pads at once stay under the ceiling
    fresh(8); top = 0;
    block(256, {E::noteOn(0, 36, 127), E::noteOn(0, 38, 127), E::noteOn(0, 49, 127), E::noteOn(0, 57, 127), E::noteOn(0, 41, 127), E::noteOn(0, 45, 127), E::noteOn(0, 48, 127), E::noteOn(0, 51, 127), E::noteOn(0, 46, 127)});
    run(0.5); std::printf("nine at once: peak %.2f\n", top); check(top <= 0.98f && top > 0.3f, "nine at once");
}

// a two bar beat at 100, hard and soft hits, a fill and crashes: what programs are measured with
static void beat(double seconds) {
    struct N { double at; int note, vel; };
    static const N bar[] = {{0, 36, 112}, {0, 49, 104}, {0.5, 42, 70}, {1, 38, 114}, {1, 42, 92}, {1.5, 42, 66}, {1.75, 39, 45}, {2, 42, 94}, {2.25, 36, 84}, {2.5, 36, 108}, {2.5, 42, 70}, {3, 38, 118}, {3, 42, 92}, {3.5, 46, 82},
                            {4, 36, 114}, {4, 42, 92}, {4.5, 42, 66}, {4.75, 39, 40}, {5, 38, 114}, {5, 42, 94}, {5.5, 36, 92}, {5.5, 42, 66}, {6, 51, 92}, {6.25, 36, 88}, {6.5, 53, 80}, {6.5, 36, 108}, {7, 38, 120}, {7.25, 48, 100}, {7.5, 45, 104}, {7.75, 41, 110}};
    const double spb = 60.0 / 100 * rate; double at = 0;
    int next = 0, loop = 0;
    while (at < seconds * rate) {
        const double due = (loop * 8 + bar[next].at) * spb;
        if (due < at + 128) { block(128, {E::noteOn(0, bar[next].note, bar[next].vel)}); if (++next == int(sizeof bar / sizeof bar[0])) { next = 0; loop++; } }
        else block(128);
        at += 128;
    }
}
static double loudness(double seconds) { record = true; tape.clear(); beat(seconds); record = false; double e = 0; for (float x : tape) e += double(x) * x; return 10 * std::log10(e / tape.size() + 1e-15); }

static void bank(int part, bool save) {
    FILE* f = std::fopen(("build/levels" + std::to_string(part) + ".txt").c_str(), "w");
    const int n = int(sizeof factoryBank / sizeof factoryBank[0]);
    for (int i = part; i < n; i += 4) {
        fresh(i); plugin->effects().hot = 0;
        const double r = loudness(4.8);
        double l = 1e-12, q = 1e-12; for (size_t k = 0; k + 1 < tape.size(); k += 2) { l += tape[k] * tape[k]; q += tape[k + 1] * tape[k + 1]; }
        const double lean = 10 * std::log10(q / l), hot = plugin->effects().hot;
        std::printf("%2d %-20s %6.1f dB  volume %+.1f  asks %.2f of the catcher  peak %.2f  lean %+.1f\n", i, factoryBank[i].name, r, plugin->get(kvolume), hot, top, lean);
        if (f) std::fprintf(f, "LEVEL\t%s\t%.2f\t%.3f\t%.3f\n", factoryBank[i].name, r, hot, top);
        check(r > -22.6 && r < -18.9, std::string("loudness of ") + factoryBank[i].name);
        check(std::fabs(lean) < 3, std::string("balance of ") + factoryBank[i].name);
        if (save) { char b[96]; std::snprintf(b, sizeof b, "build/demo/%02d.wav", i); wav(b); }
        run(7); top = 0; run(0.5); check(top < 0.002f, std::string("falls silent: ") + factoryBank[i].name);
    }
    if (f) std::fclose(f);
}

static void knobs(int part) {
    // every knob, both ends against its default, on a beat that uses the whole kit; chance off, the same recordings every time
    auto shot = [&](int id, float v) {
        bare(0); setp(krev, 20); setp(ksquash, 15); setp(ktape, id == kwow || id == khiss || id == khcut ? 60.0f : 0.0f);
        if (id == kckick || id == ktlevel || id == ktedge) setp(kSound, 0);
        if (id >= 0) setp(id, v);
        check(waitKit(), "the kit arrives");
        plugin->reset(); block(64); run(0.1);
        plugin->hands().tipsy.s = 99;
        plugin->hands().rng.s = 12345; plugin->effects().rng.s = 777;
        record = true; tape.clear();
        for (int n : {36, 38, 46, 42, 48, 45, 41, 49, 51, 37, 38, 52}) { block(128, {E::noteOn(0, n, 70)}); run(0.10); }
        if (id == kckick || id == ktlevel || id == ktedge) { put(P_CRASHL, 262, 150, false); run(0.05); lift(P_CRASHL, false); run(0.2); }
        if (id == kgrab) { E a; a.size = 3; a.data[0] = 0xA0; a.data[1] = 49; a.data[2] = 120; block(128, {a}); }
        run(0.4); record = false;
        return tape;
    };
    double base = 0;
    for (int id = part; id < Count; id += 4) {
        if (id == kkit || (id >= kSound && id < kMore) || id >= klearn) continue;       // (PADS: see remap)
        const auto& d = plugin ? plugin->param(id) : (fresh(0), plugin->param(id));
        const float lo = d.min, hi = d.max, def = d.def;
        const auto a = shot(id, def);
        double worst = 0; char line[200] = {}; int at = 0;
        for (float v : {lo, hi}) {
            if (v == def) continue;
            const auto b = shot(id, v);
            double e = 1e-15, f = 1e-15, dif = 1e-15;
            for (size_t k = 0; k < std::min(a.size(), b.size()); k++) { e += a[k] * a[k]; f += b[k] * b[k]; dif += (a[k] - b[k]) * (a[k] - b[k]); }
            const double change = 10 * std::log10(dif / e); worst = std::max(worst, change + 200);
            at += std::snprintf(line + at, sizeof line - size_t(at), "   %8.1f: changes %5.1f dB, loudness %+5.1f dB", v, change, 10 * std::log10(f / e));
        }
        std::printf("  %-13s%s\n", d.name.c_str(), line);
        check(worst - 200 > -45, d.name + " does something");
    }
    (void)base;
}

// how loud the beat is as Drive, Tape and Squash go up, far below the catcher: numbers for the makeup tables in src/dz_fx.h
static void makeup() {
    for (int id : {int(kdrive), int(ktape), int(ksquash)}) {
        double zero = 0; std::printf("  %s:", plugin ? plugin->param(id).name.c_str() : "Drive");
        for (int v : {0, 12, 25, 50, 75, 100}) { bare(0); setp(kvolume, -22); setp(id, float(v)); plugin->hands().rng.s = 5; const double r = loudness(4.8); if (!v) zero = r; std::printf(" %+.1f", r - zero); }
        std::printf(" dB at 0 12 25 50 75 100\n");
    }
}

#ifdef __SANITIZE_THREAD__                 // about 20 times slower: fewer blocks, more kit changes in them
static const int kBlocks = 700; static const float kSwap = 0.03f;
#else
static const int kBlocks = 9000; static const float kSwap = 0.004f;
#endif
static void stress() {
    fresh(0);
    Rng r; r.s = 99;
    for (double sr : {44100.0, 48000.0, 96000.0}) {
        rate = sr; plugin->prepare(rate, 512); plugin->reset();
        for (int i = 0; i < kBlocks; i++) {
            if (r.uni() < 0.02f) setp(int(r.uni() * kSound), 0), plugin->setNormalised(int(r.uni() * kSound), r.uni());
            if (r.uni() < kSwap) setp(kkit, float(int(r.uni() * 4)));
            if (r.uni() < kSwap) plugin->setNormalised(kMore + int(r.uni() * (klearn - kMore)), r.uni());          // (PADS: see remap)
            if (r.uni() < 0.003f) plugin->choose(int(r.uni() * float(plugin->numPrograms())));
            if (r.uni() < 0.1f) plugin->setNormalised(kSound + int(r.uni() * 22), r.uni() < 0.4f ? 0.0f : r.uni());
            const int n = 1 + int(r.uni() * 511);
            if (r.uni() < 0.4f) block(n, {E::noteOn(0, int(r.uni() * 127), 1 + int(r.uni() * 126)), E::noteOn(0, 36 + int(r.uni() * 16), 1 + int(r.uni() * 126))}); else block(n);
        }
    }
    rate = 44100; plugin->prepare(rate, 512);
    int users = 0; plugin->reset(); block(64); if (plugin->hands().kit) users = plugin->hands().kit->users.load();
    check(users == 0, "no voice is left on a kit after a reset");
    // leaving while a kit is being read
    for (int i = 0; i < 3; i++) { Drumz* q = new Drumz(); q->setFolder("."); q->startWorker(); std::this_thread::sleep_for(std::chrono::milliseconds(15 + 40 * i)); q->stopWorker(); delete q; }
    // no kit files: silent, no crash
    { Drumz* keep = plugin; plugin = new Drumz(); plugin->setFolder("nowhere"); plugin->startWorker(); plugin->prepare(rate, 512); top = 0; beat(1); check(top == 0, "without its files it is silent"); delete plugin; plugin = keep; }
    std::printf("stress done\n");
}
static void speed() {
    fresh(0); spent = 0; rendered = 0; beat(8);
    std::printf("speed: the beat, program 0: %.2f %% of one core here\n", 100 * spent / (rendered / rate));
    fresh(6); setp(ktape, 50); setp(kdrive, 40); setp(kpunch, 30); spent = 0; rendered = 0;
    for (int i = 0; i < 1500; i++) block(128, i % 12 == 0 ? std::initializer_list<E>{E::noteOn(0, 36 + i % 16, 110), E::noteOn(0, 49, 100)} : std::initializer_list<E>{});
    std::printf("speed: every voice busy, tuned, tape and drive on: %.2f %% (%d voices at the end)\n", 100 * spent / (rendered / rate), plugin->hands().sounding);
}

int main(int c, char** v) {
    const std::string w = c > 1 ? v[1] : "kits";
    const bool save = c > 2 && std::string(v[2]) == "--wav";
    if (w == "kits") kits();
    else if (w == "swap") swap();
    else if (w == "late") late();
    else if (w.rfind("sounds", 0) == 0) sounds(w.back() - '0');
    else if (w.rfind("spectra", 0) == 0) spectra(w.back() - '0');
    else if (w == "touch") touch();
    else if (w == "pads") pads();
    else if (w == "remap") remap();
    else if (w.rfind("knobs", 0) == 0) knobs(w.back() - '0');
    else if (w.rfind("bank", 0) == 0) bank(w.back() - '0', save);
    else if (w == "stress") stress();
    else if (w == "makeup") makeup();
    else if (w == "speed") speed();
    else { std::printf("what?\n"); return 2; }
    delete plugin;
    std::printf("%s: %s\n", w.c_str(), fails ? "FAILED" : "ok");
    return fails ? 1 : 0;
}
