import unittest,math,json
from test_pro import N,Inputs,app,r,errors

def dialog(edit=None):
    errors.clear()
    r.LANG='pl'
    i=Inputs()
    cmd=N(commandInputs=i,setDialogInitialSize=lambda w,h:None,setDialogSize=lambda w,h:None,setDialogMinimumSize=lambda w,h:None)
    for k in ('inputChanged','validateInputs','execute','destroy','incomingFromHTML'):
        setattr(cmd,k,N(add=lambda x:True))
    r.Created().open_dialog(N(command=cmd),edit)
    assert not errors,errors
    st=r.sessions[id(cmd)]
    if not edit:r.FromPanel(st).notify(N(action='mode',data='{"mode":3}'))
    assert not st.issue,st.issue
    return st,r.Fields(i)

class TestLocating(unittest.TestCase):
    def test_tolerances(self):
        for d,expected in [(3,(3.002,3.008,2.986,3)),(3.1,(3.104,3.112,3.082,3.1)),
                           (6,(6.004,6.012,5.982,6)),(8,(8.006,8.015,7.978,8)),
                           (10,(10.006,10.015,9.978,10)),(12,(12.007,12.018,11.973,12)),
                           (18,(18.007,18.018,17.973,18)),(20,(20.008,20.021,19.967,20))]:
            for measured,limit in zip(r.locating.diameter_limits(d),expected):
                self.assertAlmostEqual(measured,limit)
        self.assertIsNone(r.locating.diameter_limits(31))
    def test_sizes_and_edit(self):
        state,i=dialog()
        self.assertTrue(r.steel_mode(i))
        self.assertEqual(json.loads(state.payload)['steel']['depth_b'],4.4)
        self.assertEqual(len(set(r.locating.CATALOG_SIZES)),137)
        self.assertEqual(len(set(r.locating.SIZES)),149)
        for d,length in r.locating.SIZES:
            i.itemById('steel_size').listItems.item(1+r.locating.DIAMETERS.index(d)).isSelected=True
            state.update('steel_size')
            self.assertEqual(state.steel_lengths,r.locating.LENGTHS[d])
            idx=state.steel_lengths.index(length)+1
            i.itemById('catalog').listItems.item(idx).isSelected=True
            state.update('catalog')
            self.assertIsNone(state.issue)
            s=r.locator_settings(i)
            self.assertAlmostEqual(s.d,d)
            self.assertAlmostEqual(s.seat,length/2)
            self.assertAlmostEqual(s.depth_b,length/2+.4)
            self.assertAlmostEqual(2*s.ra,d+.05)
            self.assertAlmostEqual(2*s.rb,d+.20)
            v=N(x=0,y=0,z=1)
            data=r.make_recipe(i,s,[(v,v,v,v,70,70)],None,True)
            edit={'data':json.loads(json.dumps(data))}
            reopened,fields=dialog(edit)
            self.assertEqual(reopened.cmd.okButtonText,'Zapisz zmiany')
            self.assertTrue(r.steel_mode(fields))
            self.assertEqual(fields.itemById('catalog').selectedItem.index,idx)
            self.assertIsNone(reopened.issue)
            self.assertEqual(vars(r.locator_settings(fields)),vars(s))
            self.assertIn('Ø',r.history_name(data))
    def test_filament_diameter(self):
        state,i=dialog()
        f=i.itemById
        f('steel_size').listItems.item(1).isSelected=True
        state.update('steel_size')
        self.assertEqual(f('steel_size').selectedItem.name,'Ø1,75 mm · jak filament')
        self.assertFalse(f('standard').isVisible)
        self.assertIsNone(json.loads(state.payload)['tol'])
        self.assertEqual(len(state.steel_lengths),12)
        s=r.locator_settings(i)
        self.assertEqual((s.d,s.length,2*s.ra,2*s.rb,s.seat,s.depth_b),(1.75,8,1.8,1.95,4,4.4))
        f('steel_size').listItems.item(2).isSelected=True
        state.update('steel_size')
        self.assertTrue(f('standard').isVisible)
        self.assertIsNotNone(json.loads(state.payload)['tol'])
    def test_printed_presets(self):
        state,i=dialog()
        f=i.itemById
        for mode in (0,1,2):
            r.FromPanel(state).notify(N(action='mode',data=json.dumps(dict(mode=mode))))
            self.assertTrue(f('print_size').isVisible)
            self.assertTrue(f('print_length').isVisible)
            self.assertFalse(f('steel_size').isVisible)
            for idx,d in enumerate(r.profile.DIAMETERS,1):
                f('print_size').listItems.item(idx).isSelected=True
                state.update('print_size')
                self.assertIsNone(state.issue)
                self.assertEqual(r.settings(i).d,d)
                self.assertEqual(r.settings(i).length,r.profile.defaults(d,mode)['length'])
                self.assertTrue(state.print_lengths)
                for n,l in enumerate(state.print_lengths,2):
                    f('print_length').listItems.item(n).isSelected=True
                    state.update('print_length')
                    self.assertIsNone(state.issue,(mode,d,l,state.issue))
                    self.assertAlmostEqual(r.settings(i).length,l)
        self.assertEqual(f('print_size').selectedItem.name,'Ø20 mm')
        self.assertNotIn(10,state.print_lengths)
        f('print_length').listItems.item(1).isSelected=True
        state.update('print_length')
        self.assertAlmostEqual(r.settings(i).length,72.07)
    def test_manual(self):
        state,i=dialog()
        f=i.itemById
        f('steel_d').value=1.8
        state.update('steel_d')
        self.assertEqual(f('steel_size').selectedItem.index,0)
        self.assertEqual(state.steel_lengths,())
        f('steel_length').value=4.2
        state.update('steel_length')
        self.assertEqual(r.locator_settings(i).length,42)
        self.assertEqual(f('catalog').selectedItem.index,0)
        r.FromPanel(state).notify(N(action='mode',data='{"mode":1}'))
        f('diam').value=.345
        state.update('diam')
        self.assertEqual(f('print_size').selectedItem.index,0)
        self.assertAlmostEqual(r.settings(i).d,3.45)
    def test_limits(self):
        state,i=dialog()
        s=r.locator_settings(i)
        r.check_locator_depths(s,[(5,5.4)])
        for a,b in [(4.99,10),(10,5.39)]:
            with self.assertRaises(ValueError):r.check_locator_depths(s,[(a,b)])
        i.itemById('steel_travel').value=.06
        s=r.locator_settings(i)
        r.check_locator_depths(s,[(5,5.4)]*2)
        for count in (1,3):
            with self.assertRaises(ValueError):r.check_locator_depths(s,[(5,5.4)]*count)
        for k,bad in [('seat',8),('length',1),('entry',3),('side',-1),('allowance_b',-.1),
                      ('allowance_a',-.3),('travel',-1),('spare',0),('d',math.nan)]:
            item=i.itemById('steel_'+k)
            old=item.value
            item.value=bad/10
            with self.assertRaises(ValueError):r.locator_settings(i)
            item.value=old
    def test_change_modes(self):
        state,i=dialog()
        ev=r.FromPanel(state)
        i.itemById('standard').listItems.item(2).isSelected=True
        i.itemById('steel_seat').value=.35
        for mode in (2,1,0,3):
            ev.notify(N(action='mode',data=json.dumps(dict(mode=mode))))
            self.assertIsNone(state.issue)
            self.assertEqual(i.itemById('print').isVisible,mode!=3)
            self.assertEqual(i.itemById('catalog').isVisible,mode==3)
            self.assertEqual(i.itemById('steel_seat').isVisible,mode==3)
            self.assertEqual(json.loads(state.payload)['mode'],mode)
        self.assertEqual(json.loads(state.payload)['tol'],[2.986,3.0])
        self.assertEqual(r.locator_settings(i).seat,3.5)
if __name__=='__main__':unittest.main()
