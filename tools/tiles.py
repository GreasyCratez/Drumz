"""tiles.py - the eleven touch pads of PLAY: x, y, width, height in pixels of the kit's picture (stage.W x stage.H).

None overlaps another, and the middle of every drum and cymbal lies in its own pad, so two hands can play two at once. A pad only tells
the engine where the finger is; what is under it (stage.hit) decides which drum sounds, so a corner that shows the neighbour plays the
neighbour.
"""
TILES = dict(
    crashl=(70, 0, 284, 247),
    tomhi=(354, 0, 200, 306),
    crashr=(554, 0, 374, 150),
    china=(928, 0, 172, 150),
    tommid=(554, 150, 294, 156),
    ride=(848, 150, 252, 478),
    hat=(0, 247, 234, 183),
    pedal=(0, 430, 234, 198),
    snare=(234, 306, 204, 322),
    kick=(438, 306, 220, 322),
    tomlow=(658, 306, 190, 322),
)

if __name__ == "__main__":
    import stage
    own, seen = {}, set()
    for n, (x, y, w, h) in TILES.items():
        for m, (a, b, c, d) in TILES.items():
            assert n == m or x >= a + c or a >= x + w or y >= b + d or b >= y + h, (n, m)
        cx, cy = stage.project(stage.PIECES[n][0])
        assert x < cx < x + w and y < cy < y + h, n
    print("tiles: %d pads, %.1f %% of the picture" % (len(TILES), 100 * sum(w * h for _, _, w, h in TILES.values()) / stage.W / stage.H))
