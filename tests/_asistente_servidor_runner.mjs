// Asistente: la ruta POST /api/asistente del servidor, contra una D1 simulada (node:sqlite) y el env.AI falso de
// tests/_asistente_falso.js. Lo usa tests/test_asistente.py. Uso: node _asistente_servidor_runner.mjs RUTA_WORKER
import { DatabaseSync } from "node:sqlite";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const require = createRequire(import.meta.url);
const { crearAIFalso } = require("./_asistente_falso.js");
const RUTA = process.argv[2];
{ const T0 = Date.parse("2026-12-08T16:00:00Z"), _D = Date; globalThis.Date = class extends _D { constructor(...a) { super(...(a.length ? a : [T0])); } static now() { return T0; } }; }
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
const w = (await import(pathToFileURL(RUTA).href)).default;
const base = { DB, SECRETO: "x".repeat(40) };
const salida = {};
const uso = () => raw.prepare("SELECT name FROM sqlite_master WHERE name = 'asistente_uso'").get() ? raw.prepare("SELECT * FROM asistente_uso").all().map(r => ({ ...r })) : [];
async function pedir(nombre, env, metodo, ruta, cuerpo, token) {
  const h = {};
  if (cuerpo !== undefined) h["content-type"] = "application/json";
  if (token) h.authorization = "Bearer " + token;
  const r = await w.fetch(new Request("https://portal.prueba" + ruta, { method: metodo, headers: h, body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) }), env);
  const t = await r.text(); let b = t; try { b = JSON.parse(t); } catch (e) {}
  salida[nombre] = { status: r.status, cuerpo: b };
  return salida[nombre];
}
const imp = (await pedir("entrar_imp", base, "POST", "/api/entrar", { usuario: "importador", clave: "demo-importador" })).cuerpo.token;
const prov = (await pedir("entrar_prov", base, "POST", "/api/entrar", { usuario: "proveedor", clave: "demo-proveedor" })).cuerpo.token;
const ai = crearAIFalso(), conAI = Object.assign({ AI: ai, ASISTENTE_LIMITE: "3" }, base);
const P = { texto: "¿Qué pido hoy?" };

// El rol: sin cuenta, el proveedor (aunque haya binding), y el importador.
await pedir("sin_cuenta", conAI, "POST", "/api/asistente", P);
await pedir("proveedor", conAI, "POST", "/api/asistente", P, prov);
await pedir("get", conAI, "GET", "/api/asistente", undefined, imp);
// El largo del texto (no gasta preguntas del día).
await pedir("vacio", conAI, "POST", "/api/asistente", { texto: "   " }, imp);
await pedir("largo_501", conAI, "POST", "/api/asistente", { texto: "a".repeat(501) }, imp);
await pedir("no_texto", conAI, "POST", "/api/asistente", { texto: 42 }, imp);
// Sin el binding AI: 503 con un mensaje claro.
await pedir("sin_binding", base, "POST", "/api/asistente", P, imp);
salida.uso_antes = uso();
// Con el binding: 3 preguntas por día (ASISTENTE_LIMITE=3); la cuarta, 503. La de 500 caracteres entra.
const stockAntes = (await pedir("_s1", base, "GET", "/api/stock")).cuerpo;
await pedir("ok1", conAI, "POST", "/api/asistente", P, imp);
await pedir("ok2", conAI, "POST", "/api/asistente", { texto: "¿A quién le compro la bujía de iridio y se va a vender?" }, imp);
await pedir("ok3_500", conAI, "POST", "/api/asistente", { texto: "¿Qué pido hoy? " + "x".repeat(485) }, imp);
await pedir("cuarta", conAI, "POST", "/api/asistente", P, imp);
salida.uso = uso();
salida.stock_igual = JSON.stringify((await pedir("_s2", base, "GET", "/api/stock")).cuerpo) === JSON.stringify(stockAntes);
salida.cotizaciones = raw.prepare("SELECT COUNT(*) AS n FROM cotizaciones").get().n;
salida.pedidos = raw.prepare("SELECT COUNT(*) AS n FROM pedidos").get().n;
salida.modelos = [...new Set(ai.registro.map(x => x.modelo))];
// Cuota de Workers AI agotada (error 4006): 503. Otro error del modelo: 502.
await pedir("cuota", Object.assign({}, base, { AI: crearAIFalso({ error: "AiError: 4006: you have used up your daily free allocation of 10,000 neurons" }), ASISTENTE_LIMITE: "100" }), "POST", "/api/asistente", P, imp);
await pedir("falla", Object.assign({}, base, { AI: crearAIFalso({ error: "Network connection lost" }), ASISTENTE_LIMITE: "100" }), "POST", "/api/asistente", P, imp);
process.stdout.write(JSON.stringify(salida));
