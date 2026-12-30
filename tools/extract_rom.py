"""Take the files out of your own decrypted game: extract_rom.py <game.3ds> <out dir>

Writes romfs/, exheader.bin and exefs/, with the unpacked program as exefs/code.dec.bin.
"""
import sys,struct,os,collections
rom,out=sys.argv[1:3]
f=open(rom,'rb');N=0x4000
def rd(o,n): f.seek(o);return f.read(n)
u=lambda b,o:struct.unpack_from('<I',b,o)[0]
os.makedirs(out+'/exefs',exist_ok=True)
exh=rd(N+0x200,0x800);open(out+'/exheader.bin','wb').write(exh)
print('title',exh[:8],'compressed code flag',exh[0xd]&1)
for n,o in(('text',0x10),('ro',0x20),('data',0x30)): print(n,[hex(x) for x in struct.unpack_from('<III',exh,o)])
print('bss',hex(u(exh,0x3c)))
E=N+0x2c00;h=rd(E,0x200)
for i in range(8):
    n=h[i*16:i*16+8].rstrip(b'\0').decode()
    if n: open(out+'/exefs/'+n.strip('.')+'.bin','wb').write(rd(E+0x200+u(h,i*16+8),u(h,i*16+12)))
R=N+0x1d4000;iv=rd(R,0x60);print(iv[:4])
L=R+0x1000;h=rd(L,0x28);print('l3 hdr',hex(u(h,0)))
dm=rd(L+u(h,0xc),u(h,0x10));fm=rd(L+u(h,0x1c),u(h,0x20));D=L+u(h,0x24)
cnt=0
def walk(o,p):
    global cnt
    while o!=0xffffffff:
        _,sib,ch,fi,_,nl=struct.unpack_from('<6I',dm,o);nm=dm[o+24:o+24+nl].decode('utf-16le')
        q=p+'/'+nm if nm else p
        os.makedirs(q,exist_ok=True)
        while fi!=0xffffffff:
            _,s2,do,sz,_,fl=struct.unpack_from('<IIQQII',fm,fi);fn=fm[fi+32:fi+32+fl].decode('utf-16le')
            if '..' in fn or '/' in fn or '\\' in fn: raise SystemExit('bad name')
            open(q+'/'+fn,'wb').write(rd(D+do,sz));cnt+=1;fi=s2
        walk(ch,q);o=sib
walk(0,out+'/romfs');print('files',cnt)


def unpack(b):
    """Undo the backward LZ compression of the program code."""
    top,add=struct.unpack('<II',b[-8:]);out=bytearray(b)+bytearray(add)
    src=len(b)-(top>>24);dst=len(out);end=len(b)-(top&0xffffff)
    while src>end:
        src-=1;c=out[src]
        for i in range(8):
            if src<=end: break
            if c&(0x80>>i):
                src-=2;v=out[src]|out[src+1]<<8
                for _ in range((v>>12)+3): dst-=1;out[dst]=out[dst+(v&0xfff)+3]
            else: src-=1;dst-=1;out[dst]=out[src]
    return out


code=open(out+'/exefs/code.bin','rb').read()
open(out+'/exefs/code.dec.bin','wb').write(unpack(code) if exh[0xd]&1 else code)
