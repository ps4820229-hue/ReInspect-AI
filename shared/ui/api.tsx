import React,{useEffect,useState,createContext,useContext} from 'react';
import {QueryClient,useQuery,useQueryClient} from '@tanstack/react-query';
export type Row=Record<string,any>;
export const queryClient=new QueryClient({defaultOptions:{queries:{retry:1,refetchOnWindowFocus:true,staleTime:1000}}});
let appName=location.pathname.startsWith('/admin')?'admin':location.pathname.startsWith('/resident')?'resident':location.pathname.startsWith('/worker')?'worker':'manager';
export const token=()=>sessionStorage.getItem(`reinspect-${appName}-token`);
export function api<T=any>(path:string,options:RequestInit={}):Promise<T>{return requestApi<T>('/api/v1',path,options)}
export function apiV2<T=any>(path:string,options:RequestInit={}):Promise<T>{return requestApi<T>('/api/v2',path,options)}
async function requestApi<T=any>(version:string,path:string,options:RequestInit={}):Promise<T>{
 const headers:Record<string,string>={'X-ReInspect-Application':appName,...(token()?{Authorization:`Bearer ${token()}`}:{})};
 if(options.body && !(options.body instanceof FormData))headers['Content-Type']='application/json';
 const res=await fetch(version+path,{...options,credentials:'omit',headers:{...headers,...options.headers}});
 if(!res.ok){let message=await res.text();try{const value=JSON.parse(message);message=typeof value.detail==='string'?value.detail:JSON.stringify(value.detail);}catch{}if(res.status===401){sessionStorage.removeItem(`reinspect-${appName}-token`);window.dispatchEvent(new Event('auth-expired'));}throw Object.assign(new Error(message||`Request failed (${res.status})`),{status:res.status});}
 return res.json();
}
export const post=(path:string,data:unknown={})=>api(path,{method:'POST',body:JSON.stringify(data)});
export const put=(path:string,data:unknown)=>api(path,{method:'PUT',body:JSON.stringify(data)});
export async function download(path:string,name:string){const res=await fetch('/api/v1'+path,{credentials:'omit',headers:{Authorization:`Bearer ${token()}`}});if(!res.ok)throw new Error('Download failed');const url=URL.createObjectURL(await res.blob());const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);}
export async function upload(file:File){const body=new FormData();body.append('file',file);body.append('data_source','recorded');return api('/evidence',{method:'POST',body});}
export function EvidenceImage({id,className='',alt='Inspection evidence',video=false}:{id?:string|null,className?:string,alt?:string,video?:boolean}){
 const [url,setUrl]=useState('');const [error,setError]=useState(false);
 useEffect(()=>{setUrl('');setError(false);if(!id)return;let active=true,objectUrl='';fetch(`/api/v1/evidence/${id}/file`,{credentials:'omit',headers:{Authorization:`Bearer ${token()}`}}).then(async r=>{if(!r.ok)throw Error();return r.blob()}).then(b=>{objectUrl=URL.createObjectURL(b);if(active)setUrl(objectUrl)}).catch(()=>active&&setError(true));return()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl)}},[id]);
 return !id?<div className="evidence-empty">No capture available</div>:error?<div className="evidence-empty" role="alert">Capture unavailable</div>:!url?<div className="evidence-empty">Loading evidence…</div>:video?<video className={className} src={url} controls preload="metadata"/>:<img className={className} src={url} alt={alt}/>;
}
const Auth=createContext<{user:Row|null,login:(email:string,password:string)=>Promise<void>,logout:()=>Promise<void>,refresh:()=>void}>({user:null,login:async()=>{},logout:async()=>{},refresh:()=>{}});
export const useAuth=()=>useContext(Auth);
export function AuthProvider({children,role}:{children:React.ReactNode,role:string}){
 const [user,setUser]=useState<Row|null>(null);const [loading,setLoading]=useState(!!token());
 const refresh=()=>{if(!token()){setUser(null);setLoading(false);return}api('/auth/me').then(u=>{if(u.role===role){setUser(u);sessionStorage.setItem(`reinspect-${appName}-user`,JSON.stringify(u));}else {sessionStorage.removeItem(`reinspect-${appName}-token`);sessionStorage.removeItem(`reinspect-${appName}-user`);setUser(null)}}).catch(error=>{if(error.status===403){sessionStorage.removeItem(`reinspect-${appName}-token`);sessionStorage.removeItem(`reinspect-${appName}-user`);setUser(null)}else if(!navigator.onLine||(['resident','worker'].includes(appName)&&token())){try{setUser(JSON.parse(sessionStorage.getItem(`reinspect-${appName}-user`)||'null'))}catch{setUser(null)}}else setUser(null)}).finally(()=>setLoading(false))};
 useEffect(()=>{refresh();const expire=()=>setUser(null);window.addEventListener('auth-expired',expire);return()=>window.removeEventListener('auth-expired',expire)},[]);
 const login=async(email:string,password:string)=>{const res=await post('/auth/login',{email,password,application:role});if(res.user.role!==role)throw Error(`Use a ${role} account for this application`);sessionStorage.setItem(`reinspect-${appName}-token`,res.token);setUser(res.user);sessionStorage.setItem(`reinspect-${appName}-user`,JSON.stringify(res.user));queryClient.clear();};
 const logout=async()=>{window.dispatchEvent(new Event('auth-logout'));try{await post('/auth/logout')}finally{sessionStorage.removeItem(`reinspect-${appName}-token`);setUser(null);sessionStorage.removeItem(`reinspect-${appName}-user`);queryClient.clear();}};
 if(loading)return <div className="boot">Connecting to ReInspect…</div>;
 return <Auth.Provider value={{user,login,logout,refresh}}>{children}</Auth.Provider>;
}
export function useLive(role:string){
 const client=useQueryClient();const [connected,setConnected]=useState(false);
 useEffect(()=>{let active=true,ws:WebSocket|undefined,retry:ReturnType<typeof setTimeout>;let attempt=0;
 const connect=()=>{if(!active||!token())return;ws=new WebSocket(`${location.protocol==='https:'?'wss':'ws'}://${location.host}/api/v1/ws`);ws.onopen=()=>ws?.send(JSON.stringify({token:token()}));ws.onmessage=e=>{const event=JSON.parse(e.data);if(event.type==='ready'){setConnected(true);attempt=0;client.invalidateQueries();}if(event.type==='changed'){if(role==='worker'){client.invalidateQueries({queryKey:['worker-tasks']});client.invalidateQueries({queryKey:['worker-task']});client.invalidateQueries({queryKey:['worker-notifications']});client.invalidateQueries({queryKey:['worker-workspace']});}client.invalidateQueries({queryKey:['snapshot']});client.invalidateQueries({queryKey:['requests']});client.invalidateQueries({queryKey:['notifications']});}if(event.type==='telemetry' && role==='manager'){client.setQueryData(['snapshot'],(prev:Row|undefined)=>prev?{...prev,robots:event.data.map((t:Row)=>({...prev.robots.find((r:Row)=>r.id===t.robot_id),...t,id:t.robot_id,battery:t.battery_percent,status:t.operational_status,last_seen:t.timestamp,source:t.data_source,x:t.pose?.x??null,y:t.pose?.y??null,yaw:t.pose?.yaw??null}))}:prev);}};ws.onclose=()=>{setConnected(false);if(active)retry=setTimeout(connect,Math.min(1000*2**attempt++,10000));};ws.onerror=()=>ws?.close();};connect();return()=>{active=false;clearTimeout(retry);ws?.close();}},[client,role]);
 return connected;
}
export function useSnapshot(){return useQuery<Row>({queryKey:['snapshot'],queryFn:()=>api('/manager/snapshot'),refetchInterval:5000});}
export const human=(s?:string|null)=>s?s.replaceAll('_',' ').toLowerCase().replace(/^\w/,c=>c.toUpperCase()):'Unavailable';
export const date=(s?:string|null)=>s?new Date(s).toLocaleString('en-IN',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'—';
export const short=(s?:string)=>s?.slice(-6).toUpperCase()||'—';
