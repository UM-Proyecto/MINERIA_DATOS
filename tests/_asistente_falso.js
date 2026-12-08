// Un env.AI FALSO para las pruebas del asistente (no llama a Workers AI). Responde con la forma de glm-4.7-flash
// (choices[0].message, con tool_calls y arguments como texto JSON) y decide con reglas simples:
//  - orquestador con delegar_*: delega según palabras de la pregunta (pido → reposición, proveedor/compro →
//    proveedores, vender → demanda) y pasa el repuesto que nombre;
//  - especialista: llama sus herramientas según la consulta;
//  - orquestador sin herramientas: redacta con cifras de los resultados (o inventa una, si se pide);
//  - verificador: busca cada número de la respuesta en los resultados.
// Opciones: inventar (cuántas redacciones llevan la cifra inventada «Bs 98.765»), error (texto del error que lanza
// run), demora_ms, y llamar (para que un especialista pida herramientas de más o ajenas).
"use strict";

function sinTildes(s) { return String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
function llamada(nombre, args, i) { return { id: "c" + i, type: "function", function: { name: nombre, arguments: JSON.stringify(args) } }; }
function salida(texto, calls) {
  return { id: "falso", object: "chat.completion", model: "falso", usage: { prompt_tokens: 100, completion_tokens: 20 },
    choices: [{ index: 0, finish_reason: calls && calls.length ? "tool_calls" : "stop", message: { role: "assistant", content: texto, tool_calls: calls || [] } }] };
}

// Los números de un texto en español («Bs 3.312,64», «72,7», «16»).
const CIFRA = /\d+(?:\.\d{3})*(?:,\d+)?/g;
function numerosTexto(t) {
  return (String(t).match(CIFRA) || []).map(s => Number(s.replace(/\./g, "").replace(",", ".")));
}
function numerosJson(o, out) {
  out = out || [];
  if (typeof o === "number") out.push(o);
  else if (o && typeof o === "object") Object.values(o).forEach(v => numerosJson(v, out));
  return out;
}
function respaldada(x, nums) { return nums.some(n => Math.abs(n - x) < 1e-9 || Math.round(n) === x || Math.round(n * 10) / 10 === x || Math.round(n * 100) / 100 === x); }

function crearAIFalso(opc) {
  opc = opc || {};
  const registro = [];
  let redacciones = 0;
  return {
    registro,
    async run(modelo, entrada) {
      registro.push({ modelo, entrada });
      if (opc.demora_ms) await new Promise(r => setTimeout(r, opc.demora_ms));
      if (opc.error) throw new Error(opc.error);
      const sistema = entrada.messages[0].content, ultimo = entrada.messages[entrada.messages.length - 1].content;
      const tools = (entrada.tools || []).map(t => t.function.name), q = sinTildes(ultimo);
      if (tools.includes("delegar_reposicion")) {
        const rep = /bujia de iridio/.test(q) ? "bujía de iridio" : (ultimo.match(/REP-\d+/) || [])[0];
        const calls = [];
        const con = (n, consulta) => calls.push(llamada(n, rep ? { consulta, repuesto: rep } : { consulta }, calls.length));
        if (/pido|pedir|stock|alcanza/.test(q)) con("delegar_reposicion", "qué hay que pedir");
        if (/proveedor|compro|comprar|cuesta|dolar/.test(q)) con("delegar_proveedores", "a quién comprarle");
        if (/vender|vende|venta|temporada/.test(q)) con("delegar_demanda", "si se va a vender");
        return salida(calls.length ? "" : "Hola. Pregúntame qué pedir, a quién comprar o qué se va a vender.", calls);
      }
      if (tools.length) {
        if (opc.llamar) return salida("", opc.llamar.map((c, i) => llamada(c[0], c[1], i)));
        const rep = (ultimo.match(/\(repuesto: ([^)]+)\)/) || [])[1], a = rep ? { repuesto: rep } : {}, calls = [];
        if (tools.includes("pedir_hoy")) calls.push(rep ? llamada("stock_repuesto", a, 0) : llamada("pedir_hoy", {}, 0));
        if (tools.includes("comparar_proveedores")) { calls.push(llamada("comparar_proveedores", a, 0)); if (/dolar/.test(q)) calls.push(llamada("sensibilidad_dolar", a, 1)); }
        if (tools.includes("prediccion_venta")) { calls.push(llamada("prediccion_venta", a, 0)); if (/temporada/.test(q)) calls.push(llamada("indice_temporada", a, 1)); }
        return salida("", calls);
      }
      if (/verificador/.test(sistema)) {
        const e = JSON.parse(ultimo), nums = numerosJson(e.resultados);
        const malas = (String(e.respuesta).match(CIFRA) || []).filter(s => !respaldada(numerosTexto(s)[0], nums));
        return salida("```json\n" + JSON.stringify({ ok: malas.length === 0, cifras_sin_respaldo: malas }) + "\n```");
      }
      // Redactar: una frase por resultado, con sus cifras.
      redacciones += 1;
      const pedido = entrada.messages.filter(x => x.role === "user" && /\(JSON\):/.test(x.content))[0];
      const m = pedido && pedido.content.match(/\(JSON\):\n([\s\S]*?)\n\nRedacta/), R = m ? JSON.parse(m[1]).resultados : [];
      const partes = R.map(r => {
        const x = r.resultado;
        if (x.error) return "Falta un dato: " + x.error;
        if (r.herramienta === "pedir_hoy") return "Hoy hay que pedir " + x.n_pedir_ya + " repuestos y cuesta Bs " + String(x.costo_total_hoy_bs).replace(".", ",") + ".";
        if (r.herramienta === "stock_repuesto") return "Hay " + x.stock + " en el almacén y " + x.en_camino + " en camino.";
        if (r.herramienta === "comparar_proveedores") return "Cómprale a " + x.proveedores[0].nombre + " (Bs " + String(x.proveedores[0].total_bs).replace(".", ",") + ").";
        if (r.herramienta === "prediccion_venta") return "Es " + x.nivel.toLowerCase() + " que se venda: " + x.de_cada_100 + " de cada cien.";
        return "Revisé " + r.herramienta + ".";
      });
      if (redacciones <= (opc.inventar || 0)) partes.push("Te ahorras Bs 98.765.");
      return salida(partes.join(" ") + " Datos de demostración.");
    }
  };
}

module.exports = { crearAIFalso, numerosTexto };
