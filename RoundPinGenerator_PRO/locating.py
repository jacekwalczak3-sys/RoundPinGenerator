"""Blind holes for a separate, straight pin. Lengths and diameter offsets in mm."""
import math
from types import SimpleNamespace

# Nominal sizes in the Elesa+Ganter DIN 6325 catalogue, in mm.
# A shared size picker, not an inventory guarantee for other standards.
LENGTHS = {
    2: (5,6,8,10,12,14,16,18,20),
    2.5: (6,8,10,12,14,16,18,20,24,28),
    3: (6,8,10,12,14,16,18,20,24,28,32),
    4: (6,8,10,12,14,16,18,20,24,28,32,36,40),
    5: (8,10,12,14,16,18,20,24,28,32,36,40,45,50),
    6: (10,12,14,16,18,20,24,28,32,36,40,45,50,55,60),
    8: (12,14,16,18,20,24,28,32,36,40,45,50,55,60,70,80),
    10: (16,20,24,28,32,36,40,45,50,55,60,70,80,90,100),
    12: (16,20,24,28,32,36,40,45,50,55,60,70,80,90,100,120),
    14: (32,36,40,50,60,80),
    16: (40,50,60,70,80),
    20: (32,36,40,50,60,80,100),
}
CATALOG_SIZES = tuple((d,l) for d,lengths in LENGTHS.items() for l in lengths)
# Additional steel rod cut to length, outside the DIN catalogue.
FILAMENT_D = 1.75
LENGTHS = {FILAMENT_D: (4,5,6,8,10,12,14,16,18,20,25,30), **LENGTHS}
DIAMETERS = tuple(LENGTHS)
SIZES = tuple((d,l) for d in DIAMETERS for l in LENGTHS[d])

def diameter_limits(d):
    """ISO 286 shaft deviations in micrometres, upper size limit inclusive."""
    for upper,low,high,h8 in ((3,2,8,14),(6,4,12,18),(10,6,15,22),
                              (18,7,18,27),(30,8,21,33)):
        if 1 <= d <= upper:
            return (d+low/1000,d+high/1000,d-h8/1000,d)
    return None

def plan(d, length, seat, allowance_a, allowance_b, spare, entry, floor, side, travel):
    s = SimpleNamespace(**locals())
    def check(ok, key):
        if not ok: raise ValueError(key)
    check(all(math.isfinite(q) for q in vars(s).values()), 4)
    check(d >= 1 and length >= 2 and 1 <= seat <= length-1, 150)
    check(-.2 <= allowance_a <= 1 and 0 <= allowance_b <= 1, 151)
    check(.1 <= spare <= 5 and floor >= .2 and side >= 0 and 0 <= travel <= 5, 152)
    s.ra = (d + allowance_a)/2
    s.rb = (d + allowance_b)/2
    s.depth_b = length - seat + spare
    check(0 <= entry <= min(seat-.5, s.depth_b-.5, s.ra, s.rb), 153)
    return s

def cutter(k, radius, depth, entry, travel=0.):
    if travel:
        return k.capsule(-.02, depth, radius, travel)
    result = k.cylinder(-.02, depth, radius)
    if entry > 0:
        result = k.join(result, k.cylinder(-.02, entry, radius+entry+.02, radius))
    return result
