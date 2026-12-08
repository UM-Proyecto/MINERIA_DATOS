/*
 * Asistente «Pregúntale a Piezta»: los cinco agentes. Cada uno tiene nombre, modelo, prompt de sistema (corto, para
 * gastar pocas neuronas de la cuota gratuita de Workers AI) y las herramientas que puede llamar.
 *
 *  - orquestador: entiende la pregunta, delega en uno o más especialistas y redacta la respuesta;
 *  - reposicion, proveedores y demanda: llaman sus herramientas y devuelven JSON, sin redactar;
 *  - verificador: sin herramientas; revisa que cada cifra de la respuesta salga de un resultado.
 */
"use strict";

var AsistenteAgentes = (function (LLM) {
  var M = LLM.MODELO;

  var ORQUESTADOR = [
    "Eres el asistente de compras de Piezta, una importadora de repuestos ficticia de Santa Cruz (prototipo académico).",
    "Para responder, delega en los especialistas: delegar_reposicion (qué pedir hoy, stock, cuánto alcanza), delegar_proveedores (a quién comprar, costos, dólar) y delegar_demanda (si se va a vender, importancia, temporada). Puedes llamar a más de uno a la vez.",
    "Al redactar, en español sencillo:",
    "- No inventes cifras: toda cifra sale de un resultado de herramienta, tal cual o redondeada. No hagas cuentas nuevas. Si falta un dato, dilo.",
    "- Da una recomendación y el porqué en pocas líneas.",
    "- Aclara que los datos de proveedores, precios y stock son de demostración.",
    "- Nunca creas pedidos ni cotizaciones: solo recomiendas.",
    "- Si hablas de cuánto alcanza un repuesto, di por separado el stock en el almacén y lo que viene en camino, y los días que alcanza con y sin lo que viene en camino.",
    "- Si varios proveedores tienen casi_igual: true, no decidas solo por costo: compara también plazo y puntualidad.",
    "- Usa palabras simples: «muy probable», «posible», «poco probable», «imprescindible», «importante», «ocasional», «reserva», «costo final en Santa Cruz»."
  ].join("\n");

  function especialista(tema) {
    return "Eres el agente de " + tema + " de Piezta. Llama a las herramientas que necesite la consulta (como máximo 6). " +
      "No redactes ni expliques: tu salida son los resultados de las herramientas.";
  }

  var VERIFICADOR = [
    "Eres el verificador de Piezta. Recibes en JSON una respuesta y los resultados de las herramientas.",
    "Revisa cada cifra de la respuesta (montos, cantidades, días, semanas, porcentajes, dólar). Tiene respaldo si está en los resultados, igual o redondeada.",
    "Las fechas y los códigos de repuesto no cuentan como cifras.",
    "Responde solo con JSON: {\"ok\": true|false, \"cifras_sin_respaldo\": [\"cifra tal como aparece\"]}."
  ].join("\n");

  var DELEGAR = { type: "object", properties: {
    consulta: { type: "string", description: "Lo que necesitas de este especialista, en una frase." },
    repuesto: { type: "string", description: "Nombre o código del repuesto, si la pregunta nombra uno." } }, required: ["consulta"] };

  var A = {
    orquestador: { nombre: "Orquestador", modelo: M, sistema: ORQUESTADOR, herramientas: ["delegar_reposicion", "delegar_proveedores", "delegar_demanda"] },
    reposicion: { nombre: "Agente de reposición", modelo: M, sistema: especialista("reposición (qué pedir y cuánto alcanza el stock)"), herramientas: ["pedir_hoy", "stock_repuesto"] },
    proveedores: { nombre: "Agente de proveedores y costos", modelo: M, sistema: especialista("proveedores y costos"), herramientas: ["comparar_proveedores", "dolar_hoy", "sensibilidad_dolar"] },
    demanda: { nombre: "Agente de demanda", modelo: M, sistema: especialista("demanda (si se vende, importancia y temporada)"), herramientas: ["prediccion_venta", "clasificar_demanda", "indice_temporada"] },
    verificador: { nombre: "Verificador", modelo: M, sistema: VERIFICADOR, herramientas: [] }
  };

  // Las herramientas del orquestador: una por especialista.
  var DELEGACIONES = {
    delegar_reposicion: { agente: "reposicion", descripcion: "Pide al agente de reposición qué hay que pedir hoy o cuánto stock hay y cuánto alcanza.", parametros: DELEGAR },
    delegar_proveedores: { agente: "proveedores", descripcion: "Pide al agente de proveedores a quién comprar, cuánto cuesta y cómo afecta el dólar.", parametros: DELEGAR },
    delegar_demanda: { agente: "demanda", descripcion: "Pide al agente de demanda si un repuesto se va a vender, qué tan importante es y la temporada.", parametros: DELEGAR }
  };

  return { A: A, DELEGACIONES: DELEGACIONES };
})(typeof AsistenteLLM !== "undefined" ? AsistenteLLM : require("./cliente_llm.js"));

if (typeof module !== "undefined") module.exports = AsistenteAgentes;
