/** Occupancy presentation helpers. No cell mutation, geometry changes or I/O. */
export const OCCUPANCY_COLORS=Object.freeze({free:Object.freeze([255,255,255]),occupied:Object.freeze([166,75,24]),unknown:Object.freeze([229,231,235])});
export function occupancyColor(cell,probabilities=false){if(probabilities){if(!Number.isInteger(cell)||cell<0||cell>100)return OCCUPANCY_COLORS.unknown;return OCCUPANCY_COLORS.free.map((value,i)=>Math.round(value+(OCCUPANCY_COLORS.occupied[i]-value)*cell/100));}return cell===0?OCCUPANCY_COLORS.free:cell===100?OCCUPANCY_COLORS.occupied:OCCUPANCY_COLORS.unknown;}
export function exploredBounds(cells,width,height,probabilities=false){
 if(!Number.isInteger(width)||!Number.isInteger(height)||width<1||height<1||!Array.isArray(cells)||cells.length!==width*height)return null;
 let left=width,top=height,right=-1,bottom=-1;
 cells.forEach((cell,i)=>{if(probabilities?!(Number.isInteger(cell)&&cell>=0&&cell<=100):cell!==0&&cell!==100)return;const x=i%width,y=Math.floor(i/width);left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y)});
 return right<0?null:{left,top,right:right+1,bottom:bottom+1};
}
export function exploredZoom(bounds,width,height,frameWidth,frameHeight){
 if(!bounds||Math.min(width,height,frameWidth,frameHeight)<=0)return 1;
 const fitScale=Math.min(frameWidth/width,frameHeight/height);
 return Math.max(.5,Math.min(64,Math.min(frameWidth/(bounds.right-bounds.left),frameHeight/(bounds.bottom-bounds.top))*.9/fitScale));
}
/** Pointer selection is a preview only; never sends a robot operation. */
export function selectionFromDrag(start,end,projection,defaultYaw=0){
 if(!start||!end||![start.col,start.row,end.col,end.row,defaultYaw].every(Number.isFinite))return null;
 const a=projection.toWorld({x:start.col,y:start.row}),b=projection.toWorld({x:end.col,y:end.row});
 if(![a.x,a.y,b.x,b.y].every(Number.isFinite))return null;
 return {...a,yaw:Math.hypot(end.col-start.col,end.row-start.row)<.05?defaultYaw:Math.atan2(b.y-a.y,b.x-a.x)};
}
