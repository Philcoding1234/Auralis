import os,tempfile,unittest,struct,zipfile,subprocess,socket,threading,time
from pathlib import Path
import numpy as np
from PIL import Image
TMP=tempfile.TemporaryDirectory()
BASE=Path(TMP.name)
os.environ.update(AURALIS_HOME=str(BASE/"data"),XDG_RUNTIME_DIR=str(BASE),AURALIS_TEST_SCREEN="1",
                  QT_QPA_PLATFORM="offscreen",LP_NUM_THREADS="3")
from engine.storage import setup,install,item,items,export,put,get,dump,unpack,edit,remove
from engine.scene import Scene,keyframes
from engine.formats import texture,package,picture
from engine.service import Service,MAIN,options
from engine.media import Video,Spectrum
from engine.screens import span
import json

def u(n):
    return struct.pack("<I",n)

def create_pkg(path,entries):
    table=bytearray(u(8)+b"PKGV0009"+u(len(entries)))
    payload=bytearray()
    for name,data in entries:
        table+=u(len(name))+name+u(len(payload))+u(len(data))
        payload+=data
    path.write_bytes(table+payload)

def make_video(p):
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=160x90:r=15:d=1",
                  "-c:v","libx264","-threads","2",str(p)],check=True)

def mock_scene(path):
    (path/"materials").mkdir(parents=True)
    (path/"models").mkdir()
    Image.new("RGBA",(64,64),"orange").save(path/"materials/test.png")
    dump(path/"project.json",dict(title="Kontrolle",type="scene",file="scene.json",general=dict(properties=dict(
        show=dict(type="bool",value=True)))))
    dump(path/"scene.json",dict(general=dict(orthogonalprojection=dict(width=160,height=90)),
        objects=[dict(image="models/box.json",id=3,origin="80 45 0",visible=dict(user="show",value=True))]))
    dump(path/"models/box.json",dict(material="materials/test.json",width=64,height=64))
    dump(path/"materials/test.json",dict(passes=[dict(shader="genericimage",textures=["test"])]))

class Tests(unittest.TestCase):
    def setUp(self):
        setup()
        self.p=Path(tempfile.mkdtemp(dir=BASE))
        put("assign",{})

    def test_traversal(self):
        for name in ("../escape","/absolute",r"..\win","a/../b","C:/dir/file"):
            with zipfile.ZipFile(self.p/"bad.zip","w") as z:
                z.writestr(name,b"bad")
            with self.assertRaises(ValueError):
                install(self.p/"bad.zip")
        self.assertFalse((BASE/"escape").exists())

    def test_symlinks(self):
        (self.p/"link").symlink_to("/etc/hosts")
        with self.assertRaises(ValueError):
            install(self.p)
        with zipfile.ZipFile(self.p/"bad.zip","w") as z:
            link=zipfile.ZipInfo("link")
            link.external_attr=0o120777<<16
            z.writestr(link,"elsewhere")
        with self.assertRaises(ValueError):
            install(self.p/"bad.zip")

    def test_pkg(self):
        path=self.p/"scene.pkg"
        create_pkg(path,[(b"a/b",b"123"),(b"c",b"456")])
        self.assertEqual(package(path,self.p),"PKGV0009")
        self.assertEqual((self.p/"c").read_bytes(),b"456")
        create_pkg(path,[(b"../outside",b"bad")])
        with self.assertRaises(ValueError):
            package(path,self.p)
        create_pkg(path,[(b"x",b"bad")])
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            package(path,self.p)
        self.assertFalse((self.p/"x").exists())

    def test_packed_scene(self):
        mock_scene(self.p)
        p=self.p/"scene.json"
        create_pkg(self.p/"scene.pkg",[(b"scene.json",p.read_bytes())])
        p.unlink()
        r,i,d=item(install(self.p))
        self.assertIn("PKGV0009",i["versions"])
        self.assertFalse(p.exists())
        s=Scene(d,i,(160,90))
        self.assertNotEqual(s.frame(0),s.frame(0,dict(user=dict(show=False))))
        s.close()

    def test_tex(self):
        path=self.p/"test.tex"
        path.write_bytes(b"TEXV0005\0TEXI0001\0"+struct.pack("<7I",0,2,2,2,1,1,0)+b"TEXB0001\0"+
                         u(1)+u(1)+u(2)+u(2)+u(16)+bytes(range(16)))
        im,m=texture(path)
        self.assertEqual(im.size,(1,1))
        self.assertEqual(im.getpixel((0,0)),(0,1,2,3))
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            texture(path)

    def test_roundtrip(self):
        mock_scene(self.p)
        uid=install(self.p/"project.json")
        edit(uid,title="Neuer Titel",fav=1)
        export(uid,self.p/"export.aur")
        copy=install(self.p/"export.aur")
        self.assertEqual(item(copy)[0]["title"],"Neuer Titel")
        self.assertEqual(item(copy)[1]["source"],"WE")
        remove(uid)
        self.assertTrue((self.p/"project.json").is_file())
        self.assertTrue(item(copy)[2].is_dir())

    def test_unknown(self):
        dump(self.p/"project.json",dict(title="App",type="application",file="example.exe"))
        i=item(install(self.p))[1]
        self.assertFalse(i["ready"])
        self.assertTrue(i["issues"])

    def test_bad_shader(self):
        mock_scene(self.p)
        folder=self.p/"shaders"
        folder.mkdir()
        for ext in (".vert",".frag"):
            (folder/("genericimage"+ext)).write_text("deliberate syntax error;")
        uid=install(self.p)
        result=subprocess.run([str(MAIN),"check",uid],capture_output=True,timeout=10)
        self.assertNotEqual(result.returncode,0)
        self.assertIn("genericimage.vert",str(json.loads(result.stdout)["issues"]))

    def test_shader_and_post(self):
        uid=install(MAIN.parent/"examples/0")
        _,i,p=item(uid)
        s=Scene(p,i,(256,144))
        frame=s.frame(.25)
        self.assertNotEqual(frame,s.frame(1))
        self.assertNotEqual(frame,s.frame(.25,dict(hue=90,bloom=.5)))
        self.assertEqual(frame,s.frame(.25,dict(hue=360)))
        s.close()

    def test_obj(self):
        from engine.examples import layer,write_project
        (self.p/"shape.obj").write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
        write_project(self.p,"Modell",[layer()|dict(obj="shape.obj")])
        _,info,path=item(install(self.p))
        s=Scene(path,info,(256,144))
        self.assertNotEqual(s.frame(0),s.frame(.8))
        s.close()

    def test_fft(self):
        fft=Spectrum()
        pcm=(np.sin(np.arange(2048)*2*np.pi*86/44100)*26000).astype("<i2").tobytes()
        bass,bands=fft.analyze(pcm)
        self.assertGreater(bass,.4)
        self.assertEqual(fft.beat,1.)
        self.assertGreater(bands[1],bands[-1])
        self.assertEqual(len(bands),32)

    def test_keyframes(self):
        layer=dict(keys=[dict(t=0,x=0),dict(t=4,x=40)])
        self.assertEqual(keyframes(layer,12)["x"],20)

    def test_video_we_and_loop(self):
        make_video(self.p/"clip.mp4")
        dump(self.p/"project.json",dict(type="video",file="clip.mp4",title="Testfilm"))
        _,info,path=item(install(self.p))
        self.assertEqual(info["type"],"video")
        v=Video(path/info["file"],(160,90),{},15)
        try:
            frames=[v.frame() for _ in range(32)]
            self.assertGreater(len(set(frames)),10)
            self.assertEqual(frames[0],frames[15])
            self.assertEqual(frames[1],frames[31])
        finally:
            v.close()

    def test_monitor_and_params(self):
        m=span([dict(x=-1920,y=0,w=1920,h=1080),dict(x=0,y=-400,w=1080,h=1920)])
        self.assertEqual((m["x"],m["y"],m["w"],m["h"]),(-1920,-400,3000,1920))
        put("opt/a/*",dict(speed=1.5))
        put("opt/a/DP-1",dict(speed=2))
        self.assertEqual(options("a","DP-1")["speed"],2)
        self.assertEqual(options("a","DP-2")["speed"],1.5)

    def test_ipc(self):
        s=Service()
        for action in ("status","incorrect"):
            client,server=socket.socketpair()
            with client:
                client.sendall(json.dumps(dict(action=action)).encode()+b"\n")
                s.handle(server)
                r=json.loads(client.recv(8192))
                self.assertIn("error" if action=="incorrect" else "jobs",r)

    def test_supervisor(self):
        uid=install(MAIN.parent/"examples/0")
        s=Service()
        s.sync(True)
        try:
            s.request("apply",uid=uid)
            time.sleep(.8)
            p=s.jobs["Test"]["p"]
            self.assertIsNone(p.poll())
            self.assertTrue(s.request("pause")["paused"])
            self.assertFalse(s.request("pause")["paused"])
            p.kill()
            p.wait(timeout=4)
            s.sync()
            time.sleep(1.15)
            s.sync()
            time.sleep(.7)
            p2=s.jobs["Test"]["p"]
            self.assertNotEqual(p.pid,p2.pid)
            self.assertIsNone(p2.poll())
            self.assertEqual(s.jobs["Test"]["retries"],1)
        finally:
            s.request("stop")
        self.assertFalse(s.jobs)

    @unittest.skipUnless(os.getenv("BEACH_ZIP"),"BEACH_ZIP nicht gesetzt")
    def test_beach(self):
        uid=install(os.environ["BEACH_ZIP"])
        _,i,p=item(uid)
        self.assertEqual(i["type"],"scene")
        tex=list(p.glob("materials/*.tex"))
        self.assertEqual(len(tex),5)
        for f in tex:
            im,m=texture(f)
            self.assertEqual(m["version"],"TEXV0005/TEXI0001/TEXB0003")
            diff=np.abs(np.asarray(im,dtype=float)-np.asarray(picture(f.with_suffix(".png"))))
            self.assertLess(float(diff.mean()),3)
            if m["fmt"]==0:
                self.assertEqual(float(diff.max()),0)
        s=Scene(p,i,(640,360))
        try:
            self.assertEqual(len(s.layers),3)
            self.assertIn("flowimage • verknüpft",s.loaded)
            self.assertIn("swayimage • verknüpft",s.loaded)
            for n in range(3):
                self.assertNotEqual(s.frame(0,only=n),s.frame(1.2,only=n))
            self.assertEqual(s.frame(0,only=0),s.frame(2,dict(material={"0":{"Speed":0}}),only=0))
            self.assertNotEqual(s.frame(2),s.frame(2,dict(material={"2":{"Amount":0}})))
        finally:
            s.close()

if __name__=="__main__":
    unittest.main()
