import React from 'react';
import OrbitSelect from '../../shared/ui/OrbitSelect';
import {useI18n} from './residentCore';
export default function InboxListTools({search,setSearch,sort,setSort}:{search:string,setSearch:(v:string)=>void,sort:string,setSort:(v:string)=>void}){
 const {t}=useI18n();
 return <div className="r-inbox-tools"><label>{t('Search notifications')}<input type="search" aria-label={t('Search notifications')} value={search} onChange={e=>setSearch(e.target.value)}/></label><label>{t('Sort notifications')}<OrbitSelect aria-label={t('Sort notifications')} value={sort} onChange={e=>setSort(e.target.value)}><option value="newest">{t('Newest first')}</option><option value="oldest">{t('Oldest first')}</option></OrbitSelect></label></div>;
}
