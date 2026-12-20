/** Conservative preparation check only; commissioning supplies the real swept footprint. */
export function restrictionOverlapsClearance(vertices,col,row,radius){
 if(!Array.isArray(vertices)||vertices.length<3)return false;
 const left=col-radius,top=row-radius,right=col+radius+1,bottom=row+radius+1;
 const corners=[{col:left,row:top},{col:right,row:top},{col:right,row:bottom},{col:left,row:bottom}];
 const cross=(a,b,p)=>(b.col-a.col)*(p.row-a.row)-(b.row-a.row)*(p.col-a.col);
 const on=(a,b,p)=>Math.abs(cross(a,b,p))<1e-9&&p.col>=Math.min(a.col,b.col)-1e-9&&p.col<=Math.max(a.col,b.col)+1e-9&&p.row>=Math.min(a.row,b.row)-1e-9&&p.row<=Math.max(a.row,b.row)+1e-9;
 const intersects=(a,b,c,d)=>{const abC=cross(a,b,c),abD=cross(a,b,d),cdA=cross(c,d,a),cdB=cross(c,d,b);return abC*abD<0&&cdA*cdB<0||on(a,b,c)||on(a,b,d)||on(c,d,a)||on(c,d,b)};
 const inside=p=>{let result=false;for(let i=0,j=vertices.length-1;i<vertices.length;j=i++){const a=vertices[j],b=vertices[i];if(on(a,b,p))return true;if((a.row>p.row)!==(b.row>p.row)&&p.col<(b.col-a.col)*(p.row-a.row)/(b.row-a.row)+a.col)result=!result}return result};
 if(vertices.some(p=>p.col>=left&&p.col<=right&&p.row>=top&&p.row<=bottom)||corners.some(inside))return true;
 return vertices.some((a,i)=>corners.some((c,j)=>intersects(a,vertices[(i+1)%vertices.length],c,corners[(j+1)%4])));
}
