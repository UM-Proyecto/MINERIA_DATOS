// Datos de prueba: POST /api/anular revierte ventas, pedidos y conteos sin borrar nada, contra una D1 simulada
// (node:sqlite). Lo usa tests/test_limpiar_pruebas.py. Uso: node _anular_runner.mjs RUTA_WORKER
import { DatabaseSync } from "node:sqlite";
import { pathToFileURL } from "node:url";

const RUTA = process.argv[2];
// El reloj fijo: Date.now y también new Date() sin argumentos (el servidor usa los dos).
{ const T0 = Date.parse("2026-11-27T16:00:00Z"), _D = Date; globalThis.Date = class extends _D { constructor(...a) { super(...(a.length ? a : [T0])); } static now() { return T0; } }; }
globalThis.fetch = async () => { throw new Error("sin red: el dólar queda el incrustado"); };
const n = v => (v === undefined ? null : v);
const raw = new DatabaseSync(":memory:");
class Stmt {
  constructor(sql, args) { this.sql = sql; this.args = args || []; }
  bind(...a) { return new Stmt(this.sql, a); }
  async all() { return { results: raw.prepare(this.sql).all(...this.args.map(n)).map(r => ({ ...r })) }; }
  async first() { const r = raw.prepare(this.sql).get(...this.args.map(n)); return r === undefined ? null : { ...r }; }
  async run() { raw.prepare(this.sql).run(...this.args.map(n)); return { success: true }; }
}
const DB = { prepare: sql => new Stmt(sql), batch: async ss => {
  raw.exec("BEGIN");
  try { const r = ss.map(s => ({ results: raw.prepare(s.sql).all(...s.args.map(n)).map(x => ({ ...x })), success: true })); raw.exec("COMMIT"); return r; }
  catch (e) { raw.exec("ROLLBACK"); throw e; } } };
const w = (await import(pathToFileURL(RUTA).href)).default, env = { DB, SECRETO: "x".repeat(40) };
const salida = {};
async function pedir(nombre, metodo, ruta, cuerpo, token) {
  const h = {};
  if (cuerpo !== undefined) h["content-type"] = "application/json";
  if (token) h.authorization = "Bearer " + token;
  const r = await w.fetch(new Request("https://portal.prueba" + ruta, { method: metodo, headers: h, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) }), env);
  const t = await r.text(); let b = t; try { b = JSON.parse(t); } catch (e) {}
  salida[nombre] = { status: r.status, cuerpo: b };
  return salida[nombre];
}
const stock = async () => Object.fromEntries((await pedir("_s", "GET", "/api/stock")).cuerpo.repuestos.map(x => [x.repuesto_id, x.stock]));
const imp = (await pedir("entrar_imp", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir("entrar_prov", "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;

salida.stock_inicial = await stock();
// Una venta de prueba de dos líneas, una cotización sin vender, un pedido en camino, uno recibido, un conteo y demanda.
const cv = (await pedir("cot_vendida", "POST", "/api/cotizaciones", { lineas: [{ repuesto_id: "REP-0001", cantidad: 3 }, { repuesto_id: "REP-0005", cantidad: 2 }] })).cuerpo.numero;
await pedir("venta", "POST", `/api/cotizaciones/${cv}/venta`, {}, imp);
const cs = (await pedir("cot_sin_vender", "POST", "/api/cotizaciones", { repuesto_id: "REP-0002", cantidad: 1 })).cuerpo.numero;
const pc = (await pedir("ped_camino", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 3 }, imp)).cuerpo;
const pr = (await pedir("ped_recibido", "POST", "/api/pedidos", { repuesto_id: "REP-0003", cantidad: 4 }, imp)).cuerpo;
await pedir("recibir", "POST", `/api/pedidos/${pr.id}/recibir`, {}, imp);
await pedir("conteo", "POST", "/api/conteo", { conteos: [{ repuesto_id: "REP-0004", contado: 0, motivo: "otro", detalle: "prueba" }] }, imp);
await pedir("dem", "POST", "/api/demanda", { tipo: "busqueda", texto: "zzzz" });
await pedir("sol", "POST", "/api/solicitudes", { auto: "Mazda BT-50 2015", repuesto: "Filtro de aire", correo: "luis@correo.bo" });
salida.stock_con_pruebas = await stock();
await pedir("ventas_antes", "GET", "/api/ventas-clientes", undefined, imp);
await pedir("en_camino_antes", "GET", "/api/pedidos?estado=en_camino", undefined, imp);
const movs = (await pedir("movs", "GET", "/api/movimientos", undefined, imp)).cuerpo;
const ajuste = movs.find(m => m.motivo === "ajuste"), ventaMov = movs.find(m => m.motivo === "venta");
const demId = (await pedir("dem_antes", "GET", "/api/demanda", undefined, imp)).cuerpo.eventos.find(e => e.tipo === "busqueda").id;

// Quién puede, y lo que no se puede.
await pedir("sin_cuenta", "POST", "/api/anular", { tipo: "cotizacion", id: cv, motivo: "Dato de prueba" });
await pedir("proveedor", "POST", "/api/anular", { tipo: "cotizacion", id: cv, motivo: "Dato de prueba" }, prov);
await pedir("tipo_malo", "POST", "/api/anular", { tipo: "cliente", id: 1, motivo: "x" }, imp);
await pedir("sin_motivo", "POST", "/api/anular", { tipo: "cotizacion", id: cv }, imp);
await pedir("no_existe", "POST", "/api/anular", { tipo: "cotizacion", id: 9999, motivo: "x" }, imp);
await pedir("venta_suelta", "POST", "/api/anular", { tipo: "movimiento", id: ventaMov.id, motivo: "x" }, imp);

// Las anulaciones.
await pedir("a_cot", "POST", "/api/anular", { tipo: "cotizacion", id: cv, motivo: "Venta de prueba e2e" }, imp);
await pedir("a_cot_otra_vez", "POST", "/api/anular", { tipo: "cotizacion", id: cv, motivo: "otra vez" }, imp);
await pedir("a_cot_sin_vender", "POST", "/api/anular", { tipo: "cotizacion", id: cs, motivo: "Prueba" }, imp);
await pedir("a_ped_camino", "POST", "/api/anular", { tipo: "pedido", id: pc.id, motivo: "Pedido de prueba" }, imp);
await pedir("a_ped_recibido", "POST", "/api/anular", { tipo: "pedido", id: pr.id, motivo: "Pedido de prueba" }, imp);
await pedir("a_conteo", "POST", "/api/anular", { tipo: "movimiento", id: ajuste.id, motivo: "Conteo de prueba" }, imp);
const rev = (await pedir("_m", "GET", "/api/movimientos", undefined, imp)).cuerpo.find(m => m.anula);
await pedir("a_reversion", "POST", "/api/anular", { tipo: "movimiento", id: rev.id, motivo: "x" }, imp);
await pedir("a_dem", "POST", "/api/anular", { tipo: "demanda", id: demId, motivo: "Búsqueda de prueba" }, imp);
await pedir("a_sol", "POST", "/api/anular", { tipo: "solicitud", id: salida.sol.cuerpo.id, motivo: "Pedido de prueba" }, imp);
await pedir("vender_despues", "POST", `/api/cotizaciones/${cs}/venta`, {}, imp);

salida.stock_final = await stock();
await pedir("ventas_despues", "GET", "/api/ventas-clientes", undefined, imp);
await pedir("en_camino_despues", "GET", "/api/pedidos?estado=en_camino", undefined, imp);
await pedir("pedidos_lista", "GET", "/api/pedidos", undefined, imp);
await pedir("pedidos_todos", "GET", "/api/pedidos?anuladas=1", undefined, imp);
await pedir("cots_lista", "GET", "/api/cotizaciones", undefined, imp);
await pedir("cots_todas", "GET", "/api/cotizaciones?anuladas=1", undefined, imp);
await pedir("dem_despues", "GET", "/api/demanda", undefined, imp);
await pedir("sols", "GET", "/api/solicitudes", undefined, imp);
await pedir("anulaciones", "GET", "/api/anulaciones", undefined, imp);
await pedir("anulaciones_prov", "GET", "/api/anulaciones", undefined, prov);
await pedir("hist_0001", "GET", "/api/historial/REP-0001", undefined, imp);
await pedir("hist_0022", "GET", "/api/historial/REP-0022", undefined, imp);
salida.movs_final = raw.prepare("SELECT id, repuesto_id, cantidad, motivo, cotizacion, pedido, usuario, nota, anula, anulada, anulada_por, anulada_motivo FROM movimientos_stock ORDER BY id").all().map(r => ({ ...r }));
salida.filas_total = { cotizaciones: raw.prepare("SELECT COUNT(*) AS n FROM cotizaciones").get().n, pedidos: raw.prepare("SELECT COUNT(*) AS n FROM pedidos").get().n,
  demanda: raw.prepare("SELECT COUNT(*) AS n FROM demanda").get().n, solicitudes: raw.prepare("SELECT COUNT(*) AS n FROM solicitudes").get().n };
process.stdout.write(JSON.stringify(salida));
