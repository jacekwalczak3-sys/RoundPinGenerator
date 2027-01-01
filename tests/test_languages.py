"""Offline Fusion language, dialog and preview checks."""
from test_pro import r, core, N, dialog, Inputs, errors
import json, re, shutil, subprocess, unittest
from unittest.mock import patch
from pathlib import Path

class Languages(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr,r,'LANG',r.LANG)
        self.addCleanup(r.sessions.clear)

    def test_startup(self):
        names='ChinesePRC ChineseTaiwan Czech English French German Hungarian Italian Japanese Korean Polish PortugueseBrazilian Russian Spanish Turkish'.split()
        enum=N(**{k+'Language':v for v,k in enumerate(names)})
        expected='zh-CN en en en fr de en it ja ko pl pt-BR en es tr'.split()
        with patch.object(core,'UserLanguages',enum,create=True):
            for value,code in enumerate(expected):
                app=N(preferences=N(generalPreferences=N(userLanguage=value)))
                self.assertEqual(r.get_language(app),code)
            self.assertEqual(r.get_language(N()),'en')
            self.assertEqual(r.get_language(N(preferences=N(generalPreferences=N(userLanguage=None)))),'en')
        self.assertEqual(set(expected),set(r.TRANSLATIONS))

    def test_strings(self):
        tags=lambda v: re.findall(r'%(?:[.]\d+)?[dfs%]',v)
        expected=r.TRANSLATIONS['en']
        for lang,t in r.TRANSLATIONS.items():
            self.assertEqual(set(t),set(expected))
            for key,v in t.items():
                self.assertTrue(v.strip() and '\ufffd' not in v,(lang,key))
                fmt=tags(expected[key])
                self.assertEqual(tags(v),fmt,(lang,key))
                if fmt:
                    v % tuple('A' if x=='%s' else 1 for x in fmt if x!='%%')
            if lang!='en':
                self.assertNotEqual(t['149'],expected['149'])
                self.assertNotEqual(t['142'],expected['142'])

    def test_dialog_and_export(self):
        for lang,t in r.TRANSLATIONS.items():
            st,ev,i=dialog(lang)
            self.assertEqual(i.itemById('male').name,t['154'])
            self.assertEqual(i.itemById('fit').name,t['121'])
            event=N(add=lambda x:True)
            cmd=N(commandInputs=Inputs(),execute=event,destroy=event)
            r.ExportCreated().notify(N(command=cmd))
            self.assertFalse(errors)
            self.assertEqual(cmd.commandInputs['bodies'].name,t['89'])
            for mode in (0,1,2,3):
                ev.notify(N(action='mode',data=json.dumps(dict(mode=mode))))
                self.assertIsNone(st.issue,(lang,mode,st.issue))
                v=json.loads(st.payload)
                self.assertEqual((v['mode'],v['lang']),(mode,lang))
                self.assertEqual(v['labels'][10],t['182'])
                self.assertEqual(v['decimal'],'.' if lang in ('en','zh-CN','ja','ko') else ',')
            i.itemById('steel_length').value=0
            st.update('steel_length')
            self.assertEqual(json.loads(st.payload)['error'],t['150'])
            self.assertEqual(json.loads(st.payload)['labels'][3],t['130'])

    @unittest.skipUnless(shutil.which('node'),'Node.js required for preview test')
    def test_preview(self):
        payloads=[]
        for lang in r.TRANSLATIONS:
            st,ev,i=dialog(lang)
            for mode in (0,1,2,3):
                ev.notify(N(action='mode',data=json.dumps(dict(mode=mode))))
                payloads.append(dict(json.loads(st.payload),points=[[20,30],[25,35]]))
            i.itemById('steel_d').value=0
            st.update('steel_d')
            payloads.append(json.loads(st.payload))
        subprocess.run(['node',str(Path(__file__).with_name('check_preview.cjs'))],
                       input=json.dumps(payloads).encode(),check=True,timeout=20)
