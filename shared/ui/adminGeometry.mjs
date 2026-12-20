// Image rows count downward. The origin is the lower-left outside corner.
// x,y are metres. yaw is in radians. These helpers never authorize a goal.
function basis(m){
 const {width:w,height:h,resolution:r,origin:[x,y,a]}=m;
 if(![w,h].every(n=>Number.isSafeInteger(n)&&n>0)||![r,x,y,a].every(Number.isFinite)||r<=0)throw new RangeError('Invalid map geometry');
 return {w,h,r,x,y,c:Math.cos(a),s:Math.sin(a)};
}
export function cellCenter(m,col,row){
 const {w,h,r,x,y,c,s}=basis(m);
 if(![col,row].every(Number.isInteger)||col<0||row<0||col>=w||row>=h)throw new RangeError('Outside image');
 const u=(col+.5)*r,v=(h-row-.5)*r;
 return [x+c*u-s*v,y+s*u+c*v];
}
export function cellAt(m,X,Y){
 const {w,h,r,x,y,c,s}=basis(m);
 if(![X,Y].every(Number.isFinite))throw new RangeError('Invalid map point');
 const i=Math.floor(((X-x)*c+(Y-y)*s)/r),j=Math.floor(((Y-y)*c-(X-x)*s)/r);
 return i>=0&&i<w&&j>=0&&j<h?[i,h-1-j]:null;
}
