// Piezta 3B: conteo físico, historial y aviso al vender en el servidor, contra una D1 simulada (node:sqlite).
// Lo usa tests/test_almacen.py. Uso: node _almacen_runner.mjs RUTA_WORKER_COMPLETO
// Igual que _pedidos_runner.mjs: «hoy» fijo en el 27-11-2026 (Date.now), sin red (dólar incrustado).
import { DatabaseSync } from "node:sqlite";
import { pathToFileURL } from "node:url";

const RUTA = process.argv[2];
// El reloj fijo: Date.now y también new Date() sin argumentos (el servidor usa los dos).
{ const T0 = Date.parse("2026-11-27T16:00:00Z"), _D = Date; globalThis.Date = class extends _D { constructor(...a) { super(...(a.length ? a : [T0])); } static now() { return T0; } }; }
globalThis.fetch = async () => { throw new Error("sin red"); };
const n = v => (v === undefined ? null : v);
function d1() {
  const db = new DatabaseSync(":memory:");
  class Stmt {
    constructor(sql, args) { this.sql = sql; this.args = args || []; }
    bind(...a) { return new Stmt(this.sql, a); }
    p() { return db.prepare(this.sql); }
    async all() { return { results: this.p().all(...this.args.map(n)).map(r => ({ ...r })) }; }
    async first() { const r = this.p().get(...this.args.map(n)); return r === undefined ? null : { ...r }; }
    async run() { this.p().run(...this.args.map(n)); return { success: true }; }
  }
  return { prepare: sql => new Stmt(sql), raw: db, batch: async ss => {
    db.exec("BEGIN");
    try { const r = ss.map(s => ({ results: db.prepare(s.sql).all(...s.args.map(n)).map(x => ({ ...x })), success: true })); db.exec("COMMIT"); return r; }
    catch (e) { db.exec("ROLLBACK"); throw e; } } };
}
const w = (await import(pathToFileURL(RUTA).href)).default;
const salida = {};
async function pedir(nombre, metodo, ruta, cuerpo, token) {
  const h = {};
  if (cuerpo !== undefined) h["content-type"] = "application/json";
  if (token) h.authorization = "Bearer " + token;
  const r = await w.fetch(new Request("https://portal.prueba" + ruta, { method: metodo, headers: h, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) }), env);
  const t = await r.text();
  let b = t; try { b = JSON.parse(t); } catch (e) {}
  salida[nombre] = { status: r.status, cuerpo: b };
  return salida[nombre];
}
const env = { DB: d1(), SECRETO: "x".repeat(40) };
const imp = (await pedir("entrar", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir("entrar_prov", "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;
const stock = async (nombre, id) => (await pedir(nombre, "GET", "/api/stock")).cuerpo.repuestos.find(x => x.repuesto_id === id);

// Conteo: permisos, datos malos y una diferencia sin motivo.
await pedir("conteo_prov", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0005", contado: 1 }] }, prov);
await pedir("conteo_vacio", "POST", "/api/conteo", { conteos: [] }, imp);
await pedir("conteo_rep_mal", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-9999", contado: 1 }] }, imp);
await pedir("conteo_motivo_mal", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0005", contado: 1, motivo: "robo" }] }, imp);
await pedir("conteo_doble", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0005", contado: 1 }, { repuesto_id: "REP-0005", contado: 2 }] }, imp);
salida.s_antes = await stock("_s0", "REP-0005");
await pedir("conteo_sin_motivo", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0005", contado: salida.s_antes.stock - 1 }, { repuesto_id: "REP-0006", contado: 99 }] }, imp);
salida.s_sin_motivo = await stock("_s1", "REP-0005");
// Con motivo: una falta (perdido), una sobra (error de registro) y uno que coincide.
const s6 = (await stock("_s2", "REP-0006")).stock, s7 = (await stock("_s3", "REP-0007")).stock;
await pedir("conteo_ok", "POST", "/api/conteo", { conteos: [
  { repuesto_id: "REP-0005", contado: salida.s_antes.stock - 1, motivo: "perdido", detalle: "no está en la estantería" },
  { repuesto_id: "REP-0006", contado: s6 + 2, motivo: "error_registro" },
  { repuesto_id: "REP-0007", contado: s7 } ] }, imp);
salida.s_despues = await stock("_s4", "REP-0005");
salida.s6_despues = await stock("_s5", "REP-0006");
salida.ajustes = (await env.DB.prepare("SELECT repuesto_id, cantidad, motivo, usuario, fecha, nota FROM movimientos_stock WHERE motivo = 'ajuste' ORDER BY id").all()).results;

// Historial de REP-0022: un pedido, su recepción parcial, una venta y un ajuste; del más nuevo al más viejo.
salida.s22_antes = await stock("_s6", "REP-0022");
await pedir("ped", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 4 }, imp);
await pedir("rec", "POST", "/api/pedidos/1/recibir", { cantidad_recibida: 3 }, imp);
salida.s22_recibido = await stock("_s7", "REP-0022");
await pedir("cot", "POST", "/api/cotizaciones", { repuesto_id: "REP-0022", cantidad: 1 });
await pedir("venta", "POST", `/api/cotizaciones/${salida.cot.cuerpo.numero}/venta`, {}, imp);
await pedir("conteo_22", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0022", contado: 0, motivo: "danado" }] }, imp);
await pedir("hist", "GET", "/api/historial/REP-0022", undefined, imp);
await pedir("hist_prov", "GET", "/api/historial/REP-0022", undefined, prov);
await pedir("hist_otro", "GET", "/api/historial/REP-0002", undefined, imp);

// Aviso al vender: REP-0028 pasa de «pronto» a «pedir ya» al vender 2.
await pedir("cot28", "POST", "/api/cotizaciones", { repuesto_id: "REP-0028", cantidad: 2 });
await pedir("venta28", "POST", `/api/cotizaciones/${salida.cot28.cuerpo.numero}/venta`, {}, imp);
salida.mes_venta = new Date().toISOString().slice(0, 7);

process.stdout.write(JSON.stringify(salida));
