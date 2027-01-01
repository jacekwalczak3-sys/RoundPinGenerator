"""Run with the Python distributed with FreeCAD. No user documents touched."""
from pathlib import Path
import math,sys,importlib.util
import FreeCAD as App,Part
V=App.Vector
base=Path(__file__).resolve().parents[1]/'RoundPinGenerator_PRO'
def load(name):
    sp=importlib.util.spec_from_file_location('rpg_'+name,base/(name+'.py'))
    out=importlib.util.module_from_spec(sp)
    sp.loader.exec_module(out)
    return out
p=load('profile')
anchors=load('anchors')

class Kernel:
    @staticmethod
    def cylinder(a,b,r,r2=None,offset=0):
        pos=V(0,offset,a)
        if r2 is None or abs(r-r2)<1e-8:
            return Part.makeCylinder(r,b-a,pos)
        return Part.makeCone(r,r2,b-a,pos)
    @staticmethod
    def half(h,sign,w,start,end,span):
        return h.common(Part.makeBox(span,span,end-start,V(-span/2,w/2 if sign>0 else -w/2-span,start)))
    @staticmethod
    def slit(start,end,L,w,span):
        tool=Part.makeBox(span,w,(end if end else L+.4)-start,V(-span/2,-w/2,start))
        for t in (start,end):
            if t is not None:
                tool=tool.fuse(Part.makeCylinder(w/2,span,V(-span/2,0,t),V(1,0,0)))
        return tool
    @staticmethod
    def join(a,b): return a.fuse(b)
    @staticmethod
    def cut(a,b): return a.cut(b)
    @staticmethod
    def intersect(a,b): return a.common(b)

def xyz(pos):
    return [v/10 for v in pos]
def match(body,s):
    cones=[];cyls=[]
    for f in body.Faces:
        a=f.Surface
        pts=[xyz(v.Point) for v in f.Vertexes]
        if isinstance(a,Part.Cone):
            q=anchors.cone_anchor(xyz(a.Center),list(a.Axis),pts)
            if q: cones.append(q)
        if isinstance(a,Part.Cylinder):
            q=anchors.cylinder_anchor(xyz(a.Center),list(a.Axis),a.Radius/10,pts)
            if q:cyls.append(q)
    rec=dict(radius=(s.r+(s.rise if s.snap else 0)+.25)/10,
             end=(s.length+.25)/10,shank_radius=s.r/10,
             cone_length=(s.nose-s.land if s.snap else s.chamfer-.02)/10,
             tip_radius=(s.tip if s.snap else s.r-s.chamfer*.6)/10,
             snap=s.snap,land=s.land/10 if s.snap else 0.,shoulders=[q/10 for q in s.heads])
    hits=anchors.candidates_for(rec,cones,cyls)
    if len(hits)!=1:
        print('NO MATCH',rec,cones,cyls,flush=True)
        return False
    return True

def check(d,m):
    s=p.plan(d,m,p.defaults(d,m))
    pin,hole=p.make(s,Kernel)
    assert abs(pin.BoundBox.ZMax-s.length)<.001,(pin.BoundBox,d,m,s.length)
    a=Part.makeBox(4*d,4*d,4,V(-2*d,-2*d,-4))
    b=Part.makeBox(4*d,4*d,s.bore+1,V(-2*d,-2*d,0))
    # Refinement can mutate shared OCC faces. Refine independent copies only.
    left=a.fuse(pin.copy()).removeSplitter()
    right=b.cut(hole.copy()).removeSplitter()
    for part in [pin,hole,left,right]:
        assert part.isValid() and len(part.Solids)==1,(d,m,part.Volume,len(part.Solids))
    assert left.common(right).Volume<1e-6
    if m==2:
        mid=(s.slits[0][1]+s.slits[1][0])/2
        assert pin.isInside(V(0,0,mid),1e-6,False)
        for t in s.heads:
            assert not pin.isInside(V(0,0,t),1e-6,False)
            assert pin.isInside(V(0,s.r+s.rise-.01,t+.5*s.land),1e-6,False)
        assert right.isInside(V(0,s.neck+.025,mid),1e-6,False)
    ok=match(left,s)
    left.rotate(V(0,0,0),V(1,1,0),65)
    left.translate(V(18,1,23))
    if ok:ok=match(left,s)
    print('shape OK', d,m,'length',s.length,'anchor',ok,flush=True)
    return ok

if __name__=='__main__':
    results=[check(d,m) for d in p.DIAMETERS for m in [2,1,0]]
    assert all(results)

