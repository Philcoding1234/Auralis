from math import cos,sin,radians
from PIL import Image
from .gl import Canvas,gl,F
from .projects import Resources,number,vec,value
from .storage import obj,check
from .formats import texture
from . import shaders as sh

def matrix(x,y,w,h,angle,sw,sh):
    a,b=cos(angle),sin(angle)
    # The first row of glReadPixels is the top scanline in our presenters.
    return [2*w*a/sw,-2*w*b/sh,0,0,-2*h*b/sw,-2*h*a/sh,0,0,0,0,1,0,2*x/sw-1,1-2*y/sh,0,1]

def keyframes(layer,t):
    keys=sorted(layer.get("keys",[]),key=lambda p:p["t"])
    if not keys:
        return layer
    t=t%max(.1,layer.get("duration",10))
    left=max((k for k in keys if k["t"]<=t),key=lambda k:k["t"],default=keys[0])
    right=next((k for k in keys if k["t"]>=t),keys[-1])
    f=(t-left["t"])/max(.0001,right["t"]-left["t"])
    return layer|{k:left[k]+(right[k]-left[k])*f for k in ["x","y","w","h","angle","alpha"] if k in left and k in right}

class Scene:
    def __init__(self,path,info,size,assets="",data=None):
        self.res=Resources(path,assets)
        self.we=info.get("source")=="WE"
        self.data=data if data is not None else obj(path/info["file"])
        self.props=info.get("parameters",{})
        self.issues=[]
        self.loaded=[]
        self.tex={}
        self.meshes={}
        self.bytes=0
        self.layers=[]
        self.gpu=Canvas(*size)
        general=self.data.get("general",{})
        self.parallax=general.get("cameraparallax",False)
        dims=general.get("orthogonalprojection",{}) if self.we else self.data
        self.width=number(dims.get("width"),1920)
        self.height=number(dims.get("height"),1080)
        check(self.width>0 and self.height>0,"Projektionsgröße ungültig")
        self.bg=vec(general.get("clearcolor","0 0 0"))
        layers=self.data.get("objects" if self.we else "layers",[])
        self.byid={o.get("id"):o for o in layers if "id" in o}
        for index,o in enumerate(layers):
            try:
                if self.we:
                    self.load_we(o,index)
                else:
                    self.load_art(o,index)
            except Exception as e:
                self.issues.append(f'{o.get("name",index)} • {e}')
        if not self.layers:
            self.gpu.close()
            raise ValueError("Keine darstellbaren Ebenen. "+" | ".join(self.issues))
        self.issues=list(dict.fromkeys(self.issues))

    def load_texture(self,p):
        if p not in self.tex:
            im,m=texture(p)
            self.bytes+=im.width*im.height*4
            check(self.bytes<=512<<20,"Texturbudget überschritten")
            self.tex[p]=self.gpu.upload(im,m)
            self.loaded.append(f'{p.name} • {m["version"]} • {im.width}×{im.height}')
        return self.tex[p]

    def load_we(self,o,index):
        if not o.get("image"):
            if not any(k in o for k in ("particle","model","sound","text")):
                self.issues.append(f'Objekt {index} ohne Bild')
            return
        model=obj(self.res.find(o["image"]))
        material=obj(self.res.find(model["material"]))
        for i,p in enumerate(material["passes"][:16]):
            name=p.get("shader","genericimage")
            textures=[self.load_texture(self.res.image(x)) for x in p.get("textures",[])[:12]]
            check(textures,"Textur fehlt")
            v,f,props=sh.sources(self.res,name,p.get("combos",{}),self.issues)
            prog=self.gpu.program(v,f,name)
            self.loaded.append(f'{name} • verknüpft')
            self.layers.append((o,model,p,textures,prog,props,index))

    def load_art(self,o,index):
        textures=[]
        if o.get("image"):
            textures=[self.load_texture(self.res.find(o["image"]))]
        if o.get("obj"):
            from . import mesh
            self.meshes[index]=mesh.load(self.res.find(o["obj"]))
            self.loaded.append(o["obj"]+" • OBJ")
            prog=self.gpu.program(sh.PRE+mesh.VERT,sh.PRE+mesh.FRAG,"OBJ")
            self.layers.append((o,{},dict(blending="translucent"),[],prog,{},index))
            return
        frag=o.get("frag") or (sh.GENERIC if textures else sh.ART)
        check(len(frag)<64000,"Shader zu groß")
        prog=self.gpu.program(sh.PRE+sh.VERT,sh.PRE+frag,o.get("name","Ebene"))
        self.layers.append((o,{},dict(blending=o.get("blend","translucent")),textures,prog,{},index))

    def transform(self,o,params,depth=0):
        check(depth<32,"Zyklische Hierarchie")
        x,y=vec(value(o.get("origin",[self.width/2,self.height/2]),params))[:2]
        sx,sy=vec(value(o.get("scale","1 1 1"),params))[:2]
        angle=vec(value(o.get("angles","0 0 0"),params))[2]
        if o.get("parent") in self.byid:
            px,py,ax,ay,r=self.transform(self.byid[o["parent"]],params,depth+1)
            x,y=px+x*ax*cos(r)-y*ay*sin(r),py+x*ax*sin(r)+y*ay*cos(r)
            angle+=r
            sx*=ax
            sy*=ay
        return x,y,sx,sy,angle

    def frame(self,t,opt=None,mouse=(.5,.5),audio=None,only=None):
        opt=opt or {}
        params={k:d.get("value") for k,d in self.props.items() if isinstance(d,dict)}|opt.get("user",{})
        t*=opt.get("speed",1)
        bass,bands=audio or (0,[0]*32)
        bass*=opt.get("gain",1)
        g=self.gpu
        g.begin(self.bg)
        sx=g.w/self.width
        sy=g.h/self.height
        if opt.get("fit")!="stretch":
            sx=sy=(min if opt.get("fit")=="fit" else max)(sx,sy)
        for orig,model,p,tex,program,props,index in self.layers:
            if only is not None and index!=only:
                continue
            o=orig if self.we else keyframes(orig,t)
            if not value(o.get("visible",True),params):
                continue
            c={k:value(v,params) for k,v in p.get("constantshadervalues",{}).items()}
            for k,v in p.get("usershadervalues",{}).items():
                if isinstance(v,str) and v in params:
                    c[k]=params[v]
            for k,v in opt.get("material",{}).get(str(index),{}).items():
                c[k]=v
            if self.we:
                x,y,ax,ay,angle=self.transform(o,params)
                w,h=vec(value(o.get("size",[model.get("width",self.width),model.get("height",self.height)]),params))[:2]
                w*=ax
                h*=ay
                depth=vec(o.get("parallaxDepth","1 1"))[0] if self.parallax else 0
            else:
                x,y=o["x"],self.height-o["y"]
                w,h=o["w"],o["h"]
                angle=-radians(o.get("angle",0))
                depth=o.get("depth",0)
            x=(x-self.width/2)*sx+g.w/2+(mouse[0]-.5)*opt.get("parallax",25)*depth
            y=(y-self.height/2)*sy+g.h/2-(mouse[1]-.5)*opt.get("parallax",25)*depth
            brightness=number(value(o.get("brightness",1),params))*opt.get("brightness",1)
            alpha=number(value(o.get("alpha",1),params))*number(c.get("Alpha",1))
            uniforms=dict(g_ModelViewProjectionMatrix=matrix(x,y,w*sx,h*sy,angle,g.w,g.h),
                g_Time=t,g_PointerPosition=mouse,g_AudioVolume=bass,g_Brightness=brightness,
                g_UserAlpha=alpha,bright=brightness*number(c.get("Bright",1)),opacity=alpha,
                power=number(c.get("Power",1)),tint=vec(value(o.get("color","1 1 1"),params))[:3],
                second=vec(o.get("second","#446aff")),scroll=[number(c.get("Scroll 1 X",0)),number(c.get("Scroll 1 Y",0))],
                count=number(o.get("count",50))*opt.get("particles",1),bass=bass,intensity=opt.get("intensity",1),
                mode=sh.MODES.index(o["mode"]) if o.get("mode") in sh.MODES else 0)
            for k,d in props.items():
                v=c.get(d["material"],d.get("default",0))
                uniforms[k]=vec(v) if isinstance(v,(str,list)) else v
                if k=="g_Brightness":
                    uniforms[k]=number(v,1)*brightness
            if index in self.meshes:
                uniforms.update(spin=o.get("spin",.6),camera=o.get("camera",2.),light=vec(o.get("light","0.4 0.6 1")))
            loc=program.loc("bands")
            if loc>=0:
                gl.glUseProgram(program.id)
                gl.glUniform1fv(loc,32,(F*32)(*[v*opt.get("gain",1) for v in bands]))
            g.draw(program,tex,uniforms,p["blending"] if "blending" in p else "normal",self.meshes.get(index))
        if opt.get("contrast",1)!=1 or opt.get("hue",0) or opt.get("bloom",0):
            post=g.program(sh.PRE+sh.VERT,sh.PRE+sh.POST,"Nachbearbeitung")
            g.draw(post,[g.capture()],dict(g_ModelViewProjectionMatrix=matrix(.5,.5,1,1,0,1,1),
                pixel=[1/g.w,1/g.h],contrast=opt.get("contrast",1),hue=radians(opt.get("hue",0)),
                bloom=opt.get("bloom",0)),"normal")
        return g.pixels()

    def close(self):
        self.gpu.close()
