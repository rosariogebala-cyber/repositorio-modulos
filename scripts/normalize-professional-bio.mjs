// Keep the professional bio consistent across public commercial pages.
import { readdirSync, readFileSync, writeFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
const dir=process.argv[2] || 'public';
const bio='Soy diseñadora gráfica (UBA) y desarrolladora. Cuento con 10 años de experiencia profesional en diseño y desarrollo digital, creando sitios web, campañas y emails para marcas de distintos rubros.';
const replacements=[
  ['Soy diseñadora gráfica (UBA) y desarrolladora. Trabajé 10 años en R/GA, una agencia digital internacional, haciendo sitios, campañas y emails para marcas grandes.',bio],
  ['Diseñadora gráfica (UBA) y Senior Software Engineer, con más de 10 años de experiencia en publicidad digital, desarrollo de experiencias interactivas y CRM para marcas&nbsp;globales.',bio],
  ['Diseñadora gráfica (UBA) y Senior Software Engineer, con más de 10 años de experiencia en publicidad digital, desarrollo de experiencias interactivas y CRM para marcas globales.',bio],
  ['Trabajé 10 años en R/GA, una agencia digital internacional, haciendo sitios, campañas y emails para marcas grandes.','Cuento con 10 años de experiencia profesional en diseño y desarrollo digital, creando sitios web, campañas y emails para marcas de distintos rubros.'],
  ['<b>10 años</b> en agencia internacional','<b>10 años</b> de experiencia profesional'],
  ['<strong>10 años</strong> en agencia internacional','<strong>10 años</strong> de experiencia profesional'],
  ['10 años en agencia internacional','10 años de experiencia profesional']
];
const sections=['index.html','negocios','site_demo','playable-ads','maquetado','emails','instagram'];
const files=[];
function walk(path){let stat;try{stat=statSync(path)}catch(e){if(e.code==='ENOENT')return;throw e}if(stat.isDirectory()){for(const name of readdirSync(path))walk(join(path,name));}else if(path.endsWith('.html'))files.push(path);}
for(const part of sections)walk(join(dir,part));
let changed=0;
for(const file of files){const before=readFileSync(file,'utf8');let after=before;for(const [oldText,newText] of replacements)after=after.replaceAll(oldText,newText);if(after!==before){writeFileSync(file,after);changed++;console.log('Presentación unificada: '+file);}}
for(const path of ['index.html','negocios/index.html','site_demo/index.html']){const full=join(dir,path);if(!readFileSync(full,'utf8').includes(bio))throw new Error('Falta presentación profesional unificada en '+full);}
for(const file of files){const src=readFileSync(file,'utf8');if(/Trabajé 10 años en R\/GA|10 años<\/b> en agencia internacional|agencia digital internacional, haciendo sitios/.test(src))throw new Error('Presentación anterior aún visible en '+file);}
console.log('Presentación revisada: '+files.length+' HTML comerciales; '+changed+' actualizados.');
