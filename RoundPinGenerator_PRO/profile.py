"""Shared dimensions, section and solid recipe. All lengths here are millimetres."""
from math import isfinite, floor, sqrt
from types import SimpleNamespace

AUTO = ('length','rise','nose','land','depth','slot','closed','bridge','lead')
DIAMETERS = (2,2.5,3,3.5,4,4.5,5,5.5,*range(6,21))
LENGTHS = (2,3,4,5,6,7,8,9,10,12,14,16,18,20,22,24,25,28,30,32,35,36,40,45,50,55,60,65,70,75,80,90,100,120)

def available_lengths(d,mode):
    """Printed lengths that fit the default head, slot and bridge geometry."""
    g=defaults(d,mode)
    result=[]
    for length in LENGTHS:
        try:
            plan(d,mode,dict(g,length=length))
        except ValueError:
            continue
        result.append(length)
    return tuple(result)

def defaults(d, mode, gap=None, axial=None):
    if not isfinite(d) or d < 2:
        raise ValueError(3)
    snap = mode != 0
    t = min(1., max(0., (d-3)/3))
    if gap is None:
        gap = round(.05+.10*t,2) if snap else .15
    if axial is None:
        axial = round(.05+.15*t,2) if snap else .2
    if d < 3:
        rise = .28+.14*(d-2)
        depth = 1.4+.50*(d-2)
        length = 4.7+1.5*(d-2)
        slot = .80+.05*(d-2)
    elif d < 6:
        rise = .42+.08*t
        depth = 1.90+4.60*t
        length = 6.20+3.8*t
        slot = .85+.35*t
    else:
        rise,depth,length,slot = d/12, 6.5*d/6, 10*d/6, d/5
    rise = round(rise,2)
    nose = round(max(.8,d*2.5/6),2)
    land = round(min(.4*d/3, .4+.2*t if d<=6 else d/10),2)
    slot = round(max(slot,2*(rise-gap)+.11),2)
    depth = round(max(nose+.25,depth),2)
    bridge,lead = round(max(.8,d/3),2),round(.32*d,2)
    closed = round(max(depth, nose+.65*d),2)
    if mode == 2:
        length = max(length, closed+slot/2+1.1) + depth+slot+bridge+lead
    if not snap:
        length=max(4.,10*d/6)
    return dict(length=round(length,2),rise=rise,nose=nose,land=land,
                depth=depth,slot=slot,closed=closed,bridge=bridge,lead=lead,
                gap=gap,axial=axial)

def plan(d, mode, values, bottom=.6, floor_mm=1., entry=None, side=.0):
    """Raise a translation key for invalid dimensions. No silently clamped manual sizes."""
    def check(ok,key):
        if not ok:
            raise ValueError(key)
    check(mode in (0,1,2),126)
    v=SimpleNamespace(**values)
    check(all(isfinite(q) for q in [d,bottom,floor_mm,side,*values.values()]),4)
    check(d>=2 and v.length>=2,6)
    check(-.2<=v.gap<=1,8)
    check(bottom>=.15 and d/2+v.gap>=.6,7)
    check(0<=floor_mm<=50 and 0<=side<=50,123)
    v.d,v.r,v.mode,v.bottom,v.floor,v.side=d,d/2,mode,bottom,floor_mm,side
    v.snap=mode!=0
    v.double=mode==2
    v.neck=v.r+v.gap
    v.wide=v.neck+(v.rise if v.snap else 0)
    v.bore=v.length+bottom
    v.heads=[]
    v.slits=[]
    v.tip=v.r*.76
    v.chamfer=min(.7,v.length*.2,v.r*.25)
    v.base=v.length
    v.span=0
    if v.snap:
        check(v.gap>=0 and v.rise>v.gap,9)
        check(.2<=v.rise<=v.r*.45,10)
        check(v.land>=.1 and v.nose-v.land>=.45 and v.nose>=.8,113)
        check(2*(v.rise-v.gap)+.1<=v.slot+1e-8 and v.slot<1.3*v.r,13)
        check(v.depth>v.nose+.1 and v.slot/2<v.tip-.05,12)
        check(0<=v.axial<.5*v.nose,14)
        # Keep a cylindrical land before the cone on both detents.
        # The bridge is the exact clear distance between the two round slot ends.
        front_root=v.length-v.depth
        if v.double:
            check(v.bridge>=.6 and v.lead>=.3 and v.closed>v.nose+.1,114)
            end1=front_root-v.slot-v.bridge-v.lead
            v.heads.append(end1-v.nose)
            v.slits.append((end1-v.closed,end1+v.lead))
            v.ramp=min(v.rise,v.neck*.5)
            check(v.length-v.nose-v.axial-(end1+v.axial+v.ramp)>=.5,114)
        v.heads.append(v.length-v.nose)
        v.slits.append((front_root,None))
        v.base=v.slits[0][0]-v.slot/2
        check(v.base>=1.-1e-8,115 if v.double else 12)
        check(v.nose<.65*(v.heads[0]+v.nose),11)
        # Relief cylinders on the sides perpendicular to flexure.
        v.shift=v.rise-v.gap+.05
        v.fit=v.neck-.02
        check(v.shift<=v.slot/2+1e-8 and v.slot/2<v.fit,13)
        v.span=2*min(sqrt((v.r+v.rise)**2-(v.slot/2)**2),
                     sqrt(v.fit**2-max(0.,v.slot/2-v.shift)**2))
        check(v.span<=2*v.neck,13)
    limit=(v.heads[0]-v.axial if v.snap else v.length)-.5
    v.entry=min(round(d/12,2),floor((limit+1e-8)*100)/100) if entry is None else entry
    check(isfinite(v.entry) and 0<=v.entry<=limit+1e-8,116)
    v.chambers=[]
    for j,s in enumerate(v.heads):
        v.chambers.append((s-v.axial,s+v.nose+v.axial if j==0 and v.double else v.bore))
    return v

def section(v):
    """Upper contour of pin and bore, mirrored by the live preview."""
    pin=[(0,v.r)]
    bore=[(0,v.neck+v.entry),(v.entry,v.neck)]
    if not v.snap:
        pin.extend([(v.length-v.chamfer+.02,v.r),(v.length,v.r-.6*v.chamfer)])
    for k,s in enumerate(v.heads):
        last=k==len(v.heads)-1
        pin.extend([(s,v.r),(s,v.r+v.rise),(s+v.land,v.r+v.rise),
                    (s+v.nose,v.tip if last else v.r)])
        a,b=v.chambers[k]
        bore.extend([(a,v.neck),(a,v.wide),(b,v.wide)])
        if not last:
            bore.extend([(b,v.neck+v.ramp),(b+v.ramp,v.neck)])
    if not v.snap:
        bore.append((v.bore,v.neck))
    return dict(pin=pin,bore=bore,slits=v.slits,slot=v.slot,base=v.base,
                mode=v.mode,L=v.length,B=v.bore,neck=2*v.neck,wide=2*v.wide,
                floor=v.floor,side=v.side,span=v.span,heads=v.heads,
                land=v.land,bridge=v.bridge,depth=v.depth,closed=v.closed)

def make(v,k):
    """Construct independent solids using a kernel adapter. Never modify selected bodies."""
    cyl=k.cylinder
    eps=.02
    if not v.snap:
        z=v.length-v.chamfer
        pin=k.join(cyl(-.35,z+eps,v.r),cyl(z,v.length,v.r,v.r-.6*v.chamfer))
    else:
        pin=cyl(-.35,v.heads[-1]+eps,v.r)
        for j,s in enumerate(v.heads):
            end=s+v.nose
            tip=v.tip if j==len(v.heads)-1 else v.r
            h=k.join(cyl(s,s+v.land,v.r+v.rise),
                     cyl(s+v.land,end,v.r+v.rise,tip))
            for sign in (-1,1):
                # Trim each ear independently. The overlap with the shaft is
                # intentional; no coincident split or disconnected head body.
                part=k.half(h,sign,v.slot,s-eps,end+eps,2*(v.r+v.rise)+2)
                relief=cyl(s-eps,end+eps,v.fit,offset=sign*v.shift)
                pin=k.join(pin,k.intersect(part,relief))
        for start,end in v.slits:
            pin=k.cut(pin,k.slit(start,end,v.length,v.slot,2*(v.r+v.rise)+2))
    hole=cyl(-eps,v.bore,v.neck)
    for j,(a,b) in enumerate(v.chambers):
        hole=k.join(hole,cyl(a,b,v.wide))
        if v.double and j==0:
            hole=k.join(hole,cyl(b,b+v.ramp,v.neck+v.ramp,v.neck))
    if v.entry>0:
        hole=k.join(hole,cyl(-eps,v.entry,v.neck+v.entry+eps,v.neck))
    return pin,hole

