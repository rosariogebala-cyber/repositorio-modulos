/* GA4 de Lánzate: medición opt-in, sin datos de contacto. */
(function () {
  "use strict";
  var cfg = (window.SITE || {}).medicion || {};
  var silent = document.currentScript && document.currentScript.hasAttribute("data-lz-silent");
  if(silent && window.top !== window) return;
  var ga4 = (cfg.ga4 || (silent ? "G-H6GGJ7DP2W" : "")).trim();
  var enabled = location.protocol === "https:" && location.hostname === "www.lanzate.com.ar" && (/^\/(negocios|funnel)(?:\/|$)/.test(location.pathname)||(silent&&location.pathname==="/")) && /^G-[A-Z0-9]+$/.test(ga4);
  document.querySelectorAll("[data-medicion-on]").forEach(function (el) { el.hidden = !enabled; });
  document.querySelectorAll("[data-medicion-off]").forEach(function (el) { el.hidden = enabled; });
  document.querySelectorAll("[data-medicion-lista]").forEach(function (el) { el.textContent = "Google Analytics"; });
  if (!enabled) return;
  var key = "lanzate-negocios-analytics-v1", choice = "", started = false;
  try { choice = localStorage.getItem(key) || ""; } catch (e) {}
  if (silent && choice !== "yes") return;
  function start() {
    if (started) return;
    started = true;
    window["ga-disable-" + ga4] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("consent", "default", { analytics_storage: "granted", ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied" });
    window.gtag("js", new Date());
    var url = new URL(location.href), clean = new URL(url.origin + url.pathname), referrer = "";
    ["utm_source","utm_medium","utm_campaign","utm_content","utm_term"].forEach(function (k) {
      var v = url.searchParams.get(k);
      if (v && /^[a-zA-Z0-9_.-]{1,100}$/.test(v)) clean.searchParams.set(k,v);
    });
    try { if (document.referrer) referrer = new URL(document.referrer).origin; } catch (e) {}
    window.gtag("config", ga4, {
      allow_google_signals: false, allow_ad_personalization_signals: false,
      cookie_domain: location.hostname, cookie_path: "/negocios/", cookie_prefix: "lanzate_negocios",
      page_location: clean.href, page_referrer: referrer
    });
    var script = document.createElement("script");
    script.async = true;
    script.src = "https://www.googletagmanager.com/gtag/js?id=" + encodeURIComponent(ga4);
    document.head.appendChild(script);
  }
  function track(name, params) {
    var consentNow = ""; try{consentNow=localStorage.getItem(key)||"";}catch(e){};
    if (started && choice === "yes" && consentNow === "yes" && window.gtag) window.gtag("event", name, Object.assign({ transport_type: "beacon" }, params || {}));
  }
  var safeEvents = {game_start:["pingui","tranvia","fruti"],game_complete:["pingui","tranvia","fruti"],shop_start:["pingui-shop"],shop_complete:["pingui-shop"],shop_stock_update:["pingui-shop"],advisor_select:["presencia","ventas","autogestionable","suscripcion"],campaign_stage:["ads","web","email"],campaign_click:["ads","web","email"],demo_select:["barberia","piano","marea","pingui"],promo_select:["pingui","tranvia","fruti"],brief_click:["presencia","ventas","autogestionable","suscripcion","general","asesor","campana"],brief_start:["quick","full"],brief_review:["quick","full"],brief_saved:["quick","full"],booking_complete:["marea"]};
  window.LZTrack = function(name,value){if(Object.hasOwn(safeEvents,name)&&safeEvents[name].includes(value))track(name,{experience:value});};
  window.addEventListener("message",function(e){if(e.origin!==location.origin||!e.data||e.data.type!=="lz-demo-event")return;var frames=[document.getElementById("lz-promo-frame"),document.getElementById("lz-experience-frame")];if(!frames.some(function(frame){return frame&&e.source===frame.contentWindow}))return;window.LZTrack(e.data.name,e.data.experience);});
  document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("button[data-experience],button[data-promo]");if(b){if(b.dataset.experience)window.LZTrack("demo_select",b.dataset.experience);if(b.dataset.promo)window.LZTrack("promo_select",b.dataset.promo);}var a=e.target.closest&&e.target.closest("a[href]");if(!a)return;try{var url=new URL(a.href);if(url.origin===location.origin&&url.pathname==="/funnel/"){var plan=url.searchParams.get("plan"),source=url.searchParams.get("origen");window.LZTrack("brief_click",source==="asesor"||source==="campana"?source:safeEvents.brief_click.includes(plan)?plan:"general");}if(a.id==="lz-campaign-link"){var stage=document.getElementById("lz-campaign-panel")?.dataset.stage;window.LZTrack("campaign_click",stage);}}catch(e){} });
  if (silent) { start(); return; }
  var rubro = (location.pathname.match(/\/rubros\/([a-z0-9-]+)/) || [])[1] || "home";
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a");
    if (!a) return;
    var host;
    try { host = new URL(a.href).hostname; } catch (e) { return; }
    if (host === "wa.me" || host === "api.whatsapp.com") {
      track("whatsapp_click", { rubro: rubro });
      if (a.hasAttribute("data-wa-boceto")) track("boceto_click", { rubro: rubro });
      var plan = a.closest(".plan"), heading = plan && plan.querySelector("h3");
      if (heading && /^(Express|Negocio|Pro)$/.test(heading.textContent.trim())) track("plan_interest", { plan_name: heading.textContent.trim(), rubro: rubro });
    }
    if (a.classList.contains("example")) track("demo_click", { rubro: rubro });
  });
  var style = document.createElement("style");
  style.textContent = ".lz-analytics{position:fixed;z-index:10000;left:16px;bottom:16px;max-width:420px;width:calc(100% - 32px);box-sizing:border-box;background:#fff;color:#20164e;border:1px solid #d7d1e3;border-radius:12px;padding:16px;box-shadow:0 8px 32px #20164e35;font:14px/1.5 Arial,sans-serif}.lz-analytics[hidden]{display:none!important}.lz-analytics strong{font-size:16px}.lz-analytics p{margin:6px 0 12px}.lz-analytics a{color:#35248e;text-decoration:underline}.lz-analytics-actions{display:flex;flex-wrap:wrap;gap:8px}.lz-analytics button{font:inherit;font-weight:bold;cursor:pointer;border:1px solid #49338c;border-radius:7px;padding:9px 12px;color:#251b53;background:white}.lz-analytics button:first-child{background:#35248e;color:white}.lz-analytics-settings{font:inherit;cursor:pointer;text-decoration:underline;background:none;border:0;color:inherit;padding:4px 0}.lz-analytics button:focus-visible,.lz-analytics-settings:focus-visible{outline:3px solid #cd6e25;outline-offset:3px}";
  style.textContent += "@media(max-width:600px){.lz-analytics{max-height:45vh;overflow:auto}.lz-consent-open .wa-float{bottom:calc(var(--lz-consent-height, 180px) + 24px)}}";
  document.head.appendChild(style);
  var panel = document.createElement("aside");
  panel.className = "lz-analytics";
  panel.setAttribute("aria-label", "Preferencias de medición");
  panel.innerHTML = '<strong>Medición de visitas</strong><p>Con tu permiso, usamos Google Analytics para mejorar Lánzate y el recorrido hacia la demo. Podés rechazarlo o cambiar tu elección cuando quieras. <a href="/negocios/privacidad.html">Privacidad</a>.</p><div class="lz-analytics-actions"><button type="button" data-choice="yes">Aceptar medición</button><button type="button" data-choice="no">Rechazar</button></div>';
  var settings = document.createElement("button");
  settings.className = "lz-analytics-settings";
  settings.type = "button";
  settings.textContent = "Preferencias de medición";
  settings.setAttribute("aria-expanded", String(!choice));
  (document.querySelector("footer") || document.body).appendChild(settings);
  document.body.appendChild(panel);
  panel.hidden = !!choice;
  function syncPanel() {
    document.body.classList.toggle("lz-consent-open", !panel.hidden);
    if (!panel.hidden) document.body.style.setProperty("--lz-consent-height", panel.offsetHeight + "px");
  }
  syncPanel();
  if (window.ResizeObserver) new ResizeObserver(syncPanel).observe(panel);
  window.addEventListener("resize", syncPanel);
  function save(next) {
    choice = next;
    try { localStorage.setItem(key, choice); } catch (e) {}
    panel.hidden = true;
    settings.setAttribute("aria-expanded", "false");
    syncPanel();
    if (settings.getBoundingClientRect().top >= 0 && settings.getBoundingClientRect().bottom <= window.innerHeight) settings.focus({preventScroll:true});
    if (choice === "yes") {
      if (started) window["ga-disable-" + ga4] = false;
      else start();
    } else if (started) {
      window["ga-disable-" + ga4] = true;
      document.cookie.split(";").forEach(function (c) {
        var name = c.split("=")[0].trim();
        if (!/^lanzate_negocios_/.test(name)) return;
        document.cookie = name + "=; Max-Age=0; path=/negocios/; domain=" + location.hostname + "; Secure; SameSite=Lax";
        document.cookie = name + "=; Max-Age=0; path=/negocios/; Secure; SameSite=Lax";
      });
    }
  }
  panel.addEventListener("click", function (ev) {
    var button = ev.target.closest("button[data-choice]");
    if (button) save(button.dataset.choice);
  });
  settings.addEventListener("click", function () {
    panel.hidden = !panel.hidden;
    syncPanel();
    settings.setAttribute("aria-expanded", String(!panel.hidden));
    if (!panel.hidden) panel.querySelector("button").focus();
  });
  if (choice === "yes") start();
})();
