(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const designs = {
    'Gastronomía':['food','El sabor de encontrarnos.','Conocé nuestra propuesta y elegí tu próximo momento.','Explorar la carta','Menú de temporada · Reservas · Ubicación'],
    'Estética y belleza':['beauty','Un momento para vos.','Descubrí experiencias pensadas para tu bienestar.','Ver tratamientos','Tratamientos · Turnos · Experiencias'],
    'Comercio y productos':['shop','Eso que estabas buscando.','Encontrá productos que te acompañan todos los días.','Ver productos','Catálogo · Novedades · Consultas'],
    'Servicios profesionales':['service','Soluciones que hacen la diferencia.','Conocé cómo podemos acompañar tu próximo proyecto.','Ver servicios','Especialidades · Experiencia · Presupuestos'],
    'Deportes y fitness':['fitness','Tu próximo desafío empieza acá.','Encontrá tu ritmo y descubrí nuestras actividades.','Explorar actividades','Clases · Horarios · Consultas'],
    'Otro rubro / a definir':['service','Una propuesta hecha para vos.','Conocé lo que hacemos y conectá con nosotros.','Conocer más','Servicios · Información · Contacto']
  };
  const form=$('lz-demo-form'),preview=$('lz-preview');
  if(form&&preview){
    const business=$('lz-business'),sector=$('lz-sector'),reference=$('lz-reference'),details=$('lz-preview-details'),action=$('lz-preview-action');
    action.setAttribute('aria-controls','lz-preview-details');action.setAttribute('aria-expanded','false');
    const close=()=>{details.hidden=true;action.setAttribute('aria-expanded','false')};
    const update=()=>{
      const [layout,title,copy,cta,detail]=designs[sector.value]||designs['Otro rubro / a definir'];
      preview.dataset.layout=layout;preview.dataset.palette=form.elements['lz-color'].value;
      $('lz-preview-name').textContent=business.value.trim()||'Tu negocio';
      $('lz-preview-kicker').textContent=sector.value.toUpperCase();
      $('lz-preview-title').textContent=title;$('lz-preview-copy').textContent=copy;
      action.textContent=cta;$('lz-preview-detail').textContent=detail;close();
    };
    form.addEventListener('input',update);form.addEventListener('change',update);
    action.addEventListener('click',()=>{details.hidden=!details.hidden;action.setAttribute('aria-expanded',String(!details.hidden))});
    $('lz-preview-close').addEventListener('click',()=>{close();action.focus()});
    form.addEventListener('submit',e=>{
      e.preventDefault();
      if(!business.value.trim()){business.setCustomValidity('Ingresá el nombre de tu negocio.');business.reportValidity();return}
      try{sessionStorage.setItem('lanzate-quick-brief',JSON.stringify({business:business.value.trim(),sector:sector.value,reference:reference.value.trim(),palette:form.elements['lz-color'].value}))}catch{}
      location.assign('/funnel/?rapido=1');
    });
    business.addEventListener('input',()=>business.setCustomValidity(''));update();
  }
  const filter=$('lz-filter'),gallery=document.querySelector('[data-examples]');
  if(filter&&gallery){
    let selected='all';
    const category=card=>{const s=card.textContent.toLowerCase();if(/barber|est[ée]tica|peluq/.test(s))return 'belleza';if(/ferreter|comerc|tienda/.test(s))return 'comercio';if(/yoga|pilates|fitness|bienestar/.test(s))return 'bienestar';if(/inmobili|propiedad/.test(s))return 'inmuebles';return 'other'};
    const apply=()=>{let visible=0;gallery.querySelectorAll('.example').forEach(card=>{card.hidden=selected!=='all'&&category(card)!==selected;if(!card.hidden)visible++});$('lz-filter-status').textContent=visible+' '+(visible===1?'ejemplo':'ejemplos');};
    filter.addEventListener('click',e=>{const b=e.target.closest('button[data-filter]');if(!b)return;selected=b.dataset.filter;filter.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));apply()});
    new MutationObserver(apply).observe(gallery,{childList:true});apply();
  }
})();
