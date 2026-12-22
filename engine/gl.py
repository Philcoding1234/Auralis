"""Small desktop GL interface. One EGL pbuffer per renderer, shared shader/texture cache."""
import ctypes as C
from .storage import check

I,U,P,F,S=C.c_int,C.c_uint,C.c_void_p,C.c_float,C.c_char_p
egl=C.CDLL("libEGL.so.1")
gl=C.CDLL("libGL.so.1")

def bind(lib,name,result,*args):
    f=getattr(lib,name)
    f.restype=result
    f.argtypes=args
    return f

for symbol,rest,args in [
 ("GetPlatformDisplay",P,[U,P,P]),("GetDisplay",P,[P]),("Initialize",U,[P,P,P]),("BindAPI",U,[U]),
 ("ChooseConfig",U,[P,P,P,I,P]),("CreateContext",P,[P,P,P,P]),("CreatePbufferSurface",P,[P,P,P]),
 ("MakeCurrent",U,[P,P,P,P]),("DestroySurface",U,[P,P]),("DestroyContext",U,[P,P]),("Terminate",U,[P])]:
    bind(egl,"egl"+symbol,rest,*args)
for symbol,rest,args in [
 ("CreateShader",U,[U]),("ShaderSource",None,[U,I,P,P]),("CompileShader",None,[U]),
 ("GetShaderiv",None,[U,U,P]),("GetShaderInfoLog",None,[U,I,P,P]),("DeleteShader",None,[U]),
 ("CreateProgram",U,[]),("AttachShader",None,[U,U]),("LinkProgram",None,[U]),
 ("GetProgramiv",None,[U,U,P]),("GetProgramInfoLog",None,[U,I,P,P]),("GetString",S,[U]),
 ("GetUniformLocation",I,[U,S]),("BindAttribLocation",None,[U,U,S]),("UseProgram",None,[U]),
 ("Uniform1i",None,[I,I]),("UniformMatrix4fv",None,[I,I,U,P]),("ClearColor",None,[F]*4),
 ("GenTextures",None,[I,P]),("TexImage2D",None,[U,I,I,I,I,I,U,U,P]),
 ("TexSubImage2D",None,[U,I,I,I,I,I,U,U,P]),("VertexAttribPointer",None,[U,I,U,U,I,P]),
 ("ReadPixels",None,[I,I,I,I,U,U,P])]:
    bind(gl,"gl"+symbol,rest,*args)
for length in range(1,5):
    bind(gl,f"glUniform{length}f",None,I,*([F]*length))

def ints(*args):
    return (I*len(args))(*args)

def floats(*args):
    return (F*len(args))(*args)

def verify(handle,shader,label):
    status=I()
    query=gl.glGetShaderiv if shader else gl.glGetProgramiv
    query(handle,0x8B81 if shader else 0x8B82,C.byref(status))
    if not status.value:
        log=C.create_string_buffer(4096)
        (gl.glGetShaderInfoLog if shader else gl.glGetProgramInfoLog)(handle,4096,None,log)
        raise ValueError(f"{label} • {log.value.decode(errors='replace')}")

class Program:
    def __init__(self,vert,frag,label):
        self.id=gl.glCreateProgram()
        self.locations={}
        for code,kind,ext in ((vert,0x8B31,"vert"),(frag,0x8B30,"frag")):
            s=gl.glCreateShader(kind)
            gl.glShaderSource(s,1,C.byref(S(code.encode())),None)
            gl.glCompileShader(s)
            verify(s,True,label+"."+ext)
            gl.glAttachShader(self.id,s)
            gl.glDeleteShader(s)
        gl.glBindAttribLocation(self.id,0,b"a_Position")
        gl.glBindAttribLocation(self.id,1,b"a_TexCoord")
        gl.glBindAttribLocation(self.id,2,b"a_Normal")
        gl.glLinkProgram(self.id)
        verify(self.id,False,label)

    def loc(self,name):
        if name not in self.locations:
            self.locations[name]=gl.glGetUniformLocation(self.id,name.encode())
        return self.locations[name]

    def set(self,name,value):
        pos=self.loc(name)
        if pos<0:
            return
        if isinstance(value,(list,tuple)):
            if len(value)==16:
                gl.glUniformMatrix4fv(pos,1,0,floats(*value))
            elif 0<len(value)<=4:
                getattr(gl,f"glUniform{len(value)}f")(pos,*value)
        else:
            gl.glUniform1f(pos,float(value))

class Canvas:
    def __init__(self,w,h):
        check(0<w<=16384 and 0<h<=16384 and w*h<=34000000,"Ausgabefläche zu groß")
        self.w,self.h=w,h
        d=egl.eglGetPlatformDisplay(0x31DD,None,None)
        if not d or not egl.eglInitialize(d,None,None):
            d=egl.eglGetDisplay(None)
            check(egl.eglInitialize(d,None,None),"Kein EGL-Display")
        self.d=d
        check(egl.eglBindAPI(0x30A2),"Desktop-OpenGL fehlt")
        conf=P()
        count=I()
        attrs=ints(0x3033,1,0x3040,8,0x3024,8,0x3023,8,0x3022,8,0x3021,8,0x3025,16,0x3038)
        check(egl.eglChooseConfig(d,attrs,C.byref(conf),1,C.byref(count)) and count.value,"Keine RGBA-Konfiguration")
        self.surface=egl.eglCreatePbufferSurface(d,conf,ints(0x3057,w,0x3056,h,0x3038))
        self.ctx=egl.eglCreateContext(d,conf,None,None)
        self.use()
        self.device=gl.glGetString(0x1F01).decode()
        self.buffer=C.create_string_buffer(w*h*4)
        self.xy=floats(-.5,-.5,0,.5,-.5,0,-.5,.5,0,.5,.5,0)
        self.uv=floats(0,1,1,1,0,0,1,0)
        for i,arr,n in ((0,self.xy,3),(1,self.uv,2)):
            gl.glEnableVertexAttribArray(i)
            gl.glVertexAttribPointer(i,n,0x1406,0,0,arr)
        gl.glViewport(0,0,w,h)
        self.programs={}
        self.target=None

    def use(self):
        check(self.surface and self.ctx and egl.eglMakeCurrent(self.d,self.surface,self.surface,self.ctx),"EGL-Kontext fehlt")

    def program(self,v,f,name):
        if (v,f) not in self.programs:
            self.programs[v,f]=Program(v,f,name)
        return self.programs[v,f]

    def upload(self,im,meta):
        name=U()
        gl.glGenTextures(1,C.byref(name))
        gl.glBindTexture(3553,name.value)
        for key in (0x2802,0x2803):
            gl.glTexParameteri(3553,key,0x812F if meta.get("clamp") else 0x2901)
        for key in (0x2800,0x2801):
            gl.glTexParameteri(3553,key,0x2600 if meta.get("nearest") else 0x2601)
        gl.glTexImage2D(3553,0,0x1908,im.width,im.height,0,0x1908,0x1401,im.tobytes())
        return name.value

    def begin(self,color):
        self.use()
        gl.glClearColor(*color[:3],1.)
        gl.glClear(0x4100)

    def draw(self,prog,textures,uniforms,blend,mesh=None):
        gl.glUseProgram(prog.id)
        for i,t in enumerate(textures):
            gl.glActiveTexture(0x84C0+i)
            gl.glBindTexture(3553,t)
            gl.glUniform1i(prog.loc("g_Texture"+str(i)),i)
        for k,v in uniforms.items():
            prog.set(k,v)
        if blend in ("normal","disabled","opaque"):
            gl.glDisable(0x0BE2)
        else:
            gl.glEnable(0x0BE2)
            gl.glBlendFuncSeparate(0x0302,1 if blend=="additive" else 0x0303,1,0x0303)
        if mesh is None:
            gl.glDrawArrays(5,0,4)
        else:
            gl.glClear(0x0100)
            gl.glEnable(0x0B71)
            gl.glEnableVertexAttribArray(2)
            gl.glVertexAttribPointer(0,3,0x1406,0,24,P(mesh.ctypes.data))
            gl.glVertexAttribPointer(2,3,0x1406,0,24,P(mesh.ctypes.data+12))
            gl.glDrawArrays(4,0,len(mesh)*3)
            gl.glDisableVertexAttribArray(2)
            gl.glVertexAttribPointer(0,3,0x1406,0,0,self.xy)
            gl.glDisable(0x0B71)

    def capture(self):
        gl.glActiveTexture(0x84C0)
        if self.target is None:
            t=U()
            gl.glGenTextures(1,C.byref(t))
            self.target=t.value
            gl.glBindTexture(3553,t.value)
            gl.glTexParameteri(3553,0x2801,0x2601)
            for k in (0x2802,0x2803):
                gl.glTexParameteri(3553,k,0x812F)
            gl.glCopyTexImage2D(3553,0,0x1908,0,0,self.w,self.h,0)
        else:
            gl.glBindTexture(3553,self.target)
            gl.glCopyTexSubImage2D(3553,0,0,0,0,0,self.w,self.h)
        return self.target

    def pixels(self):
        gl.glReadPixels(0,0,self.w,self.h,0x1908,0x1401,self.buffer)
        return self.buffer.raw

    def close(self):
        egl.eglMakeCurrent(self.d,None,None,None)
        egl.eglDestroyContext(self.d,self.ctx)
        egl.eglDestroySurface(self.d,self.surface)
        egl.eglTerminate(self.d)
