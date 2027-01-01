#!/usr/bin/env python3
"""Build a native x64 Windows installer using GNU GCC/ld and Python 3 on Linux.
Usage: python3 build_setup.py [path/to/official.zip] [path/to/output.exe].
The package is embedded verbatim file-by-file, with no network/runtime dependency.
"""
import json, pathlib, struct, subprocess, sys, tempfile, zipfile

HERE = pathlib.Path(__file__).resolve().parent
ZIP = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else HERE.parent/'RoundPinGenerator_PRO_3.2.0.zip').resolve()
OUT = pathlib.Path(sys.argv[2] if len(sys.argv)>2 else HERE.parent/'RoundPinGenerator_PRO_3.2.0_Setup.exe').resolve()
FILES = {'anchors.py','bambu3mf.py','Instrukcja_PL.txt','LICENSE','locating.py','preview.html','profile.py','RoundPinGenerator_PRO.manifest','RoundPinGenerator_PRO.py','translations.json','icons/16x16.png','icons/32x32.png','icons/64x64.png'}
IMPORTS = [
 ('KERNEL32.dll', ['GetEnvironmentVariableW','GetFileAttributesW','CreateDirectoryW','CreateFileW','WriteFile','CloseHandle','MoveFileW','DeleteFileW','RemoveDirectoryW','GetLocalTime','GetModuleFileNameW','CopyFileW','GetCommandLineW','GetUserDefaultUILanguage','ExitProcess','CreateToolhelp32Snapshot','Process32FirstW','Process32NextW','GetCurrentProcessId']),
 ('USER32.dll', ['MessageBoxW']),
 ('ADVAPI32.dll', ['RegCreateKeyExW','RegSetValueExW','RegCloseKey','RegDeleteKeyW']),
]
def align(x,n): return (x+n-1)//n*n
def pack(fmt,*v): return struct.pack('<'+fmt,*v)
def gen_payload(dest):
    with zipfile.ZipFile(ZIP) as z:
        names=[n for n in z.namelist() if not n.endswith('/')]
        assert len(names)==len(FILES) and set(names)=={'RoundPinGenerator_PRO/'+n for n in FILES}
        assert json.loads(z.read('RoundPinGenerator_PRO/RoundPinGenerator_PRO.manifest'))['version']=='3.2.0'
        payload=bytearray(); items=[]
        for name in sorted(FILES):
            data=z.read('RoundPinGenerator_PRO/'+name)
            items.append((name.replace('/','\\'),len(payload),len(data)));payload+=data
    with dest.open('w') as f:
        f.write('static const unsigned char payload[] = {\n')
        for i in range(0,len(payload),32): f.write(','.join(str(b) for b in payload[i:i+32])+',\n')
        f.write('};\nstatic const struct { W name[64]; U offset,size; } files[] = {\n')
        for name,offset,size in items: f.write('{L'+json.dumps(name)+',%d,%d},\n'%(offset,size))
        f.write('};\nstatic const U file_count=sizeof(files)/sizeof(files[0]);\n')
def make_pe(elf, output):
    raw=elf.read_bytes()
    eh=struct.unpack_from('<16sHHIQQQIHHHHHH',raw)
    assert eh[0][:6]==b'\x7fELF\x02\x01' and eh[2]==62
    entry,shoff,shsize,shnum,shstrndx=eh[4],eh[6],eh[11],eh[12],eh[13]
    sh=[struct.unpack_from('<IIQQQQIIQQ',raw,shoff+i*shsize) for i in range(shnum)]
    names=raw[sh[shstrndx][4]:sh[shstrndx][4]+sh[shstrndx][5]]
    sections={}
    for s in sh:
        name=names[s[0]:].split(b'\0',1)[0].decode()
        if name in ('.text','.rdata','.data'): sections[name]=(s[3],bytearray(raw[s[4]:s[4]+s[5]]))
    assert set(sections)=={'.text','.rdata','.data'}
    syms=subprocess.check_output(['nm',str(elf)],text=True)
    iat=int(next(l.split()[0] for l in syms.splitlines() if l.endswith(' iat')),16)
    data_rva,data=sections['.data']; assert data_rva<=iat<=data_rva+len(data)-27*8
    assert not any(data[iat-data_rva:iat-data_rva+27*8])
    imports_rva=align(data_rva+len(data),4096)
    imp=bytearray(20*(len(IMPORTS)+1))
    def append(blob,boundary=1):
        imp.extend(b'\0'*(align(len(imp),boundary)-len(imp)));pos=len(imp);imp.extend(blob);return imports_rva+pos
    slot=0
    for i,(dll,names) in enumerate(IMPORTS):
        dll_rva=append(dll.encode()+b'\0')
        entries=[append(b'\0\0'+n.encode()+b'\0',2) for n in names]+[0]
        thunk=pack('Q'*len(entries),*entries)
        original=append(thunk,8)
        struct.pack_into('<IIIII',imp,20*i,original,0,0,dll_rva,iat+slot*8)
        data[iat-data_rva+slot*8:iat-data_rva+slot*8+len(thunk)]=thunk
        slot+=len(entries)
    assert slot==27
    reloc_rva=align(imports_rva+len(imp),4096)
    # Position-independent code, no absolute image pointers: ABSOLUTE padding only.
    reloc=pack('IIHH',sections['.text'][0],12,0,0)
    sec=[('.text',*sections['.text'],0x60000020),('.rdata',*sections['.rdata'],0x40000040),('.data',*sections['.data'],0xc0000040),('.idata',imports_rva,imp,0x40000040),('.reloc',reloc_rva,reloc,0x42000040)]
    dos=bytearray(128);dos[:2]=b'MZ';struct.pack_into('<I',dos,60,len(dos))
    headers_len=align(len(dos)+4+20+240+40*len(sec),512)
    coff=pack('HHIIIHH',0x8664,len(sec),0,0,0,240,0x22)
    opt=bytearray(240)
    struct.pack_into('<HBBIIIIIQIIHHHHHHIIIIHHQQQQII',opt,0,
       0x20b,1,0,align(len(sec[0][2]),512),sum(align(len(s[2]),512) for s in sec[1:]),0,
       entry,sec[0][1],0x140000000,4096,512,6,0,3,2,6,0,0,
       align(reloc_rva+len(reloc),4096),headers_len,0,2,0x8160,
       0x200000,0x10000,0x100000,0x1000,0,16)
    struct.pack_into('<II',opt,112+8,imports_rva,20*(len(IMPORTS)+1))
    struct.pack_into('<II',opt,112+5*8,reloc_rva,len(reloc))
    struct.pack_into('<II',opt,112+12*8,iat,slot*8)
    headers=bytearray(dos+b'PE\0\0'+coff+opt);body=bytearray();offset=headers_len
    for name,rva,blob,flags in sec:
        size=align(len(blob),512)
        headers+=pack('8sIIIIIIHHI',name.encode(),len(blob),rva,size,offset,0,0,0,0,flags)
        body+=blob+b'\0'*(size-len(blob));offset+=size
    output.write_bytes(headers+b'\0'*(headers_len-len(headers))+body)
with tempfile.TemporaryDirectory() as tmp:
    t=pathlib.Path(tmp);gen_payload(t/'payload.h')
    (t/'link.ld').write_text('''ENTRY(entry)
SECTIONS {
 . = 0x1000; .text : { *(.text*) }
 . = ALIGN(0x1000); .rdata : { *(.rodata*) }
 . = ALIGN(0x1000); .data : { *(.data*) *(.bss*) *(COMMON) BYTE(0) }
 /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}''')
    subprocess.run(['gcc','-c','-Os','-Wall','-Wextra','-mabi=ms','-fshort-wchar','-fno-stack-protector','-fno-asynchronous-unwind-tables','-fno-unwind-tables','-ffreestanding','-fpie','-mno-red-zone','-fno-tree-loop-distribute-patterns','-I'+tmp,str(HERE/'setup.c'),'-o',str(t/'setup.o')],check=True)
    subprocess.run(['ld','-T',str(t/'link.ld'),str(t/'setup.o'),'-o',str(t/'setup.elf')],check=True)
    assert not subprocess.check_output(['nm','-u',str(t/'setup.elf')],text=True).strip()
    make_pe(t/'setup.elf',OUT)
print(OUT, OUT.stat().st_size)
