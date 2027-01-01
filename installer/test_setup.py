#!/usr/bin/env python3
"""Run the compiled machine code against mock Windows APIs on Linux x86-64.
This is not a test of the Windows loader, SmartScreen, UI or real Fusion.
"""
import pathlib, subprocess, sys, tempfile, zipfile
here = pathlib.Path(__file__).resolve().parent
exe = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else here.parent/'RoundPinGenerator_PRO_3.2.0_Setup.exe').resolve()
archive = pathlib.Path(sys.argv[2] if len(sys.argv)>2 else here.parent/'RoundPinGenerator_PRO_3.2.0.zip').resolve()
with tempfile.TemporaryDirectory() as t:
    p=pathlib.Path(t);fusion=p/'Autodesk'/'Autodesk Fusion 360';fusion.mkdir(parents=True)
    target=fusion/'API'/'AddIns'/'RoundPinGenerator_PRO';backups=p/'RoundPinGenerator_PRO_Backups'
    runner=p/'test_mock'
    subprocess.run(['gcc','-O2',str(here/'test_mock.c'),'-o',str(runner)],check=True)
    def run(mode,expected=0):
        r=subprocess.run([str(runner),str(exe),t,mode],capture_output=True,text=True)
        print(mode,r.returncode)
        assert r.returncode==expected,(mode,r)
    run('running',1);assert not target.exists()
    run('cancel');assert not target.exists()
    run('install')
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.endswith('/'): assert (target/name.split('/',1)[1]).read_bytes()==z.read(name)
    (target/'old.txt').write_text('legacy')
    run('rollback',1);assert (target/'old.txt').read_text()=='legacy'
    run('install');assert not (target/'old.txt').exists()
    assert any((d/'old.txt').exists() for d in backups.glob('backup-*'))
    run('uninstall');assert not target.exists();assert any(backups.glob('uninstalled-*'))
    print('All mock installer scenarios passed; embedded files byte-identical.')
