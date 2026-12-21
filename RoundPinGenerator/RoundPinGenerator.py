# Round Pin Generator 1.3 — original Autodesk Fusion add-in.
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

APP = c.Application.get()
UI = APP.userInterface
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
                 'Nie można utworzyć walca lub stożka.')

def boolean(a,b,op,msg):
    require(TEMP.booleanOperation(a,b,op),msg)
    return a

def union(a,b):
    return boolean(a,b,f.BooleanTypes.UnionBooleanType,'Nie udało się połączyć geometrii kołka.')

def cut(a,b):
    return boolean(a,b,f.BooleanTypes.DifferenceBooleanType,'Nie udało się wyciąć geometrii.')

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
            'Minimalna średnica kołka: 2 mm.')
    require(math.isfinite(gap), 'Nieprawidłowy luz promieniowy.')
    # Round to 0.01 mm, including minimum manufacturable features for small pins.
    rnd = lambda v: round(v, 3)
    rise = rnd(max(0.030, diam / 12))
    nose = rnd(max(0.080, diam * 2.5 / 6))
    depth = rnd(max(nose + 0.130, diam * 7 / 6))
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
                'Nieprawidłowa wartość: '+field.name)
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
    require(r>=0.10 and L>=0.20,'Minimalna średnica i długość: 2 mm.')
    require(r+gap>=0.06 and bottom>=0.015,'Nieprawidłowy luz lub zapas dna (min. 0,15 mm).')
    require(-0.02<=gap<=0.10,'Luz promieniowy musi być od -0,20 do 1,00 mm.')
    if snap:
        require(gap>=0.0 and rise>gap,'W zatrzasku występ musi być większy od luzu promieniowego.')
        require(0.03<=rise<=r*0.45,'Występ zatrzasku: min. 0,3 mm, max. 45% promienia.')
        require(0.08<=nose<L*0.65,'Długość stożka musi być od 0,8 mm do 65% długości kołka.')
        require(depth>nose+0.12 and depth+slot/2<L-0.10,'Szczelina musi sięgać za zaczep, lecz zostawić min. 1 mm pełnej nasady.')
        require(2*(rise-gap)+0.01<=slot<r*1.3,'Szczelina za wąska na ugięcie zaczepu albo za szeroka.')
        require(0.0<=axial<min(nose, L-nose)*0.5,'Za duży luz osiowy zaczepu.')
    entry=suggested_chamfer(d,snap,L,nose,axial) if i.itemById('chamfer_auto').value else v('entry_chamfer')
    limit=entry_chamfer_limit(snap,L,nose,axial)
    require(0<=entry<=limit+1e-9,
            'Fazka wejściowa: 0–%.2f mm. Pozostaw min. 0,5 mm prostej szyjki gniazda.'%(limit*10))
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
        slit=solid(TEMP.createBox(obb),'Nie udało się utworzyć szczeliny.')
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
            'Punkt nie leży na styku wybranych brył lub oś Z nie jest prostopadła do styku.')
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
    require(result is not None,'Fusion nie wykonał operacji: '+name)
    if result.isValid:
        result.name=name
    return result

def reinforcement_settings(i):
    enabled=i.itemById('reinforce').value
    if not enabled:
        return None
    depth=i.itemById('base_depth')
    require(depth.isValidExpression and math.isfinite(depth.value) and 0<=depth.value<=5,
            'Głębokość wzmocnienia musi wynosić 0–50 mm.')
    density=i.itemById('density').value
    require(20<=density<=100,'Wypełnienie musi wynosić 20–100%.')
    return depth.value,density

def xyz(v):
    return [v.x,v.y,v.z]

def signature(body):
    box=body.boundingBox
    return xyz(box.minPoint)+xyz(box.maxPoint)+[body.volume]+xyz(body.physicalProperties.centerOfMass)

def reinforcement_records(body):
    attr=body.attributes.itemByName(ATTR_GROUP,ATTR_NAME)
    if not attr:
        return []
    data=json.loads(attr.value)
    now=signature(body)
    require(len(now)==len(data['signature']) and all(abs(x-y)<=max(1e-6,abs(y)*1e-8) for x,y in zip(now,data['signature'])),
            'Bryła z kołkami zmieniła się lub została przesunięta. Cofnij zmianę albo wygeneruj kołki od nowa przed eksportem 3MF.')
    return data['pins']

def store_reinforcement(body,records):
    if records:
        attr=body.attributes.add(ATTR_GROUP,ATTR_NAME,json.dumps({'signature':signature(body),'pins':records},separators=(',',':')))
        require(attr is not None,'Nie udało się zapisać ustawień wzmocnienia.')

def reinforcement_record(p,x,y,z,s,reinforcement):
    base,density=reinforcement
    snap,r,L,gap,bottom,rise,nose,depth,slot,axial,entry=s
    # Slight radial/axial margin includes the whole pin, including the snap head.
    # This is virtual modifier geometry, never joined to printable geometry.
    return dict(p=xyz(p),x=xyz(x),y=xyz(y),z=xyz(z),
                radius=r+(rise if snap else 0)+.025,
                start=-base,end=L+.025,density=density)

def generate(inputs):
    global TEMP
    des=f.Design.cast(APP.activeProduct)
    require(des is not None,'Otwórz projekt 3D.')
    TEMP=f.TemporaryBRepManager.get()
    a=inputs.itemById('male').selection(0).entity
    b=inputs.itemById('female').selection(0).entity
    require(a!=b,'Wybierz dwie różne bryły.')
    comp=a.parentComponent
    require(comp==b.parentComponent and not a.assemblyContext and not b.assemblyContext,
        'Wersja 1.3 obsługuje dwie lokalne bryły w tym samym komponencie (najlepiej Bryły w głównym projekcie).')
    require(a.isSolid and b.isSolid,'Wybierz dwie bryły pełne.')
    s=settings(inputs)
    reinforcement=reinforcement_settings(inputs)
    records=reinforcement_records(a)
    require(not reinforcement_records(b), "Bryła z gniazdami zawiera zapisane wzmocnienia. Wybierz bryłę bez wcześniejszych kołków.")
    origins=inputs.itemById('origins')
    pins=[]; sockets=[]
    # Preflight without modifying the live document.
    for n in range(origins.selectionCount):
        j=origins.selection(n).entity
        require(j.parentComponent==comp and not j.assemblyContext,
                'Początki połączeń muszą leżeć w tym samym komponencie co bryły.')
        p,x,y,z=orient(j,a,b)
        pin,socket=make_pair(p,x,y,z,s)
        if reinforcement:
            records.append(reinforcement_record(p,x,y,z,s,reinforcement))
        require(overlap(pin,a)>0.00001,'Kołek %d nie wnika w bryłę bazową.'%(n+1))
        require(overlap(socket,b)>socket.volume*0.975,
                'Gniazdo %d nie mieści się w bryle. Zmniejsz średnicę/długość albo przesuń punkt od krawędzi.'%(n+1))
        for old in sockets:
            require(overlap(socket,old)<0.000001,'Gniazda nakładają się. Zmniejsz kołki lub zwiększ rozstaw.')
        pins.append(pin); sockets.append(socket)
    # Verify final solids on temporary copies before writing any live features.
    ac=TEMP.copy(a); bc=TEMP.copy(b)
    for pin,socket in zip(pins,sockets):
        require(overlap(ac,pin)>0.00001,'Kołek nie łączy się z bazą.')
        union(ac,pin); cut(bc,socket)
        require(ac.isSolid and bc.isSolid and ac.lumps.count==1 and bc.lumps.count==1,
                'Operacja rozdzieliłaby bryłę; sprawdź grubość ścian i punkty.')
    # Insert tool bodies, then join/cut using documented Fusion features.
    alltools=pins+sockets
    if des.designType == f.DesignTypes.ParametricDesignType:
        bf=comp.features.baseFeatures.add()
        bf.name='Round Pin — narzędzia'
        require(bf.startEdit(),'Nie można otworzyć funkcji bazowej.')
        try:
            for t in alltools:
                require(comp.bRepBodies.add(t,bf) is not None,'Nie można dodać narzędzia.')
        finally:
            bf.finishEdit()
        results=bf.bodies
        require(results.count==len(alltools),'Nieoczekiwana liczba narzędzi geometrii.')
        stored=[results.item(k) for k in range(results.count)]
    else:
        stored=[comp.bRepBodies.add(t) for t in alltools]
        require(all(stored),'Nie można dodać narzędzi.')
    N=len(pins)
    for k,t in enumerate(stored):
        t.name=('Kołek ' if k<N else 'Gniazdo ')+str(k%N+1)
    joined=combine(comp,a,stored[:N],f.FeatureOperations.JoinFeatureOperation,'Round Pin — kołki zintegrowane')
    combine(comp,b,stored[N:],f.FeatureOperations.CutFeatureOperation,'Round Pin — gniazda')
    if records:
        require(joined.bodies.count==1,"Nie można odnaleźć wynikowej bryły kołków.")
        store_reinforcement(joined.bodies.item(0),records)
    APP.activeViewport.refresh()

class Execute(c.CommandEventHandler):
    def notify(self,args):
        try:
            generate(args.command.commandInputs)
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            UI.messageBox(str(e)+'\n\nJeśli widzisz resztki geometrii, użyj Ctrl+Z.\n\n'+traceback.format_exc(limit=3),'Round Pin — błąd')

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
                'Automatycznie: geometria zależy od średnicy. Luzy i zapas dna ustawiasz samodzielnie.'
                if i.itemById('auto').value else
                'Ręcznie: możesz zmienić wszystkie wymiary.')
        except ValueError as exc:
            i.itemById('status').text=str(exc)
        except Exception as exc:
            i.itemById('status').text='Błąd aktualizacji: '+str(exc)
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
            mode=i.addDropDownCommandInput('mode','Typ kołka',c.DropDownStyles.TextListDropDownStyle)
            mode.listItems.add('Gładki — wcisk / ustalający',False)
            mode.listItems.add('Zatrzask okrągły — na klik',True)
            def val(id,label,default):
                return i.addValueInput(id,label,'mm',c.ValueInput.createByString(str(default)+' mm'))
            auto=i.addBoolValueInput('auto','Auto proporcje',True,'',True)
            auto.tooltip='Automatycznie przelicz geometrię po zmianie średnicy.'
            auto.tooltipDescription='Odznacz, aby zmieniać wszystkie wymiary ręcznie. Luzy i zapas dna zawsze pozostają edytowalne.'
            val('diam','Średnica trzonu',6)
            val('length','Długość wystająca',10)
            val('gap','Luz promieniowy (na stronę)',0.15)
            val('bottom','Zapas głębokości gniazda',0.6)
            chamfer_auto=i.addBoolValueInput('chamfer_auto','Auto fazka otworu 45°',True,'',True)
            chamfer_auto.tooltip='Fazka wejściowa = średnica kołka / 12 (z ograniczeniem głębokości).'
            entry=val('entry_chamfer','Fazka otworu 45°',0.5)
            entry.tooltip='Odznacz Auto fazka, aby ustawić własny wymiar. 0 mm wyłącza fazkę.'
            val('rise','Występ zatrzasku (promieniowy)',0.5)
            val('nose','Długość stożka zatrzasku',2.5)
            val('depth','Długość rozcięcia',7)
            val('slot','Szerokość rozcięcia',1.2)
            val('axial','Luz osiowy pod zaczepem',0.2)
            check=i.addBoolValueInput('reinforce','Wzmocnienie do druku 3MF',True,'',True)
            check.tooltip='Zapisuje wirtualne modyfikatory kołków. Użyj eksportu Round Pin – Bambu 3MF.'
            i.addIntegerSpinnerCommandInput('density','Wypełnienie kołków (%)',20,100,5,100)
            val('base_depth','Wzmocnienie nasady (mm)',3)
            def selection(id,title,prompt,filter,minn,maxn):
                inp=i.addSelectionInput(id,title,prompt)
                inp.addSelectionFilter(filter)
                inp.setSelectionLimits(minn,maxn)
                return inp
            selection('male','Bryła z kołkami','Wybierz bryłę, do której kołki zostaną dodane.','SolidBodies',1,1)
            selection('female','Bryła z gniazdami','Wybierz drugą bryłę, w której będą otwory.','SolidBodies',1,1)
            selection('origins','Początki połączeń (1–50)','Wskaż wszystkie początki połączeń na styku brył.','JointOrigins',1,50)
            i.addTextBoxCommandInput('status','Wskazówka','Auto proporcje: zmień średnicę. Luzy pozostają bez zmian. Wybierz bryły i początki połączeń.',3,True)
            sync_auto(i)
            sync_chamfer(i)
            key=id(command)
            e=Execute(); v=Validate(); ch=Changed(); d=Destroy(key)
            sessions[key]=[e,v,ch,d]
            command.execute.add(e); command.validateInputs.add(v); command.inputChanged.add(ch); command.destroy.add(d)
        except Exception:
            UI.messageBox(traceback.format_exc(),'Round Pin — błąd okna')

def body_mesh(body):
    calc=body.meshManager.createMeshCalculator()
    calc.setQuality(f.TriangleMeshQualityOptions.VeryHighQualityTriangleMesh)
    # Absolute tolerance <= 0.02 mm regardless of whole-part size.
    calc.surfaceTolerance=min(calc.surfaceTolerance,.002)
    mesh=calc.calculate()
    require(mesh is not None,'Nie udało się utworzyć siatki bryły.')
    vertices=[tuple(10*v for v in xyz(p)) for p in mesh.nodeCoordinates]
    inds=list(mesh.nodeIndices)
    require(len(inds)%3==0,'Nieprawidłowa siatka trójkątów.')
    return vertices,[tuple(inds[k:k+3]) for k in range(0,len(inds),3)]

def prepare_export(body):
    require(body.isSolid and not body.assemblyContext,
            'Eksportuj lokalne bryły pełne (bez wystąpień zespołu).')
    records=reinforcement_records(body)
    v,t=body_mesh(body)
    name=body.name
    parts=[(name,v,t,None)]
    for k,rec in enumerate(records,1):
        v,t=bambu.cylinder_mesh([q*10 for q in rec['p']],rec['x'],rec['y'],rec['z'],
                                rec['radius']*10,rec['start']*10,rec['end']*10)
        parts.append(('Kołek %d — %d%%'%(k,rec['density']),v,t,rec['density']))
    return name,parts

class ExportExecute(c.CommandEventHandler):
    def notify(self,args):
        try:
            sel=args.command.commandInputs.itemById('bodies')
            bodies=[sel.selection(k).entity for k in range(sel.selectionCount)]
            objects=[prepare_export(b) for b in bodies]
            n=sum(len(parts)-1 for _,parts in objects)
            require(n>0,'Brak zapisanych wzmocnień. Wygeneruj kołki w wersji 1.3 z zaznaczoną opcją wzmocnienia.')
            dialog=UI.createFileDialog()
            dialog.title='Zapisz model z modyfikatorami Bambu Studio'
            dialog.filter='Bambu 3MF (*.3mf)'
            dialog.initialFilename='RoundPin.3mf'
            if dialog.showSave()!=c.DialogResults.DialogOK:
                return
            path=dialog.filename
            if not path.lower().endswith('.3mf'):
                path+='.3mf'
            bambu.write_3mf(path,objects)
            UI.messageBox('Zapisano %d brył i %d modyfikatorów.\nOtwórz 3MF w Bambu Studio, wybierz drukarkę i filament. W zakładce Obiekty sprawdź wypełnienie modyfikatorów. Ustaw orientację i rozmieść części przed cięciem.\nNie drukuj pliku, jeśli modyfikatory są widoczne jako zwykłe bryły.'%(len(objects),n),'Round Pin — Bambu 3MF')
        except Exception as e:
            args.executeFailed=True
            args.executeFailedMessage=str(e)
            UI.messageBox(str(e)+'\n'+traceback.format_exc(limit=3),'Round Pin — eksport')

class ExportCreated(c.CommandCreatedEventHandler):
    def notify(self,args):
        try:
            command=args.command
            i=command.commandInputs
            sel=i.addSelectionInput('bodies','Bryły do druku','Wybierz bryłę z kołkami, opcjonalnie także bryłę z gniazdami.')
            sel.addSelectionFilter('SolidBodies')
            sel.setSelectionLimits(1,20)
            i.addTextBoxCommandInput('info','Eksport','Zapisuje modyfikatory wraz z bryłą, bez dodatkowych części do druku. Ustawienia drukarki i filamentu wybierz w Bambu Studio. Eksportuj przed przesunięciem lub edycją brył.',5,True)
            key=id(command)
            e=ExportExecute(); d=Destroy(key)
            sessions[key]=[e,d]
            command.execute.add(e); command.destroy.add(d)
        except Exception:
            UI.messageBox(traceback.format_exc(),'Round Pin — eksport')

def run(context):
    try:
        cmddef=UI.commandDefinitions.itemById(CMD)
        if not cmddef:
            cmddef=UI.commandDefinitions.addButtonDefinition(CMD,'Round Pin Generator','Okrągłe kołki i gniazda na wcisk lub klik.')
        h=Created(); handlers.append(h); cmddef.commandCreated.add(h)
        panel=UI.allToolbarPanels.itemById(PANEL)
        require(panel is not None,'Nie znaleziono panelu Bryła → Utwórz.')
        if not panel.controls.itemById(CMD):
            panel.controls.addCommand(cmddef)
        export=UI.commandDefinitions.itemById(EXPORT_CMD)
        if not export:
            export=UI.commandDefinitions.addButtonDefinition(EXPORT_CMD,'Round Pin — eksport Bambu 3MF','Zapisz bryły i wzmocnienia kołków do Bambu Studio.')
        eh=ExportCreated(); handlers.append(eh); export.commandCreated.add(eh)
        if not panel.controls.itemById(EXPORT_CMD):
            panel.controls.addCommand(export)
    except Exception:
        UI.messageBox(traceback.format_exc(),'Round Pin — błąd uruchomienia')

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
        UI.messageBox(traceback.format_exc(),'Round Pin — błąd zatrzymania')
