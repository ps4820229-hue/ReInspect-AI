/** Adapted standard map-origin/yaw/Y-inversion and route-progress patterns from
 * the supplied ORBIT geometry/viewport. Original implementation for ReInspect;
 * no industrial maps, workspace storage, controls or transport dependencies. */
export interface Point{x:number;y:number}
export interface Pose extends Point{yaw:number}
export function createMapProjection(frame:{origin:Pose,resolution:number,height:number,offset?:Point}){
 const {origin,resolution,height}=frame;const offset=frame.offset||{x:0,y:0};
 if(![origin.x,origin.y,origin.yaw,resolution,height].every(Number.isFinite)||resolution<=0)throw Error('Invalid map frame');
 const c=Math.cos(origin.yaw),s=Math.sin(origin.yaw);
 return {toScreen(point:Point):Point{const dx=point.x-origin.x,dy=point.y-origin.y;return {x:offset.x+(c*dx+s*dy)/resolution,y:offset.y+height-(-s*dx+c*dy)/resolution}},toWorld(point:Point):Point{const x=(point.x-offset.x)*resolution,y=(height-point.y+offset.y)*resolution;return {x:origin.x+c*x-s*y,y:origin.y+s*x+c*y}}};
}
/** Locate the live pose on the route by nearest-segment projection.
 * The snapshot hint chooses the right visit when a route traverses the same
 * geometry more than once. Pose loss never invents a new progress value. */
export function routeProgressAtPose(points:number[][],pose:Point|null|undefined,hintFraction=0):number{
 const fallback=Number.isFinite(hintFraction)?Math.max(0,Math.min(1,hintFraction)):0;
 if(!pose||![pose.x,pose.y].every(Number.isFinite)||points.length<2||points.some(p=>p.length<2||!Number.isFinite(p[0])||!Number.isFinite(p[1])))return fallback;
 const lengths=points.slice(1).map((p,i)=>Math.hypot(p[0]-points[i][0],p[1]-points[i][1]));
 const total=lengths.reduce((sum,length)=>sum+length,0);
 if(!Number.isFinite(total)||total<=0)return fallback;
 const hintDistance=fallback*total;
 let travelled=0,bestSquaredDistance=Infinity,bestHintDistance=Infinity,bestProgress=fallback;
 for(let i=0;i<lengths.length;i++){
  const length=lengths[i];
  if(length===0)continue;
  const [x,y]=points[i],dx=points[i+1][0]-x,dy=points[i+1][1]-y;
  const fraction=Math.max(0,Math.min(1,((pose.x-x)*dx+(pose.y-y)*dy)/(length*length)));
  const offsetX=pose.x-(x+fraction*dx),offsetY=pose.y-(y+fraction*dy);
  const squaredDistance=offsetX*offsetX+offsetY*offsetY;
  const routeDistance=travelled+fraction*length,distanceToHint=Math.abs(routeDistance-hintDistance);
  const tied=Math.abs(squaredDistance-bestSquaredDistance)<=1e-9;
  if(squaredDistance<bestSquaredDistance-1e-9||(tied&&distanceToHint<bestHintDistance)){
   bestSquaredDistance=squaredDistance;bestHintDistance=distanceToHint;bestProgress=routeDistance/total;
  }
  travelled+=length;
 }
 return bestProgress;
}
export function splitRoute(points:number[][],fraction:number){
 if(points.length<2)return {past:[],next:points};
 const lengths=points.slice(1).map((p,i)=>Math.hypot(p[0]-points[i][0],p[1]-points[i][1]));let distance=lengths.reduce((a,b)=>a+b,0)*Math.max(0,Math.min(1,fraction));
 for(let i=0;i<lengths.length;i++){if(distance<=lengths[i]){const f=lengths[i]?distance/lengths[i]:0;const p=[points[i][0]+f*(points[i+1][0]-points[i][0]),points[i][1]+f*(points[i+1][1]-points[i][1])];return {past:[...points.slice(0,i+1),p],next:[p,...points.slice(i+1)]};}distance-=lengths[i];}
 return {past:points,next:[]};
}
