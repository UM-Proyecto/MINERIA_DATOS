// Guía de estudio del portal (docs/GUIA_ESTUDIO_PORTAL.md): calcula CADA cifra que cita la guía, con el mismo motor
// (src/simulador/motor.js) y los mismos datos (data/processed/simulador/datos_app.json) que usa el portal.
// Imprime un JSON {clave: texto ya formateado}. generar_guia.py lo vuelca en la plantilla; ninguna cifra se escribe a mano.
// Uso: node src/guia/hechos.js
"use strict";
const path = require("path");
const RAIZ = path.resolve(__dirname, "../..");
const M = require(path.join(RAIZ, "src/simulador/motor.js"));
const d = require(path.join(RAIZ, "data/processed/simulador/datos_app.json"));

const MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const MC = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const nf = (x, dec = 0) => { const v = Number(x), p = Math.abs(v).toFixed(dec).split("."); return (v < 0 ? "−" : "") + p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + (p[1] ? "," + p[1] : ""); };
const bs = (x, dec = 0) => "Bs " + nf(x, dec);
const pc = (x, dec = 0) => nf(x * 100, dec) + " %";
const mesL = m => MES[+m.slice(5, 7) - 1] + " de " + m.slice(0, 4);
const fecha = f => `${+f.slice(8, 10)} de ${MES[+f.slice(5, 7) - 1]} de ${f.slice(0, 4)}`;
const H = {};
const pon = (k, v) => { if (k in H) throw new Error("clave repetida: " + k); H[k] = String(v); };

// ---- datos y dólar
const tc = d.tc.oficial.valor;
pon("generado", fecha(d.generado));
pon("n_repuestos", d.repuestos.length);
const conteo = d.clasificacion.conteo;
pon("n_series_carparts", nf(Object.values(conteo).reduce((s, x) => s + x, 0)));
pon("n_intermitentes_carparts", nf(conteo.intermitente));
pon("n_irregulares_carparts", nf(conteo.irregular));
const meses = d.ventas["REP-0001"].map(x => x[0]);
pon("n_meses", meses.length); pon("mes_ini", mesL(meses[0])); pon("mes_fin", mesL(meses[meses.length - 1]));
pon("tc", nf(tc, 2)); pon("tc_fecha", fecha(d.tc.oficial.fecha));
pon("tc_serie_n", d.tc.serie.length); pon("tc_serie_ini", fecha(d.tc.serie[0][0])); pon("tc_serie_ini_valor", nf(d.tc.serie[0][1], 2));
pon("tc_paralelo", nf(d.tc.paralelo.valor, 2)); pon("tc_paralelo_fecha", fecha(d.tc.paralelo.fecha));
pon("simulaciones", nf(d.parametros.simulaciones)); pon("semilla", d.parametros.semilla);
pon("costo_pedido", bs(d.parametros.costo_pedido_bs)); pon("costo_capital", nf(d.parametros.costo_capital_mensual * 100, 1) + " %");

// ---- pruebas del repositorio y proveedores (para «Cómo funciona por detrás» y las preguntas del docente)
{
  const fs = require("fs"), dir = path.join(RAIZ, "tests");
  const archivos = fs.readdirSync(dir).filter(f => /^test_.*\.py$/.test(f));
  pon("n_archivos_prueba", archivos.length);
  pon("n_pruebas", nf(archivos.reduce((s, f) => s + (fs.readFileSync(path.join(dir, f), "utf8").match(/^\s*def test_/gm) || []).length, 0)));
  pon("n_e2e", fs.readdirSync(path.join(dir, "e2e")).filter(f => /\.py$/.test(f) && !f.startsWith("_")).length);
  pon("n_prov", d.proveedores.length);
}
// ---- repuesto de ejemplo: REP-0022 (el primero de la lista del simulador y el más probable de la predicción)
const ID = "REP-0022", r = d.repuestos.find(x => x.repuesto_id === ID), prov = d.proveedores.find(p => p.proveedor_id === r.proveedor_id);
const nombre = id => d.catalogo.repuestos.find(c => c.repuesto_id === id).nombre;
pon("ej_id", ID); pon("ej_nombre", nombre(ID)); pon("ej_codigo", r.codigo_carparts);
pon("ej_tipo", r.tipo_demanda); pon("ej_clase", r.clase_abc); pon("ej_adi", nf(r.adi, 2)); pon("ej_cv2", nf(r.cv2, 2));
pon("ej_meses_venta", r.meses_con_venta); pon("ej_unidades", r.unidades_totales);
pon("ej_prov", prov.nombre.replace(" (ficticio)", "")); pon("ej_incoterm", prov.incoterm); pon("ej_plazo", prov.plazo_normal_dias);
pon("ej_desvio", prov.desvio_plazo_dias); pon("ej_a_tiempo", prov.pct_entregas_a_tiempo);
pon("ej_usd", nf(r.costo_unitario_usd, 2)); pon("ej_gastos_pct", nf(prov.gastos_pct_cif, 3));
const cp = M.costoPuesto(r, prov, tc);
pon("ej_fabrica_bs", bs(cp.fabrica_bs, 2)); pon("ej_gastos_bs", bs(cp.gastos_bs, 2)); pon("ej_costo_puesto", bs(cp.total_bs, 2)); pon("ej_costo_usd", nf(cp.total_usd, 2));
pon("flete_china_pct", nf(d.proveedores.find(p => p.origen === "China").flete_pct_fob_origen, 1));
// mismo repuesto con un proveedor FOB de China, para mostrar el flete
const pFob = d.proveedores.find(p => p.origen === "China" && p.incoterm === "FOB");
const cpF = M.costoPuesto(r, pFob, tc);
pon("fob_prov", pFob.nombre.replace(" (ficticio)", "")); pon("fob_flete_pct", nf(pFob.flete_pct_aplicado, 1));
pon("fob_fabrica", bs(cpF.fabrica_bs, 2)); pon("fob_flete", bs(cpF.flete_bs, 2)); pon("fob_gastos", bs(cpF.gastos_bs, 2)); pon("fob_total", bs(cpF.total_bs, 2));

// pronóstico SBA, paso a paso sobre la serie real
const serie = d.ventas[ID].map(x => x[1]);
const pr = M.pronostico(d.ventas[ID], r.tipo_demanda);
let z = null, p = null, q = 0;
for (const v of serie) { q++; if (v > 0) { if (z === null) { z = v; p = q; } else { z += 0.1 * (v - z); p += 0.1 * (q - p); } q = 0; } }
pon("sba_z", nf(z, 2)); pon("sba_p", nf(p, 2)); pon("sba_mes", nf(pr.unidades_mes, 2)); pon("sba_dia", nf(pr.unidades_mes / 30, 3));
pon("ej_promedio_simple", nf(serie.reduce((s, x) => s + x, 0) / serie.length, 2));
pon("ej_ultimos12", serie.slice(-12).join(", "));

// política (s, S) y alerta
const al = M.alertas(d, tc), a = al.find(x => x.id === ID);
pon("ej_s", r.punto_pedido_s); pon("ej_S", r.nivel_maximo_S); pon("ej_stock", a.stock); pon("ej_camino", a.en_camino);
pon("ej_posicion", a.stock + a.en_camino);
pon("ej_posicion_vs_s", a.stock + a.en_camino <= r.punto_pedido_s ? "está en el punto de pedido o por debajo: hay que pedir" : "está por encima del punto de pedido: todavía no hace falta pedir");
pon("ej_estado", a.etiqueta); pon("ej_cant_sugerida", a.cantidad_sugerida); pon("ej_costo_sugerido", bs(a.costo_bs, 2));
pon("al_pedir", al.filter(x => x.est === 0).length); pon("al_vigilar", al.filter(x => x.est === 1).length); pon("al_cubierto", al.filter(x => x.est === 2).length);

// Regla «pide antes del…» (Motor.reposicion, Piezta 3A). La guía usa como «hoy» la fecha de corte de los datos, no el
// día en que se genera: así no cambia de un día para otro si los datos no cambian.
const RP = M.reposicion(d, tc, d.corte), RPI = {}; RP.forEach(x => { RPI[x.id] = x; });
const ALI = {}; al.forEach(x => { ALI[x.id] = x; });
const cuenta = e => RP.filter(x => x.estado === e).length;
pon("rp_hoy", fecha(d.corte)); pon("rp_pedir", cuenta("pedir_ya")); pon("rp_pronto", cuenta("pronto")); pon("rp_bien", cuenta("bien")); pon("rp_sin_ventas", cuenta("sin_ventas"));
pon("rp_reserva", d.parametros.reserva_dias); pon("rp_cobertura", d.parametros.cobertura_dias); pon("rp_umbral", d.parametros.umbral_pronto_dias);
for (const [k, id] of [["22", "REP-0022"], ["30", "REP-0030"], ["23", "REP-0023"], ["29", "REP-0029"]]) {
  const x = RPI[id];
  pon("rp" + k + "_u12", x.unidades_12m); pon("rp" + k + "_estado", x.etiqueta); pon("rp" + k + "_clasica", ALI[id].etiqueta);
  pon("rp" + k + "_texto", x.texto);
}
pon("rp22_sba", nf(ALI["REP-0022"].venta_mes, 2)); pon("rp22_indice", nf(RPI["REP-0022"].indice_temporada, 2));
pon("rp22_dias", nf(RPI["REP-0022"].dias_para_pedir, 1));
pon("rp22_sin_temporada", nf(RPI["REP-0022"].posicion / (RPI["REP-0022"].unidades_12m / 365) - (RPI["REP-0022"].plazo + d.parametros.reserva_dias), 1));
// «¿Qué tengo que comprar?» (Motor.queComprar, alcanzaPara y pedidoPorProveedor), con la misma fecha de corte y sin
// pedidos guardados. El presupuesto de ejemplo es la mitad de lo que cuesta pedir todo lo de hoy.
{
  const QC = M.queComprar(d, tc, d.corte, d.tc.oficial.fecha, []), c0 = QC.pedir_hoy[0];
  pon("qc_frase", QC.frase); pon("qc_sub", QC.sub || "(sin frase gris: no hay nada urgente)");
  pon("qc_card1", c0 ? `${c0.nombre}: «${c0.quedan_txt}», «${c0.proveedor} · ${c0.llega_txt}», «${c0.pide_txt}»; la barra dice «${c0.barra.alcanza_txt}» y «${c0.barra.tarda_txt}»` : "ninguno");
  pon("qc_prox_tit", QC.proximos.titulo); pon("qc_prox_n", QC.proximos.lista.length);
  pon("qc_bien_tit", QC.bien.titulo); pon("qc_bien_txt", QC.bien.texto); pon("qc_como", QC.como.texto);
  const mitad = Math.round(QC.costo_bs / 2), A2 = M.alcanzaPara(QC, mitad), A3 = M.alcanzaPara(QC, QC.costo_bs + 1000);
  pon("qc_presu_mitad", "Bs " + nf(mitad)); pon("qc_alc_mitad", A2.frase || "—"); pon("qc_alc_todo", A3.frase || "—");
  const X = M.pedidoPorProveedor(d, QC, QC.pedir_hoy.map(x => x.id), tc);
  pon("qc_desc", X.grupos.length ? `${X.grupos.length} ${X.grupos.length === 1 ? "proveedor" : "proveedores"}, ${nf(X.unidades)} unidades, Bs ${nf(X.total_bs, 2)}` : "nada para descargar");
}
// Almacén (Motor.almacen, Piezta 3B), con la misma fecha de corte.
const AL3 = M.almacen(d, tc, d.corte);
pon("alm_frase", AL3.resumen.frase); pon("alm_valor", AL3.resumen.frase_valor); pon("alm_estado", AL3.resumen.frase_estado);
pon("alm_prox_n", AL3.proximos.length); pon("alm_prox1", `${nombre(AL3.proximos[0].id)}: ${AL3.proximos[0].detalle}`);
pon("alm_dura1", `${nombre(AL3.duracion[0].id)}: ${AL3.duracion[0].semanas_txt}, ${AL3.duracion[0].texto}`);
pon("alm_sv_tit", AL3.sin_ventas.titulo); pon("alm_sv_parado", AL3.sin_ventas.frase_parado);
pon("alm_temporada", AL3.temporada ? `«${AL3.temporada.texto}»` : "ningún aviso: el mes que viene no es de temporada alta");
// «Cómo funciona por dentro» (Motor.comoFunciona, Piezta 9), sin la simulación (esa ya está en 5.7).
{
  const CF = M.comoFunciona(d, tc, d.corte, d.tc.oficial.fecha, false), F = CF.reposicion, L = CF.logistica;
  pon("cf_n_fun", CF.calidad.n_funciones); pon("cf_a", CF.clasificacion.abc.a); pon("cf_a_pct", nf(CF.clasificacion.abc.a_pct, 1) + " %");
  pon("cf_sba", nf(CF.pronostico.sba.mensual, 2)); pon("cf_prom12", nf(CF.pronostico.promedio12, 2)); pon("cf_nueva_mes", nf(CF.pronostico.nueva.venta_mes, 2));
  pon("cf_cambian", F.cambian); pon("cf_p", nf(L.p * 100, 1) + " %"); pon("cf_p_portal", nf(L.p_portal * 100, 1) + " %");
  pon("cf_flete_real", CF.datos.flete.filter(f => f.real).map(f => f.origen).join(", "));
  pon("cf_flete_sup", CF.datos.flete.filter(f => !f.real).map(f => f.origen).join(" y "));
}
// «¿Quién me compra?» (Motor.quienMeCompra, Piezta 8).
{
  const Q = M.quienMeCompra(d, tc, d.tc.oficial.fecha), m0 = Q.mejores[0], b0 = Q.bajan[0], F = Q.fichas[m0.id];
  pon("qm_frase", Q.frase); pon("qm_sub", Q.sub); pon("qm_dona", `«${Q.dona.titulo}» (${Q.dona.aria})`);
  pon("qm_m0", `${m0.nombre}, ${m0.monto_txt}, «${m0.chip.txt}» (${m0.chip.info.replace(/\.$/, "")})`);
  pon("qm_bajan", Q.bajan_titulo.toLowerCase()); pon("qm_b0", b0 ? `${b0.nombre}: «${b0.sugerencia}»` : "ninguno");
  pon("qm_f_top", F.top.map(r => `${r.nombre} (${r.texto})`).join(", ")); pon("qm_f_n", F.trimestres.length); pon("qm_nota", Q.nota);
}
// «¿Qué se vende más?» (Motor.queSeVende, Piezta 7), con la misma fecha de corte.
{
  const QV = M.queSeVende(d, tc, d.corte, d.tc.oficial.fecha), P = QV.prediccion, p0 = P.lista[0];
  pon("qv_frase", QV.frase); pon("qv_barra", QV.barra_aria); pon("qv_acu", QV.acumulan.texto);
  pon("qv_mes_frase", QV.temporada.frase); pon("qv_altas", QV.temporada.meses.filter(m => m.alta).map(m => m.nombre).join(", "));
  pon("qv_resumen", P.resumen); pon("qv_p0", `${p0.nombre}: «${p0.chip}» (${p0.de_cada_100} de cada 100), «${p0.accion}»`);
}
// «¿Cuánto pido y a quién?» (Piezta 6): REP-0022 con el proveedor más conveniente y los supuestos de base.
{
  const CU_ID = "REP-0022", L = M.compararProveedores(d, CU_ID, tc), P0 = L[0];
  const sup0 = {tc_base: tc, tc_90: tc, venta_pct: 0, atraso_dias: 0, precio_sigue_dolar: true};
  const o0 = {n: d.parametros.simulaciones, semilla: d.parametros.semilla, horizonte_dias: 90};
  const R0 = M.simular(d, CU_ID, P0.proveedor_id, sup0, o0), Q0 = M.quiebreDolar(d, CU_ID, P0.proveedor_id, sup0, o0), T0 = M.sensibilidad(d, CU_ID, P0.proveedor_id, sup0, o0);
  const NOM = {A: "Lo justo", B: "Para 1 mes más", C: "Para 2 meses más", D: "En dos partes"}, SUP = {dolar: "el precio del dólar", venta: "cuánto vendas", atraso: "el atraso del proveedor"};
  const u = n => `${nf(n)} ${n === 1 ? "unidad" : "unidades"}`;
  pon("cu_id", CU_ID); pon("cu_nombre", nombre(CU_ID)); pon("cu_n_prov", L.length);
  pon("cu_prov", P0.nombre.replace(" (ficticio)", "")); pon("cu_prov_bs", bs(P0.total_bs)); pon("cu_prov_plazo", P0.plazo_normal_dias);
  pon("cu_prov_cumple", Math.round(P0.pct_entregas_a_tiempo / 10));
  pon("cu_rec", NOM[R0.mejor]); pon("cu_rec_q", u(R0[R0.mejor].cantidad)); pon("cu_rec_gana", R0[R0.mejor].puntaje);
  pon("cu_rec_sin", Math.round(R0[R0.mejor].riesgo_quiebre / 10)); pon("cu_rec_gan", bs(R0[R0.mejor].ganancia_media_bs));
  pon("cu_quiebre", Q0 ? `si el dólar pasa de ${nf(Q0.valor, 2)} Bs, pide ${u(R0[Q0.despues].cantidad)} («${NOM[Q0.despues]}»)` : "aunque el dólar suba o baje, la recomendada no cambia");
  pon("cu_sens", SUP[T0[0].supuesto]);
}
// «¿Cómo vamos?» (Motor.comoVamos, Piezta 5), con la misma fecha de corte, en los dos períodos.
const CV = M.comoVamos(d, tc, d.corte, "12m", d.tc.oficial.fecha), CVT = M.comoVamos(d, tc, d.corte, "todo", d.tc.oficial.fecha);
pon("cv_frase", CV.frase); pon("cv_frase_todo", CVT.frase); pon("cv_piezas", nf(CV.piezas.valor)); pon("cv_piezas_txt", CV.piezas.texto.toLowerCase());
pon("cv_comprar", CV.comprar.valor_txt); pon("cv_comprar_bs", CV.comprar.texto); pon("cv_parado", CV.parado.valor_txt); pon("cv_parado_txt", CV.parado.texto);
pon("cv_mes_tit", CV.meses.titulo); pon("cv_mes_sub", CV.meses.sub); pon("cv_temporada", CV.temporada || "no hay mes de temporada alta");
pon("cv_cli_tit", CV.clientes.titulo); pon("cv_cli", CV.clientes.aria); pon("cv_tip_tit", CV.tipos.titulo); pon("cv_tip_todo_tit", CVT.tipos.titulo);
// Mes en curso: el mismo cálculo con 34 unidades de REP-0001 vendidas en el mes de corte (como las ventas de prueba que
// inflaban noviembre de 2026). Con el mes sin terminar no cambian la frase ni el mejor mes; el mes siguiente, sí cuentan.
{
  const mc = d.corte.slice(0, 7), a = +mc.slice(0, 4), m = +mc.slice(5, 7);
  const sig = m === 12 ? `${a + 1}-01-01` : `${a}-${String(m + 1).padStart(2, "0")}-01`;
  const dx = JSON.parse(JSON.stringify(d)); dx.clientes.ventas.push([mc, "REP-0001", d.clientes.lista[0].cliente_id, 34]);
  const A = M.comoVamos(dx, tc, d.corte, "12m", d.tc.oficial.fecha), B = M.comoVamos(dx, tc, sig, "12m", d.tc.oficial.fecha);
  pon("ec_mes", mesL(mc)); pon("ec_bs", bs(A.meses.en_curso.monto_bs)); pon("ec_etiqueta", A.meses.en_curso.etiqueta);
  const pico = X => X.meses.barras.find(b => b.mayor).mes;
  pon("ec_igual", A.frase === CV.frase && pico(A) === pico(CV) && A.meses.promedio_bs === CV.meses.promedio_bs ? "no cambian" : "cambian");
  pon("ec_tit", A.meses.titulo); pon("ec_tit_si", B.meses.titulo); pon("ec_texto", A.meses.en_curso.texto);
}
pon("cv_tipos_n", CV.tipos.lista.length); pon("cv_pie", CV.pie);
// Frase bajo cada pregunta del menú (Motor.respuestasMenu, Piezta 4), con la misma fecha de corte.
const RM = M.respuestasMenu(d, tc, d.corte);
Object.entries(RM).forEach(([k, v]) => pon("rm_" + k.replace(/-/g, "_"), v));
pon("rp_cambian", RP.filter(x => ({ pedir_ya: "Pedir ya", pronto: "Vigilar", bien: "Cubierto" })[x.estado] !== ALI[x.id].etiqueta).length);

// Monte Carlo
const sup = {tc_base: tc, tc_90: tc, venta_pct: 0, atraso_dias: 0, precio_sigue_dolar: true};
const S = M.simular(d, ID, r.proveedor_id, sup, {n: d.parametros.simulaciones, semilla: d.parametros.semilla, horizonte_dias: 90});
for (const L of ["A", "B", "C", "D"]) {
  pon(`mc_${L}_cant`, S[L].cantidad); pon(`mc_${L}_puntaje`, S[L].puntaje); pon(`mc_${L}_riesgo`, S[L].riesgo_quiebre);
  pon(`mc_${L}_gan`, bs(S[L].ganancia_media_bs)); pon(`mc_${L}_p10`, bs(S[L].ganancia_p10_bs));
}
pon("mc_mejor", S.mejor);
const Q = M.quiebreDolar(d, ID, r.proveedor_id, sup, {n: d.parametros.simulaciones, semilla: d.parametros.semilla, horizonte_dias: 90});
if (!Q) throw new Error("El ejemplo de la guía no tiene dólar de quiebre: elija otro repuesto en hechos.js");
pon("mc_quiebre", nf(Q.valor, 2)); pon("mc_quiebre_antes", Q.antes); pon("mc_quiebre_despues", Q.despues);
const SE = M.sensibilidad(d, ID, r.proveedor_id, sup, {n: d.parametros.simulaciones, semilla: d.parametros.semilla, horizonte_dias: 90});
pon("sens_1", {dolar: "el dólar", venta: "la venta", atraso: "el atraso del proveedor"}[SE[0].supuesto]); pon("sens_1_bs", bs(SE[0].rango_bs));
pon("sens_3_bs", bs(SE[SE.length - 1].rango_bs));

// ---- cotización con tramos: 12 unidades del repuesto más vendido
const T = M.dashboard(d, tc), top = T.repuestos[0];
const c = M.cotizar(d, top.id, 12, tc);
pon("cot_id", top.id); pon("cot_nombre", nombre(top.id)); pon("cot_lista", bs(c.precio_lista_bs, 2)); pon("cot_pct", c.pct_aplicado);
pon("cot_unit", bs(c.precio_unitario_bs, 2)); pon("cot_sub", bs(c.subtotal_bs, 2)); pon("cot_desc", bs(c.descuento_bs, 2)); pon("cot_total", bs(c.total_bs, 2));
// «Cotizar y vender» (Motor.vitrina y panelCotizar), con el mismo repuesto y 12 unidades.
{
  const V = M.vitrina(d, tc, d.tc.oficial.fecha), P = M.panelCotizar(d, top.id, 12, tc), x = V.tarjetas.find(t => t.id === top.id);
  pon("vv_frase", V.frase); pon("vv_sub", V.sub); pon("vv_tipos", V.tipos.length);
  pon("vv_card", `${x.nombre}: «${x.precio_txt} por unidad», «${x.hay_txt}»`);
  pon("vv_desc", P.descuento_txt); pon("vv_total", P.total_txt); pon("vv_ahorro", P.ahorro_txt || "sin ahorro");
  pon("vv_sig", P.siguiente_txt || "ya tiene el mayor descuento"); pon("vv_stock", P.stock_txt);
  const R = M.resumenCotizaciones([{numero: 1, convertida: 1, total_bs: c.total_bs}, {numero: 2, convertida: 0, total_bs: c.precio_lista_bs}], "todas");
  pon("vv_cz_frase", R.frase);
}
pon("tramo1", M.TRAMOS_EJEMPLO[0].desde); pon("tramo1_pct", M.TRAMOS_EJEMPLO[0].pct); pon("tramo2", M.TRAMOS_EJEMPLO[1].desde); pon("tramo2_pct", M.TRAMOS_EJEMPLO[1].pct);

// ---- tablero
pon("db_total", bs(T.total.monto_bs)); pon("db_unidades", nf(T.total.unidades));
pon("db_ult12", bs(T.ult12_bs)); pon("db_prev12", bs(T.prev12_bs)); pon("db_var12", ((T.ult12_bs >= T.prev12_bs) ? "+" : "−") + nf(Math.abs(T.ult12_bs - T.prev12_bs) / T.prev12_bs * 100) + " %");
pon("db_top_rep", top.id); pon("db_top_rep_u", top.unidades);
pon("db_top_cli", T.clientes[0].nombre.replace(" (ficticio)", "")); pon("db_top_cli_pct", nf(T.clientes[0].pct_total, 1) + " %"); pon("db_top5", nf(T.top5_pct) + " %");
const dm = T.demanda_mes, pico = dm.reduce((b, x, i) => x.unidades > dm[b].unidades ? i : b, 0);
pon("db_pico_mes", mesL(dm[pico].mes)); pon("db_pico_u", dm[pico].unidades); pon("db_prom_mes", nf(T.total.unidades / dm.length, 1));
const pm = i => dm.slice(i - 11, i + 1).reduce((s, x) => s + x.unidades, 0) / 12;
pon("db_pm_ult", nf(pm(dm.length - 1), 1)); pon("db_pm_prev", nf(pm(dm.length - 13), 1));
pon("db_ult12_u", dm.slice(-12).reduce((s, x) => s + x.unidades, 0));
pon("db_ult_mes", mesL(T.ultimo_mes));
const du = pm(dm.length - 1) - pm(dm.length - 13), dbv = T.ult12_bs - T.prev12_bs;
pon("db_dir_u", Math.abs(du) / pm(dm.length - 13) < 0.05 ? "se mantiene" : du > 0 ? "sube" : "baja");
pon("db_dir_bs", dbv >= 0 ? "sube" : "baja");
pon("db_mezcla", (du < 0) === (dbv >= 0) ? (dbv >= 0 ? ", porque se vendieron menos unidades pero más caras" : ", porque se vendieron más unidades pero más baratas") : "");

// ---- rotación y ABC por dinero
const R = M.rotacion(d, tc), A_ = R.repuestos.filter(f => f.clase_abc === "A");
pon("rt_A", A_.length); pon("rt_A_pct", nf(A_.reduce((s, f) => s + f.valor12_bs, 0) / R.valor12_total_bs * 100) + " %");
pon("rt_total12", bs(R.valor12_total_bs)); pon("rt_acum", R.acumulacion); pon("rt_acum_bs", bs(R.valor_acumulado_bs)); pon("rt_baja", R.baja_rotacion);
pon("rt_A_alta", R.matriz.A.alta); pon("rt_C_baja", R.matriz.C.baja);
const r1 = R.repuestos[0], r2 = R.repuestos[1];
pon("rt_1_id", r1.id); pon("rt_1_bs", bs(r1.valor12_bs)); pon("rt_1_pct", nf(r1.pct_acumulado, 1) + " %");
pon("rt_2_id", r2.id); pon("rt_2_bs", bs(r2.valor12_bs)); pon("rt_2_pct", nf(r2.pct_acumulado, 1) + " %");
const rej = R.repuestos.find(f => f.id === ID);
pon("rt_ej_u12", rej.u12); pon("rt_ej_cob", nf(rej.cobertura_meses, 1)); pon("rt_ej_rot", nf(rej.rotacion_anual, 1));

// ---- temporadas
const TM = M.temporadas(d).total;
pon("tm_pico", MES[TM.mes_pico - 1]); pon("tm_pico_i", nf(TM.indice[TM.mes_pico - 1], 1));
pon("tm_flojo", MES[TM.mes_flojo - 1]); pon("tm_flojo_i", nf(TM.indice[TM.mes_flojo - 1], 1));
pon("tm_media", nf(TM.media, 1)); pon("tm_pico_prom", nf(TM.promedio_mes[TM.mes_pico - 1], 1));
pon("tm_fuertes", TM.meses_fuertes.map(m => MES[m - 1]).join(", ")); pon("tm_n_fuertes", TM.meses_fuertes.length);

// ---- clientes
const C = M.tableroClientes(d, tc);
pon("cli_n", d.clientes.lista.length); pon("cli_tipo_top", C.por_tipo[0].tipo); pon("cli_tipo_top_pct", nf(C.por_tipo[0].monto_bs / C.total.monto_bs * 100) + " %");

// ---- predicción
const P = d.prediccion, V = P.validacion, Mo = V.modelo, MY = V.modelo_corte_youden, Re = V.regla_mes_anterior;
pon("pr_entreno", nf(V.entreno.casos)); pon("pr_entreno_desde", mesL(V.entreno.desde)); pon("pr_entreno_hasta", mesL(V.entreno.hasta));
pon("pr_prueba", nf(V.prueba.casos)); pon("pr_prueba_desde", mesL(V.prueba.desde)); pon("pr_prueba_hasta", mesL(V.prueba.hasta)); pon("pr_prueba_pos", V.prueba.positivos);
pon("pr_auc", nf(Mo.auc, 2)); pon("pr_auc_regla", nf(Re.auc, 2)); pon("pr_brier", nf(Mo.brier, 3)); pon("pr_brier_base", nf(V.brier_tasa_base, 3)); pon("pr_brier_regla", nf(Re.brier, 3));
pon("pr_tasa_base", pc(V.tasa_base_entreno)); pon("pr_youden", pc(P.corte_youden)); pon("pr_lambda", nf(P.lambda_l2));
pon("pr_exact50", pc(Mo.exactitud)); pon("pr_sens50", pc(Mo.sensibilidad)); pon("pr_esp50", pc(Mo.especificidad));
pon("pr_sensY", pc(MY.sensibilidad)); pon("pr_espY", pc(MY.especificidad)); pon("pr_exactY", pc(MY.exactitud));
pon("pr_vp", Mo.vp); pon("pr_fp", Mo.fp); pon("pr_fn", Mo.fn); pon("pr_vn", Mo.vn);
pon("pr_mes", MES[+P.mes_predicho.slice(5, 7) - 1] + " de " + P.mes_predicho.slice(0, 4));
const niv = k => P.predicciones.filter(x => x.nivel === k).length;
pon("pr_alta", niv("alta")); pon("pr_media", niv("media")); pon("pr_baja", niv("baja"));
// el cálculo de la probabilidad de REP-0022, término por término
const pe = P.predicciones.find(x => x.repuesto_id === ID), co = P.coeficientes;
let zz = co.constante;
P.variables.forEach((v, i) => {
  const x = pe.variables[v.clave], s = (x - co.medias[i]) / co.desvios[i], b = co.estandarizados.find(e => e.clave === v.clave).coef;
  zz += b * s;
  pon(`pr_x${i}`, nf(x, v.clave === "frecuencia_12m" ? 2 : 0)); pon(`pr_s${i}`, nf(s, 2)); pon(`pr_b${i}`, nf(b, 3));
});
pon("pr_const", nf(co.constante, 3)); pon("pr_z", nf(zz, 2)); pon("pr_p_calc", pc(1 / (1 + Math.exp(-zz)), 1)); pon("pr_p", pc(pe.probabilidad, 1));
if (Math.abs(1 / (1 + Math.exp(-zz)) - pe.probabilidad) > 0.001) throw new Error("La probabilidad recalculada no coincide con la del modelo");
const fuerte = co.estandarizados.slice().sort((x, y) => Math.abs(y.coef) - Math.abs(x.coef))[0];
pon("pr_var_fuerte", P.variables.find(v => v.clave === fuerte.clave).nombre.toLowerCase());

process.stdout.write(JSON.stringify(H, null, 1));
