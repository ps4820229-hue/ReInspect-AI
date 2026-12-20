import React from 'react';
import {useQuery} from '@tanstack/react-query';
import {apiV2,Row,date} from './api';
import './uncommissioned-inventory.css';
/** Physical asset identity is known; spatial configuration and authority are not. */
export default function UncommissionedInventory({propertyId}:{propertyId?:string}){
 const query=useQuery<Row>({queryKey:['uncommissioned-hardware',propertyId],queryFn:({signal})=>apiV2('/hardware-inventory?property_id='+encodeURIComponent(propertyId||''),{signal}),enabled:!!propertyId,refetchInterval:30000,retry:false});
 if(!propertyId||query.isPending)return null;
 if(query.isError)return <p role="alert">Pending equipment registration could not be retrieved.</p>;
 if(!query.data?.assets?.length)return null;
 return <section className="uncommissioned-inventory" aria-label="Equipment awaiting spatial registration"><h2>Equipment awaiting spatial registration</h2><p>Hardware identity is registered. Publishing, live viewing, navigation and physical execution remain unavailable until their separate requirements are configured.</p>{query.data.assets.map((asset:Row)=><article key={asset.inventory_record_id}><h3>{asset.name}</h3><dl>{[['Equipment identifier',asset.identifier],['Device identifier',asset.device_id],['Compute',asset.compute],['Camera',asset.camera],['Reported network address',asset.reported_ipv4||'Unknown'],['Network verification','Not verified'],['Floor / map / checkpoint','Unassigned'],['Location / camera direction','Unknown'],['Publishing permissions','None'],['Camera policy','Disabled · privacy review pending'],['Registered',date(asset.registered_at)]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><p>Spatial registration is separate from this identity record. No live measurement or operational readiness is inferred.</p></article>)}</section>;
}
