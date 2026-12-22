"""Small OBJ reader for triangulated, flat-shaded studio objects. No file references."""
import numpy as np
from .storage import read,check

def load(path):
    vertices=[]
    triangles=[]
    for line in read(path,8<<20).decode("utf-8-sig").splitlines():
        bits=line.partition("#")[0].split()
        if not bits:
            continue
        if bits[0]=="v":
            check(len(vertices)<150000 and len(bits)>=4,"OBJ-Punktlimit oder ungültiger Punkt")
            vertices.append([float(x) for x in bits[1:4]])
        elif bits[0]=="f":
            check(4<=len(bits)<=66,"Ungültige Fläche")
            face=[]
            for spec in bits[1:]:
                v=int(spec.split("/")[0])
                check(v and -len(vertices)<=v<=len(vertices),"Ungültiger OBJ-Index")
                face.append(vertices[v-1 if v>0 else v])
            for i in range(2,len(face)):
                triangles.append([face[0],face[i-1],face[i]])
            check(len(triangles)<=150000,"Zu viele Dreiecke")
    check(triangles,"Keine Dreiecke in OBJ")
    xyz=np.array(triangles,dtype=np.float64)
    check(np.isfinite(xyz).all() and np.abs(xyz).max()<1e12,"Ungültige OBJ-Koordinate")
    low=xyz.min(axis=(0,1))
    high=xyz.max(axis=(0,1))
    xyz=(xyz-(low+high)*.5)/max(1e-8,np.linalg.norm(high-low))
    n=np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0])
    n/=np.maximum(1e-10,np.linalg.norm(n,axis=1,keepdims=True))
    return np.ascontiguousarray(np.concatenate([xyz,np.repeat(n[:,None,:],3,axis=1)],axis=2),dtype=np.float32)

VERT="""
attribute vec3 a_Position;
attribute vec3 a_Normal;
uniform mat4 g_ModelViewProjectionMatrix;
uniform float g_Time,spin,camera;
varying vec3 normal;
void main(){
 float a=g_Time*spin;
 mat3 yaw=mat3(cos(a),0.,sin(a),0.,1.,0.,-sin(a),0.,cos(a));
 mat3 tilt=mat3(1.,0.,0.,0.,.94,.342,0.,-.342,.94);
 vec3 p=tilt*yaw*a_Position;
 normal=tilt*yaw*a_Normal;
 float q=max(.25,camera-p.z);
 gl_Position=g_ModelViewProjectionMatrix*vec4(p.xy*camera/q,0.,1.);
 gl_Position.z=-p.z;
}
"""
FRAG="""
uniform vec3 tint,second,light;
uniform float bright,opacity,bass;
varying vec3 normal;
void main(){
 vec3 N=normalize(normal);
 vec3 L=normalize(light);
 float diff=max(0.,dot(N,L));
 float spec=pow(max(0.,dot(N,normalize(L+vec3(0.,0.,1.)))),28.);
 gl_FragColor=vec4((tint*(.16+.86*diff)+second*(spec+.15*bass))*bright,opacity);
}
"""
