import * as T from 'three'
import {OrbitControls} from './OrbitControls.js'
const $=id=>document.getElementById(id), host=$('viewport')
const scene=new T.Scene(), camera=new T.OrthographicCamera(-1,1,1,-1,.01,100000)
camera.up.set(0,0,1)
const renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
renderer.setPixelRatio(Math.min(devicePixelRatio,2))
host.append(renderer.domElement)
const controls=new OrbitControls(camera,renderer.domElement)
controls.screenSpacePanning=true
const mesh=new T.Mesh(new T.BufferGeometry(),new T.ShaderMaterial({
vertexShader:`varying vec3 n; varying vec3 p;
void main(){ n=normalMatrix*normal;p=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
fragmentShader:`varying vec3 n; varying vec3 p;
void main(){
 vec3 N=normalize(n);
 float f=0.53+0.26*N.y+0.06*N.z-0.12*N.x;
 f+=0.19*pow(max(0.,dot(N,normalize(vec3(-.58,.78,.48)))),8.);
 f+=0.24*pow(max(0.,dot(N,normalize(vec3(.88,-.24,.53)))),15.);
 f+=0.16*pow(max(0.,dot(N,normalize(vec3(-.79,-.4,.43)))),24.);
 f-=0.17*pow(max(0.,dot(N,normalize(vec3(-.16,-.6,.85)))),7.);
 f+=0.09*pow(1.-abs(N.z),3.);
 gl_FragColor=vec4(vec3(f*.94-.045,f+.005,f*1.05+.04),1.);
}`,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
const edges=new T.LineSegments(new T.BufferGeometry(),new T.LineBasicMaterial({color:0x233952,transparent:true,opacity:.72}))
const cv=document.createElement('canvas');cv.width=cv.height=256
const ctx=cv.getContext('2d'),g=ctx.createRadialGradient(128,128,10,128,128,128)
g.addColorStop(0,'#23395465');g.addColorStop(.62,'#23395440');g.addColorStop(1,'#23395400')
ctx.fillStyle=g;ctx.fillRect(0,0,256,256)
const shadow=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({map:new T.CanvasTexture(cv),transparent:true,depthWrite:false}))
scene.add(mesh,edges,shadow)
let size=100,mode=0,extent=100,hasModel=false
shadow.visible=false
const origin=new T.Vector3(),center=new T.Vector3()
function paint(){
 renderer.render(scene,camera)
 const q=camera.quaternion.clone().invert()
 $('axis').innerHTML='<svg width="76" height="76" viewBox="-38 -38 76 76">'+['#e0525d','#22aa73','#3478fa'].map((color,i)=>{
 const v=new T.Vector3().setComponent(i,1).applyQuaternion(q)
 return `<g fill="${color}"><path d="M0 0L${v.x*24} ${-v.y*24}" stroke="${color}" stroke-width="2"/><text x="${v.x*32}" y="${-v.y*32+4}" text-anchor="middle" font-size="11" font-weight="600">${'XYZ'[i]}</text></g>`
 }).join('')+'</svg>'
}
function resize(){
 const w=host.clientWidth||1,h=host.clientHeight||1,a=w/h
 const s=size*.65*Math.max(1,1/a)
 Object.assign(camera,{left:-a*s,right:a*s,top:s,bottom:-s})
 renderer.setSize(w,h);camera.updateProjectionMatrix();paint()
}
new ResizeObserver(resize).observe(host)
controls.addEventListener('change',paint)
export function view(name='等轴测'){
 size=extent
 origin.copy(center)
 mesh.position.copy(origin).negate()
 edges.position.copy(mesh.position)
 shadow.position.x=shadow.position.y=0
 shadow.position.z=-shadow.userData.depth||0
 const dirs={'等轴测':[1,-1.45,1.28],'俯视图':[0,-.0001,1],'正视图':[0,-1,0],'右视图':[1,0,0],'仰视图':[0,-.0001,-1]}
 camera.position.set(...dirs[name]).normalize().multiplyScalar(12000)
 controls.target.set(0,0,0);camera.zoom=1;controls.update();resize()
 $('views').firstChild.nodeValue=name
}
view()
export function clearView(){
 hasModel=false
 for(const object of [mesh,edges]){
   object.geometry.dispose()
   object.geometry=new T.BufferGeometry()
 }
 shadow.visible=false
 center.set(0,0,0);extent=100
 view()
}
export function display(d,reset){
 hasModel=true
 shadow.visible=mode!==1
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.Float32BufferAttribute(d.points.flat(),3))
 geo.setIndex(d.faces.flat());geo.computeVertexNormals();geo.computeBoundingBox()
 const c=geo.boundingBox.getCenter(new T.Vector3())
 const seg=[]
 for(const line of d.lines)for(let i=1;i<line.length;i++)seg.push(...line[i-1],...line[i])
 const wire=new T.BufferGeometry()
 wire.setAttribute('position',new T.Float32BufferAttribute(seg,3))
 center.copy(c)
 extent=Math.max(...d.size,1)
 const reframe=reset||extent>size*1.5||extent<size*.28||origin.distanceTo(c)>size*.58
 if(reframe){origin.copy(c);size=extent}
 for(const [o,b] of [[mesh,geo],[edges,wire]]){o.geometry.dispose();o.geometry=b;o.position.copy(origin).negate()}
 shadow.scale.set(d.size[0]*1.48,d.size[1]*1.48,1)
 shadow.userData.depth=d.size[2]/2+extent*.028
 shadow.position.copy(c).sub(origin)
 shadow.position.z-=shadow.userData.depth
 reset?view():resize()
}
const tools=[['box','着色与边线'],['box-select','线框'],['circle','仅着色'],null,['zoom-in','放大'],['zoom-out','缩小'],['scan','适应窗口'],null,['camera','保存视图 PNG']]
tools.forEach((t,i)=>{
 const b=document.createElement(t?'button':'span')
 $('tools').append(b)
 if(!t){b.className='sep';return}
 b.innerHTML='<i data-lucide="'+t[0]+'"></i>';b.title=t[1]
 if(i===0)b.className='active'
 b.onclick=()=>{
 if(i<=2){$('tools').children[mode].className='';mode=i;b.className='active';mesh.visible=i!==1;shadow.visible=hasModel&&i!==1;edges.visible=i!==2}
 if(i===4||i===5){camera.zoom*=i===4?1.22:1/1.22;camera.updateProjectionMatrix()}
 if(i===6)view()
 if(i===8){paint();const a=document.createElement('a');a.href=renderer.domElement.toDataURL();a.download='MechCAD.png';a.click()}
 paint()
 }
})
