// Preview only. Same subdivision as backend centreline; validity is checked by backend.
type Point=[number,number];
const lerp=(a:Point,b:Point,t:number):Point=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t];
const dist=(a:Point,b:Point)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
function lineDist(p:Point,a:Point,b:Point){const d=dist(a,b);return d<1e-8?dist(p,a):Math.abs((b[0]-a[0])*(a[1]-p[1])-(a[0]-p[0])*(b[1]-a[1]))/d}
export function splineSamples(p:[Point,Point,Point,Point]){
 const points:Point[]=[p[0]];let limited=false;
 function split(q:[Point,Point,Point,Point],depth:number){
  if(limited)return;
  const chord=dist(q[0],q[3]),poly=dist(q[0],q[1])+dist(q[1],q[2])+dist(q[2],q[3]);
  if(depth>=14||(Math.max(lineDist(q[1],q[0],q[3]),lineDist(q[2],q[0],q[3]),poly-chord)<=.04&&chord<=4)){
   if(points.length>=129){limited=true;return}points.push(q[3]);return;
  }
  const x=lerp(q[0],q[1],.5),y=lerp(q[1],q[2],.5),z=lerp(q[2],q[3],.5),l=lerp(x,y,.5),r=lerp(y,z,.5),m=lerp(l,r,.5);
  split([q[0],x,l,m],depth+1);split([m,r,z,q[3]],depth+1);
 }
 split(p,0);
 const distances=[0];for(let i=1;i<points.length;i++)distances.push(distances[i-1]+dist(points[i-1],points[i]));
 return {points,distances,length:distances[distances.length-1],limited};
}
export function splinePoint(s:ReturnType<typeof splineSamples>,d:number):Point{
 d=Math.max(0,Math.min(s.length,d));const i=s.distances.findIndex(x=>x>=d);
 if(i<=0)return s.points[0];return lerp(s.points[i-1],s.points[i],(d-s.distances[i-1])/Math.max(1e-12,s.distances[i]-s.distances[i-1]));
}
