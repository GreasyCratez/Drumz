// GreasyCratez Drumz: a kit of recorded hits, unpacked from Content/Kits/<n>.dkz. SPDX-License-Identifier: MIT
// Copyright (c) 2026 GreasyCratez
//
// The file (written by tools/make_kits.py): "DKZ1", the number of hits; per hit its sound, its level (dB against the hardest snare)
// and three layers: close microphone (mono), overheads and room (stereo): frames, channels, gain, where and how long. Then the data:
// every channel packed without loss in blocks of 256 (the best of four fixed predictors, Rice codes); right is stored as right
// minus left. Reading happens on the worker thread only; the sound thread sees finished kits.
#pragma once
#include "dz_dsp.h"
#include "dz_params.h"

#include <atomic>
#include <cstdio>
#include <memory>
#include <new>
#include <string>

namespace dz {

constexpr int LAYERS = 3;                         // close, overheads, room

struct Layer { const int16_t* l = nullptr; const int16_t* r = nullptr; int frames = 0; float gain = 0; };
struct Hit { int art = 0; float level = 0; int length = 0; Layer layer[LAYERS]; };

struct Kit {
    int number = -1;
    std::vector<Hit> hits;                        // sorted by sound, then from soft to hard
    int first[ARTS] = {}, count[ARTS] = {};
    float top[ARTS] = {};                         // the level of each sound's hardest hit
    std::unique_ptr<int16_t[]> memory;
    std::atomic<int> users{0};                    // voices still playing from it
};

inline uint64_t big64(const uint8_t* p)
{
    uint64_t v;
    std::memcpy(&v, p, 8);
    return __builtin_bswap64(v);
}

// One channel. `in` must have 8 readable bytes behind `bytes`. Returns false when the data ends too early.
inline bool unpackChannel(const uint8_t* in, size_t bytes, int frames, const int16_t* left, int16_t* out)
{
    const uint64_t end = (uint64_t)bytes * 8;
    uint64_t at = 0;
    int32_t a = 0, b = 0, c = 0;
    for (int start = 0; start < frames; start += 256)
    {
        if (at + 7 > end) return false;
        const uint32_t h = (uint32_t)((big64(in + (at >> 3)) << (at & 7)) >> 57);
        at += 7;
        const int order = (int)(h >> 5), k = (int)(h & 31), n = std::min(256, frames - start);
        if (k > 18) return false;
        for (int i = 0; i < n; ++i)
        {
            if (at >= end) return false;
            const uint64_t w = big64(in + (at >> 3)) << (at & 7);
            if ((w >> 25) == 0) return false;     // no code has that many zeros
            const int q = __builtin_clzll(w);
            const uint32_t low = k ? (uint32_t)((w << (q + 1)) >> (64 - k)) : 0u;
            at += (uint64_t)(q + 1 + k);
            const uint32_t u = ((uint32_t)q << k) | low;
            const int32_t e = (int32_t)(u >> 1) ^ -(int32_t)(u & 1);
            const int32_t p = order == 0 ? 0 : order == 1 ? a : order == 2 ? 2 * a - b : 3 * (a - b) + c;
            const int32_t v = (int32_t)((uint32_t)e + (uint32_t)p);
            c = b; b = a; a = v;
            out[start + i] = (int16_t)(left ? v + left[start + i] : v);
        }
        if (n < 256) break;
    }
    return true;
}

// nullptr when the file is missing or damaged, or when there is no memory for it
inline Kit* loadKit(const std::string& path, int number, const std::atomic<bool>& stop)
{
    std::unique_ptr<FILE, int (*)(FILE*)> f(std::fopen(path.c_str(), "rb"), std::fclose);
    if (!f) return nullptr;
    char magic[4];
    uint32_t n = 0;
    if (std::fread(magic, 1, 4, f.get()) != 4 || std::memcmp(magic, "DKZ1", 4) != 0 || std::fread(&n, 4, 1, f.get()) != 1 || n < 1 || n > 2000) return nullptr;
    struct Row { uint32_t frames, channels; float gain; uint32_t at, bytes; };
    std::vector<Row> rows((size_t)n * LAYERS);
    std::unique_ptr<Kit> kit(new (std::nothrow) Kit);
    if (!kit) return nullptr;
    kit->number = number;
    kit->hits.resize(n);
    uint64_t total = 0;
    uint32_t largest = 0;
    for (uint32_t i = 0; i < n; ++i)
    {
        uint32_t art = 0;
        float level = 0;
        if (std::fread(&art, 4, 1, f.get()) != 1 || std::fread(&level, 4, 1, f.get()) != 1 || art >= (uint32_t)ARTS || !std::isfinite(level)) return nullptr;
        kit->hits[i].art = (int)art;
        kit->hits[i].level = level;
        for (int k = 0; k < LAYERS; ++k)
        {
            Row& r = rows[i * LAYERS + (size_t)k];
            if (std::fread(&r, sizeof r, 1, f.get()) != 1 || r.channels > 2 || r.frames > 2000000u || r.bytes > 20000000u || !std::isfinite(r.gain)) return nullptr;
            total += (uint64_t)r.frames * r.channels;
            largest = std::max(largest, r.bytes);
        }
    }
    if (total > 120000000u) return nullptr;
    const long data = std::ftell(f.get());
    kit->memory.reset(new (std::nothrow) int16_t[(size_t)total + 8]);
    std::unique_ptr<uint8_t[]> packed(new (std::nothrow) uint8_t[(size_t)largest + 16]);
    if (!kit->memory || !packed) return nullptr;
    int16_t* to = kit->memory.get();
    for (uint32_t i = 0; i < n; ++i)
        for (int k = 0; k < LAYERS; ++k)
        {
            const Row& r = rows[i * LAYERS + (size_t)k];
            if (stop.load(std::memory_order_relaxed)) return nullptr;
            if (r.frames == 0 || r.channels == 0) continue;
            if (std::fseek(f.get(), data + (long)r.at, SEEK_SET) != 0 || std::fread(packed.get(), 1, r.bytes, f.get()) != r.bytes) return nullptr;
            std::memset(packed.get() + r.bytes, 0, 16);
            // two channels lie one behind the other, with the length of the first in front
            Layer& L = kit->hits[i].layer[k];
            if (r.channels == 2)
            {
                uint32_t first = 0;
                std::memcpy(&first, packed.get(), 4);
                if (first + 4u > r.bytes) return nullptr;
                if (!unpackChannel(packed.get() + 4, first, (int)r.frames, nullptr, to)
                    || !unpackChannel(packed.get() + 4 + first, r.bytes - 4 - first, (int)r.frames, to, to + r.frames)) return nullptr;
            }
            else if (!unpackChannel(packed.get(), r.bytes, (int)r.frames, nullptr, to)) return nullptr;
            L.l = to;
            L.r = r.channels == 2 ? to + r.frames : to;
            L.frames = (int)r.frames;
            L.gain = r.gain;
            to += (size_t)r.frames * r.channels;
            kit->hits[i].length = std::max(kit->hits[i].length, L.frames);
        }
    std::stable_sort(kit->hits.begin(), kit->hits.end(), [](const Hit& a, const Hit& b) { return a.art != b.art ? a.art < b.art : a.level < b.level; });
    for (int a = 0; a < ARTS; ++a)
    {
        kit->first[a] = (int)kit->hits.size();
        for (int i = (int)kit->hits.size() - 1; i >= 0; --i) if (kit->hits[(size_t)i].art == a) { kit->first[a] = i; ++kit->count[a]; }
        if (kit->count[a]) kit->top[a] = kit->hits[(size_t)(kit->first[a] + kit->count[a] - 1)].level;
    }
    return kit.release();
}

}  // namespace dz
