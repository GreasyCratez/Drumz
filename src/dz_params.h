// Written by tools/panel.py: do not edit. The order and the ids are permanent.
#pragma once
#include "mpc_plugin.h"
namespace dz {
enum Param { kvolume, kkit, ktune, kdamp, kroom, klevk, ktunk, kdamk, kpank, klevs, ktuns, kdams, kpans, klevh, ktunh, kdamh, kpanh, kleva, ktuna, kdama, kpana, klevb, ktunb, kdamb, kpanb, klevc, ktunc, kdamc, kpanc, klevx, ktunx, kdamx, kpanx, klevr, ktunr, kdamr, kpanr, kclose, kover, krlen, kclick, kweight, kcrack, kbody, krev, krsize, krdamp, krpre, kpunch, ksustain, ksquash, kdrive, kbass, kmid, ktreble, klcut, ktape, kwow, khiss, khcut, kwidth, ktlevel, ktedge, kckick, kview, kdyn, kcurve, khuman, khard, khopen, khchoke, kgrab, kmap, kxhat, kyhat, kxsnare, kysnare, kxkick, kykick, kxtomhi, kytomhi, kxtommid, kytommid, kxtomlow, kytomlow, kxcrashl, kycrashl, kxcrashr, kycrashr, kxride, kyride, kxchina, kychina, kxpedal, kypedal, klhat, klsnare, klkick, kltomhi, kltommid, kltomlow, klcrashl, klcrashr, klride, klchina, klpedal, kfromkick, kfromsnare, kfromrim, kfromtoms, kfromhat, kfromcrash, kfromride, kfromchina, klatek, klates, klateh, klatet, klatex, klater, kdrunk, ksway, klearn, kpad0, kpad1, kpad2, kpad3, kpad4, kpad5, kpad6, kpad7, kpad8, kpad9, kpad10, kpad11, kpad12, kpad13, kpad14, kpad15, kpad16, Count };
constexpr int kSound = kxhat, kKits = 4, kLamps = 9;
constexpr int kMore = kfromkick;      // what 0.1.0 did not have starts here
enum Part { PT_KICK, PT_SNARE, PT_RIM, PT_TOMS, PT_HAT, PT_CRASH, PT_RIDE, PT_CHINA, PARTS };
enum Lane { LN_KICK, LN_SNARE, LN_HAT, LN_TOMS, LN_CRASH, LN_RIDE, LANES };
enum Art { KICK, SNARE, RIMSHOT, STICK, GHOST, TOM_HI, TOM_MID, TOM_LOW, HAT_SHUT, HAT_HALF, HAT_OPEN, HAT_FOOT, CRASH_L, CRASH_R, RIDE, BELL, CHINA, ARTS };
enum Group { GK, GS, GH, GA, GB, GC, GX, GR, GROUPS };
enum Piece { P_HAT, P_SNARE, P_KICK, P_TOMHI, P_TOMMID, P_TOMLOW, P_CRASHL, P_CRASHR, P_RIDE, P_CHINA, P_PEDAL, PIECES };
// each piece on the screen: the matrix from a pixel of the kit's picture to its face, and its touch pad (x, y, width, height)
struct Face { float m[9]; float pad[4]; };
constexpr Face face[PIECES] = {
    {{0.01224286f, 0.003819963f, -3.002391f, -0.0f, -0.01523856f, 5.031087f, 0.0f, 0.001023794f, 1.0f}, {0.0f, 247.0f, 234.0f, 183.0f}},
    {{0.01253225f, 0.001861038f, -5.074954f, -0.0003719883f, -0.01412327f, 6.507522f, 9.265467e-05f, 0.001075967f, 1.0f}, {234.0f, 306.0f, 204.0f, 322.0f}},
    {{0.006127264f, 1.284587e-05f, -3.436469f, -0.0f, -0.006398995f, 2.718634f, 0.0f, -0.0001932465f, 1.0f}, {438.0f, 306.0f, 220.0f, 322.0f}},
    {{0.01062913f, 0.0003219594f, -4.870231f, 0.0003814159f, -0.01148539f, 2.261025f, -9.63221e-05f, 0.0003124679f, 1.0f}, {354.0f, 0.0f, 200.0f, 306.0f}},
    {{0.01101462f, -0.000386949f, -7.2308f, -0.000395249f, -0.01191763f, 2.787331f, 0.0001077373f, 0.0003494988f, 1.0f}, {554.0f, 150.0f, 294.0f, 156.0f}},
    {{0.01002348f, -0.001644277f, -7.197479f, 0.0004755385f, -0.01106648f, 4.623592f, -0.0001330948f, 0.0009046335f, 1.0f}, {658.0f, 306.0f, 190.0f, 322.0f}},
    {{0.007627718f, 0.001006069f, -2.105132f, 0.0007287177f, -0.009300594f, 0.7755189f, -0.000161186f, 0.0004386744f, 1.0f}, {70.0f, 0.0f, 284.0f, 247.0f}},
    {{0.009529641f, -0.001123496f, -7.575368f, -0.0004677069f, -0.01153116f, 1.437211f, 9.247621e-05f, 0.0005058292f, 1.0f}, {554.0f, 0.0f, 374.0f, 150.0f}},
    {{0.01159004f, -0.002420665f, -10.42354f, -0.001267801f, -0.01381694f, 5.254749f, 0.0003378602f, 0.0007089334f, 1.0f}, {848.0f, 150.0f, 252.0f, 478.0f}},
    {{0.01598368f, -0.002685413f, -15.899f, -0.002006131f, -0.01949023f, 3.822699f, 0.0002942244f, 0.0004389405f, 1.0f}, {928.0f, 0.0f, 172.0f, 150.0f}},
    {{0.0252826f, 0.002833824f, -5.316721f, -0.0f, -0.01134252f, 6.125926f, 0.0f, 0.0003299476f, 1.0f}, {0.0f, 430.0f, 234.0f, 198.0f}}};
constexpr int front[PIECES] = {P_PEDAL, P_CRASHL, P_CRASHR, P_CHINA, P_RIDE, P_HAT, P_TOMHI, P_TOMMID, P_SNARE, P_TOMLOW, P_KICK};      // the upper ones first
inline mpc::Param descriptor(int i) {
    switch (i) {
    case 0: return mpc::floatParam("volume","Volume",-40,6,-4,"",1);
    case 1: return mpc::choiceParam("kit","Kit",{"Studio","Big Rock","Jazz","Brushes"},0);
    case 2: return mpc::floatParam("tune","Tune",-12,12,0,"",1);
    case 3: return mpc::floatParam("damp","Damp",0,100,0,"",0);
    case 4: return mpc::floatParam("room","Room",0,100,35,"",0);
    case 5: return mpc::floatParam("levk","Kick Level",-24,12,0,"",1);
    case 6: return mpc::floatParam("tunk","Kick Tune",-12,12,0,"",1);
    case 7: return mpc::floatParam("damk","Kick Damp",0,100,0,"",0);
    case 8: return mpc::floatParam("pank","Kick Pan",-100,100,0,"",0);
    case 9: return mpc::floatParam("levs","Snare Level",-24,12,0,"",1);
    case 10: return mpc::floatParam("tuns","Snare Tune",-12,12,0,"",1);
    case 11: return mpc::floatParam("dams","Snare Damp",0,100,0,"",0);
    case 12: return mpc::floatParam("pans","Snare Pan",-100,100,0,"",0);
    case 13: return mpc::floatParam("levh","Hat Level",-24,12,0,"",1);
    case 14: return mpc::floatParam("tunh","Hat Tune",-12,12,0,"",1);
    case 15: return mpc::floatParam("damh","Hat Damp",0,100,0,"",0);
    case 16: return mpc::floatParam("panh","Hat Pan",-100,100,0,"",0);
    case 17: return mpc::floatParam("leva","High Tom Level",-24,12,0,"",1);
    case 18: return mpc::floatParam("tuna","High Tom Tune",-12,12,0,"",1);
    case 19: return mpc::floatParam("dama","High Tom Damp",0,100,0,"",0);
    case 20: return mpc::floatParam("pana","High Tom Pan",-100,100,0,"",0);
    case 21: return mpc::floatParam("levb","Mid Tom Level",-24,12,0,"",1);
    case 22: return mpc::floatParam("tunb","Mid Tom Tune",-12,12,0,"",1);
    case 23: return mpc::floatParam("damb","Mid Tom Damp",0,100,0,"",0);
    case 24: return mpc::floatParam("panb","Mid Tom Pan",-100,100,0,"",0);
    case 25: return mpc::floatParam("levc","Floor Tom Level",-24,12,0,"",1);
    case 26: return mpc::floatParam("tunc","Floor Tom Tune",-12,12,0,"",1);
    case 27: return mpc::floatParam("damc","Floor Tom Damp",0,100,0,"",0);
    case 28: return mpc::floatParam("panc","Floor Tom Pan",-100,100,0,"",0);
    case 29: return mpc::floatParam("levx","Crash Level",-24,12,0,"",1);
    case 30: return mpc::floatParam("tunx","Crash Tune",-12,12,0,"",1);
    case 31: return mpc::floatParam("damx","Crash Damp",0,100,0,"",0);
    case 32: return mpc::floatParam("panx","Crash Pan",-100,100,0,"",0);
    case 33: return mpc::floatParam("levr","Ride Level",-24,12,0,"",1);
    case 34: return mpc::floatParam("tunr","Ride Tune",-12,12,0,"",1);
    case 35: return mpc::floatParam("damr","Ride Damp",0,100,0,"",0);
    case 36: return mpc::floatParam("panr","Ride Pan",-100,100,0,"",0);
    case 37: return mpc::floatParam("close","Close Mics",0,100,80,"",0);
    case 38: return mpc::floatParam("over","Overheads",0,100,70,"",0);
    case 39: return mpc::floatParam("rlen","Room Length",0,100,100,"",0);
    case 40: return mpc::floatParam("click","Kick Click",-100,100,0,"",0);
    case 41: return mpc::floatParam("weight","Kick Weight",-100,100,0,"",0);
    case 42: return mpc::floatParam("crack","Snare Crack",-100,100,0,"",0);
    case 43: return mpc::floatParam("body","Snare Body",-100,100,0,"",0);
    case 44: return mpc::floatParam("rev","Reverb",0,100,8,"",0);
    case 45: return mpc::floatParam("rsize","Reverb Size",0,100,45,"",0);
    case 46: return mpc::floatParam("rdamp","Reverb Damp",0,100,45,"",0);
    case 47: return mpc::floatParam("rpre","Pre-Delay",0,90,12,"",0);
    case 48: return mpc::floatParam("punch","Punch",-100,100,0,"",0);
    case 49: return mpc::floatParam("sustain","Sustain",-100,100,0,"",0);
    case 50: return mpc::floatParam("squash","Squash",0,100,15,"",0);
    case 51: return mpc::floatParam("drive","Drive",0,100,0,"",0);
    case 52: return mpc::floatParam("bass","Bass",-12,12,0,"",1);
    case 53: return mpc::floatParam("mid","Mid",-12,12,0,"",1);
    case 54: return mpc::floatParam("treble","Treble",-12,12,0,"",1);
    case 55: return mpc::logParam("lcut","Low Cut",20,400,20,"",0);
    case 56: return mpc::floatParam("tape","Tape",0,100,0,"",0);
    case 57: return mpc::floatParam("wow","Wow",0,100,25,"",0);
    case 58: return mpc::floatParam("hiss","Hiss",0,100,0,"",0);
    case 59: return mpc::logParam("hcut","High Cut",900,18000,9000,"",0);
    case 60: return mpc::floatParam("width","Width",0,200,100,"",0);
    case 61: return mpc::floatParam("tlevel","Touch Level",0,100,82,"",0);
    case 62: return mpc::floatParam("tedge","Edge Softer",0,100,60,"",0);
    case 63: return mpc::choiceParam("ckick","Crash + Kick",{"Off","On"},0);
    case 64: return mpc::choiceParam("view","Heard From",{"Drummer","Audience"},0);
    case 65: return mpc::floatParam("dyn","Dynamics",0,150,90,"",0);
    case 66: return mpc::floatParam("curve","Pad Curve",-100,100,0,"",0);
    case 67: return mpc::floatParam("human","Human",0,100,30,"",0);
    case 68: return mpc::floatParam("hard","Hardness",-100,100,0,"",0);
    case 69: return mpc::floatParam("hopen","Hat Pedal",0,100,0,"",0);
    case 70: return mpc::choiceParam("hchoke","Hat Choke",{"Off","On"},1);
    case 71: return mpc::choiceParam("grab","Press To Mute",{"Off","On"},1);
    case 72: return mpc::choiceParam("map","Pad Order",{"Standard","Kit Order"},0);
    case 73: return mpc::floatParam("xhat","X hat",0,1,0,"",4);
    case 74: return mpc::floatParam("yhat","Y hat",0,1,0,"",4);
    case 75: return mpc::floatParam("xsnare","X snare",0,1,0,"",4);
    case 76: return mpc::floatParam("ysnare","Y snare",0,1,0,"",4);
    case 77: return mpc::floatParam("xkick","X kick",0,1,0,"",4);
    case 78: return mpc::floatParam("ykick","Y kick",0,1,0,"",4);
    case 79: return mpc::floatParam("xtomhi","X tomhi",0,1,0,"",4);
    case 80: return mpc::floatParam("ytomhi","Y tomhi",0,1,0,"",4);
    case 81: return mpc::floatParam("xtommid","X tommid",0,1,0,"",4);
    case 82: return mpc::floatParam("ytommid","Y tommid",0,1,0,"",4);
    case 83: return mpc::floatParam("xtomlow","X tomlow",0,1,0,"",4);
    case 84: return mpc::floatParam("ytomlow","Y tomlow",0,1,0,"",4);
    case 85: return mpc::floatParam("xcrashl","X crashl",0,1,0,"",4);
    case 86: return mpc::floatParam("ycrashl","Y crashl",0,1,0,"",4);
    case 87: return mpc::floatParam("xcrashr","X crashr",0,1,0,"",4);
    case 88: return mpc::floatParam("ycrashr","Y crashr",0,1,0,"",4);
    case 89: return mpc::floatParam("xride","X ride",0,1,0,"",4);
    case 90: return mpc::floatParam("yride","Y ride",0,1,0,"",4);
    case 91: return mpc::floatParam("xchina","X china",0,1,0,"",4);
    case 92: return mpc::floatParam("ychina","Y china",0,1,0,"",4);
    case 93: return mpc::floatParam("xpedal","X pedal",0,1,0,"",4);
    case 94: return mpc::floatParam("ypedal","Y pedal",0,1,0,"",4);
    case 95: return mpc::intParam("lhat","Lamp hat",0,8,0,"");
    case 96: return mpc::intParam("lsnare","Lamp snare",0,8,0,"");
    case 97: return mpc::intParam("lkick","Lamp kick",0,8,0,"");
    case 98: return mpc::intParam("ltomhi","Lamp tomhi",0,8,0,"");
    case 99: return mpc::intParam("ltommid","Lamp tommid",0,8,0,"");
    case 100: return mpc::intParam("ltomlow","Lamp tomlow",0,8,0,"");
    case 101: return mpc::intParam("lcrashl","Lamp crashl",0,8,0,"");
    case 102: return mpc::intParam("lcrashr","Lamp crashr",0,8,0,"");
    case 103: return mpc::intParam("lride","Lamp ride",0,8,0,"");
    case 104: return mpc::intParam("lchina","Lamp china",0,8,0,"");
    case 105: return mpc::intParam("lpedal","Lamp pedal",0,8,0,"");
    case 106: return mpc::choiceParam("fromkick","Kick From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 107: return mpc::choiceParam("fromsnare","Snare From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 108: return mpc::choiceParam("fromrim","Rim From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 109: return mpc::choiceParam("fromtoms","Toms From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 110: return mpc::choiceParam("fromhat","Hat From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 111: return mpc::choiceParam("fromcrash","Crashes From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 112: return mpc::choiceParam("fromride","Ride From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 113: return mpc::choiceParam("fromchina","China From",{"As Kit","Studio","Big Rock","Jazz","Brushes"},0);
    case 114: return mpc::floatParam("latek","Kick Late",0,120,0,"",0);
    case 115: return mpc::floatParam("lates","Snare Late",0,120,0,"",0);
    case 116: return mpc::floatParam("lateh","Hat Late",0,120,0,"",0);
    case 117: return mpc::floatParam("latet","Toms Late",0,120,0,"",0);
    case 118: return mpc::floatParam("latex","Crash Late",0,120,0,"",0);
    case 119: return mpc::floatParam("later","Ride Late",0,120,0,"",0);
    case 120: return mpc::floatParam("drunk","Drunk",0,100,0,"",0);
    case 121: return mpc::floatParam("sway","Sway",0,100,0,"",0);
    case 122: return mpc::choiceParam("learn","Learn",{"Off","Kick","Snare","Rimshot","Side Stick","Soft Snare","High Tom","Mid Tom","Floor Tom","Hat Closed","Hat Half","Hat Open","Hat Pedal","Left Crash","Right Crash","Ride","Ride Bell","China","Reset All"},0);
    case 123: return mpc::intParam("pad0","Pad Kick",0,128,36,"");
    case 124: return mpc::intParam("pad1","Pad Snare",0,128,38,"");
    case 125: return mpc::intParam("pad2","Pad Rimshot",0,128,40,"");
    case 126: return mpc::intParam("pad3","Pad Side Stick",0,128,37,"");
    case 127: return mpc::intParam("pad4","Pad Soft Snare",0,128,39,"");
    case 128: return mpc::intParam("pad5","Pad High Tom",0,128,48,"");
    case 129: return mpc::intParam("pad6","Pad Mid Tom",0,128,45,"");
    case 130: return mpc::intParam("pad7","Pad Floor Tom",0,128,41,"");
    case 131: return mpc::intParam("pad8","Pad Hat Closed",0,128,42,"");
    case 132: return mpc::intParam("pad9","Pad Hat Half",0,128,54,"");
    case 133: return mpc::intParam("pad10","Pad Hat Open",0,128,46,"");
    case 134: return mpc::intParam("pad11","Pad Hat Pedal",0,128,44,"");
    case 135: return mpc::intParam("pad12","Pad Left Crash",0,128,49,"");
    case 136: return mpc::intParam("pad13","Pad Right Crash",0,128,55,"");
    case 137: return mpc::intParam("pad14","Pad Ride",0,128,51,"");
    case 138: return mpc::intParam("pad15","Pad Ride Bell",0,128,53,"");
    case 139: return mpc::intParam("pad16","Pad China",0,128,52,"");
    default: return {};
    }
}
constexpr const char* unitOf[] = {"dB","","st","%","%","dB","st","%","","dB","st","%","","dB","st","%","","dB","st","%","","dB","st","%","","dB","st","%","","dB","st","%","","dB","st","%","","%","%","%","","","","","%","%","%","ms","","","%","%","dB","dB","dB","Hz","%","%","%","Hz","%","%","%","","","%","","%","","%","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","","ms","ms","ms","ms","ms","ms","%","%","","","","","","","","","","","","","","","","","",""};
}
