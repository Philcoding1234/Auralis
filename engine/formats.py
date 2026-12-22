"""Little-endian WE readers. No code in the archive is executed."""
import ctypes as C
import io, struct
from PIL import Image
from .storage import Budget, check, copy_bytes, read, obj, MAX_FILES

def uint(f):
    b=f.read(4)
    check(len(b)==4,"Unerwartetes Dateiende")
    return int.from_bytes(b,"little")

def package(src,dst):
    size=src.stat().st_size
    with src.open("rb") as f:
        check(uint(f)==8,"PKG-Kopflänge")
        v=f.read(8).decode("ascii")
        check(v in ("PKGV0001","PKGV0009","PKGV0023"),"Ungeprüfte PKG-Version "+v)
        count=uint(f)
        check(0<count<=MAX_FILES,"PKG-Dateianzahl")
        index=[]
        budget=Budget()
        for _ in range(count):
            n=uint(f)
            check(0<n<=768,"PKG-Namenslänge")
            name=f.read(n).decode("utf8")
            offset,length=uint(f),uint(f)
            index.append((offset,length,budget.add(name,length)))
        base=f.tell()
        end=0
        for offset,length,name in sorted(index):
            check(offset>=end and base+offset+length<=size,"PKG-Bereich ungültig")
            end=offset+length
        for offset,length,name in index:
            if not (dst/name).exists():
                f.seek(base+offset)
                copy_bytes(f,dst/name,length)
        return v

def decompress(data,n):
    check(0<n<=128<<20,"LZ4-Größenlimit")
    out=C.create_string_buffer(n)
    fn=C.CDLL("liblz4.so.1").LZ4_decompress_safe
    fn.argtypes=[C.c_char_p,C.c_void_p,C.c_int,C.c_int]
    check(fn(data,out,len(data),n)==n,"LZ4-Daten beschädigt")
    return out.raw

def picture(src):
    im=Image.open(src,formats=["PNG","JPEG","WEBP","GIF","BMP","AVIF"] if "AVIF" in Image.registered_extensions().values() else ["PNG","JPEG","WEBP","GIF","BMP"])
    check(im.width*im.height<=32000000,"Bild zu groß")
    return im.convert("RGBA")

def texture(path):
    if path.suffix.lower()!=".tex":
        return picture(path),{"version":path.suffix,"clamp":True}
    f=io.BytesIO(read(path,160<<20))
    check(f.read(18)==b"TEXV0005\0TEXI0001\0","Unbekannter TEX-Kopf")
    fmt,flags,tw,th,pw,ph,_=struct.unpack("<7I",f.read(28))
    check(not flags&64 and 0<pw<=tw<=16384 and 0<ph<=th<=16384 and tw*th<=32000000,"TEX-Abmessungen oder LUT nicht unterstützt")
    head=f.read(9)
    check(head in [b"TEXB000%d\0"%i for i in range(1,5)],"TEXB-Version")
    v=int(head[7:8])
    frames=uint(f)
    check(frames==1,"Mehrbild-TEX nicht unterstützt")
    embedded=uint(f) if v>=3 else 0xffffffff
    if v>=4:
        check(uint(f)==0,"Video-TEX nicht unterstützt")
    levels=uint(f)
    check(1<=levels<=20,"Mipmap-Anzahl")
    for level in range(levels):
        w,h=uint(f),uint(f)
        check(0<w<=tw and 0<h<=th,"Ungültige Mipmap")
        packed,raw=(uint(f),uint(f)) if v>=2 else (0,0)
        n=uint(f)
        check(packed in (0,1) and 0<n<=160<<20 and raw<=128<<20,"TEX-Datenlänge")
        data=f.read(n)
        check(len(data)==n,"Abgeschnittene Mipmap")
        if level:
            continue
        if packed:
            data=decompress(data,raw)
        if embedded!=0xffffffff:
            im=picture(io.BytesIO(data))
        elif fmt in (4,6,7):
            bc={4:3,6:2,7:1}[fmt]
            check(len(data)==((w+3)//4)*((h+3)//4)*(8 if bc==1 else 16),"DXT-Länge")
            im=Image.frombytes("RGBA",(w,h),data,"bcn",(bc,"DXT"+str({1:1,2:3,3:5}[bc])))
        elif fmt==0:
            im=Image.frombytes("RGBA",(w,h),data)
        elif fmt in (8,9):
            zero=Image.new("L",(w,h))
            r=Image.frombytes("L",(w,h),data[::2] if fmt==8 else data)
            g=Image.frombytes("L",(w,h),data[1::2]) if fmt==8 else zero
            im=Image.merge("RGBA",(r,g,zero,Image.new("L",(w,h),255)))
        else:
            raise ValueError(f"TEX-Format {fmt} nicht unterstützt")
    check(im.width>=pw and im.height>=ph,"TEX-Nutzfläche unvollständig")
    side=path.with_suffix(".tex-json")
    cfg=obj(side) if side.exists() else {}
    return im.crop((0,0,pw,ph)),dict(version=f"TEXV0005/TEXI0001/TEXB000{v}",fmt=fmt,
        clamp=bool(cfg.get("clampuvs",flags&2)),nearest=bool(cfg.get("nointerpolation",flags&1)),levels=levels)
