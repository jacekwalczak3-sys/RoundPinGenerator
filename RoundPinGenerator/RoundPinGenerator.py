# Round Pin Generator 1.1 — original Autodesk Fusion add-in.
# Fusion API uses centimetres internally. All displayed dimensions are mm.
import adsk.core as c
import adsk.fusion as f
import math
import traceback

APP = c.Application.get()
UI = APP.userInterface
CMD = 'JawaRoundPinGenerator001'
PANEL = 'SolidCreatePanel'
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
    return snap,r,L,gap,bottom,rise,nose,depth,slot,axial

def make_pair(p,x,y,z,s):
    snap,r,L,gap,bottom,rise,nose,depth,slot,axial=s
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
        'Wersja 1.1 obsługuje dwie lokalne bryły w tym samym komponencie (najlepiej Bryły w głównym projekcie).')
    require(a.isSolid and b.isSolid,'Wybierz dwie bryły pełne.')
    s=settings(inputs)
    origins=inputs.itemById('origins')
    pins=[]; sockets=[]
    # Preflight without modifying the live document.
    for n in range(origins.selectionCount):
        j=origins.selection(n).entity
        require(j.parentComponent==comp and not j.assemblyContext,
                'Początki połączeń muszą leżeć w tym samym komponencie co bryły.')
        p,x,y,z=orient(j,a,b)
        pin,socket=make_pair(p,x,y,z,s)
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
    combine(comp,a,stored[:N],f.FeatureOperations.JoinFeatureOperation,'Round Pin — kołki zintegrowane')
    combine(comp,b,stored[N:],f.FeatureOperations.CutFeatureOperation,'Round Pin — gniazda')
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
            for name in ('rise','nose','depth','slot','axial'):
                i.itemById(name).isVisible=snap
            settings(i)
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
            val('rise','Występ zatrzasku (promieniowy)',0.5)
            val('nose','Długość stożka zatrzasku',2.5)
            val('depth','Długość rozcięcia',7)
            val('slot','Szerokość rozcięcia',1.2)
            val('axial','Luz osiowy pod zaczepem',0.2)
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
            key=id(command)
            e=Execute(); v=Validate(); ch=Changed(); d=Destroy(key)
            sessions[key]=[e,v,ch,d]
            command.execute.add(e); command.validateInputs.add(v); command.inputChanged.add(ch); command.destroy.add(d)
        except Exception:
            UI.messageBox(traceback.format_exc(),'Round Pin — błąd okna')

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
    except Exception:
        UI.messageBox(traceback.format_exc(),'Round Pin — błąd uruchomienia')

def stop(context):
    try:
        panel=UI.allToolbarPanels.itemById(PANEL)
        control=panel.controls.itemById(CMD) if panel else None
        if control: control.deleteMe()
        cmddef=UI.commandDefinitions.itemById(CMD)
        if cmddef: cmddef.deleteMe()
        handlers.clear(); sessions.clear()
    except Exception:
        UI.messageBox(traceback.format_exc(),'Round Pin — błąd zatrzymania')
