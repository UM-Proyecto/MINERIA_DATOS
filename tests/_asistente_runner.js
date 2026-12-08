// Asistente «Pregúntale a Piezta»: corre el orquestador con el env.AI falso (tests/_asistente_falso.js) y las
// herramientas contra el motor, y escribe un JSON con lo que revisa tests/test_asistente.py. Sin red.
// Uso: node _asistente_runner.js RUTA_DATOS_APP_JSON
"use strict";
const fs = require("fs");
const path = require("path");
const RAIZ = path.resolve(__dirname, "..");
const Motor = require(path.join(RAIZ, "src/simulador/motor.js"));
const LLM = require(path.join(RAIZ, "src/asistente/cliente_llm.js"));
const H = require(path.join(RAIZ, "src/asistente/herramientas.js"));
const AG = require(path.join(RAIZ, "src/asistente/agentes.js"));
const A = require(path.join(RAIZ, "src/asistente/orquestador.js"));
const { crearAIFalso } = require("./_asistente_falso.js");

const datos = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const HOY = "2026-12-08", TC = 11.75;
const ctx = { datos, tc: TC, fecha_dolar: "2026-11-10", fuente_dolar: "BCB", hoy: HOY };
const copia = JSON.stringify(datos);

async function preguntar(texto, opcIA, opcAs) {
  const ai = crearAIFalso(opcIA);
  try {
    const r = await A.responder(texto, ctx, Object.assign({ cliente: LLM.crearClienteWorkersAI(ai) }, opcAs || {}));
    return { r, llamadas_ai: ai.registro.length, entradas: ai.registro.map(x => x.entrada), modelos: ai.registro.map(x => x.modelo) };
  } catch (e) { return { error: { codigo: e.codigo || null, mensaje: e.message }, llamadas_ai: ai.registro.length }; }
}
const ejecutar = (n, a) => H.ejecutar(n, ctx, a).resultado;
const elegir = (o, ks) => Object.fromEntries(ks.map(k => [k, o[k]]));

(async () => {
  const out = {};
  // 1. «¿Qué pido hoy?» va al agente de reposición, que solo ve sus herramientas.
  const p1 = await preguntar("¿Qué pido hoy?");
  out.pido = { traza: p1.r.traza, respuesta: p1.r.respuesta, verificada: p1.r.verificada, llamadas: p1.r.llamadas_modelo,
    herramientas_especialista: p1.entradas[1].tools.map(t => t.function.name), modelos: p1.modelos,
    sin_razonamiento: p1.entradas.every(e => e.chat_template_kwargs && e.chat_template_kwargs.enable_thinking === false) };
  // 2. Pregunta compuesta: proveedores y demanda.
  const p2 = await preguntar("¿A quién le compro la bujía de iridio y se va a vender?");
  out.compuesta = { traza: p2.r.traza, respuesta: p2.r.respuesta, verificada: p2.r.verificada, llamadas: p2.r.llamadas_modelo };
  // 3. El verificador rechaza una cifra inventada y el orquestador corrige; con 3 inventadas se rinde.
  const p3 = await preguntar("¿Qué pido hoy?", { inventar: 1 });
  out.corrige = { traza: p3.r.traza, respuesta: p3.r.respuesta, verificada: p3.r.verificada, llamadas: p3.r.llamadas_modelo };
  const p4 = await preguntar("¿Qué pido hoy?", { inventar: 9 });
  out.se_rinde = { traza: p4.r.traza, respuesta: p4.r.respuesta, verificada: p4.r.verificada, llamadas: p4.r.llamadas_modelo, cifras: p4.r.cifras_sin_respaldo };
  // Topes: tres especialistas (solo 2 entran), más de 6 herramientas, una herramienta ajena, el tiempo y el error del modelo.
  const p5 = await preguntar("¿Qué pido hoy, a qué proveedor le compro la bujía de iridio y se va a vender?");
  out.tres = { traza: p5.r.traza, llamadas: p5.r.llamadas_modelo };
  const muchas = Array.from({ length: 8 }, () => ["pedir_hoy", {}]).concat([["comparar_proveedores", { repuesto: "REP-0022" }]]);
  const p6 = await preguntar("¿Qué pido hoy?", { llamar: muchas });
  out.muchas = { traza: p6.r.traza };
  const p7 = await preguntar("¿Qué pido hoy?", { llamar: [["comparar_proveedores", { repuesto: "REP-0022" }], ["borrar_todo", {}]] });
  out.ajena = { traza: p7.r.traza, resultados: p7.r.resultados };
  out.tiempo = await preguntar("¿Qué pido hoy?", { demora_ms: 200 }, { tiempo_llamada_ms: 50 });
  out.cuota = await preguntar("¿Qué pido hoy?", { error: "AiError: 4006: you have used up your daily free allocation of 10,000 neurons" });
  out.es_cuota = [LLM.esCuotaAgotada(new Error("4006: daily free allocation")), LLM.esCuotaAgotada(new Error("Network connection lost"))];
  out.saludo = (await preguntar("Hola")).r;
  out.sin_cliente = await A.responder("x", ctx, {}).then(() => null, e => e.codigo);
  // La forma de antes de Workers AI ({response, tool_calls}) también se entiende.
  out.normalizar_antes = LLM.normalizar({ response: "<think>x</think> hola", tool_calls: [{ name: "pedir_hoy", arguments: { a: 1 } }] });
  out.normalizar_nueva = LLM.normalizar({ choices: [{ message: { content: null, tool_calls: [{ id: "z", function: { name: "dolar_hoy", arguments: "{\"x\":2}" } }] } }] });

  // 4. Cada herramienta devuelve lo mismo que el motor.
  const R = Motor.reposicion(datos, TC, HOY), Q = Motor.queComprar(datos, TC, HOY, "2026-11-10", []);
  const V = Motor.queSeVende(datos, TC, HOY, "2026-11-10"), CAMPOS = ["id", "estado", "stock", "en_camino", "plazo", "dias_que_alcanza", "fecha_limite", "cantidad_sugerida", "costo_bs", "proveedor_id", "texto"];
  const ph = ejecutar("pedir_hoy", {});
  out.h_pedir_hoy = {
    herramienta: ph.pedir_ya.map(f => elegir(f, CAMPOS)).concat(ph.pronto.map(f => elegir(f, CAMPOS))),
    motor: R.filter(f => f.estado === "pedir_ya").concat(R.filter(f => f.estado === "pronto")).map(f => elegir(f, CAMPOS)),
    n: [ph.n_pedir_ya, Q.n], costo: [ph.costo_total_hoy_bs, Q.costo_bs], rep22: ph.pedir_ya.find(f => f.id === "REP-0022") || null };
  const sr = ejecutar("stock_repuesto", { repuesto: "bujia de iridio" }), cob = Motor.coberturaRepuesto(datos, TC, HOY, "REP-0022");
  out.h_stock = { herramienta: elegir(sr, Object.keys(cob)), motor: cob, nombre: sr.nombre };
  const cp = ejecutar("comparar_proveedores", { repuesto: "REP-0022" }), CP = Motor.compararProveedores(datos, "REP-0022", TC), PP = Motor.proveedoresParecidos(datos, "REP-0022", TC);
  out.h_proveedores = { herramienta: cp.proveedores.map(p => [p.proveedor_id, p.total_bs, p.plazo_normal_dias, p.pct_entregas_a_tiempo, p.diferencia_pct, p.casi_igual]),
    motor: PP.proveedores.map(p => [p.proveedor_id, p.total_bs, p.plazo_normal_dias, p.pct_entregas_a_tiempo, p.diferencia_pct, p.casi_igual]),
    totales_motor: CP.map(p => [p.proveedor_id, p.total_bs]), parecidos: [cp.parecidos, PP.parecidos], decide_costo: cp.decide_costo };
  out.h_dolar = ejecutar("dolar_hoy", {});
  const sd = ejecutar("sensibilidad_dolar", { repuesto: "REP-0022" }), rep22 = datos.repuestos.find(r => r.repuesto_id === "REP-0022"), prov22 = datos.proveedores.find(p => p.proveedor_id === rep22.proveedor_id);
  const Qd = Motor.quiebreDolar(datos, "REP-0022", rep22.proveedor_id, { tc_base: TC, tc_90: TC, venta_pct: 0, atraso_dias: 0, precio_sigue_dolar: true },
    { n: datos.parametros.simulaciones, semilla: datos.parametros.semilla, horizonte_dias: 90, hoy: HOY });
  out.h_sensibilidad = { herramienta: [sd.dolar_quiebre_bs, sd.costo_hoy_bs, sd.costo_en_quiebre_bs],
    motor: [Qd ? Qd.valor : null, Motor.costoPuesto(rep22, prov22, TC).total_bs, Qd ? Motor.costoPuesto(rep22, prov22, Qd.valor).total_bs : null] };
  const pv = ejecutar("prediccion_venta", { repuesto: "REP-0022" }), fila = V.prediccion.lista.find(x => x.id === "REP-0022");
  out.h_prediccion = { herramienta: [pv.nivel, pv.de_cada_100, pv.explicacion, pv.accion, pv.mes_predicho], motor: [fila.chip, fila.de_cada_100, fila.info, fila.accion, V.prediccion.mes],
    probabilidad: datos.prediccion.predicciones.find(x => x.repuesto_id === "REP-0022").probabilidad };
  const cd = ejecutar("clasificar_demanda", { repuesto: "REP-0022" }), rot = Motor.rotacion(datos, TC).repuestos.find(x => x.id === "REP-0022");
  out.h_clasificar = { herramienta: [cd.clase_abc, cd.pct_de_las_ventas, cd.unidades_12m, cd.ritmo, cd.tipo_demanda, cd.adi, cd.cv2, cd.importancia],
    motor: [rot.clase_abc, rot.pct_valor, rot.u12, rot.clase_rot, rep22.tipo_demanda, rep22.adi, rep22.cv2, V.clases.find(c => c.k === rot.clase_abc).nombre] };
  const it = ejecutar("indice_temporada", { repuesto: "REP-0022" }), T = Motor.temporadas(datos).repuestos.find(x => x.id === "REP-0022");
  out.h_temporada = { herramienta: [it.frase_general, it.meses.map(m => m.vs_normal), it.repuesto.indice_por_mes, it.repuesto.mes_pico, it.mes_que_viene],
    motor: [V.temporada.frase, V.temporada.meses.map(m => m.vs_normal), T.indice, T.mes_pico, V.temporada.meses[0].nombre] };
  out.h_no_existe = ejecutar("stock_repuesto", { repuesto: "zapato de cuero" });
  out.h_sin_repuesto = ejecutar("comparar_proveedores", {});
  out.solo_lectura = JSON.stringify(datos) === copia;
  out.agentes = Object.fromEntries(Object.entries(AG.A).map(([k, a]) => [k, { modelo: a.modelo, herramientas: a.herramientas, largo: a.sistema.length }]));
  out.herramientas = H.nombres.map(n => Object.assign({ agente: H.H[n].agente }, H.esquema(n)));
  out.topes = [A.MAX_LLAMADAS_RESPUESTA, A.MAX_HERRAMIENTAS, A.MAX_CORRECCIONES];
  out.modelo = LLM.MODELO;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
