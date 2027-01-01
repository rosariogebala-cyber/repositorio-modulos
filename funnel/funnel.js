(() => {
  "use strict";
  const $ = s => document.querySelector(s);
  const screen = $("#screen");
  const state = { gameInterest:"", planInterest:"", serviceInterest:"", sector:"", other:"", offering:[], audience:[], differentiator:[], market:"", goal:"", sections:[], functions:[], style:"", tone:[], motion:"", colors:"", font:"", inspiration:"", avoid:[], materials:[], business:"", name:"", reference:"", timeline:"", budget:"", notes:"", contact:"", consent:false, website_check:"" };
  let requestId="", requestSignature="";
  const localPreview=!["lanzate.com.ar","www.lanzate.com.ar"].includes(location.hostname);
  let step = 0, quick = false;
  const planNames = Object.freeze({presencia:"Web Presencia",ventas:"Web Ventas",autogestionable:"Web Autogestionable",suscripcion:"Web por suscripción"});
  const gameOptions = ["Promociones y descuentos","Minijuegos personalizados","Tests y recomendadores","Prefiero que Lánzate me proponga una idea","Por ahora, no"];
  const params = new URLSearchParams(location.search);
  const allowedSources=["asesor","campana","tienda","juego","email","proyectos","studio","negocios"];const origin=allowedSources.includes(params.get("origen"))?params.get("origen"):"directo";if(params.get("servicio")==="integral")state.serviceInterest="Web + email + ads";
  if(params.get("interactivo")==="1") state.gameInterest=gameOptions[3];
  if(Object.hasOwn(planNames,params.get("plan"))) state.planInterest=planNames[params.get("plan")];
  const quickPalettes = {calida:"Neutros y cálidos",natural:"Fresca y natural",creativa:"Vibrante y creativa",elegante:"Sobria y elegante"};
  function startQuick(prefill={}) {
    quick=true;
    state.business=String(prefill.business||state.business||"").slice(0,120);
    state.sector=sectors.some(x=>x[1]===prefill.sector)?prefill.sector:(state.sector||"");
    state.reference=String(prefill.reference||state.reference||"").slice(0,200);
    state.colors=quickPalettes[prefill.palette]||state.colors;
    state.goal=state.goal||({[planNames.ventas]:"Vender productos",[planNames.autogestionable]:"Gestionar mi catálogo",[planNames.suscripcion]:"Generar confianza y profesionalizar mi marca"}[state.planInterest]||"Recibir más consultas");window.LZTrack?.("brief_start","quick");
    state.style=state.style||"A definir con Lanzate";
    state.sections=state.sections.length?state.sections:["Servicios","Contacto por WhatsApp"];
    go(8);
  }
  const sectors = [["🍴","Gastronomía"],["🧴","Estética y belleza"],["🩺","Salud y bienestar"],["🛍️","Comercio y productos"],["💼","Servicios profesionales"],["🏠","Inmobiliaria y construcción"],["📚","Educación"],["🏃","Deportes y fitness"],["✈️","Turismo"],["🎉","Eventos y entretenimiento"],["🛠️","Oficios y servicios técnicos"],["🎨","Arte, diseño y cultura"],["✨","Otro rubro / a definir"]];
  const goals = [["💬","Recibir más consultas"],["👥","Conseguir nuevos clientes"],["🛒","Vender productos"],["📅","Recibir reservas o turnos"],["⭐","Generar confianza y profesionalizar mi marca"],["🖼️","Mostrar mis trabajos"],["📣","Dar a conocer mi negocio"],["🛍️","Gestionar mi catálogo"],["📩","Captar contactos o inscripciones"]];
  const common = ["Servicios","Sobre el negocio","Testimonios","Ubicación y horarios","Contacto por WhatsApp"];
  const specific = {
    "Gastronomía":["Menú y precios","Reservas","Delivery o pedidos","Fotos del local"],
    "Estética y belleza":["Tratamientos y precios","Turnos online","Antes y después","Equipo profesional"],
    "Salud y bienestar":["Especialidades","Turnos","Equipo profesional","Obras sociales"],
    "Comercio y productos":["Catálogo de productos","Precios y promociones","Compra online","Envíos y pagos"],
    "Servicios profesionales":["Portfolio","Solicitar presupuesto","Equipo profesional","Casos de éxito"],
    "Inmobiliaria y construcción":["Propiedades o proyectos","Galería","Tasaciones o presupuestos","Filtros de búsqueda"],
    "Educación":["Cursos y programas","Inscripciones","Docentes","Horarios y modalidades"],
    "Deportes y fitness":["Clases y horarios","Planes y precios","Reservas","Entrenadores"],
    "Turismo":["Destinos y paquetes","Reservas","Promociones","Galería de fotos"]
  };
  const offers = {
    "Gastronomía":["Restaurante o bar","Café / pastelería","Catering o eventos","Delivery / take away","Productos gastronómicos"],
    "Estética y belleza":["Peluquería / barbería","Tratamientos faciales o corporales","Uñas / maquillaje","Spa / masajes","Productos de belleza"],
    "Salud y bienestar":["Atención profesional","Centro o consultorio","Terapias y bienestar","Atención virtual","Servicios a domicilio"],
    "Comercio y productos":["Productos físicos","Productos artesanales","Productos digitales","Venta mayorista","Venta minorista","Tienda con local"],
    "Servicios profesionales":["Consultoría / asesoramiento","Servicios especializados","Estudio o agencia","Profesional independiente","Capacitación"],
    "Inmobiliaria y construcción":["Venta / alquiler de propiedades","Arquitectura / diseño","Construcción y reformas","Administración / tasaciones"],
    "Educación":["Clases particulares","Cursos online","Institución educativa","Talleres y capacitaciones","Programas y membresías"],
    "Deportes y fitness":["Clases grupales","Entrenamiento personalizado","Gimnasio / centro deportivo","Club / academia","Planes online"],
    "Turismo":["Alojamiento","Excursiones y experiencias","Agencia de viajes","Transporte / traslados","Paquetes turísticos"],
    "Eventos y entretenimiento":["Eventos privados","Salón / espacio","Shows y artistas","Experiencias para grupos","Producción de eventos"],
    "Oficios y servicios técnicos":["Instalaciones","Reparación / mantenimiento","Servicios a domicilio","Venta e instalación","Servicios para empresas"],
    "Arte, diseño y cultura":["Obras / productos creativos","Servicios de diseño","Fotografía / audiovisual","Talleres y muestras","Portfolio profesional"]
  };
  const audienceOptions=["Personas particulares","Familias","Jóvenes / estudiantes","Adultos","Empresas y comercios","Profesionales","Público local","Público de todo el país","Público internacional"];
  const differentialOptions=["Calidad","Experiencia","Atención personalizada","Precio competitivo","Rapidez y facilidad","Diseño / originalidad","Productos propios","Cercanía y confianza"];
  const palettes=[
    ["Neutros y cálidos",["#f4e9dc","#c4a486","#564034"]],
    ["Sobria y elegante",["#e9e5dc","#25282e","#a68c59"]],
    ["Fresca y natural",["#e8f2e6","#85a88b","#294e40"]],
    ["Suave y pastel",["#f4dce7","#d0c8f4","#b7dce8"]],
    ["Vibrante y creativa",["#ffcc36","#ff5b76","#5538ec"]],
    ["Moderna y minimalista",["#f4f4f6","#22242b","#929cae"]],
    ["Ya tengo colores de marca",[]],
    ["Que Lanzate me recomiende",[]]
  ];
  const avoidOptions=["Diseño genérico","Demasiado texto","Colores muy fuertes","Demasiadas animaciones","Estética demasiado seria","Diseño recargado","Nada en particular"];
  const styles = [
    ["Suave y minimalista","Tonos claros, sutileza y aire","estetica.webp"],
    ["Premium y elegante","Oscuro, cálido y sofisticado","barberia.webp"],
    ["Profesional y limpio","Ordenado, sobrio y confiable","inmobiliaria.webp"],
    ["Fresco y visual","Color, imágenes y naturaleza","viajes.webp"],
    ["Cercano y moderno","Amigable y profesional","idiomas.webp"],
    ["Creativo e impactante","Tipografía fuerte y contrastes","creativa.jpg"]
  ];
  const interactiveStyles = [
    {name:"Honorio",type:"Interactiva y lúdica",desc:"El visitante explora, elige opciones y participa.",feature:"Planificador, recorrido y checklist",url:"https://www.lanzate.com.ar/propuestas/honorio-4171b980ec.html",art:"party"},
    {name:"Animal",type:"Experiencia de marca",desc:"Una identidad con historia y elementos para descubrir.",feature:"Piano interactivo y relato bilingüe",url:"https://www.lanzate.com.ar/propuestas/animal-e16d1c257d.html",art:"piano"},
    {name:"Negro Urban Barber",type:"Inmersiva y dinámica",desc:"Un recorrido visual con personalización e interacción.",feature:"Reserva guiada y secuenciador",url:"https://www.lanzate.com.ar/propuestas/negro-bc5e2d1c27.html",art:"beat"}
  ];
  const materials = [["🎨","Logo"],["📸","Fotos propias"],["📱","Instagram o redes"],["🌐","Una web existente"],["📝","Textos o información comercial"],["🚀","Estoy arrancando de cero"]];
  const functions = [["💬","WhatsApp"],["✉️","Formulario de contacto"],["📅","Turnos o reservas"],["🛒","Compra online"],["🔎","Buscador o filtros"],["🌐","Varios idiomas"],["📍","Mapa"],["🎮","Experiencias interactivas"],["📲","Integración con redes"],["❓","A definir"]];
  const tones = [["✨","Elegante y sofisticada"],["💡","Creativa y disruptiva"],["🤝","Cercana y humana"],["🧭","Clara y profesional"],["⚡","Dinámica y enérgica"],["🌿","Natural y tranquila"],["🎨","Colorida y lúdica"]];
  const stageLabels = ["","Tu rubro","Tu negocio y público","Tu objetivo","Qué necesita tu web","Tu estilo","Identidad y referencias","Tu material","Datos del negocio","Tu propuesta"];
  const headlines = ["Las buenas ideas merecen despegar.","Primero, tu negocio.","Conozcámonos un poco más.","Definamos el rumbo.","Tu web empieza a tomar forma.","Hagámosla a tu estilo.","Tu identidad, tus reglas.","Todo suma.","Ya casi despegamos.","¡Listos para despegar!"];
  function make(tag, cls, content) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content !== undefined) node.textContent = content;
    return node;
  }
  function button(label, cls, fn) {
    const node = make("button", cls, label); node.type = "button"; node.addEventListener("click", fn); return node;
  }
  function heading(title, desc, intro=false) {
    const h = make("h1", intro?"intro-title":"",title); h.tabIndex=-1; screen.append(h);
    screen.append(make("p",intro?"sub intro-copy":"sub",desc));
    return h;
  }
  function go(n, focus=true) { step=n; render(focus); }
  function actions(next, back=true, label="Continuar →", disabled=false) {
    const bar=make("div","actions");
    if(back) bar.append(button("← Volver","back",()=>go(step-1)));
    else bar.append(make("span",""));
    const b=button(label,"btn btn-primary btn-lg",next); b.disabled=disabled; bar.append(b);
    screen.append(bar); return b;
  }
  function grid(data, key, multi=false, isStyle=false) {
    const options=make("div","options"+(isStyle?" styles":"")); const buttons=[];
    function sync() {
      buttons.forEach(([b,val])=>b.setAttribute("aria-pressed",String(multi?state[key].includes(val):state[key]===val)));
    }
    for (const item of data) {
      const value=isStyle?item[0]:item[1];
      const b=button("","option",()=>{
        if(multi){
          const selected=state[key]; const exclusive=(key==="materials" && value==="Estoy arrancando de cero")||(key==="functions"&&value==="A definir");
          if(selected.includes(value)) state[key]=selected.filter(v=>v!==value);
          else if(exclusive) state[key]=[value];
          else state[key]=[...selected.filter(v=>v!=="Estoy arrancando de cero"&&v!=="A definir"),value];
          sync();
        } else {
          if(key==="sector" && state.sector!==value){state.sections=[];state.offering=[];}
          state[key]=value;
          if(key==="sector") go(2);
          else go(step+1);
        }
      });
      if(isStyle) {
        const img=make("img");img.src="https://lanzate-studio-panel.vercel.app/crea-tu-web/referencias/"+item[2];img.alt="";img.loading="lazy";
        const label=make("span","style-label",value);label.append(make("span","style-desc",item[1]));b.append(img,label);
      } else {
        const icon=make("span","emoji",item[0]);icon.setAttribute("aria-hidden","true");b.append(icon,make("span","",value));
      }
      buttons.push([b,value]); options.append(b);
    }
    screen.append(options); sync(); return options;
  }
  function styleChooser() {
    const recommendation=button("","recommendation",()=>{state.style="A definir con Lanzate";go(6)});
    const rocket=make("span","recommend-icon");rocket.append(make("i","bi bi-rocket-takeoff-fill"));rocket.setAttribute("aria-hidden","true");
    const copy=make("span","recommend-copy");copy.append(make("strong","","Prefiero que Lanzate me recomiende un estilo"),make("small","","Te proponemos la estructura y estética que mejor se adapten a tu negocio."));
    recommendation.append(rocket,copy,make("span","recommend-arrow","→"));
    screen.append(recommendation);

    const classicChoice=button("","classic-choice",()=>{state.style="Web clásica y funcional · Navegación tradicional, secciones claras y contacto directo";go(6)});
    const classicArt=make("span","classic-art");classicArt.setAttribute("aria-hidden","true");
    const miniNav=make("span","classic-mini-nav");miniNav.append(make("span","",""),make("span","",""),make("span","",""));
    const miniHero=make("span","classic-mini-hero");miniHero.append(make("span","classic-mini-text"),make("span","classic-mini-photo"));
    const miniSections=make("span","classic-mini-sections");for(let i=0;i<3;i++)miniSections.append(make("span",""));
    classicArt.append(miniNav,miniHero,miniSections);
    const classicCopy=make("span","classic-choice-copy");classicCopy.append(make("strong","","Web clásica y funcional"),make("small","","Inicio, servicios, información y contacto. Una navegación clara, simple y profesional."));
    classicChoice.append(classicArt,classicCopy,make("span","recommend-arrow","→"));screen.append(classicChoice);

    const section=make("section","style-section");
    section.append(make("h2","","Experiencias interactivas"),make("p","style-intro","Sitios donde el usuario puede explorar, jugar o personalizar su visita. Probá las demos."));
    const cards=make("div","interactive-grid");
    for(const item of interactiveStyles) {
      const card=make("article","interactive-card");
      const art=make("div","experience-art "+item.art);art.setAttribute("aria-hidden","true");
      if(item.art==="party"){
        art.append(make("span","confetti confetti-a","✦"),make("span","confetti confetti-b","✶"));
        const count=make("div","party-count");count.append(make("span","","−"),make("b","","7"),make("span","","+"));art.append(count,make("span","party-tag","¡A festejar!"));
      }else if(item.art==="piano"){
        art.append(make("span","piano-label","ANIMAL"));
        const keys=make("div","piano-keys");for(let i=0;i<9;i++) keys.append(make("span",i===4?"hit":""));art.append(keys);
      }else{
        art.append(make("span","beat-label","NUB / SESSION"));
        const pads=make("div","beat-pads");for(let i=0;i<24;i++) pads.append(make("span",[0,3,7,9,12,16,19,22].includes(i)?"on":""));art.append(pads);
      }
      const info=make("div","experience-info");info.append(make("h3","",item.type),make("p","experience-name",item.name),make("p","experience-desc",item.desc),make("p","experience-feature",item.feature));
      const links=make("div","experience-actions");
      const demo=make("a","demo-link","Ver demo ↗");demo.href=item.url;demo.target="_blank";demo.rel="noopener noreferrer";demo.setAttribute("aria-label","Ver demo de "+item.name+" (abre en otra pestaña)");
      const select=button("Elegir","btn btn-primary btn-sm",()=>{state.style=item.type+" · Referencia: "+item.name+" ("+item.url+")";go(6)});select.setAttribute("aria-label","Elegir "+item.type+" — "+item.name);
      links.append(demo,select);info.append(links);card.append(art,info);cards.append(card);
    }
    section.append(cards);screen.append(section);
    const classic=make("details","classic-styles");const summary=make("summary","classic-summary");const text=make("span","");text.append(make("strong","","Ver referencias de webs clásicas"),make("small","","6 opciones de estética para una estructura tradicional."));summary.append(text,make("span","classic-chevron","⌄"));classic.append(summary);
    // Reuse the original visual cards, but keep them clearly grouped as classic structures.
    const classicGrid=grid(styles,"style",false,true);classic.append(classicGrid);screen.append(classic);
    if(styles.some(item=>item[0]===state.style))classic.open=true;
  }
  function field(form,label,key,placeholder,required=false,area=false,max=area?500:160) {
    const wrap=make("label","",label);const input=make(area?"textarea":"input");
    input.name=key; input.placeholder=placeholder;input.value=state[key];input.required=required;input.maxLength=max;
    if(area) input.rows=3;
    input.addEventListener("input",()=>state[key]=input.value);
    wrap.append(input);form.append(wrap);return input;
  }
  function choiceField(form,label,key,choices) {
    const wrap=make("label","",label),select=make("select");select.name=key;
    const empty=make("option","","Sin definir");empty.value="";select.append(empty);
    for(const value of choices){const opt=make("option","",value);opt.value=value;select.append(opt);}
    select.value=state[key];select.addEventListener("change",()=>state[key]=select.value);wrap.append(select);form.append(wrap);
  }
  // Compact selection groups stay on the same screen and require no text entry.
  function chips(title,key,values,multi=true,parent=screen) {
    const group=make("section","pick-group");const h=make("h2","pick-title",title);h.id="pick-"+key;group.setAttribute("aria-labelledby",h.id);
    const options=make("div","pick-options");const items=[];
    function sync(){for(const [b,value] of items)b.setAttribute("aria-pressed",String(multi?state[key].includes(value):state[key]===value));}
    for(const value of values){
      const b=button(value,"pick-chip",()=>{
        if(multi){const selected=state[key];state[key]=selected.includes(value)?selected.filter(x=>x!==value):value==="Nada en particular"?[value]:[...selected.filter(x=>x!=="Nada en particular"),value];}
        else state[key]=state[key]===value?"":value;
        sync();
      });items.push([b,value]);options.append(b);
    }
    group.append(h,options);parent.append(group);sync();return group;
  }
  function palettePicker(){
    const group=make("section","pick-group");group.append(make("h2","pick-title","¿Qué paleta te gusta? (opcional)"));
    const options=make("div","palette-options");const items=[];
    function sync(){items.forEach(([b,value])=>b.setAttribute("aria-pressed",String(state.colors===value)));}
    for(const [label,colors] of palettes){
      const value=label+(colors.length?" ("+colors.join(", ")+")":"");
      const b=button("","palette-choice",()=>{state.colors=state.colors===value?"":value;sync()});
      const bar=make("span","palette-swatches");bar.setAttribute("aria-hidden","true");
      if(colors.length){for(const color of colors){const swatch=make("span");swatch.style.backgroundColor=color;bar.append(swatch);}}
      else bar.append(make("span","palette-null",label.startsWith("Ya")?"🎨":"✦"));
      b.append(bar,make("span","",label));items.push([b,value]);options.append(b);
    }
    group.append(options);screen.append(group);sync();
  }
  function colorDirection(){return [state.colors,state.font?"Tipografía: "+state.font:""].filter(Boolean).join(" · ");}
  function summaryPairs() {
    return [
      ["Negocio",state.business.trim()],["Nombre",state.name.trim()],["Contacto",state.contact.trim()],["Rubro",state.sector],
      ["Qué ofrece",state.offering.join(", ")],["Público objetivo",state.audience.join(", ")],["Diferencial",state.differentiator.join(", ")],["Alcance geográfico",state.market],
      ["Objetivo",state.goal],["Plan de interés",state.planInterest],["Gamificación",state.gameInterest],["Servicios adicionales",state.serviceInterest],["Contenido",state.sections.join(", ")||"A definir"],["Funcionalidades",state.functions.join(", ")],["Estilo",state.style],
      ["Sensación de marca",state.tone.join(", ")],["Animaciones",state.motion],["Colores / identidad",colorDirection()],["Referencias de diseño",state.inspiration.trim()],["Qué evitar",state.avoid.join(", ")],
      ["Material",state.materials.join(", ")||"A definir"],["Instagram / web del negocio",state.reference.trim()],["Plazo",state.timeline],["Presupuesto orientativo",state.budget.trim()],["Comentarios",state.notes.trim()]
    ].filter(([,v])=>v);
  }
  function validContact(value) {
    const v=value.trim(), phone=v.replace(/\D/g,"");
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)||(/^[+\d\s().-]+$/.test(v)&&phone.length>=8&&phone.length<=15);
  }
  function newId(){
    if(crypto.randomUUID)return crypto.randomUUID();
    const bytes=crypto.getRandomValues(new Uint8Array(16));bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128;
    const h=Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("");
    return h.slice(0,8)+"-"+h.slice(8,12)+"-"+h.slice(12,16)+"-"+h.slice(16,20)+"-"+h.slice(20);
  }
  function payload(){
    return {schema_version:2,business:state.business,name:state.name,contact:state.contact,sector:state.sector,offering:state.offering.join(", "),audience:state.audience.join(", "),differentiator:state.differentiator.join(", "),market:state.market,goal:state.goal,sections:state.sections,functions:state.functions,style:state.style,tone:state.tone,motion:state.motion,colors:colorDirection(),inspiration:state.inspiration,avoid:state.avoid.join(", "),materials:state.materials,reference:state.reference,timeline:state.timeline,budget:state.budget,notes:[origin!=="directo"?"Origen comercial: "+origin:"",state.serviceInterest?"Servicios de interés: "+state.serviceInterest:"",state.planInterest?"Plan de interés: "+state.planInterest:"",state.gameInterest?"Gamificación: "+state.gameInterest:"",state.notes].filter(Boolean).join("\n")};
  }
  function confirmation(id,preview){
    screen.replaceChildren();
    heading(preview?"¡Así se vería la confirmación!":"¡Recibimos tu brief! 🚀",preview?"Modo de prueba: no se enviaron ni se guardaron datos reales.":"Ya tenemos tus respuestas. Te vamos a contactar para coordinar la propuesta.");
    const box=make("div","saved-confirmation");box.append(make("i","bi bi-check-lg"),make("strong","",preview?"Envío simulado":"Solicitud registrada"),make("span","","Referencia: "+id));screen.append(box);
    if(preview){const link=make("a","btn btn-primary btn-lg","Ver panel de prueba →");link.href="/maquetas/briefs.html";screen.append(link);}
    else {
      const number=String(window.SITE?.whatsapp||"").replace(/\D/g,"");
      if(number){
        screen.append(make("p","sub","Si nos avisás por WhatsApp, podremos ver tu solicitud más rápido. No hace falta escribir nada."));
        const message=["¡Hola, Lanzate! 🚀 Acabo de completar mi brief web.","","Negocio: "+state.business.trim(),"Rubro: "+state.sector,"Objetivo: "+state.goal,...(state.planInterest?["Plan de interés: "+state.planInterest]:[]),...(state.gameInterest?["Gamificación: "+state.gameInterest]:[]),"Referencia de solicitud: "+id,"","El brief completo ya está guardado en su administrador. ¿Podemos preparar mi propuesta?"].join("\n");
        const wa=make("a","btn btn-whatsapp-brief btn-lg btn-block");
        wa.append(make("i","bi bi-whatsapp"),document.createTextNode(" Avisar a Lanzate por WhatsApp"));
        wa.href="https://wa.me/"+number+"?text="+encodeURIComponent(message);wa.target="_blank";wa.rel="noopener noreferrer";
        screen.append(wa,make("p","privacy","Se abre WhatsApp con el mensaje listo. Tocá Enviar para avisarnos. Tu brief ya está guardado, aunque no lo envíes."));
      }else screen.append(make("p","privacy","Tu brief ya está guardado."));
    }
  }
  async function submitBrief(b,status){
    if(localPreview){confirmation("DEMO-LOCAL",true);return;}
    if(!state.consent||!validContact(state.contact)){go(8);return;}
    const data=payload(),signature=JSON.stringify(data);
    if(signature!==requestSignature){requestSignature=signature;requestId=newId();}
    b.disabled=true;b.textContent="Guardando…";status.textContent="";
    try{
      const r=await fetch(window.LANZATE_BRIEF_API,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:requestId,payload:data,consent:state.consent,website_check:state.website_check})});
      const result=await r.json();
      if(!r.ok||result.saved!==true||result.id!==requestId)throw Error(result.error||"storage");
      window.LZTrack?.("brief_saved",quick?"quick":"full");confirmation(result.id,false);
    }catch(err){
      const messages={not_configured:"El registro online todavía no está conectado. Reintentá más tarde.",rate_limit:"Recibimos varias solicitudes. Esperá un rato y reintentá.",invalid:"Revisá tus datos de contacto.",conflict:"Hubo un conflicto. Revisá el brief e intentá nuevamente."};
      status.textContent=messages[err.message]||"No pudimos confirmar el guardado. Reintentá.";
      b.disabled=false;b.textContent="Solicitar mi demo →";
    }
  }
  function brief() {return "¡Hola, Lanzate! 🚀 Completé el brief para mi demo web.\n\n"+summaryPairs().map(([k,v])=>k+": "+v).join("\n")+"\n\n¿Podemos preparar una propuesta?";}
  function render(focus=false) {
    screen.replaceChildren();screen.classList.remove("screen");void screen.offsetWidth;screen.classList.add("screen");
    const percent=step===0?0:quick?(step===9?100:50):Math.round(step/9*100);
    $("#progress").hidden=step===0;
    $("#step-label").textContent=stageLabels[step];
    $("#step-count").textContent=quick?(step===9?"Revisión · 2 de 2":"Datos · 1 de 2"):step===9?"¡Completado!":step+" de 8";
    $("#progress-fill").style.width=percent+"%";
    $(".progress-track").setAttribute("aria-valuenow",percent);
    $("#mission-fill").style.width=percent+"%";
    const title=$("#mission-title"); title.textContent=headlines[step];
    $("#mission-caption").textContent=step===0?"Una idea, muchas posibilidades.":step===9?"Tu brief ya está preparado.":"Tu misión va tomando forma. "+percent+"%";
    if(step===0){
      const h=heading("Tu próxima web empieza acá.","Diseñamos una web original para tu marca, con un hero propio. Las referencias son inspiración, no plantillas. Contanos qué te representa y crearemos una propuesta personalizada.",true);
      h.replaceChildren(document.createTextNode("Tu próxima web "),make("em","","empieza acá."));
      const pills=make("div","intro-pills");["Diseño original","Una propuesta a medida","Sin compromiso"].forEach(p=>pills.append(make("span","",p)));screen.append(pills);
      screen.append(button("Solicitud rápida · 1 min →","btn btn-lime btn-lg",()=>startQuick()),button("Completar el brief visual · 3–4 min","btn btn-primary btn-lg",()=>{quick=false;window.LZTrack?.("brief_start","full");go(1)}));
    } else if(step===1){
      heading("¿A qué te dedicás?","Elegí el rubro que mejor representa a tu negocio.");
      grid(sectors,"sector");
      screen.append(button("← Volver","back",()=>go(0)));
    } else if(step===2){
      heading("¿Qué hace único a tu negocio?","Tocá las opciones que te representan. Podés elegir varias o continuar sin responder.");
      const offersForSector=offers[state.sector]||["Productos","Servicios","Experiencias","Capacitaciones","Profesional independiente","Otro"];
      chips("¿Qué ofrecés?","offering",offersForSector);
      chips("¿A quién querés llegar?","audience",audienceOptions);
      chips("¿Por qué te eligen?","differentiator",differentialOptions);
      const form=make("div","fields");
      choiceField(form,"¿Dónde atendés o vendés?","market",["Mi barrio o ciudad","Varias ciudades o provincias","Toda Argentina","Internacional","Online sin límite geográfico"]);
      screen.append(form);actions(()=>go(3));
    } else if(step===3){
      heading("¿Qué querés que logre tu web?","Elegí tu objetivo principal.");
      grid(goals,"goal");screen.append(button("← Volver","back",()=>go(2)));
    } else if(step===4){
      heading("¿Qué te gustaría mostrar?","Marcá las opciones que te interesan. Podés elegir varias.");
      grid([...new Set([...(specific[state.sector]||["Productos o servicios","Precios","Galería de fotos"]),...common,"Preguntas frecuentes"])].map(v=>["+",v]),"sections",true);
      const more=make("details","classic-styles");const summary=make("summary","classic-summary");
      summary.append(make("span","","¿Qué debería poder hacer el visitante? (opcional)"),make("span","classic-chevron","⌄"));more.append(summary);
      more.append(grid(functions,"functions",true));screen.append(more);if(state.functions.length)more.open=true;
      actions(()=>go(5));screen.append(button("Todavía no lo sé","text-action",()=>{state.sections=[];go(5)}));
    } else if(step===5){
      heading("¿Cuál de estas webs te gusta más?","Elegí el tipo de experiencia que imaginás, no el rubro. Mirá ejemplos y encontrá el que más te representa.");
      styleChooser();screen.append(button("← Volver","back",()=>go(4)));
    } else if(step===6){
      heading("¿Qué querés que transmita tu marca?","Elegí las sensaciones y colores que te gustan. Todo es opcional.");
      grid(tones,"tone",true);palettePicker();
      const form=make("div","fields");
      choiceField(form,"¿Cuánta interactividad imaginás?","motion",["Minimal: apenas animaciones","Movimiento sutil y fluido","Una experiencia dinámica con scroll y transiciones","Muy interactiva: explorar, jugar o personalizar","Prefiero que Lanzate lo defina"]);
      screen.append(form);
      const more=make("details","classic-styles");const summary=make("summary","classic-summary");
      summary.append(make("span","","Más preferencias de diseño (opcional)"),make("span","classic-chevron","⌄"));more.append(summary);
      chips("¿Qué tipo de tipografía preferís?","font",["Moderna y geométrica","Editorial con personalidad","Clásica y elegante","Creativa y atrevida","Que Lanzate elija"],false,more);
      chips("¿Qué querés evitar?","avoid",avoidOptions,true,more);screen.append(more);if(state.font||state.avoid.length)more.open=true;
      actions(()=>go(7));screen.append(button("Confío en Lanzate","text-action",()=>go(7)));
    } else if(step===7){
      heading("¿Qué tenés preparado?","No hace falta tener todo para empezar. Seleccioná lo que ya tenés.");
      grid(materials,"materials",true);actions(()=>go(8));
    } else if(step===8){
      heading(quick?"Solicitá tu demo a medida.":"¡Ya casi estamos!",quick?"Contanos lo básico para diseñar una propuesta original de tu marca.":"Solo necesitamos el nombre de tu negocio y un medio de contacto.");
      const form=make("form","fields");
      const business=field(form,"Nombre del negocio *","business","Ej. Alma Estética",true,false,120);
      business.addEventListener("input",()=>business.setCustomValidity(""));
      if(quick){
        choiceField(form,"Rubro *","sector",sectors.map(x=>x[1]));
        const sector=form.querySelector('select[name="sector"]');sector.required=true;
      }
      if(quick&&(state.planInterest||state.serviceInterest)){const selection=make("p","lz-quick-selection");selection.textContent="Tu selección: "+[state.planInterest,state.serviceInterest].filter(Boolean).join(" · ");form.append(selection);}
      const optional=make("details","classic-styles");const optionalSummary=make("summary","classic-summary");optionalSummary.append(make("span","","Contanos un poco más (opcional)"),make("span","classic-chevron","⌄"));optional.append(optionalSummary);const optionalFields=make("div","fields");
      if(quick){field(optionalFields,"Instagram o web","reference","@tunegocio",false,false,200);choiceField(optionalFields,"Tu objetivo","goal",goals.map(x=>x[1]));choiceField(optionalFields,"¿Qué plan te interesa?","planInterest",Object.values(planNames));}
      choiceField(optionalFields,"¿Te gustaría sumar una experiencia interactiva?","gameInterest",gameOptions);
      choiceField(optionalFields,"¿Qué otros servicios te interesan?","serviceInterest",["Solo web","Email marketing","Ads y publicidad interactiva","Web + email + ads","Prefiero que me asesoren"]);
      optional.append(optionalFields);form.append(optional);
      const contact=field(form,"WhatsApp o email *","contact","Ej. +54 9 11 1234 5678",true);
      contact.autocomplete="on";contact.addEventListener("input",()=>contact.setCustomValidity(""));
      const extras=make("details","classic-styles");const extraSummary=make("summary","classic-summary");extraSummary.append(make("span","","Plazo y presupuesto (opcional)"),make("span","classic-chevron","⌄"));extras.append(extraSummary);
      const extraFields=make("div","fields");
      choiceField(extraFields,"¿Cuándo te gustaría tenerla?","timeline",["Lo antes posible","En las próximas semanas","En 1 a 2 meses","No tengo fecha definida"]);
      choiceField(extraFields,"¿Tenés un presupuesto pensado?","budget",["Tengo un presupuesto definido","Quiero recibir una propuesta personalizada","Necesito una recomendación"]);
      extras.append(extraFields);form.append(extras);if(state.timeline||state.budget)extras.open=true;
      const honey=field(form,"Dejar vacío","website_check","");honey.tabIndex=-1;honey.autocomplete="off";honey.parentElement.classList.add("brief-honeypot");honey.parentElement.setAttribute("aria-hidden","true");
      const consentLabel=make("label","consent-row");const consent=make("input");consent.type="checkbox";consent.required=true;consent.checked=state.consent;consent.addEventListener("change",()=>state.consent=consent.checked);
      consentLabel.append(consent,make("span","","Acepto que Lanzate guarde estos datos y me contacte para preparar mi propuesta. No se solicitan datos sensibles."));form.append(consentLabel);
      if(localPreview)form.append(make("p","preview-warning","Vista de prueba. Usá datos ficticios; no se guardarán ni enviarán a un servidor."));
      const bar=make("div","actions");bar.append(button("← Volver","back",()=>{if(quick){quick=false;go(0)}else go(7)}));
      const submit=make("button","btn btn-primary btn-lg","Ver mi brief →");submit.type="submit";bar.append(submit);form.append(bar);
      form.addEventListener("submit",e=>{e.preventDefault();if(!state.business.trim()){business.setCustomValidity("Ingresá el nombre de tu negocio.");business.reportValidity();return}if(!validContact(state.contact)){contact.setCustomValidity("Ingresá un WhatsApp o un email válido.");contact.reportValidity();return}window.LZTrack?.("brief_review",quick?"quick":"full");go(9)});
      screen.append(form);
    } else {
      heading("¡Tenemos rumbo! 🚀","Revisá tus respuestas y mandanos el brief. Así podemos preparar tu demo.");
      const dl=make("dl","summary"); summaryPairs().forEach(([k,v])=>{const row=make("div");row.append(make("dt","",k),make("dd","",v));dl.append(row)});screen.append(dl);
      const saveStatus=make("p","notice");saveStatus.setAttribute("role","status");
      const save=button(localPreview?"Probar solicitud (modo local) →":"Solicitar mi demo →","btn btn-lime btn-lg btn-block",()=>submitBrief(save,saveStatus));
      const saveActions=make("div","actions");saveActions.append(save);screen.append(saveActions,saveStatus);
      screen.append(make("p","privacy",localPreview?"La prueba local no guarda datos ni envía mensajes.":"Primero guardamos tu brief de forma privada. Después podés avisar a Lanzate por WhatsApp con un mensaje listo."));
      const status=make("p","notice");status.setAttribute("role","status");
      const links=make("div","actions");links.append(button("← Revisar respuestas","back",()=>go(quick?8:1)),button("Copiar brief","text-action",async()=>{try{await navigator.clipboard.writeText(brief());status.textContent="Brief copiado."}catch{status.textContent="No se pudo copiar. Podés seleccionar el resumen."}}));screen.append(links,status);
    }
    if(focus){screen.querySelector("h1")?.focus({preventScroll:true});if(window.matchMedia("(max-width:850px)").matches) $(".question-shell").scrollIntoView({block:"start",behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});}
  }
  if(params.get("rapido")==="1"){
    let prefill={};
    try{prefill=JSON.parse(sessionStorage.getItem("lanzate-quick-brief")||"{}")||{};sessionStorage.removeItem("lanzate-quick-brief")}catch{}
    startQuick(prefill);
  }else render();
})();

