"""Outside Fusion: create real dialog/event objects against small API stand-ins."""
from pathlib import Path
import math,sys,types,importlib.util,json,tempfile,zipfile,unittest
from types import SimpleNamespace as N
from xml.etree import ElementTree as ET
root=Path(__file__).resolve().parents[1]/'RoundPinGenerator_PRO'
core=types.ModuleType('adsk.core')
fusion=types.ModuleType('adsk.fusion')
pkg=types.ModuleType('adsk')
pkg.core=core
pkg.fusion=fusion
sys.modules.update({'adsk':pkg,'adsk.core':core,'adsk.fusion':fusion})
errors=[]
app=N(activeViewport=N(height=900),userInterface=N(messageBox=lambda *a:errors.append(str(a))))
core.Application=N(get=lambda:app)
core.ValueInput=N(createByReal=float,createByString=lambda s:float(s.split()[0]))
core.DropDownStyles=N(TextListDropDownStyle=1)
for cls in ['CommandEventHandler','ValidateInputsEventHandler','InputChangedEventHandler','HTMLEventHandler','CommandCreatedEventHandler']:
    setattr(core,cls,object)
spec=importlib.util.spec_from_file_location('test_rpg',root/'RoundPinGenerator_PRO.py')
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
p=r.profile

class Choices(list):
    def add(self,name,selected):
        self.append(N(index=len(self),name=name,isSelected=selected))
    def item(self,n):
        for el in self: el.isSelected=False
        return self[n]

class Field(N):
    @property
    def selectedItem(self): return next(item for item in self.listItems if item.isSelected)
    def setSelectionLimits(self,a,b): self.limits=(a,b)
    def addSelectionFilter(self,key):self.filters.append(key)
    def sendInfoToHTML(self,action,data):self.preview=json.loads(data)

class Inputs(dict):
    def itemById(self,key):return self.get(key)
    def __getattr__(self,method):
        if not method.startswith('add'):raise AttributeError(method)
        def add(key,label,*args):
            assert key not in self
            self[key]=item=Field(name=label,id=key,children=Inputs(),value=args[-1] if args else None,
                                 filters=[],listItems=Choices(),isEnabled=True,isValidExpression=True,
                                 selectionCount=0)
            return item
        return add

def dialog(lang='pl'):
    errors.clear()
    r.LANG=lang
    ins=Inputs()
    cmd=N(commandInputs=ins,setDialogInitialSize=lambda w,h:None,setDialogSize=lambda w,h:None,setDialogMinimumSize=lambda w,h:None)
    for k in ('inputChanged','validateInputs','execute','destroy','incomingFromHTML'):
        setattr(cmd,k,N(add=lambda x:True))
    r.Created().notify(N(command=cmd))
    assert not errors,errors
    st=r.sessions[id(cmd)]
    assert not st.issue,st.issue
    ev=r.FromPanel(st)
    ev.notify(N(action='ready'))
    return st,ev,r.Fields(ins)

def previews():
    st,ev,i=dialog()
    result=[]
    for mode in range(3):
        ev.notify(N(action='mode',data=json.dumps(dict(mode=mode))))
        data=i.itemById('diagram').preview.copy()
        data['points']=[[3,15],[3,12.1]]
        result.append(data)
    return result

class TestPro(unittest.TestCase):
    def test_right_click_collapsed_group(self):
        from unittest.mock import patch, Mock
        class SwigPyObject: pass
        des=object()
        features=[N(parentComponent=N(parentDesign=des)),object(),object()]
        entry=dict(features=features,group=object(),node=None)
        active=features+[None]
        controls=Mock()
        controls.itemById.return_value=None
        button=controls.addCommand.return_value
        button.isVisible=False
        cmd=object()
        args=N(selectedEntities=features+[SwigPyObject()],linearMarkingMenu=N(controls=controls))
        with patch.object(r,'find_history',return_value=entry),patch.object(app,'activeProduct',des,create=True),patch.multiple(
                fusion,create=True,TimelineGroup=N(cast=lambda x:None),BaseFeature=N(cast=lambda x:x if x is features[0] else None),
                CustomFeature=N(cast=lambda x:None),Design=N(cast=lambda x:x)),patch.multiple(
                r.UI,create=True,activeSelections=N(count=4,item=lambda k:N(entity=active[k])),
                commandDefinitions=N(itemById=lambda ident:cmd)),patch.object(r.Created,'open_dialog') as show:
            r.show_history_menu(args)
            controls.addCommand.assert_called_once_with(cmd,'FusionEditFeatureCommand',True)
            self.assertTrue(button.isVisible)
            r.EditCreated(True).notify(args)
            show.assert_called_once_with(args,entry)
            self.assertIsNone(r.context_target)
            active[-1]=object()
            r.show_history_menu(args)
            controls.addCommand.assert_called_once()
            self.assertIsNone(r.context_target)
            active[-1]=None
            args.selectedEntities[2]=object()
            self.assertEqual(r.menu_items(args),[])

    def test_group_header_and_mixed_selection(self):
        from unittest.mock import patch
        des=object()
        group=object()
        features=[N(parentComponent=N(parentDesign=des)),object(),object()]
        entry=dict(features=features,group=group,node=None)
        with patch.object(r,'find_history',return_value=entry),patch.object(app,'activeProduct',des,create=True),patch.multiple(
                fusion,create=True,TimelineGroup=N(cast=lambda x:x if x is group else None),
                CustomFeature=N(cast=lambda x:None),Design=N(cast=lambda x:x)):
            self.assertIs(r.selected_history(features+[None]),entry)
            self.assertIs(r.selected_history(features+[group]),entry)
            with self.assertRaises(ValueError):r.selected_history(features+[object()])
            with self.assertRaises(ValueError):r.selected_history([None])

    def test_restore_legacy_and_saved(self):
        st,ev,fields=dialog()
        s=p.plan(3,2,p.defaults(3,2))
        data=dict(mm=vars(s),frames=[{}],reinforcement=[.2,75])
        r.restore_recipe(fields,data)
        self.assertTrue(fields.itemById('auto').value)
        self.assertEqual(r.settings(fields).heads,s.heads)
        self.assertEqual(r.reinforcement_settings(fields),(.2,75))
        data.update(flags=dict(auto=False,axial_auto=True,gap_auto=False,chamfer_auto=False),roll=.6)
        data['mm']['slot']=.9
        r.restore_recipe(fields,data)
        self.assertFalse(fields.itemById('auto').value)
        self.assertAlmostEqual(r.settings(fields).slot,.9)
        self.assertAlmostEqual(fields.itemById('roll').value,.6)

    def test_ray(self):
        # cm internally, returned axial depths in mm, both directions.
        class Vec:
            def __init__(self,z):self.z=z
            def copy(self):return Vec(self.z)
            def scaleBy(self,k):self.z*=k
            def translateBy(self,v):self.z+=v.z
            def dotProduct(self,v):return self.z*v.z
            def distanceTo(self,v):return abs(self.z-v.z)
            def vectorTo(self,v):return Vec(v.z-self.z)
        class Items(list):
            @property
            def count(self):return len(self)
            def item(self,j):return self[j]
        core.ObjectCollection=N(create=Items)
        core.Plane=fusion.BRepFace=N(cast=lambda x:x)
        fusion.BRepEntityTypes=N(BRepFaceEntityType=1)
        a=N(boundingBox=N(minPoint=Vec(-.6),maxPoint=Vec(0)))
        b=N(boundingBox=N(minPoint=Vec(0),maxPoint=Vec(1.4)))
        hits=[(a,-.6),(a,0),(b,0),(b,1.4)]
        def find(start,axis,entity,tol,visible,pts):
            fs=Items()
            for body,z in hits:
                pts.append(Vec(z))
                fs.append(N(body=body,geometry=True,evaluator=N(getNormalAtPoint=lambda p:(True,Vec(1)))))
            return fs
        comp=N(findBRepUsingRay=find)
        for sign in [1,-1]:
            t1,t2=r.measure(comp,a,b,Vec(0),Vec(sign))
            self.assertAlmostEqual(t1,-6*sign)
            self.assertAlmostEqual(t2,14*sign)
        hits[2]=(b,.1)
        with self.assertRaises(ValueError):r.measure(comp,a,b,Vec(0),Vec(1))
        hits[2]=(b,-.6)
        with self.assertRaises(ValueError):r.measure(comp,a,b,Vec(0),Vec(1))
        for u,v,idx in [(a,b,1),(b,a,0)]:
            for sign in (-1,1):
                trim=[]
                depths=r.measure(comp,u,v,Vec(0),Vec(sign),trim)
                self.assertEqual(trim,[(idx,6.)])
                self.assertAlmostEqual(depths[idx],14*sign)
                self.assertAlmostEqual(depths[1-idx],-6*sign)
        hits[1]=(a,.05)
        with self.assertRaises(ValueError):r.measure(comp,a,b,Vec(0),Vec(1),[])

    def test_inactive_zero(self):
        st,ev,i=dialog()
        side=i.itemById('side')
        side.isValidExpression=False
        for side.expression in ('0 mm','0,000 mm','0.00','-0'):
            st.update('side')
            self.assertFalse(st.issue)
        for side.expression in ('','0.3 ?','0 deg','2/0','-1'):
            st.update('side')
            self.assertTrue(st.issue)

    def test_selection_error_keeps_drawing(self):
        st,ev,i=dialog()
        for k in ('male','female','origins'):
            i.itemById(k).selectionCount=1
        st.update('origins')
        self.assertTrue(st.issue)
        self.assertIn('warning',json.loads(st.payload))
        self.assertIn('pin',json.loads(st.payload))
        i.itemById('origins').selectionCount=0
        st.update('origins')
        self.assertFalse(st.issue)

    def test_auto(self):
        for mode in range(3):
            for n in range(200,2001):
                d=n/100
                s=p.plan(d,mode,p.defaults(d,mode))
                if mode:
                    self.assertLessEqual(s.span,2*s.neck)
                    self.assertGreaterEqual(s.base,.9999)
                    self.assertGreaterEqual(s.slot,2*s.shift-1.e-7)
                if mode==2:
                    self.assertAlmostEqual(s.slits[1][0]-s.slits[0][1]-s.slot,s.bridge)
                    self.assertGreater(s.chambers[1][0],s.chambers[0][1]+s.ramp)
    def test_auto3(self):
        q=previews()
        self.assertEqual([x['mode'] for x in q],[0,1,2])
        self.assertAlmostEqual(q[1]['L'],6.2)
        self.assertAlmostEqual(q[1]['base'],3.875)
        self.assertAlmostEqual(q[2]['L'],10.91)
        self.assertAlmostEqual(q[2]['B'],11.51)
        self.assertEqual(q[2]['bridge'],1.)
        self.assertEqual(q[2]['slot'],.85)
        self.assertEqual(q[2]['land'],.4)
    def test_ui(self):
        st,ev,i=dialog()
        at=i.itemById
        self.assertEqual(at('origins').filters,['JointOrigins','SketchPoints'])
        self.assertEqual(at('origins').limits,(1,50))
        self.assertFalse(at('bridge').isVisible)
        ev.notify(N(action='mode',data='{"mode":2}'))
        self.assertTrue(at('bridge').isVisible)
        at('diam').value=.6
        st.update('diam')
        self.assertAlmostEqual(at('length').value,2.162)
        self.assertAlmostEqual(at('land').value,.06)
        at('auto').value=False
        st.update('auto')
        self.assertTrue(at('land').isEnabled)
        at('bridge').value=.01
        st.update('bridge')
        self.assertTrue(st.issue)
        at('bridge').value=.2
        st.update('bridge')
        self.assertFalse(st.issue)
        at('slot').value=.02
        st.update('slot')
        self.assertTrue(st.issue)
        ev.notify(N(action='mode',data='{"mode":0}'))
        self.assertFalse(st.issue)
        at('gap_auto').value=False
        at('gap').value=-.005
        st.update('gap')
        self.assertAlmostEqual(r.settings(i).neck,2.95)
        self.assertFalse(at('slot').isVisible)
    def test_floor(self):
        q=p.plan(3,2,p.defaults(3,2))
        r.check_floor(2,q,12.51)
        with self.assertRaisesRegex(ValueError,'3'):
            r.check_floor(2,q,12.50)
    def test_invalid(self):
        for k,v in [('length',5),('land',1.25),('bridge',.01),('slot',.74),('depth',.45),('closed',.1),('lead',0),('length',math.nan)]:
            with self.assertRaises(ValueError):p.plan(3,2,dict(p.defaults(3,2),**{k:v}))
    def test_lang(self):
        for lang,t in r.TRANSLATIONS.items():
            r.LANG=lang
            self.assertEqual(set(t),set(r.TRANSLATIONS['en']))
            self.assertIn('2',r.tr(117)%(2,3.,4.,1.))
            self.assertIn('2',r.tr(118)%(2,1,1.))
    def test_legacy_and_export(self):
        a=r.anchors
        rec=dict(radius=.217,end=.645,shank_radius=.15,cone_length=.125,tip_radius=.114,snap=True)
        cones=[dict(tip=[0,0,.62],head=.192,z=[0,0,1],tip_radius=.114,cone_length=.125)]
        cyls=[dict(a=[0,0,0],b=[0,0,.495],r=.15,z=[0,0,1])]
        self.assertEqual(len(a.candidates_for(rec,cones,cyls)),1)
        mesh=r.bambu.cylinder_mesh([0,0,0],[1,0,0],[0,1,0],[0,0,1],2.17,-3,11.16)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'PRO.3mf'
            r.bambu.write_3mf(file,[('A',[('A',*mesh,None),('Pin',*mesh,100)]),('B',[('B',*mesh,None)])])
            with zipfile.ZipFile(file) as z:
                self.assertIsNone(z.testzip())
                for name in z.namelist():ET.fromstring(z.read(name))
                xml=ET.fromstring(z.read('Metadata/model_settings.config'))
                self.assertEqual(xml.find(".//part[@subtype='modifier_part']/metadata[@key='sparse_infill_density']").get('value'),'100%')
if __name__=='__main__':
    if 'preview' in sys.argv: print(json.dumps(previews()))
    else: unittest.main()

