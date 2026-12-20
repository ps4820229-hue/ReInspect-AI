import {defineConfig} from 'vite';import react from '@vitejs/plugin-react';
export default defineConfig({base:'/admin/',plugins:[react()],server:{proxy:{'/api':{target:'http://127.0.0.1:8790',ws:true}}},build:{sourcemap:false,emptyOutDir:true,...(process.env.REINSPECT_BUILD_ROOT?{outDir:process.env.REINSPECT_BUILD_ROOT+'/admin-app/dist'}:{})}});
