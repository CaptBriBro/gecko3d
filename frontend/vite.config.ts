import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';
// Only the separate developer server needs a proxy. The normal launcher serves the
// built UI and /api together on the chosen port, using relative browser URLs.
const raw=(globalThis as {process?:{env?:Record<string,string|undefined>}}).process?.env?.FORMA_PORT??'8765';
const port=Number(raw);
if(!/^[0-9]{1,5}$/.test(raw)||!Number.isInteger(port)||port<1024||port>65535)throw Error('FORMA_PORT: usa una porta da 1024 a 65535.');
export default defineConfig({plugins:[sveltekit()],server:{proxy:{'/api':{target:`http://127.0.0.1:${port}`,changeOrigin:true}}}});
