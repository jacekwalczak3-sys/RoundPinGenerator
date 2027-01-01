from check_solids import Kernel,Part,V,load
import math
loc=load('locating')
class Tools(Kernel):
    @staticmethod
    def capsule(a,b,r,length):
        body=Part.makeBox(length,2*r,b-a,V(-length/2,-r,a))
        for offset in (-length/2,length/2):
            body=body.fuse(Part.makeCylinder(r,b-a,V(offset,0,a)))
        return body

def check(d,length):
    s=loc.plan(d,length,length/2,.05,.2,.4,.25,1,1,.6)
    a=Part.makeBox(60,30,s.seat+1,V(-30,-15,-s.seat-1))
    b=Part.makeBox(60,30,s.depth_b+1,V(-30,-15,0))
    for x,travel in ((-15,0),(15,.6)):
        base=loc.cutter(Tools,s.ra,s.seat,s.entry)
        base.rotate(V(),V(1,0,0),180)
        top=loc.cutter(Tools,s.rb,s.depth_b,s.entry,travel)
        base.translate(V(x,0,0))
        top.translate(V(x,0,0))
        a=a.cut(base)
        b=b.cut(top)
        for shape in (a,b):assert shape.isValid() and len(shape.Solids)==1
        dowel=Part.makeCylinder(d/2,length,V(x,0,-s.seat))
        for shape in (a,b):assert shape.common(dowel).Volume<1e-7
        if travel:
            assert abs(top.BoundBox.XLength-2*s.rb-travel)<1e-6
            assert abs(top.BoundBox.YLength-2*s.rb)<1e-6
            b.translate(V(.3,0,0))
            assert b.common(dowel).Volume<1e-7
    return True
print('FreeCAD OK',sum(check(*pair) for pair in loc.SIZES))
