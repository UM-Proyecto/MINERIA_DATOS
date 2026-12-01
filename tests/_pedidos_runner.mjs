// Piezta 3A: pedidos a proveedores y regla «pide antes del…» en el servidor, contra una D1 simulada (node:sqlite).
// Lo usa tests/test_pedidos.py. Uso: node _pedidos_runner.mjs RUTA_WORKER_COMPLETO
// La fecha de hoy del servidor (hoyBolivia, que usa Date.now) se fija en el 27-11-2026 para que el resultado no dependa
// del día en que se corre la prueba. Los movimientos llevan la hora real (new Date()), como en producción.
import { DatabaseSync } from "node:sqlite";
import { pathToFileURL } from "node:url";

const RUTA = process.argv[2];
const AHORA = Date.parse("2026-11-27T16:00:00Z");
// El reloj fijo: Date.now y también new Date() sin argumentos (el servidor usa los dos).
{ const T0 = AHORA, _D = Date; globalThis.Date = class extends _D { constructor(...a) { super(...(a.length ? a : [T0])); } static now() { return T0; } }; }
globalThis.fetch = async () => { throw new Error("sin red: el dólar queda el incrustado"); };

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

let k = 0;
async function cargar() { k++; return (await import(pathToFileURL(RUTA).href + "?v=" + k)).default; }
const salida = {};
async function pedir(w, env, nombre, metodo, ruta, cuerpo, token) {
  const h = {};
  if (cuerpo !== undefined) h["content-type"] = "application/json";
  if (token) h.authorization = "Bearer " + token;
  const r = await w.fetch(new Request("https://portal.prueba" + ruta, { method: metodo, headers: h, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) }), env);
  const t = await r.text();
  let b = t; try { b = JSON.parse(t); } catch (e) {}
  salida[nombre] = { status: r.status, cuerpo: b };
  return salida[nombre];
}
const stockDe = async (w, env, nombre, id) => (await pedir(w, env, nombre, "GET", "/api/stock")).cuerpo.repuestos.find(x => x.repuesto_id === id);

const SEC = "x".repeat(40);
const w = await cargar(), env = { DB: d1(), SECRETO: SEC };
const imp = (await pedir(w, env, "entrar_imp", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir(w, env, "entrar_prov", "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;

// Permisos: solo el importador crea, lista, recibe y cancela.
await pedir(w, env, "crear_sin_sesion", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 4 });
await pedir(w, env, "crear_prov", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 4 }, prov);
await pedir(w, env, "listar_prov", "GET", "/api/pedidos", undefined, prov);
await pedir(w, env, "recibir_prov", "POST", "/api/pedidos/1/recibir", {}, prov);

// Datos malos.
await pedir(w, env, "crear_cero", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 0 }, imp);
await pedir(w, env, "crear_rep_mal", "POST", "/api/pedidos", { repuesto_id: "REP-9999", cantidad: 2 }, imp);
await pedir(w, env, "crear_prov_mal", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 2, proveedor_id: "PROV-XX" }, imp);

// Crear dos pedidos: uno al proveedor de demostración (PROV-CN-03) y otro al proveedor asignado de REP-0002 (PROV-BR-01).
salida.stock_0022_antes = await stockDe(w, env, "_s1", "REP-0022");
await pedir(w, env, "crear_1", "POST", "/api/pedidos", { repuesto_id: "REP-0022", cantidad: 4, proveedor_id: "PROV-CN-03" }, imp);
await pedir(w, env, "crear_2", "POST", "/api/pedidos", { repuesto_id: "REP-0002", cantidad: 6 }, imp);
salida.stock_0022_pedido = await stockDe(w, env, "_s2", "REP-0022");
await pedir(w, env, "listar_camino", "GET", "/api/pedidos?estado=en_camino", undefined, imp);
await pedir(w, env, "listar_raro", "GET", "/api/pedidos?estado=perdido", undefined, imp);
await pedir(w, env, "miprov", "GET", "/api/proveedor", undefined, prov);

// Recibir menos de lo pedido: entra al stock lo que llegó, queda anotado y sale de «en camino».
await pedir(w, env, "recibir_mas", "POST", "/api/pedidos/1/recibir", { cantidad_recibida: 5 }, imp);
await pedir(w, env, "recibir_1", "POST", "/api/pedidos/1/recibir", { cantidad_recibida: 3 }, imp);
salida.stock_0022_recibido = await stockDe(w, env, "_s3", "REP-0022");
await pedir(w, env, "recibir_1_otra_vez", "POST", "/api/pedidos/1/recibir", { cantidad_recibida: 3 }, imp);
salida.stock_0022_final = await stockDe(w, env, "_s4", "REP-0022");
salida.entradas = (await env.DB.prepare("SELECT repuesto_id, cantidad, pedido FROM movimientos_stock WHERE motivo = 'entrada'").all()).results;

// Cancelar.
await pedir(w, env, "cancelar_2", "POST", "/api/pedidos/2/cancelar", {}, imp);
await pedir(w, env, "cancelar_2_otra_vez", "POST", "/api/pedidos/2/cancelar", {}, imp);
await pedir(w, env, "recibir_cancelado", "POST", "/api/pedidos/2/recibir", {}, imp);
await pedir(w, env, "recibir_no_existe", "POST", "/api/pedidos/99/recibir", {}, imp);
salida.stock_0002_final = await stockDe(w, env, "_s5", "REP-0002");
await pedir(w, env, "listar_todos", "GET", "/api/pedidos", undefined, imp);

// Una venta que cruza el umbral: REP-0028 está «pronto»; al vender 2 de sus 4 unidades pasa a «pedir ya».
await pedir(w, env, "cot_cruza", "POST", "/api/cotizaciones", { repuesto_id: "REP-0028", cantidad: 2 }, undefined);
await pedir(w, env, "venta_cruza", "POST", `/api/cotizaciones/${salida.cot_cruza.cuerpo.numero}/venta`, {}, imp);
salida.mes_venta = (await env.DB.prepare("SELECT substr(fecha, 1, 7) AS m FROM movimientos_stock WHERE motivo = 'venta' AND repuesto_id = 'REP-0028'").first()).m;
// Y una que no cambia el estado: REP-0001 tiene stock para años.
await pedir(w, env, "cot_igual", "POST", "/api/cotizaciones", { repuesto_id: "REP-0001", cantidad: 1 }, undefined);
await pedir(w, env, "venta_igual", "POST", `/api/cotizaciones/${salida.cot_igual.cuerpo.numero}/venta`, {}, imp);

// Migración: una base de antes de 3A (movimientos_stock sin «entrada» ni columna pedido) se migra sin perder filas.
{
  const vieja = d1();
  vieja.raw.exec(`CREATE TABLE movimientos_stock (
     id INTEGER PRIMARY KEY AUTOINCREMENT, repuesto_id TEXT NOT NULL, cantidad INTEGER NOT NULL CHECK (cantidad <> 0),
     motivo TEXT NOT NULL CHECK (motivo IN ('venta', 'ajuste')), cotizacion INTEGER, fecha TEXT NOT NULL, usuario TEXT NOT NULL)`);
  vieja.raw.exec("INSERT INTO movimientos_stock (repuesto_id, cantidad, motivo, fecha, usuario) VALUES ('REP-0005', -2, 'ajuste', '2026-11-20T10:00:00Z', 'importador')");
  const w2 = await cargar(), env2 = { DB: vieja, SECRETO: SEC };
  const imp2 = (await pedir(w2, env2, "m_entrar", "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
  await pedir(w2, env2, "m_crear", "POST", "/api/pedidos", { repuesto_id: "REP-0005", cantidad: 2 }, imp2);
  await pedir(w2, env2, "m_recibir", "POST", "/api/pedidos/1/recibir", {}, imp2);
  salida.migracion = {
    sql: vieja.raw.prepare("SELECT sql FROM sqlite_master WHERE name = 'movimientos_stock'").get().sql,
    filas: vieja.raw.prepare("SELECT id, repuesto_id, cantidad, motivo, pedido FROM movimientos_stock ORDER BY id").all().map(r => ({ ...r })),
    indices: vieja.raw.prepare("SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'movimientos_stock' ORDER BY name").all().map(r => r.name),
  };
  salida.m_stock = await stockDe(w2, env2, "_m", "REP-0005");
}

process.stdout.write(JSON.stringify(salida));
