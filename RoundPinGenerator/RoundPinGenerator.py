# Round Pin Generator 1.6 — original Autodesk Fusion add-in.
# Fusion API uses centimetres internally. All displayed dimensions are mm.
import adsk.core as c
import adsk.fusion as f
import math
import traceback
import json
import os
import importlib.util

_spec = importlib.util.spec_from_file_location("round_pin_bambu3mf", os.path.join(os.path.dirname(__file__), "bambu3mf.py"))
bambu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bambu)
_anchor_spec = importlib.util.spec_from_file_location("round_pin_anchors", os.path.join(os.path.dirname(__file__), "anchors.py"))
anchors = importlib.util.module_from_spec(_anchor_spec)
_anchor_spec.loader.exec_module(anchors)

APP = c.Application.get()
UI = APP.userInterface
# Read Fusion's own language preference, never the operating-system locale.
with open(os.path.join(os.path.dirname(__file__), 'translations.json'), encoding='utf-8') as _file:
    TRANSLATIONS = json.load(_file)

def get_language(app):
    try:
        lang=app.preferences.generalPreferences.userLanguage
        for enum_name,code in (('PolishLanguage','pl'),('EnglishLanguage','en'),
                               ('GermanLanguage','de'),('FrenchLanguage','fr'),
                               ('SpanishLanguage','es'),('ItalianLanguage','it')):
            if lang==getattr(c.UserLanguages,enum_name,None):
                return code
    except Exception:
        pass
    return 'en'

LANG = get_language(APP)

def tr(key):
    key=str(key)
    return TRANSLATIONS[LANG].get(key,TRANSLATIONS['en'][key])

CMD = 'JawaRoundPinGenerator001'
PANEL = 'SolidCreatePanel'
EXPORT_CMD = 'JawaRoundPinBambuExport012'
ATTR_GROUP = 'RoundPinGenerator'
ATTR_NAME = 'reinforcement_v1'
handlers = []
sessions = {}
TEMP = None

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

# Suggested geometry (database units: cm). Keep all manufacturing clearances
# independent of pin diameter. The 6 mm defaults match version 1.0 exactly.
AUTO_FIELDS = ('length', 'rise', 'nose', 'depth', 'slot')

def suggested_geometry(diam, gap):
    require(math.isfinite(diam) and diam >= 0.20,
            tr(3))
    require(math.isfinite(gap), tr(4))
    # Round to 0.01 mm, including minimum manufacturable features for small pins.
    rnd = lambda v: round(v, 3)
    # Small printed pins need more solid root and less snap interference.
    # Blend back to the original geometry by diameter 6 mm.
    # This is an experimental FDM profile, not a material strength guarantee.
    if diam < 0.60:
        if diam <= 0.30:
            head = 0.020 + (diam - 0.20) * 0.02
        else:
            head = 0.022 + (diam - 0.30) * (0.050 - 0.022) / 0.30
        blend = max(0.0, (diam - 0.30) / 0.30)
        depth_ratio = (2.8 / 3) + blend * (7 / 6 - 2.8 / 3)
    else:
        head = diam / 12
        depth_ratio = 7 / 6
    rise = rnd(head)
    nose = rnd(max(0.080, diam * 2.5 / 6))
    depth = rnd(max(nose + 0.130, diam * depth_ratio))
    slot = rnd(max(0.080, diam * 1.2 / 6, 2 * (rise - gap) + 0.012))
    length = rnd(max(0.400, diam * 10 / 6, depth + slot/2 + 0.110))
    return dict(length=length, rise=rise, nose=nose, depth=depth, slot=slot)

def sync_auto(i):
    auto = i.itemById('auto').value
    for name in AUTO_FIELDS:
        i.itemById(name).isEnabled = not auto
    if not auto:
        return
    diam = i.itemById('diam')
    gap = i.itemById('gap')
    if not diam.isValidExpression or not gap.isValidExpression:
        return
    values = suggested_geometry(diam.value, gap.value)
    for name, value in values.items():
        field = i.itemById(name)
        if not field.isValidExpression or abs(field.value - value) > 1e-8:
            field.value = value

def entry_chamfer_limit(snap,L,nose,axial):
    # Keep at least 0.5 mm of straight bore before the retaining shoulder
    # (or before the end of the pin for smooth sockets).
    return max(0.0, L-(nose+axial if snap else 0)-.05)

def suggested_chamfer(diam,snap,L,nose,axial):
    # 45 degrees: equal radial and axial dimensions. Round in mm to .01.
    limit=entry_chamfer_limit(snap,L,nose,axial)
    return max(0.0,min(round(diam/12,3),math.floor((limit+1e-10)*1000)/1000))

def sync_chamfer(i):
    auto=i.itemById('chamfer_auto').value
    field=i.itemById('entry_chamfer')
    field.isEnabled=not auto
    if not auto:
        return
    ids=['diam','length','nose','axial','gap']
    if not all(i.itemById(k).isValidExpression for k in ids):
        return
    d=i.itemById('diam').value
    if not math.isfinite(d) or d<.2:
        return
    snap=i.itemById('mode').selectedItem.index==1
    geom=suggested_geometry(d,i.itemById('gap').value) if i.itemById('auto').value else None
    L=geom['length'] if geom is not None else i.itemById('length').value
    nose=geom['nose'] if geom is not None else i.itemById('nose').value
    value=suggested_chamfer(d,snap,L,nose,i.itemById('axial').value)
    if not field.isValidExpression or abs(field.value-value)>1e-8:
        field.value=value

def settings(i):
    # All lengths in cm. Gap is RADIAL, not diametral.
    def v(name):
        field=i.itemById(name)
        require(field.isValidExpression and math.isfinite(field.value),
                tr(5)+field.name)
        return field.value
    snap=i.itemById('mode').selectedItem.index == 1
    d=v('diam')
    r=d/2
    gap=v('gap')
    bottom=v('bottom')
    proposed=suggested_geometry(d,gap) if i.itemById('auto').value else None
    geom=lambda name: proposed[name] if proposed is not None else v(name)
    L=geom('length')
    rise=geom('rise')
    nose=geom('nose')
    depth=geom('depth')
    slot=geom('slot')
    axial=v('axial')
    require(r>=0.10 and L>=0.20,tr(6))
    require(r+gap>=0.06 and bottom>=0.015,tr(7))
    require(-0.02<=gap<=0.10,tr(8))
    if snap:
        require(gap>=0.0 and rise>gap,tr(9))
        require(0.02<=rise<=r*0.45,tr(10))
        require(0.08<=nose<L*0.65,tr(11))
        require(depth>nose+0.12 and depth+slot/2<L-0.10,tr(12))
        require(2*(rise-gap)+0.01<=slot<r*1.3,tr(13))
        require(0.0<=axial<min(nose, L-nose)*0.5,tr(14))
    entry=suggested_chamfer(d,snap,L,nose,axial) if i.itemById('chamfer_auto').value else v('entry_chamfer')
    limit=entry_chamfer_limit(snap,L,nose,axial)
    require(0<=entry<=limit+1e-9,
            tr(15)%(limit*10))
    return snap,r,L,gap,bottom,rise,nose,depth,slot,axial,entry

def make_pair(p,x,y,z,s):
    snap,r,L,gap,bottom,rise,nose,depth,slot,axial,entry=s
    # Embed by 0.35 mm to ensure pin joins the first body.
    embed=0.035
    eps=0.002
    if snap:
        shoulder=L-nose
        # The cone overlaps its cylindrical stem slightly, avoiding a coincident join.
        pin=cyl(p,z,-embed,shoulder+eps,r)
        union(pin,cyl(p,z,shoulder,L,r+rise,r*0.76))
        # Open-ended slit with rounded root. X is slit length, Y is slit width.
        root=L-depth
        xspan=2*(r+rise)+0.20
        top=L+0.04
        obb=c.OrientedBoundingBox3D.create(point(p,z,(root+top)/2),x,y,xspan,slot,top-root)
        slit=solid(TEMP.createBox(obb),tr(16))
        fillet=cyl(point(p,z,root),x,-xspan/2,xspan/2,slot/2)
        union(slit,fillet)
        cut(pin,slit)
        socket=cyl(p,z,-eps,L+bottom,r+gap)
        union(socket,cyl(p,z,shoulder-axial,L+bottom,r+rise+gap))
    else:
        chamfer=min(0.07,L*0.2,r*0.25)
        pin=cyl(p,z,-embed,L-chamfer+eps,r)
        union(pin,cyl(p,z,L-chamfer,L,r,r-chamfer*0.6))
        socket=cyl(p,z,-eps,L+bottom,r+gap)
    if entry>0:
        # A true 45-degree conical entrance. Extend outside the mating plane
        # by eps; measured at z=0 its radius is exactly r+gap+entry.
        # Overlap the existing socket to union the cut tools reliably.
        union(socket,cyl(p,z,-eps,entry,r+gap+entry+eps,r+gap))
    return pin,socket

def orient(j,a,b):
    p,x,y,z=j.transform.getAsCoordinateSystem()
    x.normalize(); y.normalize(); z.normalize()
    # Probe the bodies on both sides of the mating plane with tiny solid cylinders.
    plus=cyl(p,z,0.008,0.028,0.012)
    minus=cyl(p,z,-0.028,-0.008,0.012)
    def in_body(body,probe):
        return overlap(probe,body)>probe.volume*0.8
    forward=in_body(a,minus) and in_body(b,plus)
    reverse=in_body(a,plus) and in_body(b,minus)
    require(forward != reverse,
            tr(17))
    if reverse:
        z.scaleBy(-1)
        y.scaleBy(-1)
    return p,x,y,z

def combine(comp,target,tools,operation,name):
    coll=c.ObjectCollection.create()
    for b in tools: coll.add(b)
    inp=comp.features.combineFeatures.createInput(target,coll)
    inp.operation=operation
    inp.isKeepToolBodies=False
    inp.isNewComponent=False
    result=comp.features.combineFeatures.add(inp)
    require(result is not None,tr(18)+name)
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
    snap,r,L,gap,bottom,rise,nose,depth,slot,axial,entry=s
    # Slight radial/axial margin includes the whole pin, including the snap head.
    # This is virtual modifier geometry, never joined to printable geometry.
    return dict(p=xyz(p),x=xyz(x),y=xyz(y),z=xyz(z),
                radius=r+(rise if snap else 0)+.025,
                start=-base,end=L+.025,density=density,
                snap=snap,shank_radius=r,cone_length=nose if snap else min(.07,L*.2,r*.25)-.002,
                tip_radius=r*.76 if snap else r-min(.07,L*.2,r*.25)*.6)

def generate(inputs):
    global TEMP
    des=f.Design.cast(APP.activeProduct)
    require(des is not None,tr(23))
    TEMP=f.TemporaryBRepManager.get()
    a=inputs.itemById('male').selection(0).entity
    b=inputs.itemById('female').selection(0).entity
    require(a!=b,tr(24))
    comp=a.parentComponent
    require(comp==b.parentComponent and not a.assemblyContext and not b.assemblyContext,
        tr(25))
    require(a.isSolid and b.isSolid,tr(26))
    s=settings(inputs)
    reinforcement=reinforcement_settings(inputs)
    records=reinforcement_records(a)
    other_records=reinforcement_records(b)
    new_records=[]
    origins=inputs.itemById('origins')
    pins=[]; sockets=[]
    # Preflight without modifying the live document.
    for n in range(origins.selectionCount):
        j=origins.selection(n).entity
        require(j.parentComponent==comp and not j.assemblyContext,
                tr(28))
        p,x,y,z=orient(j,a,b)
        pin,socket=make_pair(p,x,y,z,s)
        if reinforcement:
            new_records.append(reinforcement_record(p,x,y,z,s,reinforcement))
        require(overlap(pin,a)>0.00001,tr(29)%(n+1))
        require(overlap(socket,b)>socket.volume*0.975,
                tr(30)%(n+1))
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
    # Insert tool bodies, then join/cut using documented Fusion features.
    alltools=pins+sockets
    if des.designType == f.DesignTypes.ParametricDesignType:
        bf=comp.features.baseFeatures.add()
        bf.name=tr(34)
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
        t.name=(tr(39) if k<N else tr(40))+str(k%N+1)
    joined=combine(comp,a,stored[:N],f.FeatureOperations.JoinFeatureOperation,tr(41))
    cut_result=combine(comp,b,stored[N:],f.FeatureOperations.CutFeatureOperation,tr(42))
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
    APP.activeViewport.refresh()
    if unresolved_count:
        UI.messageBox(tr(101)%unresolved_count,"Round Pin Generator")

class Execute(c.CommandEventHandler):
    def notify(self,args):
        try:
            generate(args.command.commandInputs)
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            UI.messageBox(str(e)+tr(44)+traceback.format_exc(limit=3),tr(45))

class Validate(c.ValidateInputsEventHandler):
    def notify(self,args):
        try:
            i=args.inputs
            settings(i)
            reinforcement_settings(i)
            args.areInputsValid=(i.itemById('male').selectionCount==1 and i.itemById('female').selectionCount==1 and i.itemById('origins').selectionCount>=1)
        except Exception:
            args.areInputsValid=False

class Changed(c.InputChangedEventHandler):
    def __init__(self):
        super().__init__()
        self.updating=False

    def notify(self,args):
        if self.updating:
            return
        self.updating=True
        try:
            i=args.inputs
            snap=i.itemById('mode').selectedItem.index==1
            if args.input.id in ('diam','gap','auto','mode'):
                sync_auto(i)
            if args.input.id in ('diam','gap','auto','mode','length','nose','axial','chamfer_auto'):
                sync_chamfer(i)
            for name in ('rise','nose','depth','slot','axial'):
                i.itemById(name).isVisible=snap
            enabled=i.itemById("reinforce").value
            for field in ("base_depth","density"):
                i.itemById(field).isEnabled=enabled
            settings(i)
            reinforcement_settings(i)
            i.itemById('status').text=(
                tr(46)
                if i.itemById('auto').value else
                tr(47))
        except ValueError as exc:
            i.itemById('status').text=str(exc)
        except Exception as exc:
            i.itemById('status').text=tr(48)+str(exc)
        finally:
            self.updating=False

class Destroy(c.CommandEventHandler):
    def __init__(self,key):
        super().__init__(); self.key=key
    def notify(self,args):
        sessions.pop(self.key,None)

class Created(c.CommandCreatedEventHandler):
    def notify(self,args):
        try:
            command=args.command
            i=command.commandInputs
            command.isRepeatable=True
            mode=i.addDropDownCommandInput('mode',tr(49),c.DropDownStyles.TextListDropDownStyle)
            mode.listItems.add(tr(50),False)
            mode.listItems.add(tr(51),True)
            def val(id,label,default):
                return i.addValueInput(id,label,'mm',c.ValueInput.createByString(str(default)+' mm'))
            auto=i.addBoolValueInput('auto',tr(52),True,'',True)
            auto.tooltip=tr(53)
            auto.tooltipDescription=tr(54)
            val('diam',tr(55),6)
            val('length',tr(56),10)
            val('gap',tr(57),0.15)
            val('bottom',tr(58),0.6)
            chamfer_auto=i.addBoolValueInput('chamfer_auto',tr(59),True,'',True)
            chamfer_auto.tooltip=tr(60)
            entry=val('entry_chamfer',tr(61),0.5)
            entry.tooltip=tr(62)
            val('rise',tr(63),0.5)
            val('nose',tr(64),2.5)
            val('depth',tr(65),7)
            val('slot',tr(66),1.2)
            val('axial',tr(67),0.2)
            check=i.addBoolValueInput('reinforce',tr(68),True,'',True)
            check.tooltip=tr(69)
            i.addIntegerSpinnerCommandInput('density',tr(70),20,100,5,100)
            val('base_depth',tr(71),3)
            def selection(id,title,prompt,filter,minn,maxn):
                inp=i.addSelectionInput(id,title,prompt)
                inp.addSelectionFilter(filter)
                inp.setSelectionLimits(minn,maxn)
                return inp
            selection('male',tr(72),tr(73),'SolidBodies',1,1)
            selection('female',tr(74),tr(75),'SolidBodies',1,1)
            selection('origins',tr(76),tr(77),'JointOrigins',1,50)
            i.addTextBoxCommandInput('status',tr(78),tr(79),3,True)
            sync_auto(i)
            sync_chamfer(i)
            key=id(command)
            e=Execute(); v=Validate(); ch=Changed(); d=Destroy(key)
            sessions[key]=[e,v,ch,d]
            command.execute.add(e); command.validateInputs.add(v); command.inputChanged.add(ch); command.destroy.add(d)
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
            dialog.initialFilename='RoundPin.3mf'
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

def run(context):
    global LANG
    LANG=get_language(APP)
    try:
        cmddef=UI.commandDefinitions.itemById(CMD)
        if not cmddef:
            cmddef=UI.commandDefinitions.addButtonDefinition(CMD,'Round Pin Generator',tr(93))
        h=Created(); handlers.append(h); cmddef.commandCreated.add(h)
        panel=UI.allToolbarPanels.itemById(PANEL)
        require(panel is not None,tr(94))
        if not panel.controls.itemById(CMD):
            panel.controls.addCommand(cmddef)
        export=UI.commandDefinitions.itemById(EXPORT_CMD)
        if not export:
            export=UI.commandDefinitions.addButtonDefinition(EXPORT_CMD,tr(95),tr(96))
        eh=ExportCreated(); handlers.append(eh); export.commandCreated.add(eh)
        if not panel.controls.itemById(EXPORT_CMD):
            panel.controls.addCommand(export)
    except Exception:
        UI.messageBox(traceback.format_exc(),tr(97))

def stop(context):
    try:
        panel=UI.allToolbarPanels.itemById(PANEL)
        for ident in (CMD,EXPORT_CMD):
            control=panel.controls.itemById(ident) if panel else None
            if control: control.deleteMe()
            cmddef=UI.commandDefinitions.itemById(ident)
            if cmddef: cmddef.deleteMe()
        handlers.clear(); sessions.clear()
    except Exception:
        UI.messageBox(traceback.format_exc(),tr(98))
