"use strict";

const NIVELES = [
  ["nada", "E", "Sin título"],
  ["eso", "C2", "ESO"],
  ["bach", "C1", "Bachillerato o FP media"],
  ["fps", "B", "FP superior"],
  ["uni", "A", "Universidad"],
  ["", "?", "No lo dice el BOE"],
];
const MOTIVOS = {
  "sin plazo": "El anuncio no deja claro el plazo.",
  "sin calendario": "Aún no hay calendario oficial de festivos para contar el plazo.",
  "cuenta desde otro boletín": "El plazo cuenta desde otro boletín, no desde el BOE.",
  "cuenta desde el último boletín": "Cuenta desde el último boletín que lo publique: puede cerrar más tarde.",
  "no aclara qué días": "No dice si los días son hábiles: se da la fecha más temprana.",
  "agosto puede no contar": "Agosto puede no contar: míralo en el anuncio.",
  "varios plazos": "Cada plaza tiene su plazo: míralo en el anuncio.",
  "ampliado solo para algunas": "Se amplió el plazo, pero no para todas las plazas: se deja la fecha primera.",
  "reabierto solo para algunas": "Reabierto solo para algunas de estas plazas: mira si la tuya está.",
  "un cambio posterior toca el plazo": "Un anuncio posterior cambió el plazo: compruébalo.",
};
const AVISOS = {
  "corrige": "Tiene una corrección",
  "abre plazo": "Se amplió o reabrió el plazo",
  "toca el plazo": "Se cambió el plazo",
  "retira en parte": "Se retiró una parte",
};
const TURNOS = {
  discapacidad: "Turno para personas con discapacidad",
  interna: "Promoción interna",
  movilidad: "Movilidad entre administraciones",
  concurso: "Concurso entre funcionarios",
  "designación": "Libre designación entre funcionarios",
  docente: "Profesorado universitario",
  reservada: "Cupo reservado",
};
const DENTRO = ["interna", "movilidad", "concurso", "designación", "reservada"];
const FRECUENTES = [
  "Administrativo", "Auxiliar administrativo", "Policía local", "Conserje", "Trabajador social",
  "Arquitecto", "Bombero", "Educador", "Biblioteca", "Informática",
];
const MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(" ");
const SEMANA = "domingo lunes martes miércoles jueves viernes sábado".split(" ");
const TANDA = 60;

const $ = (id) => document.getElementById(id);
const mil = (n) => n.toLocaleString("es-ES", { useGrouping: "always" });
const llano = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const ficha = (id) => `https://www.boe.es/diario_boe/txt.php?id=${id}`;
const plural = (n, uno, varios) => `${mil(n)} ${n === 1 ? uno : varios}`;

function crear(etiqueta, atributos = {}, ...hijos) {
  const e = document.createElement(etiqueta);
  for (const [k, v] of Object.entries(atributos)) {
    if (v === false || v == null) continue;
    if (k in e && k !== "list") e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...hijos.filter((h) => h != null && h !== false));
  return e;
}

/* ---------------------------------------------------------------- fechas */

const aDia = (iso) => Math.round(Date.parse(iso + "T00:00:00Z") / 864e5);
const deDia = (n) => new Date(n * 864e5);
const HOY = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Madrid" }).format(new Date());

function fechaLarga(iso, conSemana = true) {
  const d = deDia(aDia(iso));
  const anio = iso.slice(0, 4) !== HOY.slice(0, 4) ? ` de ${iso.slice(0, 4)}` : "";
  const texto = `${d.getUTCDate()} de ${MESES[d.getUTCMonth()]}${anio}`;
  return conSemana ? `${SEMANA[d.getUTCDay()]} ${texto}` : texto;
}
function quedan(iso) {
  const n = aDia(iso) - aDia(HOY);
  return n === 0 ? "cierra hoy" : n === 1 ? "cierra mañana" : `quedan ${n} días`;
}

/* ----------------------------------------------------------------- datos */

let datos, puestos, vistas = TANDA;
const filtro = { estudios: new Set(), texto: "", lugar: "", quien: "todos", dia: "", nuevas: false };

// «Administrativo/a» tiene que aparecer buscando «administrativo» y «administrativa».
const buscable = (t) =>
  llano(t).replace(/(\w+)o\/a\b/g, "$1o $1a").replace(/(\w+)\/a\b/g, "$1 $1a").replace(/\/o\b/g, " ");
const palabras = (t) =>
  llano(t).split(/[^a-z0-9ñ]+/).filter((p) => p && !/^(de|del|la|el|los|las|y|en|o|a)$/.test(p))
    .map((p) => (p.length > 4 ? p.replace(/(?:([dlnrz])es|s)$/, "$1") : p))
    .map((p) => (p.length > 5 ? p.replace(/[oa]$/, "") : p));

function preparar(d) {
  datos = d;
  puestos = [];
  for (const f of d.filas) {
    if (f.c && f.c < HOY) continue;
    for (const q of f.q) {
      puestos.push({ f, q, busca: buscable(`${q.x} ${f.o} ${f.p || ""}`) });
    }
  }
}

const contiene = (p, lista) => lista.every((w) => new RegExp(`\\b${w}`).test(p.busca));

// Lo que trajo el último BOE: convocatorias nuevas y plazos que ha vuelto a abrir.
const reabierta = (f) => (f.av || []).some((a) => a.que === "abre plazo" && a.fecha === datos.ultimo);
const esNueva = (f) => f.f === datos.ultimo || reabierta(f);

function cumple(p, salvo) {
  const { f, q } = p;
  if (salvo !== "estudios" && filtro.estudios.size && !filtro.estudios.has(q.e || "")) return false;
  if (filtro.nuevas && !esNueva(f)) return false;
  if (salvo !== "dia" && filtro.dia && f.c !== filtro.dia) return false;
  if (filtro.lugar === "estado" ? f.a !== "estado" : filtro.lugar && f.p !== filtro.lugar) return false;
  if (filtro.quien === "todos" && !q.ac.some((a) => a === "libre" || a === "discapacidad") && q.ac.length) return false;
  if (filtro.quien === "discapacidad" && !q.ac.includes("discapacidad")) return false;
  if (filtro.quien === "docente" && !q.ac.includes("docente")) return false;
  if (filtro.quien === "dentro" && !q.ac.some((a) => DENTRO.includes(a))) return false;
  return !filtro.palabras?.length || contiene(p, filtro.palabras);
}

const sumar = (lista) => lista.reduce((n, p) => n + (p.q.n || 0), 0);

/* --------------------------------------------------------------- impreso */

function pintarEstudios() {
  const lista = puestos.filter((p) => cumple(p, "estudios"));
  $("estudios").replaceChildren(...NIVELES.map(([clave, letra, nombre]) => {
    const n = lista.filter((p) => (p.q.e || "") === clave).length;
    return crear("button", {
      type: "button", className: "opcion", "aria-pressed": String(filtro.estudios.has(clave)),
      onclick() {
        filtro.estudios.has(clave) ? filtro.estudios.delete(clave) : filtro.estudios.add(clave);
        cambiar(() => $("estudios").children[NIVELES.findIndex((x) => x[0] === clave)].focus());
      },
    }, crear("span", { className: "burbuja", "aria-hidden": "true" }, letra), nombre,
    crear("small", { title: `${n} puestos` }, mil(n)));
  }));
}

function pintarDias() {
  const lista = puestos.filter((p) => p.f.c && cumple(p, "dia"));
  const por = new Map();
  for (const p of lista) por.set(p.f.c, (por.get(p.f.c) || 0) + 1);
  const hoy = aDia(HOY);
  const semana = (deDia(hoy).getUTCDay() + 6) % 7;
  const lunes = semana > 4 ? hoy - semana + 7 : hoy - semana;
  const cuerpo = crear("tbody");
  for (let s = 0; s < 6; s++) {
    const tr = crear("tr");
    for (let d = 0; d < 5; d++) {
      const dia = lunes + s * 7 + d;
      const iso = deDia(dia).toISOString().slice(0, 10);
      const n = por.get(iso) || 0;
      tr.append(crear("td", {}, crear("button", {
        type: "button", className: "dia", disabled: !n && filtro.dia !== iso,
        "aria-pressed": String(filtro.dia === iso),
        "aria-label": `${fechaLarga(iso)}: ${plural(n, "puesto", "puestos")}`,
        onclick() { filtro.dia = filtro.dia === iso ? "" : iso; cambiar(() => document.querySelector(`[data-dia="${iso}"]`)?.focus()); },
        "data-dia": iso,
      }, crear("span", { className: "burbuja" }, String(deDia(dia).getUTCDate())), crear("small", {}, n ? mil(n) : "\u00a0"))));
    }
    cuerpo.append(tr);
  }
  const fin = deDia(lunes + 39).toISOString().slice(0, 10);
  const luego = lista.filter((p) => p.f.c > fin).length;
  $("dias").replaceChildren(
    crear("table", { role: "presentation" }, crear("thead", {}, crear("tr", {}, ..."LMXJV".split("").map((l) => crear("th", {}, l)))), cuerpo),
    crear("p", {}, "Debajo de cada día, los puestos que cierran." + (luego ? ` Después hay ${mil(luego)} más.` : "")),
  );
}

function pintarLugares() {
  const cuenta = new Map();
  for (const p of puestos) if (p.f.p) cuenta.set(p.f.p, (cuenta.get(p.f.p) || 0) + 1);
  const orden = [...cuenta.keys()].sort((a, b) => a.localeCompare(b, "es"));
  $("lugar").replaceChildren(
    crear("option", { value: "" }, "Toda España"),
    crear("option", { value: "estado" }, "Ministerios y organismos del Estado"),
    crear("optgroup", { label: "Provincia" }, ...orden.map((p) => crear("option", { value: p }, p))),
  );
}

function pintarFrecuentes() {
  const abiertos = puestos.filter((p) => p.q.ac.includes("libre") || p.q.ac.includes("discapacidad"));
  $("frecuentes").replaceChildren(...FRECUENTES
    .filter((t) => abiertos.some((p) => contiene(p, palabras(t))))
    .map((t) => crear("button", { type: "button", onclick() { $("texto").value = filtro.texto = t; cambiar(); } }, t)));
}

/* -------------------------------------------------------- cómo apuntarse */

// Solo cuenta lo que dice el BOE o lo que se ha comprobado; si falta un dato, lo dice.
// Cada paso es una lista de trozos: texto suelto o [dirección, texto] para un enlace.
const casa = (u) => new URL(u).hostname.replace(/^www\./, "");
const deQuien = (o) => (/^(Diputación|Mancomunidad|Comarca|Ciudad|Entidad|Agrupación|Gerencia|Fundación|Junta|Agencia|Universi|Comuni|Comisión|Cuadrilla|Mancomunitat)/.test(o) ? "de la " : "del ") + o;

function sitio(u) {
  if (/(^|\/)ips\.redsara\.es/.test(u)) return "portal de Inscripción en Pruebas Selectivas";
  if (/\/\/re[cg]\.redsara\.es/.test(u)) return "Registro Electrónico General del Estado";
  return casa(u);
}
const enBoletin = (b) => [b.u ? [b.u, b.boletin] : b.boletin, `${b.numero ? ` número ${b.numero}` : ""}, del ${b.fecha}`];

function pasos(f) {
  const { h = {}, s, b } = f;
  const lista = [];
  if (f.a === "local") {
    lista.push(b
      ? ["Lee las bases, que dicen qué papeles piden, si hay que pagar tasa y cómo se entrega todo. Están en el ", ...enBoletin(b), "."]
      : ["Lee las bases: el anuncio del BOE dice dónde se han publicado."]);
    const quien = s?.de ? `, de quien depende${/^Ayuntamiento/.test(s.de) ? " este organismo" : ""}` : "";
    if (s?.k === "sede") {
      lista.push(["Lo normal es presentar la solicitud en la ", [s.u, `sede electrónica ${deQuien(s.de || f.o)}`], `${quien}, o en persona en su registro. Las bases dicen si valen las dos cosas.`]);
    } else if (s) {
      lista.push(["Lo normal es presentar la solicitud en su sede electrónica o en su registro. No tenemos la dirección exacta de la sede: entra por la ", [s.u, `web ${deQuien(s.de || f.o)}`], `${quien}.`]);
    } else {
      lista.push(["Lo normal es presentar la solicitud en su sede electrónica o en su registro. No hemos podido comprobar la dirección, así que no la ponemos: viene en las bases."]);
    }
    return lista;
  }
  if (h.u) lista.push([`La solicitud se presenta en ${sitio(h.u) === casa(h.u) ? "" : "el "}`, [h.u, sitio(h.u)], "."]);
  else if (h.fu) lista.push(["La solicitud se presenta en el Portal Funciona, donde solo entra el personal de la Administración."]);
  else if (h.v) lista.push(["La solicitud se presenta por internet. El anuncio no da la dirección, pero la sede que cita en otros es ", [h.v, casa(h.v)], "."]);
  else if (h.se) lista.push(["La solicitud se presenta en su sede electrónica, pero el anuncio no da la dirección."]);
  else if (h.i) lista.push(["La solicitud se presenta por internet. La dirección no está clara en el anuncio."]);
  else if (h.r) lista.push(["La solicitud se entrega en el registro que indica el anuncio, en cualquier otro registro público o en Correos."]);
  else if (b) lista.push(["Este anuncio no explica cómo apuntarse. La convocatoria completa está en el ", ...enBoletin(b), "."]);
  else lista.push(["El anuncio no deja claro dónde se presenta la solicitud: ", [ficha(f.id), "míralo en el BOE"], "."]);
  if (h.u && h.r) lista.push(["También vale cualquier registro público o una oficina de Correos."]);
  if (h.i && (h.u || h.v)) lista.push(["Solo se admite por internet."]);
  if (h.m) lista.push([/^79/.test(h.m) ? `Se usa el modelo ${h.m}, que es también con el que se paga la tasa.` : `El impreso es el ${h.m} del anuncio.`]);
  return lista;
}
const enTexto = (f) => pasos(f).map((p) => p.map((t) => (Array.isArray(t) ? t[1] : t)).join("")).join(" ");
const irA = (f) => f.h?.u || f.h?.v || f.s?.u || "";

let numero = 0;
function pintarPasos(f) {
  return crear("div", { className: "pasos", id: `pasos-${++numero}`, hidden: true },
    crear("ol", {}, ...pasos(f).map((p) => crear("li", {}, ...p.map((t) => (Array.isArray(t) ? crear("a", { href: t[0] }, t[1]) : t))))),
    crear("p", {}, crear("a", { href: "#presentarla" }, "Qué necesitas para presentarla"), "."));
}

/* ----------------------------------------------------------------- lista */

function pintarFila({ f, q }) {
  const lugar = f.p && !llano(f.o).includes(llano(f.p)) ? `${f.o} (${f.p})` : f.o;
  const turnos = q.ac.filter((a) => TURNOS[a]).map((a) => TURNOS[a]);
  if (q.ac.includes("libre") && turnos.length) turnos.unshift("Turno libre");
  const extra = [turnos.map((t, i) => (i ? t[0].toLowerCase() + t.slice(1) : t)).join(" y "), q.l && "Personal laboral"].filter(Boolean).join(". ");
  const nivel = NIVELES.find((n) => n[0] === (q.e || ""));
  const burbujas = NIVELES.slice(0, 5).map(([clave, letra]) => crear("span", {
    className: "burbuja" + (clave && clave === q.e ? (q.de ? " floja" : " llena") : ""),
  }, letra));
  const hoja = pintarPasos(f);
  return crear("li", { className: "fila" },
    crear("p", { className: "plazas" }, q.n ? mil(q.n) : "–", crear("small", {}, q.n === 1 ? "plaza" : "plazas")),
    crear("div", {},
      crear("h3", { className: "puesto" }, q.x),
      crear("p", { className: "donde" }, lugar),
      extra && crear("p", { className: "matiz" }, extra + "."),
      f.f === datos.ultimo && crear("p", { className: "matiz nueva" }, `Nueva: salió en el BOE del ${fechaLarga(f.f)}.`),
      f.ab && f.ab > HOY && crear("p", { className: "matiz ojo" }, `Aún no ha empezado: se abre el ${fechaLarga(f.ab, false)}.`),
      f.m && crear("p", { className: "matiz ojo" }, MOTIVOS[f.m] || "Comprueba la fecha en el anuncio."),
      ...(f.av || []).filter((a) => AVISOS[a.que]).map((a) => crear("p", { className: "matiz" },
        crear("a", { href: ficha(a.id) }, AVISOS[a.que]), ` (${fechaLarga(a.fecha, false)})${a.parcial ? ", solo para algunos casos" : ""}.`)),
    ),
    crear("div", { className: "grupo", title: q.de ? "Deducido de la escala o de la profesión" : "" },
      crear("div", { "aria-hidden": "true" }, ...burbujas),
      crear("p", {}, q.e ? nivel[2] : "Estudios: no lo dice")),
    crear("div", { className: "hacer" },
      crear("button", { type: "button", className: "como", "aria-expanded": "false", "aria-controls": hoja.id, "aria-label": `Cómo apuntarse a ${q.x}, ${lugar}`,
        onclick(e) { hoja.hidden = !hoja.hidden; e.currentTarget.setAttribute("aria-expanded", String(!hoja.hidden)); } }, "Cómo apuntarse"),
      crear("a", { href: ficha(f.id), "aria-label": `Ver el anuncio de ${q.x}, ${lugar}, en el BOE` }, "Ver en el BOE"),
      f.c && crear("button", { type: "button", "aria-label": `Apuntar en el calendario el cierre de ${q.x}`,
        onclick: () => bajar(calendario([{ f, q }]), `cierre-${f.id}.ics`, "text/calendar") }, "Guardar fecha")),
    hoja,
  );
}

let actuales = [];
function pintarLista() {
  const trozos = [];
  let dia, ul;
  for (const p of actuales.slice(0, vistas)) {
    const c = p.f.c || "";
    if (c !== dia) {
      dia = c;
      const total = actuales.filter((x) => (x.f.c || "") === c).length;
      const nombre = c ? fechaLarga(c) : "Sin fecha clara";
      trozos.push(crear("h2", { className: "cierre" }, nombre[0].toUpperCase() + nombre.slice(1),
        crear("span", {}, (c ? quedan(c) + ", " : "") + plural(total, "puesto", "puestos"))));
      trozos.push(ul = crear("ul", { className: "puestos" }));
    }
    ul.append(pintarFila(p));
  }
  if (!actuales.length) {
    trozos.push(crear("p", { className: "vacio" }, "No hay ninguna convocatoria abierta con esos filtros. Prueba con otra provincia, con menos palabras o vaciando las burbujas."));
    // Buscar un ayuntamiento y ver «0» confunde si lo que tiene es promoción interna o movilidad.
    const antes = filtro.quien;
    filtro.quien = "";
    const otras = puestos.filter((p) => cumple(p)).length;
    filtro.quien = antes;
    if (antes && otras) {
      trozos.push(crear("p", { className: "vacio" }, `Sí hay ${plural(otras, "puesto", "puestos")}, pero no para «${$("quien").selectedOptions[0].text}». `,
        crear("button", { type: "button", className: "enlace", onclick() {
          $("quien").value = "";
          $("quien").dispatchEvent(new Event("change", { bubbles: true }));
        } }, otras === 1 ? "Verlo" : "Verlos")));
    }
  }
  $("filas").replaceChildren(...trozos);
  $("mas").hidden = actuales.length <= vistas;
  $("mas").textContent = `Ver ${Math.min(TANDA, actuales.length - vistas)} más de ${mil(actuales.length)}`;
}

function clave() {
  // Qué calendario del servidor corresponde a los filtros puestos.
  const lugar = filtro.lugar ? llano(filtro.lugar).replace(/[^a-z0-9]+/g, "-") : "todo";
  const uno = filtro.estudios.size === 1 ? [...filtro.estudios][0] : "";
  return { fichero: `${lugar}${uno ? "-" + uno : ""}.ics`, uno };
}

function cambiar(despues) {
  filtro.palabras = palabras(filtro.texto);
  vistas = TANDA;
  actuales = puestos.filter((p) => cumple(p)).sort((a, b) => (a.f.c || "9999").localeCompare(b.f.c || "9999"));
  const anuncios = new Set(actuales.map((p) => p.f.id)).size;
  const plazas = sumar(actuales);
  $("cuenta").replaceChildren(plural(plazas, "plaza", "plazas") + " ",
    crear("span", {}, `en ${plural(actuales.length, "puesto", "puestos")} de ${plural(anuncios, "convocatoria", "convocatorias")}`));
  const sinFecha = sumar(actuales.filter((p) => !p.f.c));
  $("sinfecha").hidden = !sinFecha;
  $("sinfecha").textContent = `${sinFecha === 1 ? "Una de esas plazas no tiene" : `${mil(sinFecha)} de esas plazas no tienen`} una fecha de cierre clara en el BOE. Van al final de la lista.`;
  const mudos = filtro.estudios.size && !filtro.estudios.has("") ? puestos.filter((p) => !p.q.e && cumple(p, "estudios")).length : 0;
  $("mudos").hidden = !mudos;
  $("mudos").replaceChildren(`${mudos === 1 ? "Hay 1 puesto más que no dice" : `Hay ${mil(mudos)} puestos más que no dicen`} en el BOE qué estudios piden. `,
    crear("button", { type: "button", className: "enlace", onclick() { filtro.estudios.add(""); cambiar(); } }, "Verlos también"));
  $("limpiar").hidden = !(filtro.estudios.size || filtro.texto || filtro.lugar || filtro.dia || filtro.nuevas || filtro.quien !== "todos");
  $("llevar").hidden = !actuales.length;
  const { fichero, uno } = clave();
  $("suscribir").href = new URL(`calendario/${fichero}`, location.href).href.replace(/^https?:/, "webcal:");
  const donde = filtro.lugar === "estado" ? "del Estado" : filtro.lugar ? `de ${filtro.lugar}` : "de toda España";
  $("explica-suscribir").textContent = `Suscrito, tu calendario se pone al día solo con las plazas ${donde}` +
    (uno ? ` que piden ${NIVELES.find((n) => n[0] === uno)[2]}` : "") + " abiertas a cualquier persona.";
  pintarEstudios();
  pintarDias();
  pintarLista();
  if ($("nuevas")) $("nuevas").textContent = filtro.nuevas ? "Ver todos los puestos" : "Ver solo lo nuevo";
  guardarEnlace();
  if (typeof despues === "function") despues();
}

function guardarEnlace() {
  const q = new URLSearchParams();
  if (filtro.texto) q.set("q", filtro.texto);
  if (filtro.lugar) q.set("donde", filtro.lugar);
  if (filtro.quien !== "todos") q.set("quien", filtro.quien || "todas");
  if (filtro.estudios.size) q.set("estudios", [...filtro.estudios].map((e) => e || "sin").join(","));
  if (filtro.dia) q.set("dia", filtro.dia);
  if (filtro.nuevas) q.set("nuevas", "1");
  history.replaceState(null, "", q.size ? "?" + q : location.pathname);
}
function leerEnlace() {
  const q = new URLSearchParams(location.search);
  filtro.texto = q.get("q") || "";
  filtro.lugar = q.get("donde") || "";
  const quien = q.get("quien");
  filtro.quien = quien === "todas" ? "" : [..."todos discapacidad dentro docente".split(" ")].includes(quien) ? quien : "todos";
  for (const e of (q.get("estudios") || "").split(",")) {
    const n = NIVELES.find((x) => x[0] === (e === "sin" ? "" : e || null));
    if (n) filtro.estudios.add(n[0]);
  }
  if (/^\d{4}-\d\d-\d\d$/.test(q.get("dia") || "")) filtro.dia = q.get("dia");
  filtro.nuevas = q.get("nuevas") === "1";
}

/* -------------------------------------------------------------- descargas */

function bajar(contenido, nombre, tipo) {
  const url = URL.createObjectURL(new Blob([contenido], { type: tipo }));
  const a = crear("a", { href: url, download: nombre });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

function calendario(lista) {
  const e = (t) => t.replace(/([\\;,])/g, "\\$1").replace(/\n/g, "\\n");
  const bytes = new TextEncoder();
  const doblar = (l) => {
    let salida = "", actual = "";
    for (const c of l) {
      if (bytes.encode(actual + c).length > (salida ? 74 : 75)) { salida += (salida ? "\r\n " : "") + actual; actual = ""; }
      actual += c;
    }
    return salida ? salida + "\r\n " + actual : actual;
  };
  const sello = new Date().toISOString().replace(/[-:]|\.\d+/g, "");
  const por = new Map();
  for (const p of lista) if (p.f.c) por.set(p.f.id, [...(por.get(p.f.id) || []), p]);
  const lineas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Plazo abierto//ES", "CALSCALE:GREGORIAN"];
  for (const [id, ps] of por) {
    const f = ps[0].f;
    const detalle = ps.map(({ q }) => (q.n ? `${q.n} de ${q.x}` : q.x));
    detalle.push(f.m ? MOTIVOS[f.m] || "Comprueba la fecha en el anuncio." : "Con festivos autonómicos o locales puede cerrar algún día después.",
      ...(irA(f) ? [`Dónde apuntarse: ${irA(f)}`] : []), `Anuncio: ${ficha(id)}`);
    lineas.push("BEGIN:VEVENT", `UID:${id}@plazo-abierto`, `DTSTAMP:${sello}`,
      `DTSTART;VALUE=DATE:${f.c.replaceAll("-", "")}`,
      `DTEND;VALUE=DATE:${deDia(aDia(f.c) + 1).toISOString().slice(0, 10).replaceAll("-", "")}`,
      `SUMMARY:${e(`Cierra: ${ps[0].q.x}${ps.length > 1 ? ` y ${ps.length - 1} más` : ""}, ${f.o}`)}`,
      `DESCRIPTION:${e(detalle.join("\n"))}`, `URL:${ficha(id)}`, "TRANSP:TRANSPARENT",
      "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P3D", `DESCRIPTION:${e("Quedan 3 días para presentar la solicitud")}`, "END:VALARM",
      "END:VEVENT");
  }
  return [...lineas, "END:VCALENDAR"].map(doblar).join("\r\n") + "\r\n";
}

// Un .xlsx es un zip con unos cuantos XML dentro; aquí se guarda sin comprimir.
function zip(ficheros) {
  const tabla = Uint32Array.from({ length: 256 }, (_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
    return n >>> 0;
  });
  const crc = (b) => { let c = ~0; for (const x of b) c = tabla[(c ^ x) & 255] ^ (c >>> 8); return ~c >>> 0; };
  const partes = [], indice = [];
  let pos = 0;
  for (const [nombre, texto] of ficheros) {
    const n = new TextEncoder().encode(nombre), b = new TextEncoder().encode(texto);
    const comun = [20, 0, 0, 8, 0, 0, 0, 0, 33, 0]; // versión, nombres en UTF-8, sin comprimir, fecha
    const cola = new DataView(new ArrayBuffer(16));
    cola.setUint32(0, crc(b), true); cola.setUint32(4, b.length, true); cola.setUint32(8, b.length, true); cola.setUint16(12, n.length, true);
    const resto = new Uint8Array(cola.buffer);
    partes.push(new Uint8Array([80, 75, 3, 4, ...comun]), resto, n, b);
    const donde = new DataView(new ArrayBuffer(14));
    donde.setUint32(10, pos, true);
    indice.push(new Uint8Array([80, 75, 1, 2, 20, 0, ...comun]), resto, new Uint8Array(donde.buffer), n);
    pos += 14 + 16 + n.length + b.length;
  }
  const largo = indice.reduce((s, x) => s + x.length, 0);
  const fin = new DataView(new ArrayBuffer(22));
  fin.setUint32(0, 0x06054b50, true); fin.setUint16(8, ficheros.length, true); fin.setUint16(10, ficheros.length, true);
  fin.setUint32(12, largo, true); fin.setUint32(16, pos, true);
  return new Blob([...partes, ...indice, fin.buffer]);
}

function excel(lista) {
  const x = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "");
  const col = (i) => String.fromCharCode(65 + i);
  const cabeza = ["Cierra", "Plazas", "Puesto", "Organismo", "Provincia", "Estudios", "Grupo", "Quién puede", "Publicado", "Comprobar la fecha", "Cómo apuntarse", "Dónde", "Anuncio"];
  const anchos = [12, 8, 46, 40, 16, 26, 8, 34, 12, 44, 70, 34, 24];
  const texto = (v, i, r, s = 0) => (v ? `<c r="${col(i)}${r}" s="${s}" t="inlineStr"><is><t xml:space="preserve">${x(v)}</t></is></c>` : "");
  const numero = (v, i, r, s = 0) => (v ? `<c r="${col(i)}${r}" s="${s}"><v>${v}</v></c>` : "");
  const enlace = (u, t, i, r) => `<c r="${col(i)}${r}" s="3" t="str"><f>HYPERLINK("${x(u)}","${x(t)}")</f><v>${x(t)}</v></c>`;
  const serie = (iso) => iso && aDia(iso) + 25569;
  const filas = lista.map(({ f, q }, k) => {
    const r = k + 2;
    return `<row r="${r}">` + numero(serie(f.c), 0, r, 2) + numero(q.n, 1, r) + texto(q.x, 2, r) + texto(f.o, 3, r) + texto(f.p, 4, r) +
      texto(q.e ? NIVELES.find((n) => n[0] === q.e)[2] : "No lo dice", 5, r) + texto(q.g, 6, r) +
      texto(q.ac.map((a) => TURNOS[a] || "Turno libre").join(" y "), 7, r) + numero(serie(f.f), 8, r, 2) + texto(f.m && (MOTIVOS[f.m] || "Sí"), 9, r) +
      texto(enTexto(f), 10, r) + (irA(f) ? enlace(irA(f), sitio(irA(f)), 11, r) : "") + enlace(ficha(f.id), f.id, 12, r) + "</row>";
  }).join("");
  const xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
  const hoja = `${xml}<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${anchos.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join("")}</cols><sheetData><row r="1">${cabeza.map((t, i) => texto(t, i, 1, 1)).join("")}</row>${filas}</sheetData><autoFilter ref="A1:M${lista.length + 1}"/></worksheet>`;
  const NS = "http://schemas.openxmlformats.org";
  return zip([
    ["[Content_Types].xml", `${xml}<Types xmlns="${NS}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>`],
    ["_rels/.rels", `${xml}<Relationships xmlns="${NS}/package/2006/relationships"><Relationship Id="rId1" Type="${NS}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`],
    ["xl/workbook.xml", `${xml}<workbook xmlns="${NS}/spreadsheetml/2006/main" xmlns:r="${NS}/officeDocument/2006/relationships"><sheets><sheet name="Plazos abiertos" sheetId="1" r:id="rId1"/></sheets><definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">'Plazos abiertos'!$A$1:$M$${lista.length + 1}</definedName></definedNames></workbook>`],
    ["xl/_rels/workbook.xml.rels", `${xml}<Relationships xmlns="${NS}/package/2006/relationships"><Relationship Id="rId1" Type="${NS}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="${NS}/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`],
    ["xl/styles.xml", `${xml}<styleSheet xmlns="${NS}/spreadsheetml/2006/main"><fonts count="3"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font><font><u/><sz val="11"/><color rgb="FF9A1F4E"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFC22F68"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4"><xf fontId="0" fillId="0"/><xf fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf numFmtId="14" fontId="0" fillId="0" applyNumberFormat="1"/><xf fontId="2" fillId="0" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`],
    ["xl/worksheets/sheet1.xml", hoja],
  ]);
}

/* --------------------------------------------------------------- arranque */

async function empezar() {
  const r = await fetch("datos/abiertas.json", { cache: "no-cache" });
  if (!r.ok) throw new Error(r.status);
  preparar(await r.json());

  const libres = puestos.filter((p) => cumple(p) && p.f.c && !(p.f.ab > HOY));
  $("entrada").replaceChildren("Hoy puedes apuntarte a ", crear("b", {}, plural(sumar(libres), "plaza", "plazas") + " de empleo público"),
    ". Son las oposiciones del BOE con el plazo abierto, ordenadas por el día en que cierran.");
  const nuevos = puestos.filter((p) => esNueva(p.f) && cumple(p)).length;
  $("al-dia").textContent = "Se actualiza sola cada mañana que sale el BOE. " + (nuevos
    ? `El último, del ${fechaLarga(datos.ultimo)}, trajo ${plural(nuevos, "puesto al que puedes", "puestos a los que puedes")} apuntarte. `
    : `El último, del ${fechaLarga(datos.ultimo)}, no trajo ninguna plaza abierta a cualquier persona.`);
  if (nuevos) $("al-dia").append(crear("button", { type: "button", id: "nuevas", className: "enlace", onclick() { filtro.nuevas = !filtro.nuevas; cambiar(); if (filtro.nuevas) $("lista").scrollIntoView(); } }));
  if (aDia(HOY) - aDia(datos.ultimo) > 3) {
    $("viejo").hidden = false;
    $("viejo").textContent = `La lista no se actualiza desde el ${fechaLarga(datos.ultimo, false)}. Pueden faltar convocatorias recientes.`;
  }
  $("tabla").href = `datos/oposiciones-${datos.anio}.csv`;
  $("tabla").textContent = `${mil(datos.convocatorias)} convocatorias de ${datos.anio}, en CSV`;

  leerEnlace();
  pintarLugares();
  pintarFrecuentes();
  $("texto").value = filtro.texto;
  $("lugar").value = filtro.lugar;
  if ($("lugar").selectedIndex < 0) $("lugar").value = filtro.lugar = "";
  $("quien").value = filtro.quien;

  let espera;
  $("texto").addEventListener("input", (e) => {
    filtro.texto = e.target.value;
    clearTimeout(espera);
    espera = setTimeout(cambiar, 150);
  });
  $("lugar").addEventListener("change", (e) => { filtro.lugar = e.target.value; cambiar(); });
  $("quien").addEventListener("change", (e) => { filtro.quien = e.target.value; cambiar(); });
  $("filtros").addEventListener("submit", (e) => { e.preventDefault(); $("lista").focus(); $("lista").scrollIntoView(); });
  $("limpiar").addEventListener("click", () => {
    filtro.estudios.clear();
    Object.assign(filtro, { texto: "", lugar: "", quien: "todos", dia: "", nuevas: false });
    $("texto").value = ""; $("lugar").value = ""; $("quien").value = "todos";
    cambiar(() => $("texto").focus());
  });
  $("mas").addEventListener("click", () => {
    const antes = vistas;
    vistas += TANDA;
    pintarLista();
    document.querySelectorAll(".fila")[antes]?.querySelector("a").focus({ preventScroll: true });
  });
  $("excel").addEventListener("click", () => bajar(excel(actuales), `plazo-abierto-${HOY}.xlsx`, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"));
  $("ics").addEventListener("click", () => bajar(calendario(actuales), `plazo-abierto-${HOY}.ics`, "text/calendar"));
  cambiar();
}

empezar().catch(() => {
  $("cuenta").textContent = "No se ha podido cargar la lista. Recarga la página en un momento.";
});
