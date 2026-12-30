import type {MixedConstraint,MixedEntity,MixedPointRef,MixedProfile,Point} from '../models/parametric';

// Draft and display helpers only. The backend remains the geometry/constraint authority.
export const copyProfile=(p:MixedProfile):MixedProfile=>JSON.parse(JSON.stringify(p));
export const loops=(p:MixedProfile)=>[p.entities,...(p.holes??[])];
export const entities=(p:MixedProfile)=>loops(p).flat();
const rad=Math.PI/180;
export const polar=(center:Point,r:number,a:number):Point=>[center[0]+r*Math.cos(a*rad),center[1]+r*Math.sin(a*rad)];
export function pointOf(e:MixedEntity,p:MixedPointRef['point']):Point {
 if(e.kind==='segment'&&p!=='center')return e[p];
 if(e.kind!=='segment'&&p==='center')return e.center;
 if(e.kind==='arc'&&p!=='center')return polar(e.center,e.radius,e.start_angle+(p==='end'?e.sweep:0));
 throw Error('Punto incompatibile con entità');
}
export const pointNames=(e:MixedEntity):MixedPointRef['point'][]=>e.kind==='segment'?['start','end']:e.kind==='circle'?['center']:['start','end','center'];
const d=(a:Point,b:Point)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const valid=(p:Point)=>p.every(x=>Number.isFinite(x)&&Math.abs(x)<=10000);
const angle=(c:Point,p:Point)=>Math.atan2(p[1]-c[1],p[0]-c[0])/rad;
const norm=(a:number)=>(a%360+360)%360;
export type Tool='segment'|'arc'|'circle';
export function fromClicks(kind:Tool,id:string,p:Point[]):MixedEntity {
 if(p.length!==(kind==='arc'?3:2)||!p.every(valid))throw Error('Punti non validi');
 const [a,b,c]=p;
 if(d(a,b)<.001)throw Error('Punti troppo vicini');
 if(kind==='segment')return {kind,id,start:a,end:b};
 if(kind==='circle'){const radius=d(a,b);if(radius>10000)throw Error('Raggio fuori dai limiti');return {kind,id,center:a,radius};}
 // Three points: start, intermediate, end. Use translated coordinates for stability.
 const x=b[0]-a[0],y=b[1]-a[1],u=c[0]-a[0],v=c[1]-a[1];
 const det=2*(x*v-y*u),scale=Math.max(x*x+y*y,u*u+v*v);
 if(d(a,c)<.001||d(b,c)<.001||Math.abs(det)<1e-10*scale)throw Error('Arco: tre punti distinti non allineati');
 const center:Point=[a[0]+(v*(x*x+y*y)-y*(u*u+v*v))/det,a[1]+(x*(u*u+v*v)-u*(x*x+y*y))/det];
 const radius=d(center,a),start_angle=angle(center,a),end=norm(angle(center,c)-start_angle),mid=norm(angle(center,b)-start_angle);
 const sweep=mid<end?end:end-360;
 if(!valid(center)||!Number.isFinite(radius)||radius<.001||radius>10000||Math.abs(sweep)<.01||Math.abs(sweep)>359.99)throw Error('Arco fuori dai limiti');
 return {kind,id,center,radius,start_angle,sweep};
}
export function nextId(p:MixedProfile):string {const used=new Set(entities(p).map(e=>e.id));let n=1;while(used.has(`e${n}`))n++;return `e${n}`;}
export function appendEntity(p:MixedProfile,index:number,e:MixedEntity):MixedProfile {
 const q=copyProfile(p),ls=loops(q),l=ls[index];
 if(!l)throw Error('Contorno inesistente');
 if(entities(q).length>=24||entities(q).some(x=>x.id===e.id))throw Error('Limite o ID duplicato');
 if(l.some(x=>x.kind==='circle')||(e.kind==='circle'&&l.length))throw Error('Cerchio: contorno autonomo richiesto');
 l.push(e);return q;
}
export function addHole(p:MixedProfile):MixedProfile {const q=copyProfile(p);q.holes??=[];if(q.holes.length>=8)throw Error('Massimo otto fori');q.holes.push([]);return q;}
export const references=(c:MixedConstraint):string[]=>c.kind==='coincident'?[c.a.entity,c.b.entity]:c.kind==='fix'?[c.a.entity]:c.kind==='tangent'?[c.a,c.b]:[c.a];
export function remove(p:MixedProfile,index:number,id?:string):MixedProfile {
 const q=copyProfile(p),l=loops(q)[index];if(!l)throw Error('Contorno inesistente');
 const ids=id?[id]:l.map(e=>e.id);
 if(q.constraints.some(c=>references(c).some(x=>ids.includes(x))))throw Error('Rimuovere prima i vincoli che riferiscono le entità');
 if(id){const i=l.findIndex(e=>e.id===id);if(i<0)throw Error('Entità inesistente');l.splice(i,1);}
 else if(index===0)q.entities=[];else q.holes!.splice(index-1,1);
 return q;
}
export function addConstraint(p:MixedProfile,c:MixedConstraint):MixedProfile {
 const q=copyProfile(p),es=entities(q),find=(id:string)=>{const e=es.find(x=>x.id===id);if(!e)throw Error('Selezionare un’entità');return e;};
 if(q.constraints.length>=72)throw Error('Massimo 72 vincoli');
 if(c.kind==='fix'||c.kind==='coincident'){pointOf(find(c.a.entity),c.a.point);if(c.kind==='coincident'){pointOf(find(c.b.entity),c.b.point);if(c.a.entity===c.b.entity&&c.a.point===c.b.point)throw Error('Punti identici');}else if(!valid(c.point))throw Error('Punto non valido');}
 else if(c.kind==='tangent'){find(c.a);find(c.b);if(c.a===c.b||!loops(q).some(l=>l.some((e,i)=>e.id===c.a&&l[(i+1)%l.length].id===c.b)))throw Error('Tangenza: selezionare due entità consecutive orientate');}
 else {const e=find(c.a);if((c.kind==='radius')===(e.kind==='segment'))throw Error('Vincolo incompatibile');if('value' in c&&(!Number.isFinite(c.value)||c.value<.001||c.value>(c.kind==='radius'?10000:20000)))throw Error('Quota non valida');}
 q.constraints.push(c);return q;
}
export function svgPath(e:MixedEntity):string {
 if(e.kind==='segment')return `M ${e.start[0]} ${-e.start[1]} L ${e.end[0]} ${-e.end[1]}`;
 if(e.kind==='circle'){const [x,y]=e.center,r=e.radius;return `M ${x+r} ${-y} A ${r} ${r} 0 1 0 ${x-r} ${-y} A ${r} ${r} 0 1 0 ${x+r} ${-y}`;}
 const a=pointOf(e,'start'),b=pointOf(e,'end');return `M ${a[0]} ${-a[1]} A ${e.radius} ${e.radius} 0 ${Math.abs(e.sweep)>180?1:0} ${e.sweep>0?0:1} ${b[0]} ${-b[1]}`;
}
