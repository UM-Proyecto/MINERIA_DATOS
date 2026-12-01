// Piezta tienda: «Pídenos el repuesto» (POST/GET /api/solicitudes) y la fecha de llegada del pedido en camino más
// cercano en /api/stock, contra una D1 simulada (node:sqlite). Lo usa tests/test_tienda_catalogo.py.
// Uso: node _solicitudes_runner.mjs RUTA_WORKER_COMPLETO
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
const imp = (await pedir("entrar_imp", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir("entrar_prov", "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;

// Solicitudes: sin cuenta; los tres datos son obligatorios y el correo tiene que tener forma de correo.
await pedir("sol_ok", "POST", "/api/solicitudes", { auto: "  Toyota   Corolla 2015 ", repuesto: "Filtro de aire", correo: "ana@taller.com" });
await pedir("sol_sin_auto", "POST", "/api/solicitudes", { repuesto: "Filtro de aire", correo: "ana@taller.com" });
await pedir("sol_sin_rep", "POST", "/api/solicitudes", { auto: "Toyota Corolla 2015", repuesto: "  ", correo: "ana@taller.com" });
await pedir("sol_sin_correo", "POST", "/api/solicitudes", { auto: "Toyota Corolla 2015", repuesto: "Filtro de aire" });
await pedir("sol_correo_mal", "POST", "/api/solicitudes", { auto: "Toyota Corolla 2015", repuesto: "Filtro de aire", correo: "ana@taller" });
await pedir("sol_largo", "POST", "/api/solicitudes", { auto: "x".repeat(81), repuesto: "Filtro", correo: "ana@taller.com" });
await pedir("sol_2", "POST", "/api/solicitudes", { auto: "Nissan March 2018", repuesto: "Bujías", correo: "luis@correo.bo" });
await pedir("listar_sin", "GET", "/api/solicitudes");
await pedir("listar_prov", "GET", "/api/solicitudes", undefined, prov);
await pedir("listar_imp", "GET", "/api/solicitudes", undefined, imp);

// /api/stock: sin pedidos, «llega» es null; con dos pedidos en camino, la fecha más cercana; recibido, vuelve a null.
const stock = async (nombre, id) => (await pedir(nombre, "GET", "/api/stock")).cuerpo.repuestos.find(x => x.repuesto_id === id);
salida.st_antes = await stock("_s1", "REP-0022");
await pedir("ped_1", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 4, proveedor_id: "PROV-CN-02" }, imp);   // 60 días
await pedir("ped_2", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 2, proveedor_id: "PROV-CN-03" }, imp);
salida.st_pedido = await stock("_s2", "REP-0022");
await pedir("rec_1", "POST", "/api/pedidos/1/recibir", {}, imp);
await pedir("rec_2", "POST", "/api/pedidos/2/recibir", {}, imp);
salida.st_recibido = await stock("_s3", "REP-0022");
process.stdout.write(JSON.stringify(salida));
