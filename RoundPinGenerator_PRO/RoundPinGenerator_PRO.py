# Round Pin Generator PRO 3.2.0 — original Autodesk Fusion add-in.
# Fusion API uses centimetres internally. All displayed dimensions are mm.
import adsk.core as c
import adsk.fusion as f
import math
import re
import traceback
import json
import os
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("round_pin_bambu3mf", os.path.join(os.path.dirname(__file__), "bambu3mf.py"))
bambu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bambu)
_anchor_spec = importlib.util.spec_from_file_location("round_pin_anchors", os.path.join(os.path.dirname(__file__), "anchors.py"))
anchors = importlib.util.module_from_spec(_anchor_spec)
_anchor_spec.loader.exec_module(anchors)

_profile_spec = importlib.util.spec_from_file_location('rpg_pro_profile', Path(__file__).with_name('profile.py'))
profile = importlib.util.module_from_spec(_profile_spec)
_profile_spec.loader.exec_module(profile)
_loc_spec=importlib.util.spec_from_file_location('rpg_locator',Path(__file__).with_name('locating.py'))
locating=importlib.util.module_from_spec(_loc_spec)
_loc_spec.loader.exec_module(locating)

APP = c.Application.get()
UI = APP.userInterface
# Read Fusion's own language preference, never the operating-system locale.
with open(os.path.join(os.path.dirname(__file__), 'translations.json'), encoding='utf-8') as _file:
    TRANSLATIONS = json.load(_file)

LANGUAGES = {
    'EnglishLanguage':'en', 'PolishLanguage':'pl', 'GermanLanguage':'de',
    'FrenchLanguage':'fr', 'SpanishLanguage':'es', 'ItalianLanguage':'it',
    'JapaneseLanguage':'ja', 'KoreanLanguage':'ko', 'ChinesePRCLanguage':'zh-CN',
    'PortugueseBrazilianLanguage':'pt-BR', 'TurkishLanguage':'tr',
}
DECIMAL_COMMA = {'pl','de','fr','es','it','pt-BR','tr'}

def get_language(app):
    try:
        lang=app.preferences.generalPreferences.userLanguage
        for enum_name,code in LANGUAGES.items():
            if lang is not None and lang==getattr(c.UserLanguages,enum_name,None) and code in TRANSLATIONS:
                return code
    except Exception:
        pass
    return 'en'

LANG = get_language(APP)

def tr(key):
    key=str(key)
    return TRANSLATIONS[LANG].get(key,TRANSLATIONS['en'][key])

CMD = 'JawaRoundPinPRO210'
STEEL=3
STANDARDS=('DIN 6325 / ISO 8734 - m6','DIN 7 / ISO 2338 - m6','DIN 7 / ISO 2338 - h8')
PANEL = 'SolidCreatePanel'
EXPORT_CMD = 'JawaRoundPinPROBambu200'
ATTR_GROUP = 'RoundPinGenerator'
ATTR_NAME = 'reinforcement_v1'
handlers = []
sessions = {}
TEMP = None
FEATURE_ID='JawaRoundPinPRO_History_v1'
EDIT_ID='JawaRoundPinPRO_Edit_v1'
MENU_ID='JawaRoundPinPRO_Menu_v1'
definition=None
menu_handler=None
context_target=None

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def point(p, v, t):
    q = p.copy()
    d = v.copy()
    d.scaleBy(t)
    q.translateBy(d)
    return q

def solid(b, msg):
    require(b is not None and b.isSolid, msg)
    return b

def cyl(p, z, a, b, r1, r2=None):
    return solid(TEMP.createCylinderOrCone(point(p,z,a),r1,point(p,z,b),r1 if r2 is None else r2),
                 tr(0))

def boolean(a,b,op,msg):
    require(TEMP.booleanOperation(a,b,op),msg)
    return a

def union(a,b):
    return boolean(a,b,f.BooleanTypes.UnionBooleanType,tr(1))

def cut(a,b):
    return boolean(a,b,f.BooleanTypes.DifferenceBooleanType,tr(2))

def overlap(a,b):
    q = TEMP.copy(a)
    if not TEMP.booleanOperation(q,b,f.BooleanTypes.IntersectionBooleanType):
        return 0.0
    return q.volume if q.isSolid else 0.0

class Fields:
    # Fusion versions differ in whether itemById searches inside tabs.
    def __init__(self,inputs):
        self.raw=inputs
        self.cache={}

    def itemById(self,key):
        if key in self.cache: return self.cache[key]
        item=self.raw.itemById(key)
        if not item:
            for tab in ('connection','details','fit','print'):
                child=self.raw.itemById(tab)
                item=child.children.itemById(key) if child else None
                if item: break
        if not item: raise KeyError(key)
        self.cache[key]=item
        return item

def numeric(field,unit='mm'):
    # A zero on an unopened tab may not have been evaluated by Fusion yet.
    if not field.isValidExpression:
        expr=field.expression.strip()
        if re.fullmatch(r'[+-]?0+(?:[.,]0+)?\s*(?:'+unit+r')?',expr):
            return 0.
        raise ValueError(tr(5)+field.name)
    v=field.value
    require(math.isfinite(v),tr(5)+field.name)
    return v

def value_mm(i,name):
    return 10*numeric(i.itemById(name))

def settings(i,sync=False):
    mode=i.itemById('mode').selectedItem.index
    d=value_mm(i,'diam')
    def override(name,key):
        return None if i.itemById(key).value else value_mm(i,name)
    try:
        g=profile.defaults(d,mode,override('gap','gap_auto'),
                           override('axial','axial_auto') if mode else None)
        auto=i.itemById('auto').value
        if not auto:
            for name in profile.AUTO:
                if name=='length' or (mode and (mode==2 or name not in ('closed','lead','bridge'))):
                    g[name]=value_mm(i,name)
        s=profile.plan(d,mode,g,value_mm(i,'bottom'),value_mm(i,'floor'),
                       override('entry_chamfer','chamfer_auto'),value_mm(i,'side'))
    except ValueError as ex:
        if ex.args and isinstance(ex.args[0],int):
            raise ValueError(tr(ex.args[0])) from None
        raise
    if sync:
        for name,val in dict(g,entry_chamfer=s.entry).items():
            field=i.itemById(name)
            if not field.isEnabled and (not field.isValidExpression or abs(field.value-val/10)>1e-8):
                field.value=val/10
    return s

class Kernel:
    """Conversion mm -> cm only here. Local Z is the pin axis, X the slot direction."""
    def __init__(self,p,x,y,z):
        self.p,self.x,self.y,self.z=p,x,y,z

    def cylinder(self,start,end,r,r2=None,offset=0):
        p=point(self.p,self.y,offset/10)
        return cyl(p,self.z,start/10,end/10,r/10,None if r2 is None else r2/10)

    def capsule(self,start,end,r,travel):
        half=travel/20
        center=point(self.p,self.z,(start+end)/20)
        obb=c.OrientedBoundingBox3D.create(center,self.x,self.y,travel/10,r/5,(end-start)/10)
        tool=solid(TEMP.createBox(obb),tr(16))
        for offset in (-half,half):
            union(tool,cyl(point(self.p,self.x,offset),self.z,start/10,end/10,r/10))
        return tool

    def half(self,h,sign,w,start,end,span):
        center=point(point(self.p,self.z,(start+end)/20),self.y,sign*(w+span)/20)
        obb=c.OrientedBoundingBox3D.create(center,self.x,self.y,span/10,span/10,(end-start)/10)
        return self.intersect(TEMP.copy(h),solid(TEMP.createBox(obb),tr(16)))

    def slit(self,start,end,L,w,span):
        top=L+.4 if end is None else end
        obb=c.OrientedBoundingBox3D.create(point(self.p,self.z,(start+top)/20),
                                           self.x,self.y,span/10,w/10,(top-start)/10)
        tool=solid(TEMP.createBox(obb),tr(16))
        for t in ((start,) if end is None else (start,end)):
            union(tool,cyl(point(self.p,self.z,t/10),self.x,-span/20,span/20,w/20))
        return tool

    join=staticmethod(union)
    cut=staticmethod(cut)
    @staticmethod
    def intersect(a,b):
        return solid(boolean(a,b,f.BooleanTypes.IntersectionBooleanType,tr(2)),tr(0))

def check_floor(n,s,t2):
    if t2+1e-5<s.bore+s.floor:
        raise ValueError(tr(117)%(n+1,t2,s.bore+s.floor,s.bore+s.floor-t2))

def check_material(k,s,b,n):
    # Entire disk under the cavity, radial wall around chambers and a tapered entrance.
    # Exclude only the intentional projection of the cutter above the mating plane.
    tip=.001
    def contained(tool):
        vol=tool.volume
        require(overlap(tool,b)>=vol*(1.-1.e-6),tr(30)%(n+1))
    contained(k.cylinder(tip,s.bore+s.floor,s.neck+s.side))
    if s.entry>tip:
        contained(k.cylinder(tip,s.entry,s.neck+s.side+s.entry-tip,s.neck+s.side))
    for j,(a,bottom) in enumerate(s.chambers):
        contained(k.cylinder(a,bottom+(s.floor if j==len(s.chambers)-1 else 0),s.wide+s.side))
        if j==0 and s.double:
            contained(k.cylinder(bottom,bottom+s.ramp,s.neck+s.ramp+s.side,s.neck+s.side))

def measure(comp,a,b,p,z,trim=None):
    # Paired face hits immediately adjacent to the chosen contact, including stepped bodies.
    lengths=[]
    for body in (a,b):
        box=body.boundingBox
        lengths.extend(p.distanceTo(t) for t in (box.minPoint,box.maxPoint))
    start=point(p,z,-(2*max(lengths)+1))
    pts=c.ObjectCollection.create()
    faces=comp.findBRepUsingRay(start,z,f.BRepEntityTypes.BRepFaceEntityType,-1.,False,pts)
    hits=[[],[]]
    for j in range(faces.count):
        face=f.BRepFace.cast(faces.item(j))
        if not face: continue
        idx=0 if face.body==a else (1 if face.body==b else -1)
        if idx<0: continue
        q=pts.item(j)
        t=p.vectorTo(q).dotProduct(z)*10
        if abs(t)<=.001:
            ok,normal=face.evaluator.getNormalAtPoint(q)
            require(ok and c.Plane.cast(face.geometry) and abs(normal.dotProduct(z))>.99999,tr(17))
            t=0.
        hits[idx].append(t)
    def intervals(row):
        ordered=[]
        for t in sorted(row):
            if not ordered or abs(t-ordered[-1])>.0001:
                ordered.append(t)
        require(len(ordered)%2==0,tr(17))
        for left,right in zip(ordered[::2],ordered[1::2]):
            if left<=0<=right:
                return left,right
        raise ValueError(tr(17))
    ranges=list(map(intervals,hits))
    inside=[idx for idx,row in enumerate(ranges) if 0. not in row]
    if inside:
        # Permit a trim only when exactly one solid crosses the other one's face.
        require(trim is not None and len(inside)==1,tr(17))
        idx=inside[0]
        lo,hi=ranges[idx]
        u,v=ranges[1-idx]
        trim.append((idx,min(hi,v)-max(lo,u)))
        ranges[idx]=(lo,0.) if u==0 else (0.,hi)
    ta,tb=(lo+hi for lo,hi in ranges)
    require(ta*tb<0,tr(17))
    return ta,tb

def selection_frames(inputs,trim=None,locator=False):
    a=inputs.itemById('male').selection(0).entity
    b=inputs.itemById('female').selection(0).entity
    require(a!=b,tr(24))
    comp=a.parentComponent
    require(comp==b.parentComponent and not a.assemblyContext and not b.assemblyContext,tr(25))
    require(a.isSolid and b.isSolid,tr(26))
    origins=inputs.itemById('origins')
    if not locator and inputs.itemById('mode').selectedItem.index:
        rotation=numeric(inputs.itemById('roll'),'deg')
    else:
        rotation=0.
    frames=[]
    for n in range(origins.selectionCount):
        j=origins.selection(n).entity
        require(not j.assemblyContext,tr(28))
        if f.SketchPoint.cast(j):
            sk=j.parentSketch
            require(sk.parentComponent==comp,tr(28))
            p=sk.sketchToModelSpace(j.geometry)
            x,y=sk.xDirection,sk.yDirection
            z=x.crossProduct(y)
        else:
            require(f.JointOrigin.cast(j) and j.parentComponent==comp,tr(28))
            p,x,y,z=j.transform.getAsCoordinateSystem()
        require(z.normalize() and x.normalize(),tr(17))
        try:
            ta,tb=measure(comp,a,b,p,z,trim)
        except ValueError as e:
            raise ValueError('#%d · %s'%(n+1,e)) from None
        if tb<0: z.scaleBy(-1)
        if rotation:
            mat=c.Matrix3D.create()
            mat.setToRotation(rotation,z,c.Point3D.create(0,0,0))
            x.transformBy(mat)
        y=z.crossProduct(x)
        require(y.normalize(),tr(17))
        frames.append((p,x,y,z,abs(ta),abs(tb)))
    require(1<=len(frames)<=50,tr(76))
    if trim: require(len({idx for idx,d in trim})==1,tr(140))
    return a,b,frames


def combine(comp,target,tools,operation,name,keep=False):
    coll=c.ObjectCollection.create()
    for b in tools: coll.add(b)
    inp=comp.features.combineFeatures.createInput(target,coll)
    inp.operation=operation
    inp.isKeepToolBodies=keep
    inp.isNewComponent=False
    result=comp.features.combineFeatures.add(inp)
    require(result is not None and result.isValid and result.healthState!=f.FeatureHealthStates.ErrorFeatureHealthState,tr(18)+name)
    if result.isValid:
        result.name=name
    return result

def reinforcement_settings(i):
    enabled=i.itemById('reinforce').value
    if not enabled:
        return None
    depth=i.itemById('base_depth')
    require(depth.isValidExpression and math.isfinite(depth.value) and 0<=depth.value<=5,
            tr(19))
    density=i.itemById('density').value
    require(20<=density<=100,tr(20))
    return depth.value,density

def xyz(v):
    return [v.x,v.y,v.z]

def signature(body):
    box=body.boundingBox
    return xyz(box.minPoint)+xyz(box.maxPoint)+[body.volume]+xyz(body.physicalProperties.centerOfMass)

def read_reinforcement(body):
    attr=body.attributes.itemByName(ATTR_GROUP,ATTR_NAME)
    return json.loads(attr.value) if attr else {'signature':[], 'pins':[]}

def face_anchors(body):
    cones=[]; cylinders=[]
    for face in body.faces:
        try:
            geom=face.geometry
            cone=c.Cone.cast(geom)
            cylinder=c.Cylinder.cast(geom) if not cone else None
            if not cone and not cylinder: continue
            pts=[xyz(v.geometry) for v in face.vertices]
            # Closed circle edges may have only a seam vertex. Add the actual
            # edge start point if available; never use the infinite cone bounds.
            for edge in face.edges:
                try:
                    v=edge.startVertex
                    if v: pts.append(xyz(v.geometry))
                    v=edge.endVertex
                    if v: pts.append(xyz(v.geometry))
                except Exception:
                    pass
            if cone:
                anchor=anchors.cone_anchor(xyz(cone.origin),xyz(cone.axis),pts)
                if anchor: cones.append(anchor)
            elif cylinder:
                anchor=anchors.cylinder_anchor(xyz(cylinder.origin),xyz(cylinder.axis),cylinder.radius,pts)
                if anchor: cylinders.append(anchor)
        except Exception:
            # One unrelated face must not block adding new connectors.
            continue
    return cones,cylinders

def reinforcement_records(body,force=False):
    data=read_reinforcement(body)
    records=data['pins']
    if not records: return []
    now=signature(body)
    old=data.get('signature',[])
    same=len(now)==len(old) and all(abs(x-y)<=max(1e-6,abs(y)*1e-8) for x,y in zip(now,old))
    if same and not force:
        return records
    cones,cylinders=face_anchors(body)
    delta=anchors.signature_translation(old,now)
    return anchors.resolve(records,cones,cylinders,delta)

def store_reinforcement(body,records):
    if records:
        attr=body.attributes.add(ATTR_GROUP,ATTR_NAME,json.dumps({'signature':signature(body),'pins':records},separators=(',',':')))
        require(attr is not None,tr(22))

def refresh_after_edit(body,records,reserved=()):
    # Records already matched in the preflight; locate them on the changed
    # result, preserving any records we cannot safely associate.
    if not records: return []
    cones,cylinders=face_anchors(body)
    return anchors.resolve(records,cones,cylinders,reserved=reserved)

def reinforcement_record(p,x,y,z,s,reinforcement):
    base,density=reinforcement
    return dict(p=xyz(p),x=xyz(x),y=xyz(y),z=xyz(z),
                radius=(s.r+(s.rise if s.snap else 0)+.25)/10,
                start=-base,end=(s.length+.25)/10,density=density,
                snap=s.snap,shank_radius=s.r/10,mode=s.mode,
                land=s.land/10 if s.snap else 0.,
                shoulders=[v/10 for v in s.heads],
                cone_length=(s.nose-s.land if s.snap else s.chamfer-.02)/10,
                tip_radius=(s.tip if s.snap else s.r-s.chamfer*.6)/10)


def build_tools(a,b,frames,s,reinforcement):
    new_records=[]
    pins=[]; sockets=[]
    for n,(p,x,y,z,t1,t2) in enumerate(frames):
        check_floor(n,s,t2)
        kernel=Kernel(p,x,y,z)
        foot=kernel.cylinder(-.35,-.001,s.r)
        require(overlap(foot,a)>=foot.volume*(1.-1.e-6),tr(29)%(n+1))
        check_material(kernel,s,b,n)
        pin,socket=profile.make(s,kernel)
        if reinforcement:
            new_records.append(reinforcement_record(p,x,y,z,s,reinforcement))
        require(overlap(pin,a)>0.00001,tr(29)%(n+1))
        for old in sockets:
            require(overlap(socket,old)<0.000001,tr(31))
        pins.append(pin); sockets.append(socket)
    # Verify final solids on temporary copies before writing any live features.
    ac=TEMP.copy(a); bc=TEMP.copy(b)
    for pin,socket in zip(pins,sockets):
        require(overlap(ac,pin)>0.00001,tr(32))
        union(ac,pin); cut(bc,socket)
        require(ac.isSolid and bc.isSolid and ac.lumps.count==1 and bc.lumps.count==1,
                tr(33))
    return pins,sockets,new_records

LOC_FIELDS=('d','length','seat','allowance_a','allowance_b','spare','entry','floor','side','travel')
LOC_DEFAULTS=(3.,8.,4.,.05,.20,.40,.25,1.,1.,0.)

def locator_settings(i):
    values=[value_mm(i,'steel_'+k) for k in LOC_FIELDS]
    try: s=locating.plan(*values)
    except ValueError as ex: raise ValueError(tr(ex.args[0])) from None
    s.standard=i.itemById('standard').selectedItem.index
    return s

def steel_mode(i):
    return i.itemById('mode').selectedItem.index==STEEL

def check_locator_depths(s,depths):
    if s.travel: require(len(depths)==2,tr(169))
    for n,(ta,tb) in enumerate(depths,1):
        for label,actual,need in [('A',ta,s.seat+s.floor),('B',tb,s.depth_b+s.floor)]:
            require(actual+1e-5>=need,tr(170)%(n,label,actual,need))

def locator_tools(a,b,frames,s):
    check_locator_depths(s,[row[-2:] for row in frames])
    groups=[[],[]]
    for n,(p,x,y,z,ta,tb) in enumerate(frames):
        travel=s.travel if n==1 else 0
        if travel:
            x=frames[0][0].vectorTo(p)
            require(x.normalize() and abs(x.dotProduct(z))<1e-6 and
                    z.dotProduct(frames[0][3])>.999999,tr(169))
            y=z.crossProduct(x)
        reverse=z.copy()
        reverse.scaleBy(-1)
        for idx,(part,direction,r,depth,span) in enumerate(
                ((a,reverse,s.ra,s.seat,0),(b,z,s.rb,s.depth_b,travel))):
            k=Kernel(p,x,y,direction)
            # A conservative envelope protects the floor and wall around the full cut.
            entry=0 if span else s.entry
            envelope=(k.capsule(.001,depth+s.floor,r+s.side,span) if span else
                      k.cylinder(.001,depth+s.floor,r+s.side))
            checks=[envelope]
            if entry>.001:
                checks.append(k.cylinder(.001,entry,r+s.side+entry-.001,r+s.side))
            for check in checks:
                require(overlap(check,part)>=check.volume*(1-1.e-6),tr(171)%(n+1,'AB'[idx]))
            tool=locating.cutter(k,r,depth,entry,span)
            for other in groups[idx]: require(overlap(other,tool)<1.e-7,tr(31))
            groups[idx].append(tool)
    for obj,tools in zip((a,b),groups):
        trial=TEMP.copy(obj)
        for tool in tools:
            before=trial.volume
            cut(trial,tool)
            require(trial.isSolid and trial.lumps.count==1 and 0<trial.volume<before,tr(33))
    return groups[0],groups[1],[]

def generate(inputs,locator=False):
    global TEMP
    des=f.Design.cast(APP.activeProduct)
    require(des is not None,tr(23))
    TEMP=f.TemporaryBRepManager.get()
    trim=None if locator else []
    a,b,frames=selection_frames(inputs,trim,locator)
    target=trim[0][0] if trim else None
    original=[a,b]
    if trim:
        require(inputs.itemById('trim').value,tr(138)%(original[target].name,max(q[1] for q in trim)))
    comp=a.parentComponent
    s=locator_settings(inputs) if locator else settings(inputs)
    reinforcement=None if locator else reinforcement_settings(inputs)
    records=reinforcement_records(a)
    other_records=reinforcement_records(b)
    if trim:
        trial=cut(TEMP.copy(original[target]),TEMP.copy(original[1-target]))
        require(trial.isSolid and trial.lumps.count==1 and 0<trial.volume<original[target].volume,tr(140))
        if target==0: a=trial
        else: b=trial
    if locator:
        pins,sockets,new_records=locator_tools(a,b,frames,s)
    else:
        pins,sockets,new_records=build_tools(a,b,frames,s,reinforcement)
    # Insert tool bodies, then join/cut using documented Fusion features.
    first=None
    if trim:
        first=combine(comp,original[target],[original[1-target]],f.FeatureOperations.CutFeatureOperation,tr(137),True)
        # With Keep Tools Fusion can include the retained tool in bodies.
        candidates=[obj for obj in first.bodies if obj!=original[1-target]]
        require(len(candidates)==1 and candidates[0].isSolid and
                math.isclose(candidates[0].volume,trial.volume,rel_tol=1.e-5,abs_tol=1.e-7),tr(140))
        original[target]=candidates[0]
        a,b=original
    alltools=pins+sockets
    if des.designType == f.DesignTypes.ParametricDesignType:
        bf=comp.features.baseFeatures.add()
        bf.name=tr(149 if locator else 34)
        require(bf.startEdit(),tr(35))
        try:
            for t in alltools:
                require(comp.bRepBodies.add(t,bf) is not None,tr(36))
        finally:
            bf.finishEdit()
        results=bf.bodies
        require(results.count==len(alltools),tr(37))
        stored=[results.item(k) for k in range(results.count)]
    else:
        stored=[comp.bRepBodies.add(t) for t in alltools]
        require(all(stored),tr(38))
    N=len(pins)
    for k,t in enumerate(stored):
        t.name=(('A ' if k<N else 'B ') if locator else (tr(39) if k<N else tr(40)))+str(k%N+1)
    first_op=f.FeatureOperations.CutFeatureOperation if locator else f.FeatureOperations.JoinFeatureOperation
    joined=combine(comp,a,stored[:N],first_op,tr(154 if locator else 41))
    cut_result=combine(comp,b,stored[N:],f.FeatureOperations.CutFeatureOperation,tr(155 if locator else 42))
    unresolved_count=0
    if records or new_records:
        require(joined.bodies.count==1,tr(43))
        body=joined.bodies.item(0)
        refreshed=refresh_after_edit(body,records,new_records)+new_records
        store_reinforcement(body,refreshed)
        unresolved_count+=sum(bool(q.get("unresolved")) for q in refreshed)
    if other_records:
        require(cut_result.bodies.count==1,tr(43))
        body=cut_result.bodies.item(0)
        refreshed=refresh_after_edit(body,other_records)
        store_reinforcement(body,refreshed)
        unresolved_count+=sum(bool(q.get("unresolved")) for q in refreshed)
    if des.designType == f.DesignTypes.ParametricDesignType:
        recipe=make_recipe(inputs,s,frames,reinforcement,locator)
        write_recipe(bf,recipe)
        sequence=([first] if first else [])+[bf,joined,cut_result]
        if definition:
            wrap_history(sequence,recipe)
        else:
            group=des.timeline.timelineGroups.add(sequence[0].timelineObject.index,cut_result.timelineObject.index)
            group.name=history_name(recipe)
    APP.activeViewport.refresh()
    if unresolved_count:
        UI.messageBox(tr(101)%unresolved_count,"Round Pin Generator")

class Execute(c.CommandEventHandler):
    def __init__(self,edit=None):
        super().__init__()
        self.edit=edit
    def notify(self,args):
        try:
            inputs=Fields(args.command.commandInputs)
            if self.edit: edit_history(self.edit,inputs)
            else: generate(inputs,steel_mode(inputs))
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            UI.messageBox(str(e)+tr(44)+traceback.format_exc(limit=3),tr(45))

def complete(i):
    return all(i.itemById(k).selectionCount for k in ('male','female','origins'))

def size_label(value,diameter=False):
    number='%g'%value
    if LANG in DECIMAL_COMMA: number=number.replace('.',',')
    return ('Ø' if diameter else '')+number+' mm'

def choose_size(menu,options,value,offset=1):
    index=options.index(value)+offset if value in options else 0
    if not menu.selectedItem or menu.selectedItem.index!=index:
        menu.listItems.item(index).isSelected=True

class Session:
    def __init__(self,cmd,edit=None):
        self.cmd=cmd
        self.edit=edit
        self.busy=False
        self.preview=None
        self.ready=False
        self.frames=[]
        self.trim=[]
        self.issue=None
        self.payload=None
        self.events=[]
        self.shown_mode=None
        self.print_key=None
        self.preset_mode=None
        self.print_lengths=()
        self.steel_key=None
        self.steel_lengths=()

    def steel_sizes(self,field,changed):
        diameter=field('steel_size')
        length=field('catalog')
        if changed=='steel_size':
            idx=diameter.selectedItem.index
            if not idx:
                field('details').activate()
                return
            d=locating.DIAMETERS[idx-1]
            field('steel_d').value=d/10
            options=locating.LENGTHS[d]
            old=field('steel_length').value*10
            selected=min(options,key=lambda l:abs(l-old))
            field('steel_length').value=selected/10
            field('steel_seat').value=selected/20
        elif changed=='catalog':
            idx=length.selectedItem.index
            if not idx:
                field('details').activate()
                return
            selected=self.steel_lengths[idx-1]
            field('steel_length').value=selected/10
            field('steel_seat').value=selected/20
        d=round(field('steel_d').value*10,8)
        field('standard').isVisible=d!=locating.FILAMENT_D
        current=round(field('steel_length').value*10,8)
        choose_size(diameter,locating.DIAMETERS,d)
        if d!=self.steel_key:
            self.steel_lengths=locating.LENGTHS.get(d,())
            length.listItems.clear()
            length.listItems.add(tr(158),current not in self.steel_lengths)
            for l in self.steel_lengths:
                length.listItems.add(size_label(l),l==current)
            self.steel_key=d
        choose_size(length,self.steel_lengths,current)

    def print_sizes(self,field,mode,changed):
        diameter=field('print_size')
        length=field('print_length')
        auto=field('auto')
        if self.preset_mode is not None and self.preset_mode!=mode:
            auto.value=True
            self.preset_mode=None
        if changed in profile.AUTO or changed in ('auto','print_size','diam','print_length'):
            self.preset_mode=None
        if changed=='print_size':
            idx=diameter.selectedItem.index
            if not idx:
                field('details').activate()
                return
            field('diam').value=profile.DIAMETERS[idx-1]/10
            auto.value=True
        elif changed=='print_length':
            idx=length.selectedItem.index
            auto.value=idx==1
            if not idx:
                field('details').activate()
                return
            if idx>1:
                field('length').value=self.print_lengths[idx-2]/10
                self.preset_mode=mode
        d=round(field('diam').value*10,8)
        choose_size(diameter,profile.DIAMETERS,d)
        if self.print_key!=(mode,d):
            try: g=profile.defaults(d,mode)
            except ValueError: raise ValueError(tr(3)) from None
            self.print_lengths=profile.available_lengths(d,mode)
            length.listItems.clear()
            length.listItems.add(tr(158),not auto.value)
            length.listItems.add(tr(186)+' · '+size_label(g['length']),auto.value)
            for l in self.print_lengths:
                length.listItems.add(size_label(l),False)
            self.print_key=(mode,d)
        if auto.value:
            if length.selectedItem.index!=1: length.listItems.item(1).isSelected=True
        else:
            choose_size(length,self.print_lengths,round(field('length').value*10,8),2)

    def send(self):
        if self.ready and self.preview and self.payload:
            try:
                self.preview.sendInfoToHTML('profile',self.payload)
            except Exception:
                self.ready=False

    def update(self,changed=None):
        if self.busy: return
        self.busy=True
        i=Fields(self.cmd.commandInputs)
        field=i.itemById
        data=None
        try:
            mode=field('mode').selectedItem.index
            steel=mode==STEEL
            switching=mode!=self.shown_mode
            if switching or changed in ('male','female','origins','roll','mode',None):
                self.frames=[]
                self.trim=[]
            if not self.edit and (switching or changed in ('male','female','origins')):
                field('trim').value=False
                field('trim').isVisible=False
            if changed in ('male','female') and field(changed).selectionCount:
                field('female' if changed=='male' else 'origins').hasFocus=True
            if switching:
                for key in ('print_size','print_length','diam','auto','bottom','floor','side','gap_auto','gap','chamfer_auto','entry_chamfer','print'):
                    field(key).isVisible=not steel
                for key in ('standard','steel_size','catalog')+tuple('steel_'+k for k in LOC_FIELDS):
                    field(key).isVisible=steel
                self.shown_mode=mode
            if steel: self.steel_sizes(field,changed)
            else: self.print_sizes(field,mode,changed)
            auto=field('auto').value
            for key in profile.AUTO:
                visible=not steel and (key=='length' or (mode>0 and (mode==2 or key not in ('closed','lead','bridge'))))
                field(key).isVisible=visible
                field(key).isEnabled=visible and not auto
            for key in ('axial','axial_auto','roll'):
                field(key).isVisible=mode in (1,2)
            for key,switch in [('gap','gap_auto'),('axial','axial_auto'),('entry_chamfer','chamfer_auto')]:
                field(key).isEnabled=not field(switch).value
            for key in ('base_depth','density'):
                field(key).isEnabled=field('reinforce').value
            if steel:
                s=locator_settings(i)
                custom_rod=round(s.d,8)==locating.FILAMENT_D
                limits=None if custom_rod else locating.diameter_limits(s.d)
                tol=limits[2:] if limits and s.standard==2 else (limits[:2] if limits else None)
                data=dict(mode=STEEL,steel=vars(s),B=s.depth_b,L=s.length,floor=s.floor,
                          standard=tr(185) if custom_rod else STANDARDS[s.standard],tol=tol)
            else:
                s=settings(i,True)
                data=profile.section(s)
                reinforcement_settings(i)
            data['points']=[]
            if self.edit:
                self.frames=self.edit['data'].get('depths',[])
            elif complete(i) and not self.frames:
                trim=[]
                a,b,self.frames=selection_frames(i,None if steel else trim,steel)
                self.trim=trim
            if not self.edit and not complete(i):
                self.frames=[]
                self.trim=[]
            if not self.edit: field('trim').isVisible=bool(self.trim)
            data['points']=[[row[-2],row[-1]] for row in self.frames]
            if self.trim:
                body=field(('male','female')[self.trim[0][0]]).selection(0).entity
                info=(body.name,max(row[1] for row in self.trim))
                require(field('trim').value,tr(138)%info)
            if steel:
                count=len(self.edit['data']['frames']) if self.edit else len(self.frames)
                if self.frames: check_locator_depths(s,data['points'])
                if count and s.travel: require(count==2,tr(169))
                line=tr(174)%(2*s.rb,2*s.rb+s.travel) if s.travel else tr(173)%(s.seat+s.floor,s.depth_b+s.floor)
                msg=(tr(175 if self.edit else 176)%count if count else tr(79))+'\n'+line
            elif self.frames:
                j=min(range(len(self.frames)),key=lambda k:self.frames[k][-1])
                t=self.frames[j][-1]
                check_floor(j,s,t)
                msg=tr(118)%(len(self.frames),j+1,t-s.bore)
            else:
                msg=tr(145)%len(self.edit['data']['frames']) if self.edit else tr(79)
            if self.trim:msg=tr(139)%info+' '+msg
            field('status').text=msg
            self.issue=None
        except Exception as exc:
            self.issue=str(exc) or tr(48)
            field('status').text=self.issue
            if data is None: data=dict(error=self.issue,mode=field('mode').selectedItem.index)
            else: data['warning']=self.issue
        finally:
            self.busy=False
        data.update(lang=LANG,decimal=',' if LANG in DECIMAL_COMMA else '.',
                    labels=[tr(k) for k in (127,128,129,130,131,132,133,134,135,136,182,187)])
        self.payload=json.dumps(data,ensure_ascii=False)
        self.send()

class Validate(c.ValidateInputsEventHandler):
    def __init__(self,session):
        super().__init__()
        self.session=session
    def notify(self,args):
        try:
            i=Fields(self.session.cmd.commandInputs)
            st=self.session
            if steel_mode(i):
                s=locator_settings(i)
                if not st.edit and complete(i) and not st.frames and not st.busy and not st.issue:
                    st.update()
                if st.frames: check_locator_depths(s,[q[-2:] for q in st.frames])
                args.areInputsValid=bool(not st.issue and not st.busy and (st.edit or
                    (complete(i) and len(st.frames)==i.itemById('origins').selectionCount)))
                return
            s=settings(i)
            reinforcement_settings(i)
            if st.edit:
                args.areInputsValid=not st.issue and all(q[-1]+1.e-5>=s.bore+s.floor for q in st.frames)
                return
            if complete(i) and not st.frames and not st.busy and not st.issue:
                st.update()
            args.areInputsValid=bool(complete(i) and not st.issue and
                len(st.frames)==i.itemById('origins').selectionCount and
                (not st.trim or i.itemById('trim').value) and
                all(t[-1]+1e-5>=s.bore+s.floor for t in st.frames))
        except Exception:
            args.areInputsValid=False

class Changed(c.InputChangedEventHandler):
    def __init__(self,session):
        super().__init__()
        self.session=session
    def notify(self,args):
        key=args.input.id if args.input else ''
        if key not in ('status','diagram'):
            self.session.update(key)

class FromPanel(c.HTMLEventHandler):
    def __init__(self,session):
        super().__init__()
        self.session=session
    def notify(self,args):
        st=self.session
        try:
            if args.action=='ready':
                st.ready=True
                st.send()
            elif args.action=='mode':
                n=json.loads(args.data)['mode']
                require(type(n)==int and n in (0,1,2,STEEL),tr(126))
                Fields(st.cmd.commandInputs).itemById('mode').listItems.item(n).isSelected=True
                st.update('mode')
            args.returnData='OK'
        except Exception as e:
            args.returnData=str(e)

class Destroy(c.CommandEventHandler):
    def __init__(self,key):
        super().__init__()
        self.key=key
    def notify(self,args):
        sessions.pop(self.key,None)

class Created(c.CommandCreatedEventHandler):
    def notify(self,args):
        self.open_dialog(args)

    def open_dialog(self,args,edit=None):
        try:
            command=args.command
            command.isRepeatable=not bool(edit)
            command.isExecutedWhenPreEmpted=False
            height=min(920,max(620,int(APP.activeViewport.height)+105))
            command.setDialogInitialSize(550,height)
            i=command.commandInputs
            st=Session(command,edit)
            for key,label,prompt,filters,count in [] if edit else [
                ('male',154,179,['SolidBodies'],1),('female',155,180,['SolidBodies'],1),
                ('origins',76,77,['JointOrigins','SketchPoints'],50)]:
                sel=i.addSelectionInput(key,tr(label),tr(prompt))
                for kind in filters: sel.addSelectionFilter(kind)
                sel.setSelectionLimits(1,count)
            i.addTextBoxCommandInput('status',tr(78),tr(79),2,True).isFullWidth=True
            if not edit:
                trim=i.addBoolValueInput('trim',tr(137),True,'',False)
                trim.tooltipDescription=tr(141)
                trim.isVisible=False
            main=i.addTabCommandInput('connection',tr(119)).children
            dims=i.addTabCommandInput('details',tr(120)).children
            fit=i.addTabCommandInput('fit',tr(121)).children
            print3d=i.addTabCommandInput('print','Bambu 3MF').children
            mode=dims.addDropDownCommandInput('mode',tr(49),c.DropDownStyles.TextListDropDownStyle)
            for label in (127,128,129,182):
                mode.listItems.add(tr(label),label==128)
            def val(tab,id,label,mm):
                initial=c.ValueInput.createByString('0 mm') if mm==0 else c.ValueInput.createByReal(mm/10)
                return tab.addValueInput(id,tr(label),'mm',initial)
            def toggle(tab,id,label):
                return tab.addBoolValueInput(id,tr(label),True,'',True)
            val(dims,'diam',55,3.)
            old_steel=bool(edit and edit['data'].get('locator'))
            vals=edit['data']['mm'] if old_steel else dict(zip(LOC_FIELDS,LOC_DEFAULTS))
            for key,label,series in [('print_size',55,profile.DIAMETERS),('print_length',56,()),
                                     ('steel_size',157,locating.DIAMETERS),('catalog',160,())]:
                menu=main.addDropDownCommandInput(key,tr(label),c.DropDownStyles.TextListDropDownStyle)
                menu.listItems.add(tr(158),True)
                for d in series:
                    suffix=' · '+tr(184) if key=='steel_size' and d==locating.FILAMENT_D else ''
                    menu.listItems.add(size_label(d,True)+suffix,False)
            std=dims.addDropDownCommandInput('standard',tr(183),c.DropDownStyles.TextListDropDownStyle)
            for n,label in enumerate(STANDARDS):
                std.listItems.add(label,n==vals.get('standard',0))
            for n,name in enumerate(LOC_FIELDS):
                item=val(dims if n<3 else fit,'steel_'+name,159+n,vals[name])
                if name=='travel': item.tooltipDescription=tr(181)
            dims.addValueInput('roll',tr(112),'deg',c.ValueInput.createByString('0 deg'))
            try:
                path=Path(__file__).with_name('preview.html')
                if path.is_file():
                    panel_height=190 if APP.activeViewport.height<750 else 325
                    st.preview=main.addBrowserCommandInput('diagram',tr(119),path.resolve().as_uri(),175,panel_height)
                    st.preview.isFullWidth=True
            except Exception:
                st.preview=None
            toggle(dims,'auto',52).tooltipDescription=tr(54)
            initial=profile.defaults(3.,1)
            for key,label in zip(profile.AUTO,(56,63,64,108,65,66,109,110,111)):
                ctl=val(dims,key,label,initial[key])
                if key=='depth': ctl.tooltip=tr(106)
            val(fit,'bottom',58,.60)
            val(fit,'floor',124,1.)
            val(fit,'side',125,0.)
            toggle(fit,'gap_auto',102).tooltip=tr(103)
            val(fit,'gap',57,.05)
            toggle(fit,'axial_auto',104).tooltip=tr(105)
            val(fit,'axial',67,.05)
            toggle(fit,'chamfer_auto',59).tooltip=tr(60)
            val(fit,'entry_chamfer',61,.25).tooltip=tr(62)
            toggle(print3d,'reinforce',68).tooltip=tr(69)
            print3d.addIntegerSpinnerCommandInput('density',tr(70),20,100,5,100)
            val(print3d,'base_depth',71,3)
            print3d.addTextBoxCommandInput('export_help','',tr(92),6,True)
            if old_steel:
                mode.listItems.item(STEEL).isSelected=True
                if vals['d']>=2: dims.itemById('diam').value=vals['d']/10
            elif edit:
                restore_recipe(Fields(i),edit['data'])
            if edit:
                command.okButtonText=tr(144)
            key=id(command)
            sessions[key]=st
            events=[(command.execute,Execute(edit)),(command.inputChanged,Changed(st)),
                    (command.validateInputs,Validate(st)),(command.destroy,Destroy(key))]
            if st.preview: events.append((command.incomingFromHTML,FromPanel(st)))
            for event,handler in events:
                st.events.append(handler)
                event.add(handler)
            st.update()
            command.setDialogMinimumSize(480, min(570,int(APP.activeViewport.height)))
            command.setDialogSize(550,height)
        except Exception:
            UI.messageBox(traceback.format_exc(),tr(80))


def body_mesh(body):
    calc=body.meshManager.createMeshCalculator()
    calc.setQuality(f.TriangleMeshQualityOptions.VeryHighQualityTriangleMesh)
    # Absolute tolerance <= 0.02 mm regardless of whole-part size.
    calc.surfaceTolerance=min(calc.surfaceTolerance,.002)
    mesh=calc.calculate()
    require(mesh is not None,tr(81))
    vertices=[tuple(10*v for v in xyz(p)) for p in mesh.nodeCoordinates]
    inds=list(mesh.nodeIndices)
    require(len(inds)%3==0,tr(82))
    return vertices,[tuple(inds[k:k+3]) for k in range(0,len(inds),3)]

def prepare_export(body,skip_unresolved=False):
    require(body.isSolid and not body.assemblyContext,
            tr(83))
    records=reinforcement_records(body)
    missing=sum(bool(r.get('unresolved')) for r in records)
    require(skip_unresolved or not missing,tr(21)%(body.name,missing))
    records=[r for r in records if not r.get('unresolved')]
    v,t=body_mesh(body)
    name=body.name
    parts=[(name,v,t,None)]
    for k,rec in enumerate(records,1):
        v,t=bambu.cylinder_mesh([q*10 for q in rec['p']],rec['x'],rec['y'],rec['z'],
                                rec['radius']*10,rec['start']*10,rec['end']*10)
        parts.append((tr(84)%(k,rec['density']),v,t,rec['density']))
    return (name,parts),missing

class ExportExecute(c.CommandEventHandler):
    def notify(self,args):
        try:
            sel=args.command.commandInputs.itemById('bodies')
            bodies=[sel.selection(k).entity for k in range(sel.selectionCount)]
            allow=args.command.commandInputs.itemById('skip_unresolved').value
            prepared=[prepare_export(b,allow) for b in bodies]
            objects=[v[0] for v in prepared]
            skipped=sum(v[1] for v in prepared)
            n=sum(len(parts)-1 for _,parts in objects)
            require(n>0 or (allow and skipped>0),tr(85))
            dialog=UI.createFileDialog()
            dialog.title=tr(86)
            dialog.filter='Bambu 3MF (*.3mf)'
            dialog.initialFilename='RoundPin_PRO.3mf'
            if dialog.showSave()!=c.DialogResults.DialogOK:
                return
            path=dialog.filename
            if not path.lower().endswith('.3mf'):
                path+='.3mf'
            bambu.write_3mf(path,objects)
            UI.messageBox(tr(87)%(len(objects),n)+(tr(100)%skipped if skipped else ''),'Round Pin — Bambu 3MF')
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            UI.messageBox(str(e)+'\n'+traceback.format_exc(limit=3),tr(88))

class ExportCreated(c.CommandCreatedEventHandler):
    def notify(self,args):
        try:
            command=args.command
            i=command.commandInputs
            sel=i.addSelectionInput('bodies',tr(89),tr(90))
            sel.addSelectionFilter('SolidBodies')
            sel.setSelectionLimits(1,20)
            i.addBoolValueInput('skip_unresolved',tr(99),True,'',False)
            i.addTextBoxCommandInput('info',tr(91),tr(92),5,True)
            key=id(command)
            e=ExportExecute(); d=Destroy(key)
            sessions[key]=[e,d]
            command.execute.add(e); command.destroy.add(d)
        except Exception:
            UI.messageBox(traceback.format_exc(),tr(88))

def history_name(data):
    mm=data['mm']
    if data.get('locator'):
        return '%s · Ø%g × %g mm · %d'%(tr(149),mm['d'],mm['length'],len(data['frames']))
    return 'Round Pin PRO · Ø%g · %s × %d'%(mm['d'],tr(127+mm['mode']),len(data['frames']))

def make_recipe(inputs,s,frames,reinforcement,locator=False):
    data=dict(mm=vars(s),frames=[dict(p=xyz(q[0]),x=xyz(q[1]),z=xyz(q[3])) for q in frames],
              depths=[list(q[-2:]) for q in frames])
    if locator: return dict(data,locator=True)
    flags={k:bool(inputs.itemById(k).value) for k in ('auto','gap_auto','chamfer_auto','axial_auto')}
    return dict(data,flags=flags,roll=numeric(inputs.itemById('roll'),'deg') if s.snap else 0.,
                reinforcement=reinforcement)

def write_recipe(feature,data):
    require(feature.attributes.add('RoundPinGeneratorPRO','recipe_2',
        json.dumps(data,separators=(',',':'),allow_nan=False)),tr(146))

def restore_recipe(inputs,data):
    mm=data['mm']
    field=inputs.itemById
    field('mode').listItems.item(mm['mode']).isSelected=True
    values={k:mm[k] for k in (*profile.AUTO,'gap','axial','bottom','floor','side')}
    values.update(diam=mm['d'],entry_chamfer=mm['entry'])
    for k,v in values.items(): field(k).value=v/10
    field('roll').value=data.get('roll',0.)
    flags=data.get('flags')
    if not flags:
        # Legacy recipes keep dimensions and the actual rotated X vector.
        # Infer AUTO only where recomputing gives exactly the saved geometry.
        d,m=mm['d'],mm['mode']
        defaults=profile.defaults(d,m)
        auto=profile.defaults(d,m,mm['gap'],mm['axial'])
        flags=dict(auto=all(math.isclose(auto[k],mm[k]) for k in profile.AUTO),
                   gap_auto=math.isclose(defaults['gap'],mm['gap']),
                   axial_auto=math.isclose(defaults['axial'],mm['axial']),
                   chamfer_auto=math.isclose(profile.plan(d,m,{k:mm[k] for k in
                       (*profile.AUTO,'gap','axial')}).entry,mm['entry']))
    for k in ('auto','gap_auto','axial_auto','chamfer_auto'): field(k).value=flags[k]
    reinf=data.get('reinforcement')
    field('reinforce').value=bool(reinf)
    if reinf: field('base_depth').value,field('density').value=reinf

def wrap_history(features,data):
    require(definition and features[-1].timelineObject.index-features[0].timelineObject.index==len(features)-1,tr(146))
    coll=features[-1].parentComponent.features.customFeatures
    inp=coll.createInput(definition)
    require(inp and inp.setStartAndEndFeatures(features[0],features[-1]),tr(146))
    node=coll.add(inp)
    require(node,tr(146))
    node.name=history_name(data)
    return node

def find_history(entity):
    node=f.CustomFeature.cast(entity)
    group=f.TimelineGroup.cast(entity)
    if not node and not group:
        tl=getattr(entity,'timelineObject',None)
        group=tl.parentGroup if tl else None
        if not group and (f.BaseFeature.cast(entity) or f.CombineFeature.cast(entity)):
            for item in entity.parentComponent.features.customFeatures:
                if item.definition and item.definition.id==FEATURE_ID and any(feat==entity for feat in item.features):
                    node=item
                    break
    if node:
        require(node.definition and node.definition.id==FEATURE_ID,tr(143))
        features=list(node.features)
    elif group and group.count in (3,4):
        features=[group.item(k).entity for k in range(group.count)]
    else: raise ValueError(tr(143))
    require(len(features) in (3,4) and f.BaseFeature.cast(features[-3]) and
            all(f.CombineFeature.cast(obj) for obj in features if obj!=features[-3]),tr(143))
    attr=features[-3].attributes.itemByName('RoundPinGeneratorPRO','recipe_2')
    require(attr,tr(143))
    data=json.loads(attr.value)
    require(1<=len(data['frames'])<=50 and (data.get('locator') or data['mm']['mode'] in (0,1,2)),tr(146))
    return dict(node=node,group=group,features=features,data=data)

def edit_frames(data,inputs,a,b):
    angle=numeric(inputs.itemById('roll'),'deg') if inputs.itemById('mode').selectedItem.index in (1,2) else 0.
    delta=angle-data.get('roll',0.)
    frames=[]
    for row in data['frames']:
        p=c.Point3D.create(*row['p'])
        x=c.Vector3D.create(*row['x'])
        z=c.Vector3D.create(*row['z'])
        require(z.normalize() and x.normalize() and abs(x.dotProduct(z))<1.e-6,tr(146))
        if delta:
            mat=c.Matrix3D.create()
            mat.setToRotation(delta,z,c.Point3D.create(0,0,0))
            x.transformBy(mat)
        ta,tb=measure(a.parentComponent,a,b,p,z)
        require(ta<0<tb,tr(17))
        frames.append((p,x,z.crossProduct(x),z,-ta,tb))
    return frames

def edit_history(edit,inputs):
    # Only called in execute. Fusion owns the undo transaction and rolls it
    # back on executeFailed. A cancelled dialog never moves the timeline.
    global TEMP
    TEMP=f.TemporaryBRepManager.get()
    des=f.Design.cast(APP.activeProduct)
    require(des and des.designType==f.DesignTypes.ParametricDesignType,tr(146))
    timeline=des.timeline
    node,group,features,data=(edit[k] for k in ('node','group','features','data'))
    bf,join,hole=features[-3:]
    require(bf.parentComponent.parentDesign==des,tr(146))
    was_locator=bool(data.get('locator'))
    locator=steel_mode(inputs)
    settings_new=locator_settings(inputs) if locator else settings(inputs)
    reinf=None if locator else reinforcement_settings(inputs)
    def roll(feature,before):
        require(feature.timelineObject.rollTo(before),tr(146))
    require(timeline.markerPosition==timeline.count,tr(147))
    def healthy(feat):
        return feat.healthState!=f.FeatureHealthStates.ErrorFeatureHealthState
    def failures():
        return [k for k in range(timeline.count)
                if getattr(timeline.item(k).entity,'healthState',None)==f.FeatureHealthStates.ErrorFeatureHealthState]
    before_errors=failures()
    opened=False
    try:
        if node:
            roll(node,True)
            require(node.setStartAndEndFeatures(None,None),tr(146))
            opened=True
        else:
            group.isExpanded=True
            require(group.deleteMe(False),tr(146)) # remove the wrapper only
        require(features[-1].timelineObject.index-features[0].timelineObject.index==len(features)-1,tr(146))
        roll(hole,True)
        require(hole.operation==f.FeatureOperations.CutFeatureOperation and
                hole.toolBodies.count==len(data['frames']),tr(146))
        b=hole.targetBody
        sockets=list(hole.toolBodies)
        roll(join,True)
        first_op=f.FeatureOperations.CutFeatureOperation if was_locator else f.FeatureOperations.JoinFeatureOperation
        require(join.operation==first_op and
                join.toolBodies.count==len(data['frames']),tr(146))
        pins=list(join.toolBodies)
        a=join.targetBody
        existing=list(bf.bodies)
        require(len(existing)==len(pins)*2 and all(u==v for u,v in zip(existing,pins+sockets)),tr(146))
        roll(bf,True)
        require(a and b and a.isValid and b.isValid and a!=b,tr(146))
        frames=edit_frames(data,inputs,a,b)
        if locator:
            pins,sockets,new_records=locator_tools(a,b,frames,settings_new)
        else:
            pins,sockets,new_records=build_tools(a,b,frames,settings_new,reinf)
        recipe=make_recipe(inputs,settings_new,frames,reinf,locator)
        roll(bf,False)
        require(bf.startEdit(),tr(35))
        try:
            require(bf.bodies.count==len(pins)*2,tr(37))
            for k,tool in enumerate(pins+sockets):
                require(bf.updateBody(bf.bodies.item(k),tool),tr(146))
        finally:
            require(bf.finishEdit(),tr(146))
        if was_locator!=locator:
            roll(join,True)
            desired=f.FeatureOperations.CutFeatureOperation if locator else f.FeatureOperations.JoinFeatureOperation
            join.operation=desired
            require(join.operation==desired,tr(146))
            join.name=tr(154 if locator else 41)
            hole.name=tr(155 if locator else 42)
            bf.name=tr(149 if locator else 34)
        roll(hole,False)
        require(all(healthy(feat) for feat in (bf,join,hole)),tr(146))
        require(join.bodies.count==1 and hole.bodies.count==1,tr(43))
        body=join.bodies.item(0)
        write_recipe(bf,recipe)
        if node:
            roll(node,True)
            require(node.setStartAndEndFeatures(features[0],features[-1]),tr(146))
            opened=False
            node.name=history_name(recipe)
        else:
            node=wrap_history(features,recipe)
        timeline.moveToEnd()
        require(timeline.markerPosition==timeline.count and healthy(node) and len(failures())<=len(before_errors),tr(148))
        require(body.isValid and body.isSolid,tr(148))
        old=read_reinforcement(body)['pins']
        keep=[rec for rec in old if not any(anchors.same_location(rec,pos) for pos in data['frames'])]
        if old or new_records:
            if was_locator: keep=old
            records=refresh_after_edit(body,keep,new_records)+new_records
            if records: store_reinforcement(body,records)
            else:
                attr=body.attributes.itemByName(ATTR_GROUP,ATTR_NAME)
                if attr: require(attr.deleteMe(),tr(146))
        if locator or was_locator:
            part=hole.bodies.item(0)
            records=read_reinforcement(part)['pins']
            if records: store_reinforcement(part,refresh_after_edit(part,records))
        APP.activeViewport.refresh()
        return node
    finally:
        if opened:
            try:
                roll(node,True)
                node.setStartAndEndFeatures(features[0],features[-1])
            except Exception: pass
        if timeline.markerPosition!=timeline.count: timeline.moveToEnd()

def selected_history(items):
    # Clicking a collapsed group selects its three or four children in Fusion.
    # The context menu can additionally include the group itself.
    require(1<=len(items)<=5,tr(143))
    # Fusion sometimes appends an empty Selection for the collapsed header.
    entities=[getattr(obj,'entity',obj) if not f.TimelineGroup.cast(obj) else obj for obj in items if obj is not None]
    entities=[x for x in entities if x is not None]
    require(entities,tr(143))
    target=next((x for x in entities if f.TimelineGroup.cast(x) or f.CustomFeature.cast(x)),entities[0])
    edit=find_history(target)
    members=edit['features']+[edit['node'],edit['group']]
    require(all(x and any(y and x==y for y in members) for x in entities),tr(143))
    require(edit['features'][-3].parentComponent.parentDesign==f.Design.cast(APP.activeProduct),tr(143))
    return edit

def active_history_items():
    sel=UI.activeSelections
    if sel.count>5: return []
    return [sel.item(k).entity for k in range(sel.count)]

def menu_items(args):
    items=list(args.selectedEntities)
    if not items or len(items)>5: return []
    # Fusion exposes a collapsed header as an opaque SwigPyObject in
    # selectedEntities, but as None in activeSelections. Cross-check
    # the children before treating that last handle as the header.
    header=len(items) in (4,5) and type(items[-1]).__name__=='SwigPyObject'
    if header:
        active=active_history_items()
        if len(active)!=len(items) or active[-1] is not None or active[:-1]!=items[:-1]: return []
        items=active[:-1]
    if not any(x and (f.BaseFeature.cast(x) or f.CustomFeature.cast(x) or
                      f.TimelineGroup.cast(x) or f.CombineFeature.cast(x)) for x in items): return []
    try: edit=selected_history(items)
    except ValueError: return []
    if header and (not edit['group'] or len(edit['features'])!=len(items)): return []
    return items

def show_history_menu(args):
    global context_target
    context_target=None
    items=menu_items(args)
    if not items: return
    controls=args.linearMarkingMenu.controls
    cmd=UI.commandDefinitions.itemById(MENU_ID)
    button=controls.itemById(MENU_ID)
    if not button:
        try: button=controls.addCommand(cmd,'FusionEditFeatureCommand',True)
        except RuntimeError: button=None
    if not button: button=controls.addCommand(cmd)
    if button:
        context_target=items
        if not button.isVisible: button.isVisible=True

class EditCreated(c.CommandCreatedEventHandler):
    def __init__(self,from_menu=False):
        super().__init__()
        self.from_menu=from_menu
    def notify(self,args):
        global context_target
        try:
            items=context_target if self.from_menu else active_history_items()
            require(items,tr(143))
            edit=selected_history(items)
            Created().open_dialog(args,edit)
        except Exception as exc:
            UI.messageBox(str(exc),tr(142))
            args.command.isExecutedWhenPreEmpted=False
        finally:
            context_target=None

def register_history(panel):
    global definition,menu_handler
    icons=str(Path(__file__).with_name('icons'))
    edit=UI.commandDefinitions.itemById(EDIT_ID)
    if not edit: edit=UI.commandDefinitions.addButtonDefinition(EDIT_ID,tr(142),tr(143),icons)
    handler=EditCreated()
    edit.commandCreated.add(handler)
    handlers.append(handler)
    menu=UI.commandDefinitions.itemById(MENU_ID)
    if not menu: menu=UI.commandDefinitions.addButtonDefinition(MENU_ID,tr(142),tr(143),icons)
    menu_created=EditCreated(True)
    menu.commandCreated.add(menu_created)
    handlers.append(menu_created)
    definition=f.CustomFeatureDefinition.create(FEATURE_ID,'Round Pin PRO',icons)
    require(definition,tr(146))
    definition.editCommandId=EDIT_ID
    if not panel.controls.itemById(EDIT_ID): panel.controls.addCommand(edit)
    class Menu(c.MarkingMenuEventHandler):
        def notify(self,args):
            try: show_history_menu(args)
            except Exception: APP.log('Round Pin PRO menu: '+traceback.format_exc(limit=3))
    menu_handler=Menu()
    UI.markingMenuDisplaying.add(menu_handler)
    handlers.append(menu_handler)


def run(context):
    global LANG
    LANG=get_language(APP)
    try:
        cmddef=UI.commandDefinitions.itemById(CMD)
        if not cmddef:
            cmddef=UI.commandDefinitions.addButtonDefinition(CMD,'Round Pin Generator PRO 3.2.0',tr(93))
        h=Created(); handlers.append(h); cmddef.commandCreated.add(h)
        panel=UI.allToolbarPanels.itemById(PANEL)
        require(panel is not None,tr(94))
        if not panel.controls.itemById(CMD):
            panel.controls.addCommand(cmddef)
        export=UI.commandDefinitions.itemById(EXPORT_CMD)
        if not export:
            export=UI.commandDefinitions.addButtonDefinition(EXPORT_CMD,'PRO · '+tr(95),tr(96))
        eh=ExportCreated(); handlers.append(eh); export.commandCreated.add(eh)
        if not panel.controls.itemById(EXPORT_CMD):
            panel.controls.addCommand(export)
        register_history(panel)
    except Exception:
        UI.messageBox(traceback.format_exc(),tr(97))

def stop(context):
    global definition,menu_handler,context_target
    try:
        if menu_handler: UI.markingMenuDisplaying.remove(menu_handler)
        menu_handler=context_target=definition=None
        panel=UI.allToolbarPanels.itemById(PANEL)
        for ident in (CMD,EXPORT_CMD,EDIT_ID,MENU_ID):
            control=panel.controls.itemById(ident) if panel else None
            if control: control.deleteMe()
            cmddef=UI.commandDefinitions.itemById(ident)
            if cmddef: cmddef.deleteMe()
        handlers.clear(); sessions.clear()
    except Exception:
        UI.messageBox(traceback.format_exc(),tr(98))
