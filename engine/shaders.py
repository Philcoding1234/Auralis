import re,json
from .storage import read,check

PRE="""#version 330 compatibility
#define mul(a,b) ((b)*(a))
#define frac fract
#define lerp mix
#define saturate(a) clamp(a,0.0,1.0)
#define texSample2D texture2D
#define atan2 atan
"""
VERT="""
attribute vec3 a_Position;
attribute vec2 a_TexCoord;
uniform mat4 g_ModelViewProjectionMatrix;
varying vec2 v_TexCoord;
void main(){
    gl_Position=g_ModelViewProjectionMatrix*vec4(a_Position,1.);
    v_TexCoord=a_TexCoord;
}
"""
GENERIC="""
varying vec2 v_TexCoord;
uniform sampler2D g_Texture0;
uniform float g_Time, bright, opacity, power;
uniform vec3 tint;
uniform vec2 scroll;
void main(){
    vec4 c=texture2D(g_Texture0,v_TexCoord+g_Time*scroll);
    gl_FragColor=vec4(pow(max(c.rgb,vec3(0)),vec3(power))*tint*bright,c.a*opacity);
}
"""
# Shapes, gradient, particle field, audio bars. All coordinates in local UV.
ART="""
varying vec2 v_TexCoord;
uniform float g_Time, opacity, bright, count, bass, mode, intensity;
uniform vec3 tint, second;
uniform vec2 g_PointerPosition;
uniform float bands[32];
float hash(vec2 p){return fract(sin(dot(p,vec2(65.552,12.121)))*4313.43);}
void main(){
 vec2 uv=v_TexCoord;
 float t=g_Time;
 vec3 c=tint;
 float a=1.;
 if(mode<0.5){
    float k=uv.y+.16*sin(uv.x*4.+t*.32)+.06*cos(uv.x*9.-t*.21);
    c=mix(tint,second,smoothstep(-.05,1.05,k));
 }else if(mode<1.5){
    float r=length(uv-.5);
    a=1.-smoothstep(.48,.5,r);
 }else if(mode<2.5){
    float r=length(uv-.5);
    a=pow(max(0.,1.-r*2.),2.);
 }else if(mode<5.5){
    a=0.;
    for(int i=1;i<=3;i++){
      float z=float(i);
      vec2 p=uv*vec2(1.7,1.)*sqrt(count)*z;
      p.y-=(mode<3.5?1.1:(mode<4.5?10.:-1.6))*t*z;
      p.x+=sin(p.y*.2+t*.6)*.3;
      vec2 h=floor(p);
      vec2 d=fract(p)-.2-.6*vec2(hash(h),hash(h+.17));
      if(mode<4.5 && mode>3.5) d*=vec2(2.5,.18);
      a+=1.-smoothstep(.02,.07+.03*bass,length(d));
    }
 }else if(mode<6.5){
    float x=uv.x*32.;
    a=step(1.-uv.y,bands[clamp(int(x),0,31)]+.015)*step(fract(x),.8);
    c=mix(second,tint,uv.y);
 }else{
    float y=uv.y+.12*sin(uv.x*5.+t*.4)+.04*sin(uv.x*15.-t*.67);
    float v=.08/(abs(y-.5)+.07);
    c=mix(tint,second,uv.x);
    a=v*(.6+.4*sin(uv.x*7.+t*.6));
 }
 gl_FragColor=vec4(c*bright*(1.+bass*intensity),clamp(a*opacity,0.,1.));
}
"""
MODES=["Verlauf","Kreis","Glühen","Schnee","Regen","Funken","Spektrum","Polarlicht"]

def expand(res,code,issues,stack=(),budget=None):
    if budget is None:
        budget=[0]
    budget[0]+=len(code)
    check(len(stack)<12 and budget[0]<512000,"Shader-Include-Limit")
    def include(m):
        name=m.group(1)
        check(name not in stack,"Zyklisches Include "+name)
        if name in ("common_fragment.h","common_vertex.h","common.h"):
            issues.append("Kompatibilitätsmakros für "+name)
            return ""
        p=res.find("shaders/"+name,name)
        return expand(res,read(p,128000).decode("utf-8-sig"),issues,stack+(name,),budget)
    code=re.sub(r'(?m)^\s*#\s*version[^\n]*','',code)
    return re.sub(r'(?m)^[ \t]*#\s*include\s*["<]([^">]+)[">]',include,code)

def sources(res,name,combos,issues):
    prefix=PRE
    for k,v in combos.items():
        check(re.fullmatch(r"[a-zA-Z_]\w*",k) and abs(int(v))<65536,"Ungültige Shader-Kombination")
        prefix+=f"#define {k} {int(v)}\n"
    try:
        vs,fs=[res.find("shaders/"+name+suffix) for suffix in (".vert",".frag")]
    except FileNotFoundError:
        if name.lower().startswith("genericimage"):
            issues.append("Interner Standardshader für "+name)
            return PRE+VERT,PRE+GENERIC,{}
        raise
    vert,frag=[expand(res,read(p,128000).decode("utf-8-sig"),issues) for p in (vs,fs)]
    props={}
    for key,meta in re.findall(r'uniform\s+\w+\s+(\w+)\s*;\s*//\s*(\{[^\n]+\})',vert+"\n"+frag):
        try:
            d=json.loads(meta)
            if "material" in d:
                props[key]=d
        except ValueError:
            issues.append("Ungültige Uniform-Metadaten "+key)
    return prefix+vert,prefix+frag,props

POST="""
varying vec2 v_TexCoord;
uniform sampler2D g_Texture0;
uniform float contrast,hue,bloom;
uniform vec2 pixel;
void main(){
 vec2 uv=v_TexCoord;
 vec3 c=texture2D(g_Texture0,uv).rgb;
 if(bloom>0.){
   vec3 glow=vec3(0.);
   for(int i=-2;i<=2;i++)
    for(int j=-2;j<=2;j++){
      vec3 s=texture2D(g_Texture0,uv+vec2(i,j)*pixel*3.).rgb;
      glow+=max(s-.62,vec3(0.));
    }
   c+=glow*bloom/25.;
 }
 vec3 k=normalize(vec3(1.));
 c=c*cos(hue)+cross(k,c)*sin(hue)+k*dot(k,c)*(1.-cos(hue));
 gl_FragColor=vec4((c-.5)*contrast+.5,1.);
}
"""
