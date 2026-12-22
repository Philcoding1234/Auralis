"""Original, editable shader projects. Never include third-party assets."""
from .storage import Path,dump,install,get,put

SKY="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
uniform vec2 g_PointerPosition;
float rand(vec2 p){return fract(sin(dot(p,vec2(13.811,71.234)))*54127.41);}
float n(float x){return mix(rand(vec2(floor(x))),rand(vec2(1.+floor(x))),smoothstep(0.,1.,fract(x)));}
void main(){
 vec2 p=v_TexCoord; float t=g_Time*.2;
 vec3 c=mix(tint,second,smoothstep(.03,.81,p.y));
 vec2 q=(p-vec2(.65,.39))*vec2(1.777,1.);
 float r=length(q);
 c+=vec3(1.,.54,.24)*.27*exp(-r*4.);
 c=mix(c,vec3(1.,.92,.74),1.-smoothstep(.134,.136,r-.015*bass));
 c+=step(.997,rand(floor(p*vec2(400.,225.))))*.56*(1.-p.y);
 for(int j=0;j<6;j++){
   float z=float(j);
   float x=p.x*3.+z*8.+t*.04+g_PointerPosition.x*.05*z;
   float peak=.43+z*.073+.13*n(x)+.065*n(x*3.)+.026*n(x*9.)+.012*n(x*30.)+.005*n(x*90.);
   vec3 col=mix(tint*.24,second,.65-.12*z);
   c=mix(c,col,smoothstep(peak,peak+.004,p.y));
 }
 gl_FragColor=vec4(c*bright,opacity);
}
"""
WAVE="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
void main(){
 vec2 p=v_TexCoord-.5;
 float t=g_Time*.25;
 vec3 c=tint*.08;
 for(int i=1;i<34;i++){
  float n=float(i)/34.;
  float y=p.y+.15*sin(p.x*6.+t+n*3.)+.18*cos(p.x*3.-t+n*2.)+.4*(n-.5);
  float l=.0017/(.002+abs(y));
  c+=mix(tint,second,n)*l*(.54+bass);
 }
 gl_FragColor=vec4(c*bright,opacity);
}
"""
SPACE="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
float noise(vec2 p){return fract(sin(dot(p,vec2(44.78,92.17)))*41224.31);}
void main(){
 vec2 uv=v_TexCoord;
 vec2 p=(uv-.5)*vec2(1.78,1.);
 float t=g_Time*.14;
 vec3 c=tint*.14;
 c+=step(.996,noise(floor((p+vec2(.001*t,0.))*270.)))*(.6+.4*sin(90.*p.y+t));
 float r=length(p)-.264-.015*bass;
 vec2 q=mat2(.94,.34,-.34,.94)*p;
 float d=length(q*vec2(1.,4.));
 c+=second*.11*exp(-abs(r)*12.);
 if(r<0.){
   vec3 N=vec3(p/.28,sqrt(max(0.,1.-dot(p,p)/.0784)));
   float k=max(0.,dot(N,normalize(vec3(.7,-.8,-.25))));
   c=mix(tint*.12,second,pow(k,.65))+.12*second*k*sin(90.*q.y+sin(q.x*24.+t));
 }
 if((r>=0. || q.y>0.) && d>.36 && d<.72){
   c=mix(c,mix(tint,second,smoothstep(.36,.72,d)),.47+.21*cos(140.*d+t)+.14*sin(340.*d));
 }
 gl_FragColor=vec4(c*bright,opacity);
}
"""
AURORA="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
void main(){
 vec2 uv=v_TexCoord;
 float t=g_Time*.3;
 vec3 c=tint*(.24+.8*uv.y);
 for(int i=1;i<=5;i++){
    float z=float(i)*.07;
    float y=uv.y-.30+.22*sin(t*.4+uv.x*4.+z*3.)+.09*cos(-t+uv.x*11.+z);
    float ray=.48+.45*sin(uv.x*80.+cos(uv.x*20.+t)*4.+z+t)+.07*sin(uv.x*251.);
    float k=exp(-abs(y)*8.)*(.60+.40*ray)*.38;
    c+=mix(second,vec3(.5,.32,.95),uv.x)*k;
 }
 float h=uv.y-.92+.1*sin(uv.x*5.)+.05*cos(uv.x*19.)+.017*sin(uv.x*91.);
 c=mix(c,tint*.15,smoothstep(.0,.004,h));
 gl_FragColor=vec4(c*bright,opacity);
}
"""
TUNNEL="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
void main(){
 vec2 q=(v_TexCoord-.5)*vec2(1.777,1.);
 float r=length(q);
 float angle=atan(q.y,q.x);
 vec3 c=tint*.06;
 for(int i=1;i<19;i++){
    float j=float(i);
    float x=angle+j*.17+g_Time*.24;
    float edge=.052+j*.036+.04*sin(x*3.)+.022*sin(5.*x);
    float dist=abs(edge-r-.05*bass);
    c+=mix(tint,second,j/19.)*.0025/(.002+dist);
 }
 gl_FragColor=vec4(c*bright,opacity);
}
"""
DUNES="""
varying vec2 v_TexCoord;
uniform float g_Time,bright,opacity,bass;
uniform vec3 tint,second;
void main(){
 vec2 uv=v_TexCoord;
 float t=g_Time*.3;
 vec3 c=mix(tint,second,uv.y);
 float r=length((uv-vec2(.31,.44))*vec2(1.78,1.));
 c+=vec3(.5,.5,.4)*exp(-r*4.);
 if(r<.19) c=vec3(.96,.91,.72);
 for(int i=0;i<8;i++){
   float z=float(i);
   float y=uv.y-.44-z*.07+.12*sin(uv.x*4.5+z*2.+t*.25)+.04*cos(9.*uv.x-z*1.6+t*.36);
   vec3 col=mix(second,tint*.2,z/8.);
   c=mix(c,col*(.52+.48*exp(-y*12.)),smoothstep(.0,.004,y));
 }
 gl_FragColor=vec4(c*bright,opacity);
}
"""
SAMPLES=[
 ("Abendgrat","Landschaft","#47255f","#ff9858",SKY),
 ("Stromlinien","Abstrakt","#16f5cf","#5456ff",WAVE),
 ("Umlaufbahn","Weltraum","#7667ef","#ffb5ab",SPACE),
 ("Fjord","Landschaft","#122964","#55e3c2",AURORA),
 ("Infrarot","Abstrakt","#eb356b","#ffc170",TUNNEL),
 ("Dünen","Landschaft","#542763","#ff7b51",DUNES)]

def layer(mode="Verlauf"):
    return dict(name=mode,mode=mode,x=960,y=540,w=1920,h=1080,angle=0,alpha=1,
          depth=0,count=60,color="#253076",second="#7e56ef",keys=[])

def write_project(path,title,layers,tags="Studio",author="Lokal",license="Unbekannt"):
    dump(path/"auralis.json",dict(format=1,name=title,author=author,type="scene",version="1.0",tags=tags,
                              file="scene.json",license=license,preview="preview.jpg" if (path/"preview.jpg").exists() else ""))
    dump(path/"scene.json",dict(width=1920,height=1080,layers=layers))

def seed():
    if not get("examples"):
        for p in sorted((Path(__file__).resolve().parents[1]/"examples").glob("*/auralis.json"),reverse=True):
            install(p.parent)
        put("examples",True)

if __name__=="__main__":
    from .scene import Scene
    from PIL import Image
    from .storage import obj
    for i,(name,tag,a,b,frag) in enumerate(SAMPLES):
        p=Path("examples")/str(i)
        p.mkdir(exist_ok=True,parents=True)
        layers=[layer()|dict(frag=frag,color=a,second=b,name=name)]
        if i==3:
            layers.append(layer("Schnee")|dict(color="#ffffff",alpha=.7,count=22))
        write_project(p,name,layers,tag,"Auralis","GPL-3.0")
        s=Scene(p,obj(p/"auralis.json"),(640,360))
        Image.frombytes("RGBA",(640,360),s.frame(0)).convert("RGB").save(p/"preview.jpg",quality=92)
        s.close()
        write_project(p,name,layers,tag,"Auralis","GPL-3.0")
