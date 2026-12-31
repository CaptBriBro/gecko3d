<script lang="ts">
 import {onMount} from 'svelte';import * as THREE from 'three';import {OrbitControls} from 'three/addons/controls/OrbitControls.js';import {TransformControls} from 'three/addons/controls/TransformControls.js';import type {Mesh,Vec3} from '$lib/models/project';import type {FaceHit} from '$lib/models/face';import type {ResizeFeatureMode,ResizePayload} from '$lib/editor/inspectorHelpers';
 import {buildResizeFaceZones,clearResizeFaces,setResizeFaceHighlighted,updateResizeFaceDuringDrag,type ResizeFaceInfo} from './resizeFaces3d';
 import {clearOverlayGroup,computeFeatureDragCoords,createFeatureDragState,rebuildFeatureOverlay,type FeatureDragState,type FeatureOverlayData} from './featureOverlay3d';
 import {glbTemplate,buildGlbObject,type GlbPlacementView} from './glbScene3d';
 import {registerOverlayHost,runOverlayFrame} from './viewportOverlay';
 import {computeSnapOffset,DEFAULT_SNAP_OPTIONS,shiftAabb,type Aabb3D,type AxisSnapHit,type SnapOptions} from '$lib/editor/snap3d';
 import {dragToSurfaces,type SnapSurface} from '$lib/editor/surfaceSnap';
 type ViewPreset='iso'|'top'|'front'|'right'|'fit';
 type GizmoMode='select'|'translate'|'resize'|'rotate'|'scale';
 type TransformLimits={translateZ?:boolean;rotateXY?:boolean;scale?:boolean};
 type TransformPayload={id:string;mode:'translate'|'rotate'|'scale';translate:Vec3;rotateRad:Vec3;scale:Vec3;pivot:Vec3};
 type ResizeDrag={info:ResizeFaceInfo;plane:THREE.Plane;startHit:THREE.Vector3;lastDelta:number};
 let {
  meshes=[],selected='',onSelect=()=>{},onFacePick,onContextMenu,showGrid=true,cameraPreset=null,facePickActive=false,faceBadge=true,faceHit=null,emptyMessage='',
  transformMode='select',canTransform=false,transformLimits={translateZ:true,rotateXY:true,scale:true},onTransformModeChange,onTransformEnd,onResizeEnd,
  featureOverlay=null,onFeatureMove,resizeFeatureMode='edge',onResizeFeatureModeChange,glbPlacements=[],overlayHost=false,snapSurfaces=[],snapKitIds=new Set<string>()
 }:{
  meshes:Mesh[];selected?:string;onSelect?:(id:string)=>void;onFacePick?:(hit:FaceHit)=>void;onContextMenu?:(hit:{id:string;clientX:number;clientY:number})=>void;showGrid?:boolean;cameraPreset?:{view:ViewPreset;nonce:number}|null;facePickActive?:boolean;faceBadge?:boolean;faceHit?:FaceHit|null;emptyMessage?:string;
  transformMode?:GizmoMode;canTransform?:boolean;transformLimits?:TransformLimits;onTransformModeChange?:(mode:GizmoMode)=>void;onTransformEnd?:(payload:TransformPayload)=>void;onResizeEnd?:(payload:ResizePayload)=>void;
  featureOverlay?:FeatureOverlayData|null;onFeatureMove?:(objectId:string,featureId:string,x:number,y:number)=>void;
  resizeFeatureMode?:ResizeFeatureMode;onResizeFeatureModeChange?:(mode:ResizeFeatureMode)=>void;
  glbPlacements?:GlbPlacementView[];
  /** main viewport: accept transient overlays (run simulator) through viewportOverlay.ts */
  overlayHost?:boolean;
  /** surfaces of assembled kits, and the ids of their parts: dragged pieces lock onto them */
  snapSurfaces?:SnapSurface[];snapKitIds?:Set<string>;
 }=$props();
 let glbTick=$state(0);
 let host:HTMLDivElement,ready=$state(false),error=$state(''),resizeHud=$state('');
 let snapOpts=$state<SnapOptions>({...DEFAULT_SNAP_OPTIONS});
 let renderer:THREE.WebGLRenderer,scene:THREE.Scene,camera:THREE.PerspectiveCamera,orbit:OrbitControls,tc:TransformControls,group:THREE.Group,selectedGroup:THREE.Group,resizeGroup:THREE.Group,faceMarkerGroup:THREE.Group,featureOverlayGroup:THREE.Group,snapGuideGroup:THREE.Group,grid:THREE.GridHelper;
 let frame=0,start=[0,0],fitted=false,gizmoDragging=false,gizmoJustDragged=false;
 let dragStartBox:Aabb3D|null=null,dragTargetBoxes:Aabb3D[]=[],dragSurfaces:SnapSurface[]=[],snapApplying=false;
 const SURFACE_REACH=12;
 let resizeHitMeshes:THREE.Mesh[]=[],hoveredResizeFace:ResizeFaceInfo|null=null,activeResizeDrag:ResizeDrag|null=null;
 let activeOverlayMeta:{frame:import('$lib/editor/facePlacement').FaceFrame;objectMatrix:THREE.Matrix4}|null=null;
 let activeFeatureData:FeatureOverlayData|null=null,activeFeatureDrag:FeatureDragState|null=null,activeOnFeatureMove:((oid:string,fid:string,x:number,y:number)=>void)|undefined;
 let startPivot=new THREE.Vector3(),activeSelectedId='',activeTransformMode:GizmoMode='select',activeOnTransformEnd:((p:TransformPayload)=>void)|undefined,activeOnResizeEnd:((p:ResizePayload)=>void)|undefined,activeOnFacePick:((hit:FaceHit)=>void)|undefined,activeFacePickActive=false;
 const axisLabels:readonly string[]=['Larghezza (X)','Profondità (Y)','Altezza (Z)'];
 const axisUnits:readonly THREE.Vector3[]=[new THREE.Vector3(1,0,0),new THREE.Vector3(0,1,0),new THREE.Vector3(0,0,1)];
 const isPartOfSelected=(meshId:string,active:string)=>!!active&&(meshId===active||meshId.startsWith(active+'::'));
 function clearGroup(g:THREE.Group){for(const child of [...g.children]){g.remove(child);if(child===selectedGroup)continue;child.traverse(o=>{if(o.userData.glbShared)return;if(o instanceof THREE.Mesh||o instanceof THREE.Line){o.geometry.dispose();(o.material as THREE.Material).dispose()}})}}
 function clearResizeHandles(){hoveredResizeFace=null;resizeHitMeshes=[];if(resizeGroup)clearResizeFaces(resizeGroup)}
 function clearFaceMarker(){if(!faceMarkerGroup)return;for(const child of [...faceMarkerGroup.children]){faceMarkerGroup.remove(child);child.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Line){o.geometry.dispose();(o.material as THREE.Material).dispose()}})}}
 function drawFaceMarker(hit:FaceHit|null){
  if(!faceMarkerGroup)return;
  clearFaceMarker();
  if(!hit)return;
  const origin=new THREE.Vector3(...hit.point);
  const normal=new THREE.Vector3(...hit.normal).normalize();
  if(normal.lengthSq()<1e-6)return;
  const b=group?new THREE.Box3().setFromObject(group):new THREE.Box3();
  const radius=b.isEmpty()?2:Math.min(5,Math.max(0.8,b.getSize(new THREE.Vector3()).length()*0.045));
  const ring=new THREE.Mesh(
   new THREE.RingGeometry(radius*0.45,radius,28),
   new THREE.MeshBasicMaterial({color:0xffc966,side:THREE.DoubleSide,depthTest:false,transparent:true,opacity:0.95})
  );
  ring.renderOrder=12;
  const quat=new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,0,1),normal);
  ring.position.copy(origin).addScaledVector(normal,0.05);
  ring.quaternion.copy(quat);
  faceMarkerGroup.add(ring);
  const dot=new THREE.Mesh(
   new THREE.SphereGeometry(radius*0.18,12,12),
   new THREE.MeshBasicMaterial({color:0xffe29a,depthTest:false})
  );
  dot.renderOrder=13;
  dot.position.copy(origin);
  faceMarkerGroup.add(dot);
  const arrow=new THREE.ArrowHelper(normal,origin,radius*3.1,0xffc966,radius*0.85,radius*0.5);
  arrow.renderOrder=12;
  arrow.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Line){(o.material as THREE.Material).depthTest=false}});
  faceMarkerGroup.add(arrow);
 }
 function clearSnapGuides(){if(!snapGuideGroup)return;for(const child of [...snapGuideGroup.children]){snapGuideGroup.remove(child);child.traverse(o=>{if(o instanceof THREE.Mesh||o instanceof THREE.Line){o.geometry.dispose();(o.material as THREE.Material).dispose()}})}}
 function collectOtherBoxes(skip?:Set<string>):Aabb3D[]{
  const out:Aabb3D[]=[];
  if(!group)return out;
  for(const ch of group.children){
   if(ch===selectedGroup||skip?.has(String(ch.userData.id).split('::')[0]))continue;
   const b=new THREE.Box3().setFromObject(ch);
   if(!b.isEmpty())out.push({min:[b.min.x,b.min.y,b.min.z],max:[b.max.x,b.max.y,b.max.z]});
  }
  return out;
 }
 function drawSnapGuides(moving:Aabb3D,hits:AxisSnapHit[]){
  clearSnapGuides();
  if(!snapGuideGroup)return;
  const cx=(moving.min[0]+moving.max[0])*0.5;
  const cy=(moving.min[1]+moving.max[1])*0.5;
  const cz=(moving.min[2]+moving.max[2])*0.5;
  for(const h of hits){
   if(h.kind==='grid')continue;
   const color=h.kind==='contact'||h.kind==='floor'?0x4fd1b5:h.kind==='center'?0xf2be5c:0x5eb8ff;
   let uMin:number,uMax:number,vMin:number,vMax:number;
   if(h.target){
    const pad=4;
    if(h.axis===0){uMin=Math.min(moving.min[1],h.target.min[1])-pad;uMax=Math.max(moving.max[1],h.target.max[1])+pad;vMin=Math.min(moving.min[2],h.target.min[2])-pad;vMax=Math.max(moving.max[2],h.target.max[2])+pad}
    else if(h.axis===1){uMin=Math.min(moving.min[0],h.target.min[0])-pad;uMax=Math.max(moving.max[0],h.target.max[0])+pad;vMin=Math.min(moving.min[2],h.target.min[2])-pad;vMax=Math.max(moving.max[2],h.target.max[2])+pad}
    else{uMin=Math.min(moving.min[0],h.target.min[0])-pad;uMax=Math.max(moving.max[0],h.target.max[0])+pad;vMin=Math.min(moving.min[1],h.target.min[1])-pad;vMax=Math.max(moving.max[1],h.target.max[1])+pad}
   }else{
    const ext=40;
    if(h.axis===0){uMin=cy-ext;uMax=cy+ext;vMin=cz-ext;vMax=cz+ext}
    else if(h.axis===1){uMin=cx-ext;uMax=cx+ext;vMin=cz-ext;vMax=cz+ext}
    else{uMin=cx-ext;uMax=cx+ext;vMin=cy-ext;vMax=cy+ext}
   }
   const p=(u:number,v:number):THREE.Vector3=>h.axis===0?new THREE.Vector3(h.value,u,v):h.axis===1?new THREE.Vector3(u,h.value,v):new THREE.Vector3(u,v,h.value);
   const pts=[p(uMin,vMin),p(uMax,vMin),p(uMax,vMax),p(uMin,vMax),p(uMin,vMin)];
   const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts),new THREE.LineBasicMaterial({color,depthTest:false,transparent:true,opacity:0.95}));
   line.renderOrder=25;
   snapGuideGroup.add(line);
  }
 }
 function clean(){if(!group)return;if(tc)tc.detach();clearResizeHandles();clearSnapGuides();if(selectedGroup)clearGroup(selectedGroup);clearGroup(group)}
 function rebuildResizeHandles(){
  if(!resizeGroup||!selectedGroup)return;
  clearResizeHandles();
  const allowFaces=!!activeSelectedId&&canTransform&&!facePickActive&&transformLimits.scale!==false&&activeTransformMode==='resize'&&selectedGroup.children.length>0;
  if(!allowFaces)return;
  resizeHitMeshes=buildResizeFaceZones(resizeGroup,selectedGroup);
 }
 function syncFeatureOverlay(data:FeatureOverlayData|null){
  activeFeatureData=data;
  if(!featureOverlayGroup)return;
  activeOverlayMeta=rebuildFeatureOverlay(featureOverlayGroup,data);
 }
 function syncGizmo(){
  if(!tc||!selectedGroup)return;
  const allowScale=transformLimits.scale!==false;
  const allowZ=transformLimits.translateZ!==false;
  const allowXY=transformLimits.rotateXY!==false;
  const effective:GizmoMode=(transformMode==='scale'||transformMode==='resize')&&!allowScale?'translate':transformMode;
  activeTransformMode=effective;
  if(effective==='resize'){
   tc.detach();
  }else if(effective!=='select'&&activeSelectedId&&canTransform&&!facePickActive&&selectedGroup.children.length>0){
   tc.setMode(effective);
   tc.showX=effective==='rotate'?allowXY:true;
   tc.showY=effective==='rotate'?allowXY:true;
   tc.showZ=effective==='translate'?allowZ:true;
   tc.attach(selectedGroup);
  }else{
   tc.detach();
  }
  rebuildResizeHandles();
 }
 function redraw(items:Mesh[],active:string,glbs:GlbPlacementView[]=[]){
  if(!group||!selectedGroup)return;
  clean();
  activeSelectedId=active;
  selectedGroup.position.set(0,0,0);selectedGroup.rotation.set(0,0,0);selectedGroup.scale.set(1,1,1);
  const pickedObjects:(THREE.Mesh|THREE.Line)[]=[];
  for(const m of items){
   const hit=isPartOfSelected(m.id,active);
   const op=Math.min(1,Math.max(0.05,m.opacity??1));
   const isTrans=op<0.99;
   let g:THREE.BufferGeometry=new THREE.BufferGeometry();let o:THREE.Mesh|THREE.Line;
   if(m.line){
    const points=m.line.map(p=>new THREE.Vector3(...p));
    if(m.radius&&points.length>=2){
     const path=new THREE.CurvePath<THREE.Vector3>();
     for(let i=1;i<points.length;i++){if(points[i-1].distanceToSquared(points[i])>1e-10)path.add(new THREE.LineCurve3(points[i-1],points[i]))}
     if(path.curves.length){g.dispose();g=new THREE.TubeGeometry(path,Math.max(12,path.curves.length*12),m.radius,8,false);o=new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:hit?'#ffcd75':m.color,emissive:hit?'#4d3312':'#000000',roughness:.65,transparent:isTrans,opacity:op,depthWrite:!isTrans}))}
     else{g.setFromPoints(points);o=new THREE.Line(g,new THREE.LineBasicMaterial({color:hit?'#ffcd75':m.color,transparent:isTrans,opacity:op}))}
    }else{g.setFromPoints(points);o=new THREE.Line(g,new THREE.LineBasicMaterial({color:hit?'#ffcd75':m.color,transparent:isTrans,opacity:op}))}
   }else{
    g.setAttribute('position',new THREE.Float32BufferAttribute(m.vertices!.flat(),3));
    g.setIndex(m.triangles!.flat());g.computeVertexNormals();
    o=new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:hit?'#efb66e':m.color,emissive:hit?'#4d3312':'#000000',roughness:isTrans?.25:.65,metalness:.1,side:THREE.DoubleSide,transparent:isTrans,opacity:op,depthWrite:!isTrans}));
   }
   o.renderOrder=isTrans?2:0;
   o.userData.id=m.id;
   if(hit)pickedObjects.push(o);else group.add(o);
  }
  const pickedGlb:THREE.Object3D[]=[];
  for(const v of glbs){
   if(!v.visible)continue;
   const tpl=glbTemplate(v,()=>{glbTick++});
   if(!tpl)continue;
   const obj=buildGlbObject(v,tpl);
   if(isPartOfSelected(v.id,active)){pickedGlb.push(obj);const box=new THREE.BoxHelper(obj,0xffcd75);box.matrixAutoUpdate=true;box.userData.id=v.id;pickedGlb.push(box)}else group.add(obj);
  }
  if(pickedObjects.length||pickedGlb.length){
   const b=new THREE.Box3();
   for(const obj of pickedGlb)b.expandByObject(obj);
   for(const obj of pickedObjects)b.expandByObject(obj);
   const center=b.isEmpty()?new THREE.Vector3():b.getCenter(new THREE.Vector3());
   selectedGroup.position.copy(center);startPivot.copy(center);
   for(const obj of [...pickedObjects,...pickedGlb]){obj.position.sub(center);selectedGroup.add(obj)}
   group.add(selectedGroup);
  }
  if(!fitted&&(items.length||group.children.length)){applyPreset('fit');fitted=true}
  syncGizmo();
 }
 function applyPreset(view:ViewPreset){if(!group||!camera||!orbit)return;const b=new THREE.Box3().setFromObject(group);scene.getObjectByName('firmware')?.traverseVisible(o=>{if(o instanceof THREE.Mesh)b.expandByObject(o)});const empty=b.isEmpty();const c=empty?new THREE.Vector3(0,0,0):b.getCenter(new THREE.Vector3());const d=empty?60:Math.max(b.getSize(new THREE.Vector3()).length(),2);let dir=new THREE.Vector3(.8,-1,.8);if(view==='top')dir=new THREE.Vector3(0,-0.001,1.45);else if(view==='front')dir=new THREE.Vector3(0,-1.45,0);else if(view==='right')dir=new THREE.Vector3(1.45,0,0);orbit.target.copy(c);camera.position.copy(c).add(dir.multiplyScalar(d));orbit.update()}
 function fit(){applyPreset('fit')}
 $effect(()=>{activeOnTransformEnd=onTransformEnd});
 $effect(()=>{activeOnResizeEnd=onResizeEnd});
 $effect(()=>{activeOnFeatureMove=onFeatureMove});
 $effect(()=>{activeOnFacePick=onFacePick;activeFacePickActive=facePickActive});
 $effect(()=>{const fh=faceHit;if(ready)drawFaceMarker(fh)});
 $effect(()=>{const ov=featureOverlay;if(ready)syncFeatureOverlay(ov)});
 $effect(()=>{const data=meshes,active=selected,glbs=glbPlacements;glbTick;if(ready)redraw(data,active,glbs)});
 $effect(()=>{transformMode;canTransform;facePickActive;transformLimits.translateZ;transformLimits.rotateXY;transformLimits.scale;if(ready)syncGizmo()});
 $effect(()=>{const visible=showGrid;if(ready&&grid)grid.visible=visible});
 $effect(()=>{const req=cameraPreset;if(ready&&req)applyPreset(req.view)});
 onMount(()=>{
  try{
   renderer=new THREE.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(2,window.devicePixelRatio));renderer.setClearColor(0x07141d);host.append(renderer.domElement);
   scene=new THREE.Scene();camera=new THREE.PerspectiveCamera(42,1,.05,5000);camera.up.set(0,0,1);camera.position.set(45,-60,45);
   orbit=new OrbitControls(camera,renderer.domElement);orbit.enableDamping=true;
   scene.add(new THREE.HemisphereLight(0xe4f0ff,0x596275,2.4));const light=new THREE.DirectionalLight(0xffffff,2.5);light.position.set(20,-25,45);scene.add(light);
   grid=new THREE.GridHelper(200,40,0x385865,0x1b3441);grid.rotation.x=Math.PI/2;grid.visible=showGrid;scene.add(grid,new THREE.AxesHelper(12));
   group=new THREE.Group();selectedGroup=new THREE.Group();resizeGroup=new THREE.Group();faceMarkerGroup=new THREE.Group();featureOverlayGroup=new THREE.Group();snapGuideGroup=new THREE.Group();scene.add(group,resizeGroup,faceMarkerGroup,featureOverlayGroup,snapGuideGroup);
   tc=new TransformControls(camera,renderer.domElement);tc.setSize(.8);scene.add(tc.getHelper());
   tc.addEventListener('objectChange',()=>{
    if(!gizmoDragging||snapApplying||activeTransformMode!=='translate'||!snapOpts.enabled||!dragStartBox)return;
    const dx=selectedGroup.position.x-startPivot.x,dy=selectedGroup.position.y-startPivot.y,dz=selectedGroup.position.z-startPivot.z;
    const moving=shiftAabb(dragStartBox,[dx,dy,dz]);
    // surfaces of a kit first (floor, shelves, walls), then the usual snapping on the axes left free
    const onKit=dragSurfaces.length&&snapOpts.contact?dragToSurfaces(moving,dragSurfaces,SURFACE_REACH):null;
    const res=computeSnapOffset(moving,dragTargetBoxes,snapOpts,transformLimits.translateZ!==false);
    onKit?.hits.forEach((s,axis)=>{
     if(!s||(axis===2&&transformLimits.translateZ===false))return;
     res.offset[axis]=onKit.delta[axis];
     res.hits=[...res.hits.filter(h=>h.axis!==axis),{axis:axis as 0|1|2,kind:'contact',delta:onKit.delta[axis],value:s.plane,target:null,label:s.label}];
     res.summary=`Snap: ${res.hits.filter(h=>h.kind!=='grid').map(h=>h.label).join(' · ')}`;
    });
    if(Math.abs(res.offset[0])>1e-6||Math.abs(res.offset[1])>1e-6||Math.abs(res.offset[2])>1e-6){
     snapApplying=true;
     selectedGroup.position.set(
      selectedGroup.position.x+res.offset[0],
      selectedGroup.position.y+res.offset[1],
      selectedGroup.position.z+res.offset[2]
     );
     snapApplying=false;
    }
    const snappedBox=shiftAabb(moving,res.offset);
    drawSnapGuides(snappedBox,res.hits);
    resizeHud=res.summary;
   });
   tc.addEventListener('dragging-changed',e=>{
    const dragging=Boolean(e.value);gizmoDragging=dragging;orbit.enabled=!dragging;
    if(dragging){
     startPivot.copy(selectedGroup.position);resizeGroup.visible=false;
     const b=new THREE.Box3().setFromObject(selectedGroup);
     dragStartBox=b.isEmpty()?null:{min:[b.min.x,b.min.y,b.min.z],max:[b.max.x,b.max.y,b.max.z]};
     const kitDragged=selectedGroup.children.some(c=>snapKitIds.has(String(c.userData.id).split('::')[0]));
     dragSurfaces=kitDragged?[]:snapSurfaces;
     dragTargetBoxes=collectOtherBoxes(kitDragged?undefined:snapKitIds);
    }
    else{
     resizeGroup.visible=true;dragStartBox=null;dragTargetBoxes=[];dragSurfaces=[];clearSnapGuides();resizeHud='';
     gizmoJustDragged=true;setTimeout(()=>{gizmoJustDragged=false},60);
     if(activeSelectedId&&activeTransformMode!=='select'&&activeTransformMode!=='resize'&&activeOnTransformEnd){
      const dx=selectedGroup.position.x-startPivot.x,dy=selectedGroup.position.y-startPivot.y,dz=selectedGroup.position.z-startPivot.z;
      const rx=selectedGroup.rotation.x,ry=selectedGroup.rotation.y,rz=selectedGroup.rotation.z;
      const sx=selectedGroup.scale.x,sy=selectedGroup.scale.y,sz=selectedGroup.scale.z;
      const moved=activeTransformMode==='translate'?Math.hypot(dx,dy,dz)>1e-3:activeTransformMode==='rotate'?Math.hypot(rx,ry,rz)>1e-3:Math.hypot(sx-1,sy-1,sz-1)>1e-3;
      if(moved)activeOnTransformEnd({id:activeSelectedId,mode:activeTransformMode,translate:[dx,dy,dz],rotateRad:[rx,ry,rz],scale:[sx,sy,sz],pivot:[startPivot.x,startPivot.y,startPivot.z]});
     }
    }
   });
   const resize=new ResizeObserver(()=>{renderer.setSize(host.clientWidth,host.clientHeight);camera.aspect=host.clientWidth/Math.max(1,host.clientHeight);camera.updateProjectionMatrix()});resize.observe(host);
   const ray=new THREE.Raycaster();ray.params.Line.threshold=.4;
   const setRayFromEvent=(e:PointerEvent)=>{
    const r=renderer.domElement.getBoundingClientRect();
    ray.setFromCamera(new THREE.Vector2((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1),camera);
   };
   const onCapturePointerDown=(e:PointerEvent)=>{
    if(e.button!==0||facePickActive)return;
    setRayFromEvent(e);
    if(activeFeatureData&&activeOverlayMeta&&featureOverlayGroup.children.length){
     const fh=ray.intersectObjects(featureOverlayGroup.children,true).find(h=>h.object.userData.isFeatureHandle);
     if(fh){
      e.stopImmediatePropagation();e.preventDefault();
      activeFeatureDrag=createFeatureDragState(fh.point,activeOverlayMeta.frame,activeOverlayMeta.objectMatrix,activeFeatureData);
      orbit.enabled=false;tc.enabled=false;renderer.domElement.style.cursor='grabbing';
      resizeHud=`Sposta lavorazione: X ${activeFeatureData.feature.x.toFixed(1)}, Y ${activeFeatureData.feature.y.toFixed(1)} mm`;
      return;
     }
    }
    if(!resizeHitMeshes.length)return;
    const hit=ray.intersectObjects(resizeHitMeshes,false)[0];
    if(!hit)return;
    const info=hit.object.userData.resizeFace as ResizeFaceInfo|undefined;
    if(!info)return;
    e.stopImmediatePropagation();e.preventDefault();
    const axisVec=axisUnits[info.axis];
    const camDir=new THREE.Vector3();camera.getWorldDirection(camDir);
    const tangent=new THREE.Vector3().crossVectors(axisVec,camDir);
    if(tangent.lengthSq()<1e-6)tangent.set(info.axis===0?0:1,info.axis===1?0:1,0);
    const normal=new THREE.Vector3().crossVectors(tangent,axisVec).normalize();
    const plane=new THREE.Plane().setFromNormalAndCoplanarPoint(normal,hit.point);
    setResizeFaceHighlighted(hoveredResizeFace,false);
    hoveredResizeFace=info;
    setResizeFaceHighlighted(info,true);
    activeResizeDrag={info,plane,startHit:hit.point.clone(),lastDelta:0};
    orbit.enabled=false;tc.enabled=false;renderer.domElement.style.cursor='grabbing';
    resizeHud=`${axisLabels[info.axis]}: ${info.sizeBeforeMm.toFixed(1)} mm (0.0)`;
   };
   const onWindowPointerMove=(e:PointerEvent)=>{
    if(activeFeatureDrag){
     setRayFromEvent(e);
     const step=e.shiftKey?0.1:0.5;
     const next=computeFeatureDragCoords(ray.ray,activeFeatureDrag,step);
     if(next){
      rebuildFeatureOverlay(featureOverlayGroup,activeFeatureDrag.data,next);
      resizeHud=`Posizione su faccia ${activeFeatureDrag.frame.face}: ${activeFeatureDrag.frame.uLabel} ${next.x.toFixed(1)}, ${activeFeatureDrag.frame.vLabel} ${next.y.toFixed(1)} mm`;
     }
     return;
    }
    if(activeResizeDrag){
     setRayFromEvent(e);
     const hitPt=new THREE.Vector3();
     if(!ray.ray.intersectPlane(activeResizeDrag.plane,hitPt))return;
     const info=activeResizeDrag.info;
     const dirVec=axisUnits[info.axis].clone().multiplyScalar(info.sign);
     const rawDelta=hitPt.sub(activeResizeDrag.startHit).dot(dirVec);
     const step=e.shiftKey?0.1:0.5;
     const snapped=Math.round(rawDelta/step)*step;
     const nextSize=Math.max(0.5,info.sizeBeforeMm+snapped);
     const deltaMm=nextSize-info.sizeBeforeMm;
     activeResizeDrag.lastDelta=deltaMm;
     const ratio=nextSize/Math.max(0.01,info.sizeBeforeMm);
     const nextScale=new THREE.Vector3(1,1,1);nextScale.setComponent(info.axis,ratio);
     selectedGroup.scale.copy(nextScale);
     const nextCenter=info.center.clone();
     nextCenter.setComponent(info.axis,info.center.getComponent(info.axis)+info.sign*(deltaMm/2));
     selectedGroup.position.copy(nextCenter);
     updateResizeFaceDuringDrag(info,nextCenter,nextSize);
     const signStr=deltaMm>=0?'+':'';
     resizeHud=`${axisLabels[info.axis]}: ${nextSize.toFixed(1)} mm (${signStr}${deltaMm.toFixed(1)})`;
     return;
    }
    if(!gizmoDragging&&!facePickActive){
     setRayFromEvent(e);
     if(activeFeatureData&&featureOverlayGroup.children.length){
      const fh=ray.intersectObjects(featureOverlayGroup.children,true).find(h=>h.object.userData.isFeatureHandle);
      if(fh){renderer.domElement.style.cursor='grab';if(hoveredResizeFace){setResizeFaceHighlighted(hoveredResizeFace,false);hoveredResizeFace=null}return}
     }
     if(resizeHitMeshes.length){
      const hit=ray.intersectObjects(resizeHitMeshes,false)[0];
      const nextHover=hit?(hit.object.userData.resizeFace as ResizeFaceInfo):null;
      if(hoveredResizeFace!==nextHover){
       setResizeFaceHighlighted(hoveredResizeFace,false);
       hoveredResizeFace=nextHover;
       setResizeFaceHighlighted(hoveredResizeFace,true);
       renderer.domElement.style.cursor=hoveredResizeFace?'grab':'';
      }
      return;
     }
     renderer.domElement.style.cursor='';
    }
   };
   const onWindowPointerUp=()=>{
    if(activeFeatureDrag){
     const final=activeFeatureDrag;activeFeatureDrag=null;
     orbit.enabled=true;tc.enabled=true;renderer.domElement.style.cursor='';resizeHud='';
     gizmoJustDragged=true;setTimeout(()=>{gizmoJustDragged=false},60);
     if((Math.abs(final.lastX-final.startFeatX)>1e-4||Math.abs(final.lastY-final.startFeatY)>1e-4)&&activeOnFeatureMove){
      activeOnFeatureMove(final.data.object.id,final.data.feature.id,final.lastX,final.lastY);
     }else{
      syncFeatureOverlay(activeFeatureData);
     }
     return;
    }
    if(!activeResizeDrag)return;
    const final=activeResizeDrag;activeResizeDrag=null;
    orbit.enabled=true;tc.enabled=true;renderer.domElement.style.cursor='';resizeHud='';
    gizmoJustDragged=true;setTimeout(()=>{gizmoJustDragged=false},60);
    if(Math.abs(final.lastDelta)>1e-3&&activeOnResizeEnd&&activeSelectedId){
     activeOnResizeEnd({id:activeSelectedId,axis:final.info.axis,sign:final.info.sign,deltaMm:final.lastDelta,sizeBeforeMm:final.info.sizeBeforeMm});
    }else{
     selectedGroup.scale.set(1,1,1);selectedGroup.position.copy(final.info.center);rebuildResizeHandles();
    }
   };
   renderer.domElement.addEventListener('pointerdown',onCapturePointerDown,{capture:true});
   window.addEventListener('pointermove',onWindowPointerMove);
   window.addEventListener('pointerup',onWindowPointerUp);
   renderer.domElement.addEventListener('pointerdown',e=>{start=[e.clientX,e.clientY]});
   renderer.domElement.addEventListener('pointerup',e=>{
    if(e.button!==0||gizmoDragging||gizmoJustDragged||Math.hypot(e.clientX-start[0],e.clientY-start[1])>5)return;
    setRayFromEvent(e);
    const hit=ray.intersectObjects(group.children,true)[0];
    if(hit){
     const hitId=typeof hit.object.userData.id==='string'?hit.object.userData.id:'';
     if(hitId)onSelect(hitId);
     if(activeOnFacePick&&hit.face&&hitId){const normal=hit.face.normal.clone().transformDirection(hit.object.matrixWorld);activeOnFacePick({id:hitId,point:hit.point.toArray() as Vec3,normal:normal.toArray() as Vec3})}
    }else if(!activeFacePickActive){onSelect('')}
   });
   renderer.domElement.addEventListener('contextmenu',e=>{
    if(!onContextMenu)return;
    setRayFromEvent(e);
    const hit=ray.intersectObjects(group.children,true)[0];
    if(hit&&typeof hit.object.userData.id==='string'){
     e.preventDefault();
     const hitId=hit.object.userData.id;
     onSelect(hitId);
     onContextMenu({id:hitId,clientX:e.clientX,clientY:e.clientY});
    }
   });
   const unhost=overlayHost?registerOverlayHost({scene,camera,controls:orbit,dom:renderer.domElement}):null;
   function tick(){frame=requestAnimationFrame(tick);if(unhost)runOverlayFrame();orbit.update();renderer.render(scene,camera)}tick();ready=true;
   return()=>{unhost?.();cancelAnimationFrame(frame);resize.disconnect();renderer.domElement.removeEventListener('pointerdown',onCapturePointerDown,{capture:true});window.removeEventListener('pointermove',onWindowPointerMove);window.removeEventListener('pointerup',onWindowPointerUp);clearFaceMarker();clearSnapGuides();clearOverlayGroup(featureOverlayGroup);clean();scene.remove(tc.getHelper(),resizeGroup,faceMarkerGroup,featureOverlayGroup,snapGuideGroup);tc.dispose();orbit.dispose();renderer.dispose();renderer.domElement.remove()};
  }catch(e){error=String(e)}
 });
</script>
<div class="viewport" class:face-pick={facePickActive} bind:this={host}>
 <div class="view-label">
  <span>Z ↑</span>
  <div class="view-buttons">
   <button type="button" onclick={()=>applyPreset('iso')}>Iso</button>
   <button type="button" onclick={()=>applyPreset('top')}>Alto</button>
   <button type="button" onclick={()=>applyPreset('front')}>Fronte</button>
   <button type="button" onclick={()=>applyPreset('right')}>Destra</button>
   <button type="button" onclick={fit}>Inquadra</button>
  </div>
  {#if facePickActive&&faceBadge}<span class="face-badge">SELEZIONE FACCIA ATTIVA</span>{/if}
  {#if onTransformEnd&&onTransformModeChange}
   <div class="gizmo-buttons" role="toolbar" aria-label="Strumenti di trasformazione 3D">
    <button type="button" class:active={transformMode==='select'} onclick={()=>onTransformModeChange('select')} title="Solo selezione (Q)">Seleziona</button>
    <button type="button" class:active={transformMode==='translate'} onclick={()=>onTransformModeChange('translate')} title="Sposta con frecce o allunga dai lati (G/W)">Sposta</button>
    <button type="button" class:active={transformMode==='resize'} disabled={transformLimits.scale===false} onclick={()=>onTransformModeChange('resize')} title="Allunga o accorcia dalle facce (D)">Allunga</button>
    <button type="button" class:active={transformMode==='rotate'} onclick={()=>onTransformModeChange('rotate')} title="Ruota (R/E)">Ruota</button>
    <button type="button" class:active={transformMode==='scale'} disabled={transformLimits.scale===false} onclick={()=>onTransformModeChange('scale')} title="Scala (S)">Scala</button>
    <button type="button" class:active={snapOpts.enabled} onclick={()=>snapOpts={...snapOpts,enabled:!snapOpts.enabled}} title="Aggancia a facce, bordi, centri, piano Z=0 e griglia mentre sposti">Snap 3D</button>
   </div>
  {/if}
 </div>
 {#if transformMode==='translate'&&snapOpts.enabled}
  <div class="resize-mode-bar" role="group" aria-label="Modalità snap 3D">
   <span>Snap:</span>
   <button type="button" class:active={snapOpts.contact} onclick={()=>snapOpts={...snapOpts,contact:!snapOpts.contact}} title="Aggancia faccia a faccia e al piano Z=0">Contatto</button>
   <button type="button" class:active={snapOpts.align} onclick={()=>snapOpts={...snapOpts,align:!snapOpts.align}} title="Allinea i bordi agli altri pezzi">Allinea</button>
   <button type="button" class:active={snapOpts.center} onclick={()=>snapOpts={...snapOpts,center:!snapOpts.center}} title="Centra rispetto agli altri pezzi e all'origine">Centro</button>
   <button type="button" class:active={snapOpts.grid} onclick={()=>snapOpts={...snapOpts,grid:!snapOpts.grid}} title="Arrotonda il movimento alla griglia (1 mm)">Griglia {snapOpts.gridStep}mm</button>
  </div>
 {/if}
 {#if transformMode==='resize'&&onResizeFeatureModeChange}
  <div class="resize-mode-bar" role="group" aria-label="Comportamento fori e tasche durante allungamento">
   <span>Fori/Tasche:</span>
   <button type="button" class:active={resizeFeatureMode==='fixed'} onclick={()=>onResizeFeatureModeChange('fixed')} title="Mantieni la distanza dal centro">Fissi</button>
   <button type="button" class:active={resizeFeatureMode==='edge'} onclick={()=>onResizeFeatureModeChange('edge')} title="Mantieni la stessa distanza dal bordo">Segui bordi</button>
   <button type="button" class:active={resizeFeatureMode==='proportional'} onclick={()=>onResizeFeatureModeChange('proportional')} title="Ridistribuisci proporzionalmente">Scala %</button>
  </div>
 {/if}
 {#if resizeHud}<div class="resize-hud" role="status">{resizeHud} · <small>Shift = 0.1 mm</small></div>{/if}
 {#if emptyMessage&&!meshes.length&&!error}<div class="empty-overlay">{emptyMessage}</div>{/if}
 {#if error}<p class="error">WebGL non disponibile: {error}</p>{/if}
</div>
<style>
 .viewport{position:relative;min-height:320px;height:100%;overflow:hidden;background:#07141d;border-radius:12px}
 .viewport :global(canvas){display:block;width:100%;height:100%}
 .viewport.face-pick :global(canvas){cursor:crosshair}
 .view-label{position:absolute;top:10px;left:10px;right:10px;z-index:1;font-size:10px;letter-spacing:1px;color:#93a6bc;display:flex;align-items:center;gap:8px;flex-wrap:wrap;pointer-events:none}
 .view-buttons,.gizmo-buttons{display:flex;gap:4px;pointer-events:auto}
 .gizmo-buttons{margin-left:auto}
 .view-buttons button,.gizmo-buttons button{padding:6px 9px;font-size:11px;letter-spacing:0;background:#142735ee;border-color:#294b5d;border-radius:8px}
 .view-buttons button:hover,.gizmo-buttons button:hover{background:#2d3e52}
 .gizmo-buttons button.active{background:#00b879;border-color:#17e0a0;color:#fff}
 .face-badge{background:#7c5b22e6;color:#ffe6b0;border:1px solid #d9a441;border-radius:4px;padding:3px 8px;font-weight:700;letter-spacing:.6px}
 .resize-mode-bar{position:absolute;top:40px;right:10px;z-index:2;display:flex;align-items:center;gap:4px;background:#16222ee6;border:1px solid #3c546c;border-radius:6px;padding:3px 6px;font-size:10px;color:#b8cfe4}
 .resize-mode-bar button{padding:2px 6px;font-size:10px;background:#1e2f40;border:1px solid #445c73;color:#d6e6f5;border-radius:4px;cursor:pointer}
 .resize-mode-bar button.active{background:#204c45;border-color:#5bc6af;color:#eafffa;font-weight:600}
 .empty-overlay{position:absolute;inset:0;display:grid;place-items:center;padding:24px;text-align:center;color:#8fa5bb;font-size:13px;pointer-events:none;background:radial-gradient(circle at center,transparent,#141a2266)}
</style>
