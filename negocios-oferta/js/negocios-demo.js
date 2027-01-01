(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const frame = $('lz-experience-frame');
  const buttons = Array.from(document.querySelectorAll('button[data-experience]'));
  if (!frame || !buttons.length) return;
  const projects = {
    barberia: {
      name: 'La Esquilada',
      url: '/negocios/proyectos/barberia-la-esquilada/',
      instruction: 'Arrastrá la máquina sobre las letras para cortarles el pelo y probá elegir tu turno.'
    },
    piano: {
      name: 'Compás',
      url: '/negocios/proyectos/barberia-compas/',
      instruction: 'Tocá las teclas del piano y escuchá las notas. Explorá los servicios y probá reservar un turno.'
    },
    marea: {
      name: 'Marea Yoga',
      url: '/negocios/proyectos/yoga-marea/',
      instruction: 'Tocá el sol para hacer una pausa y respirar. Explorá los horarios y probá reservar una clase.'
    },
    pingui: {name:'Pingüi Helados',url:'/negocios/proyectos/pingui-tienda/',instruction:'Elegí sabores, armá tu caja y probá el carrito. Explorá también la gestión de stock de ejemplo.'}
  };
  function select(button) {
    const project = projects[button.dataset.experience];
    if (!project) return;
    buttons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    $('lz-experience-name').textContent = project.name;
    $('lz-experience-instruction').textContent = project.instruction;
    $('lz-experience-full').href = project.url;
    frame.title = project.name + ' — demo interactiva de Lánzate';
    if (frame.getAttribute('src') !== project.url) frame.src = project.url;
  }
  buttons.forEach(button => button.addEventListener('click', () => select(button)));
})();
