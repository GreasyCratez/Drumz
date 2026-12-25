// Written by tools/bank.py: do not edit.
#pragma once
#include "dz_params.h"
namespace dz {
struct BankValue { int id; float value; };
struct BankProgram { const char* name; int count; BankValue values[64]; };
static const BankProgram factoryBank[] = {
    {"First Take", 8, {{kkit, 0}, {kpunch, 12}, {ksquash, 22}, {kcrack, 10}, {kweight, 15}, {kclick, 12}, {krev, 10}, {kvolume, 0.2f}}},
    {"Dry Booth", 7, {{kkit, 0}, {kroom, 6}, {kover, 48}, {krev, 0}, {kdamp, 18}, {ksquash, 25}, {kvolume, 1.7f}}},
    {"Tight Pocket", 9, {{kkit, 0}, {kroom, 15}, {kdamp, 34}, {kpunch, 30}, {ksustain, -28}, {ksquash, 30}, {krev, 4}, {ktuns, 1}, {kvolume, 2.4f}}},
    {"Radio Ready", 11, {{kkit, 0}, {kclick, 24}, {kweight, 28}, {kcrack, 14}, {kbody, 12}, {kpunch, 8}, {ksquash, 60}, {ktreble, 2}, {krev, 12}, {kroom, 30}, {kvolume, -0.7f}}},
    {"Tea Towels", 11, {{kkit, 0}, {kdamp, 58}, {ktune, -2}, {kover, 42}, {kroom, 16}, {ktape, 42}, {khcut, 8000}, {ksquash, 30}, {krev, 0}, {kweight, 20}, {kvolume, 1.7f}}},
    {"Dusty Crate", 12, {{kkit, 0}, {ktape, 78}, {khcut, 4600}, {kwow, 35}, {khiss, 22}, {kdrive, 22}, {ksquash, 55}, {kroom, 28}, {ktune, -1.5f}, {krev, 0}, {kwidth, 60}, {kvolume, 1.2f}}},
    {"Slow Motion", 8, {{kkit, 0}, {ktune, -5}, {kroom, 62}, {ksustain, 30}, {krev, 22}, {krsize, 70}, {ksquash, 30}, {kvolume, -0.9f}}},
    {"Snap And Air", 12, {{kkit, 0}, {ktuns, 3}, {klevs, -2.5f}, {kcrack, 12}, {ktreble, 3}, {kweight, 25}, {ksquash, 62}, {kdrive, 26}, {kroom, 22}, {krev, 10}, {krsize, 25}, {kvolume, 1.3f}}},
    {"Big Rock Stage", 8, {{kkit, 1}, {kroom, 48}, {kpunch, 15}, {ksquash, 28}, {kclick, 20}, {kweight, 20}, {krev, 8}, {kvolume, 0.6f}}},
    {"Arena Night", 9, {{kkit, 1}, {kroom, 75}, {krev, 32}, {krsize, 85}, {krpre, 35}, {ksquash, 32}, {kcrack, 20}, {kweight, 22}, {kvolume, 0.9f}}},
    {"Stone Hall", 8, {{kkit, 1}, {kroom, 96}, {kclose, 48}, {kover, 62}, {ksquash, 42}, {krev, 14}, {krsize, 70}, {kvolume, 2.9f}}},
    {"Cut Off Room", 9, {{kkit, 1}, {kroom, 100}, {krlen, 34}, {ksquash, 45}, {kcrack, 25}, {kbody, 20}, {kpunch, 15}, {krev, 0}, {kvolume, 0.4f}}},
    {"Garage Door", 9, {{kkit, 1}, {kdrive, 52}, {ksquash, 58}, {kroom, 58}, {kmid, 2}, {ktreble, -1}, {krev, 0}, {kwidth, 70}, {kvolume, 1.4f}}},
    {"Heavy Boots", 11, {{kkit, 1}, {ktune, -3}, {kclick, 58}, {kweight, 42}, {kcrack, 22}, {kpunch, 34}, {ksquash, 40}, {kmid, -3}, {ktreble, 2}, {kroom, 38}, {kvolume, -1.6f}}},
    {"Cassette Demo", 11, {{kkit, 1}, {ktape, 62}, {khcut, 6500}, {kwow, 30}, {khiss, 20}, {kdrive, 34}, {ksquash, 50}, {kwidth, 45}, {kroom, 40}, {krev, 0}, {kvolume, 2}}},
    {"Thunder Hill", 9, {{kkit, 1}, {ktune, -7}, {kroom, 82}, {ksustain, 35}, {krev, 26}, {krsize, 90}, {ksquash, 36}, {kweight, 30}, {kvolume, -1.7f}}},
    {"Small Club", 6, {{kkit, 2}, {kroom, 42}, {krev, 12}, {krsize, 38}, {ksquash, 8}, {kvolume, 1.2f}}},
    {"Late Set", 9, {{kkit, 2}, {kclose, 52}, {kover, 92}, {kroom, 48}, {krev, 16}, {krsize, 50}, {ksquash, 4}, {ktune, 1}, {kvolume, 3.4f}}},
    {"Bop Corner", 9, {{kkit, 2}, {ktune, 2.5f}, {kover, 86}, {kclose, 60}, {kroom, 30}, {ksquash, 8}, {ktreble, 1}, {krev, 8}, {kvolume, 3.7f}}},
    {"Warm Lounge", 10, {{kkit, 2}, {ktape, 34}, {khcut, 7500}, {kwow, 18}, {ktreble, -2}, {kbass, 2}, {kroom, 34}, {krev, 14}, {ksquash, 20}, {kvolume, -0.1f}}},
    {"Lazy Loop", 11, {{kkit, 2}, {ktape, 70}, {khcut, 5000}, {kdamp, 30}, {ksquash, 55}, {kdrive, 18}, {ktune, -2}, {kwidth, 60}, {krev, 0}, {kweight, 30}, {kvolume, 1.1f}}},
    {"Soft Brushes", 6, {{kkit, 3}, {kroom, 36}, {krev, 14}, {krsize, 45}, {ksquash, 14}, {kvolume, 0.8f}}},
    {"Rainy Window", 10, {{kkit, 3}, {kroom, 50}, {krev, 38}, {krsize, 78}, {krpre, 28}, {ktreble, -1}, {ktape, 20}, {khcut, 9000}, {ksquash, 14}, {kvolume, 0.9f}}},
    {"Front Porch", 9, {{kkit, 3}, {kroom, 16}, {kdamp, 22}, {kclose, 88}, {kover, 56}, {ksquash, 28}, {kweight, 20}, {krev, 4}, {kvolume, -0.2f}}},
    {"Midnight Tape", 11, {{kkit, 3}, {ktape, 58}, {khcut, 5600}, {khiss, 18}, {kwow, 28}, {ksquash, 34}, {kroom, 30}, {krev, 18}, {krsize, 60}, {ktune, -1}, {kvolume, 1.4f}}},
    {"From The Front Row", 8, {{kkit, 0}, {kview, 1}, {kroom, 58}, {kclose, 62}, {krev, 20}, {krsize, 62}, {ksquash, 18}, {kvolume, 3.5f}}},
    {"One Speaker", 11, {{kkit, 1}, {kwidth, 0}, {klcut, 130}, {khcut, 5200}, {ktape, 40}, {kdrive, 52}, {ksquash, 70}, {kmid, 4}, {kroom, 45}, {krev, 0}, {kvolume, 4.9f}}},
    {"Little Toms", 9, {{kkit, 0}, {ktune, 5}, {kdamp, 28}, {kpunch, 8}, {kroom, 20}, {ksquash, 38}, {krev, 8}, {krsize, 20}, {kvolume, 0.6f}}},
};
}
