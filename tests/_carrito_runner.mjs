// Piezta tienda: cotizaciones de varias líneas, su venta (descuenta cada stock) y el registro de demanda no atendida,
// contra una D1 simulada (node:sqlite). Lo usa tests/test_carrito_demanda.py. Uso: node _carrito_runner.mjs RUTA_WORKER
import { DatabaseSync } from "node:sqlite";
import { pathToFileURL } from "node:url";

const RUTA = process.argv[2];
const AHORA = Date.parse("2026-11-27T16:00:00Z");
// El reloj fijo: Date.now y también new Date() sin argumentos (el servidor usa los dos).
{ const T0 = AHORA, _D = Date; globalThis.Date = class extends _D { constructor(...a) { super(...(a.length ? a : [T0])); } static now() { return T0; } }; }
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
const stock = async (nombre) => Object.fromEntries((await pedir(nombre, "GET", "/api/stock")).cuerpo.repuestos.map(x => [x.repuesto_id, x.stock]));
const imp = (await pedir("entrar_imp", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir("entrar_prov", "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;

// Cotizaciones: una de varias líneas (con un repuesto repetido, que se suma), una de antes (un solo repuesto) y malas.
await pedir("cot_varias", "POST", "/api/cotizaciones", { lineas: [{ repuesto_id: "REP-0001", cantidad: 6 }, { repuesto_id: "REP-0005", cantidad: 2 }, { repuesto_id: "REP-0001", cantidad: 1 }],
  cliente_nombre: "Taller Prueba", correo: "ana@taller.com" });
await pedir("cot_una", "POST", "/api/cotizaciones", { repuesto_id: "REP-0002", cantidad: 3 });
await pedir("cot_vacia", "POST", "/api/cotizaciones", { lineas: [] });
await pedir("cot_mala", "POST", "/api/cotizaciones", { lineas: [{ repuesto_id: "REP-0001", cantidad: 0 }] });
await pedir("cot_noexiste", "POST", "/api/cotizaciones", { lineas: [{ repuesto_id: "REP-0001", cantidad: 1 }, { repuesto_id: "REP-9999", cantidad: 1 }] });
await pedir("cot_muchas", "POST", "/api/cotizaciones", { lineas: Array.from({ length: 31 }, () => ({ repuesto_id: "REP-0001", cantidad: 1 })) });
await pedir("listar", "GET", "/api/cotizaciones", undefined, imp);
salida.csv = await (async () => { const r = await w.fetch(new Request("https://portal.prueba/api/cotizaciones?formato=csv", { headers: { authorization: "Bearer " + imp } }), env); return await r.text(); })();

// Venta de la de varias líneas: descuenta cada stock una sola vez.
salida.stock_antes = await stock("_s1");
const nv = salida.cot_varias.cuerpo.numero;
await pedir("venta_varias", "POST", `/api/cotizaciones/${nv}/venta`, {}, imp);
salida.stock_despues = await stock("_s2");
await pedir("venta_varias_otra_vez", "POST", `/api/cotizaciones/${nv}/venta`, {}, imp);
salida.stock_final = await stock("_s3");
salida.movs = (await DB.prepare("SELECT repuesto_id, cantidad, cotizacion FROM movimientos_stock WHERE motivo = 'venta' ORDER BY id").all()).results;
await pedir("ventas_clientes", "GET", "/api/ventas-clientes", undefined, imp);
// Una cotización de dos líneas donde a una le falta stock: sin forzar no vende nada.
await pedir("cot_falta", "POST", "/api/cotizaciones", { lineas: [{ repuesto_id: "REP-0003", cantidad: 1 }, { repuesto_id: "REP-0004", cantidad: 99999 }] });
salida.stock_falta_antes = await stock("_s4");
await pedir("venta_falta", "POST", `/api/cotizaciones/${salida.cot_falta.cuerpo.numero}/venta`, {}, imp);
salida.stock_falta_despues = await stock("_s5");
await pedir("venta_falta_forzada", "POST", `/api/cotizaciones/${salida.cot_falta.cuerpo.numero}/venta`, { forzar: true }, imp);
salida.stock_forzada = await stock("_s6");

// Demanda no atendida.
await pedir("d_busqueda", "POST", "/api/demanda", { tipo: "busqueda", texto: "filtro de aire mi correo ana@taller.com tel 70012345" });
await pedir("d_auto", "POST", "/api/demanda", { tipo: "auto_sin_repuestos", marca: "MAZDA", modelo: "BT-50", anio: "2015" });
await pedir("d_auto2", "POST", "/api/demanda", { tipo: "auto_sin_repuestos", marca: "MAZDA", modelo: "BT-50" });
await pedir("d_no_esta", "POST", "/api/demanda", { tipo: "auto_no_esta", auto: "Chery Tiggo 2019" });
await pedir("d_agotado", "POST", "/api/demanda", { tipo: "agotado", repuesto_id: "REP-0022" });
await pedir("d_tipo_malo", "POST", "/api/demanda", { tipo: "otro", texto: "x" });
await pedir("d_solicitud_directa", "POST", "/api/demanda", { tipo: "solicitud", texto: "x" });
await pedir("d_sin_texto", "POST", "/api/demanda", { tipo: "busqueda" });
await pedir("d_anio_malo", "POST", "/api/demanda", { tipo: "auto_sin_repuestos", marca: "MAZDA", anio: "15" });
await pedir("d_rep_malo", "POST", "/api/demanda", { tipo: "agotado", repuesto_id: "REP-9999" });
await pedir("sol", "POST", "/api/solicitudes", { auto: "Mazda BT-50 2015", repuesto: "Filtro de aire", correo: "luis@correo.bo" });
await pedir("dem_sin", "GET", "/api/demanda");
await pedir("dem_prov", "GET", "/api/demanda", undefined, prov);
await pedir("dem_imp", "GET", "/api/demanda", undefined, imp);
await pedir("resp", "POST", `/api/solicitudes/${salida.sol.cuerpo.id}/respondida`, {}, imp);
await pedir("resp_no", "POST", "/api/solicitudes/999/respondida", {}, imp);
await pedir("resp_prov", "POST", `/api/solicitudes/${salida.sol.cuerpo.id}/respondida`, {}, prov);
await pedir("dem_imp2", "GET", "/api/demanda", undefined, imp);
salida.columnas_demanda = raw.prepare("PRAGMA table_info(demanda)").all().map(c => c.name);
salida.demanda_cruda = raw.prepare("SELECT * FROM demanda ORDER BY id").all().map(r => ({ ...r }));
salida.indices = raw.prepare("SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'movimientos_stock' ORDER BY name").all().map(r => r.name);
process.stdout.write(JSON.stringify(salida));
