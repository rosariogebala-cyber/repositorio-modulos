(() => {
  'use strict';
  const frame=document.getElementById('lz-promo-frame'), instruction=document.getElementById('lz-promo-instruction'), full=document.getElementById('lz-promo-full');
  const choices=Array.from(document.querySelectorAll('[data-promo]'));
  if(!frame||!instruction||!full||!choices.length)return;
  const promos={
    pingui:{url:'/negocios/gamificacion/pingui/',title:'Pingüi Helados: juego interactivo de atrapar helados',instruction:'Pingüi Helados: atrapá cinco gustos para desbloquear un 10% OFF de ejemplo.'},
    tranvia:{url:'/negocios/gamificacion/tranvia/',title:'Café Tranvía: raspadita promocional interactiva',instruction:'Café Tranvía: raspá el 60% y descubrí un café gratis con tu próxima medialuna.'},
    fruti:{url:'/negocios/gamificacion/fruti/',title:'FrutiPópolis: memory promocional interactivo',instruction:'FrutiPópolis: encontrá los seis pares de frutas y desbloqueá un 2×1 en jugos.'}
  };
  for(const b of choices)b.addEventListener('click',()=>{
    const p=promos[b.dataset.promo];if(!p)return;
    choices.forEach(c=>c.setAttribute('aria-pressed',String(c===b)));
    instruction.textContent=p.instruction;frame.title=p.title;full.href=p.url;
    if(frame.getAttribute('src')!==p.url)frame.src=p.url;
  });
})();