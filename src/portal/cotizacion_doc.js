/*
 * Cotización imprimible y correo simulado de Piezta, marca ficticia (SCRUM-83).
 *
 * Lo usan la tienda (src/tienda/plantilla_tienda.html) y el área de la empresa (src/simulador/plantilla_app.html):
 * los dos generadores lo incrustan justo después del motor. No calcula precios: recibe la cotización tal como la
 * guardó el servidor (o la fila de Cotizaciones guardadas) y solo la presenta.
 *
 *   CotizacionDoc.documento(q, op)  -> HTML completo de la cotización, listo para imprimir o guardar en PDF.
 *   CotizacionDoc.correo(q, op)     -> {para, asunto, cuerpo, adjunto} del correo que acompaña a la cotización.
 *   CotizacionDoc.abrir(html)       -> abre el documento en una pestaña nueva (desde un clic del usuario).
 *   CotizacionDoc.correoValido(s)   -> true si la dirección tiene forma de correo.
 *
 * q: numero, fecha (ISO), cantidad, precio_lista_bs, pct_aplicado, total_bs, tc, tc_fecha, repuesto_id, y si las hay,
 *    correo, cliente_nombre, repuesto_nombre, precio_unitario_bs, subtotal_bs y descuento_bs (si faltan, se derivan).
 *    Piezta tienda: si q.lineas tiene más de una línea ([{repuesto_id, repuesto_nombre, cantidad, precio_lista_bs,
 *    pct_aplicado, total_bs}]), la cotización lleva una fila por repuesto y el total es q.total_bs.
 * op: tramos (los de Motor.TRAMOS_EJEMPLO) y validez_dias (7). El logotipo de Piezta va aquí mismo (LOGO), igual a
 *     src/estilo/logo.svg (lo comprueba tests/test_piezta.py).
 *
 * El envío del correo es SIMULADO: el servidor solo registra la dirección y la hora; no se manda nada.
 */
var CotizacionDoc = (function () {
  "use strict";
  var MES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  var NOTA = "Ventas: base pública carparts. Clientes, proveedores, precios y stock: datos de demostración.";
  var DATASET = "https://robjhyndman.com/expsmooth/";
  var LOGO = '<svg class="pz-logo-ico" viewBox="0 0 32 32" width="32" height="32" aria-hidden="true" focusable="false"><rect width="32" height="32" rx="9" fill="#3451C7"/><circle cx="16" cy="16" r="7" fill="none" stroke="#FFFFFF" stroke-width="2.4"/><circle cx="16" cy="16" r="2.4" fill="#FFB547"/></svg>';
  var MARCA = "Piezta";

  function esc(s) { return String(s === null || s === undefined ? "" : s).replace(/[&<>"]/g, function (c) { return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]; }); }
  function nf(x, d) {
    var v = Number(x), neg = v < 0, p = Math.abs(v).toFixed(d === undefined ? 2 : d).split(".");
    return (neg ? "−" : "") + p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + (p[1] ? "," + p[1] : "");
  }
  function bs(x) { return "Bs " + nf(x, 2); }
  function fecha(iso) { var d = new Date(String(iso).length <= 10 ? iso + "T12:00:00" : iso); return d.getDate() + " de " + MES[d.getMonth()] + " de " + d.getFullYear(); }
  function sumarDias(iso, n) { var d = new Date(String(iso).length <= 10 ? iso + "T12:00:00" : iso); d.setDate(d.getDate() + n); return d.toISOString(); }
  function numeroTxt(n) { return String(n).padStart(6, "0"); }
  function correoValido(s) { return typeof s === "string" && s.length <= 120 && /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s.trim()); }

  // Completa los importes que faltan con la misma aritmética del motor (precio por unidad = total / cantidad).
  function completar(q) {
    var x = {}; for (var k in q) x[k] = q[k];
    x.subtotal_bs = x.subtotal_bs !== undefined ? x.subtotal_bs : Math.round(x.precio_lista_bs * x.cantidad * 100) / 100;
    x.descuento_bs = x.descuento_bs !== undefined ? x.descuento_bs : Math.round((x.subtotal_bs - x.total_bs) * 100) / 100;
    x.precio_unitario_bs = x.precio_unitario_bs !== undefined ? x.precio_unitario_bs : Math.round(x.total_bs / x.cantidad * 100) / 100;
    return x;
  }

  // Las líneas de una cotización de varios repuestos (null si es de uno solo, que se presenta como siempre).
  function variasLineas(q) { return q.lineas && q.lineas.length > 1 ? q.lineas.map(function (l) { return completar(l); }) : null; }
  function suma(ls, k) { return Math.round(ls.reduce(function (s, l) { return s + Number(l[k]); }, 0) * 100) / 100; }

  function tramosTxt(tramos, pct) {
    var t = (tramos || []).slice().sort(function (a, b) { return a.desde - b.desde; }), f = [{desde: 1, hasta: t.length ? t[0].desde - 1 : null, pct: 0}];
    t.forEach(function (x, i) { f.push({desde: x.desde, hasta: i + 1 < t.length ? t[i + 1].desde - 1 : null, pct: x.pct}); });
    return f.map(function (x) {
      return '<tr' + (x.pct === pct ? ' class="on"' : "") + "><td>" + (x.hasta === null ? x.desde + " o más" : x.desde + " a " + x.hasta) + " unidades</td><td>" +
        (x.pct ? x.pct + " % de descuento" : "precio de lista") + "</td></tr>";
    }).join("");
  }

  function correo(q, op) {
    var ls = variasLineas(q);
    q = ls ? q : completar(q); op = op || {};
    var vence = fecha(sumarDias(q.fecha, op.validez_dias || 7)), nom = q.repuesto_nombre || q.repuesto_id;
    var detalle = ls
      ? ls.map(function (l) { return "  " + (l.repuesto_nombre || l.repuesto_id) + " (" + l.repuesto_id + "): " + nf(l.cantidad, 0) + " × " + bs(l.precio_unitario_bs) +
          (l.pct_aplicado ? " (" + nf(l.pct_aplicado, Number.isInteger(l.pct_aplicado) ? 0 : 2) + " % menos)" : "") + " = " + bs(l.total_bs) + "\n"; }).join("") +
        "  Total: " + bs(q.total_bs) + "\n\n"
      : "  " + nom + " (" + q.repuesto_id + ")\n" +
        "  Cantidad: " + nf(q.cantidad, 0) + " unidades\n" +
        "  Precio por unidad: " + bs(q.precio_unitario_bs) + (q.pct_aplicado ? " (incluye " + nf(q.pct_aplicado, Number.isInteger(q.pct_aplicado) ? 0 : 2) + " % de descuento por cantidad)" : "") + "\n" +
        "  Total: " + bs(q.total_bs) + "\n\n";
    return {
      para: q.correo || "",
      asunto: "Cotización N° " + numeroTxt(q.numero) + " de " + MARCA + ": " + (ls ? ls.length + " repuestos" : nom),
      cuerpo: "Estimado cliente:\n\n" +
        "Le enviamos la cotización N° " + numeroTxt(q.numero) + ", emitida el " + fecha(q.fecha) + ":\n\n" +
        detalle +
        "Los precios están en bolivianos con el dólar oficial del Banco Central de Bolivia de " + nf(q.tc, 2) + " Bs (" + fecha(q.tc_fecha) + "). " +
        "La cotización es válida hasta el " + vence + ". Para hacer el pedido, presente este número en la tienda.\n\n" +
        "Adjuntamos la cotización en PDF.\n\nAtentamente,\n" + MARCA + " · Santa Cruz de la Sierra\n(" + MARCA + " es una marca ficticia de un prototipo académico.)",
      adjunto: "Cotizacion_" + MARCA + "_" + numeroTxt(q.numero) + ".pdf",
    };
  }

  function documento(q, op) {
    var ls = variasLineas(q);
    q = ls ? Object.assign({}, q, {subtotal_bs: suma(ls, "subtotal_bs"), descuento_bs: suma(ls, "descuento_bs"), pct_aplicado: null}) : completar(q); op = op || {};
    var vence = fecha(sumarDias(q.fecha, op.validez_dias || 7)), nom = q.repuesto_nombre || q.repuesto_id;
    var pctTxt = q.pct_aplicado ? nf(q.pct_aplicado, Number.isInteger(q.pct_aplicado) ? 0 : 2) + " %" : "—";
    return '<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">' +
      "<title>Cotización N° " + numeroTxt(q.numero) + " · " + MARCA + "</title><style>" +
      "@page{size:A4;margin:14mm}" +
      "*{box-sizing:border-box}body{margin:0;background:#F3F4F9;color:#1D1D1F;font:13px/1.5 -apple-system,BlinkMacSystemFont,'SF Pro Text',Inter,system-ui,sans-serif;font-variant-numeric:tabular-nums}" +
      ".hoja{max-width:794px;margin:24px auto;background:#fff;border-radius:20px;overflow:hidden;box-shadow:0 1px 2px rgba(16,24,64,.06),0 8px 24px rgba(16,24,64,.05)}" +
      ".proto{background:#EEF1FF;color:#1E2A66;font-size:11px;padding:6px 28px}" +
      ".cab{background:#3451C7;color:#fff;display:flex;justify-content:space-between;align-items:center;gap:16px;padding:18px 28px}" +
      ".pz-logo{display:inline-flex;align-items:center;gap:8px;font-weight:700;font-size:22px;letter-spacing:-.02em}.pz-logo svg{width:36px;height:36px;border-radius:9px;box-shadow:0 0 0 2px rgba(255,255,255,.85)}.cab .n{text-align:right}.cab .n b{display:block;font-size:20px;letter-spacing:.02em}.cab .n span{font-size:12px;opacity:.9}" +
      ".cuerpo{padding:22px 28px 26px}" +
      ".dos{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-bottom:18px}.dos h2{font-size:10.5px;letter-spacing:1.2px;text-transform:uppercase;color:#5E6272;margin:0 0 4px}" +
      ".dos p{margin:0}" +
      "table{width:100%;border-collapse:collapse}th{font-size:11px;text-align:left;color:#5E6272;font-weight:600;border-bottom:2px solid #3451C7;padding:6px 8px}" +
      "td{padding:8px;border-bottom:1px solid #ECEDF3;vertical-align:top}td.n,th.n{text-align:right;white-space:nowrap}td small{display:block;color:#5E6272;font-size:11px}" +
      ".tot{margin-left:auto;width:360px;margin-top:10px}.tot td{border:0;padding:3px 8px}.tot tr.t td{border-top:2px solid #3451C7;font-weight:700;font-size:16px;padding-top:8px}" +
      ".tc{margin-top:14px;font-size:12px;color:#3E4252}" +
      ".tr{width:auto;margin-top:6px}.tr td{border:0;padding:2px 14px 2px 0;font-size:12px}.tr tr.on td{font-weight:700;color:#24399A}" +
      "h3{font-size:12px;margin:18px 0 0}" +
      ".cond{margin-top:18px;border-top:1px solid #ECEDF3;padding-top:12px;font-size:11.5px;color:#3E4252}.cond p{margin:0 0 4px}" +
      ".pie{margin-top:12px;font-size:11px;color:#5E6272}.pie a{color:inherit}" +
      ".acc{max-width:794px;margin:0 auto 24px;text-align:center}.acc button{font:inherit;font-weight:600;background:#3451C7;color:#fff;border:0;border-radius:12px;min-height:44px;padding:10px 18px;cursor:pointer}.acc button:hover{background:#24399A}" +
      "@media (max-width:600px){.cab{flex-direction:column;align-items:flex-start}.cab .n{text-align:left}.dos{grid-template-columns:1fr}.tot{width:100%}.cuerpo,.cab,.proto{padding-left:16px;padding-right:16px}.hoja{margin:0}" +
      ".items th:nth-child(3),.items td:nth-child(3),.items th:nth-child(4),.items td:nth-child(4){display:none}.items th,.items td{padding:6px 4px;font-size:12px}.items small{white-space:nowrap}}" +
      "@media print{body{background:#fff}.hoja{box-shadow:none;margin:0;max-width:none}.acc{display:none}.cab,.proto{-webkit-print-color-adjust:exact;print-color-adjust:exact}}" +
      "</style></head><body><div class=\"hoja\">" +
      '<div class="proto"><b>PROTOTIPO ACADÉMICO</b> (Proyecto Integrador, Univalle). ' + MARCA + ' es una marca ficticia: esta cotización es de demostración.</div>' +
      '<div class="cab"><span class="pz-logo" role="img" aria-label="' + MARCA + '">' + LOGO + '<span aria-hidden="true">' + MARCA + '</span></span>' +
      '<div class="n"><b>COTIZACIÓN N° ' + numeroTxt(q.numero) + "</b><span>Emitida el " + fecha(q.fecha) + " · válida hasta el " + vence + "</span></div></div>" +
      '<div class="cuerpo"><div class="dos"><div><h2>Cliente</h2><p>' + (q.cliente_nombre ? esc(q.cliente_nombre) : "Cliente de la tienda en línea") + "</p>" +
      (q.correo ? "<p>" + esc(q.correo) + "</p>" : "") + "</div>" +
      "<div><h2>Emitida por</h2><p>" + MARCA + " · Santa Cruz de la Sierra</p><p>Tienda en línea</p></div></div>" +
      '<div style="overflow-x:auto"><table class="items"><thead><tr><th>Repuesto</th><th class="n">Cantidad</th><th class="n">Precio de lista</th><th class="n">Descuento</th><th class="n">Precio por unidad</th><th class="n">Importe</th></tr></thead><tbody>' +
      (ls || [q]).map(function (l) {
        var pt = l.pct_aplicado ? nf(l.pct_aplicado, Number.isInteger(l.pct_aplicado) ? 0 : 2) + " %" : "—";
        return "<tr><td><b>" + esc(l.repuesto_nombre || l.repuesto_id) + "</b><small>Código " + esc(l.repuesto_id) + "</small></td><td class=\"n\">" + nf(l.cantidad, 0) + '</td><td class="n">' + bs(l.precio_lista_bs) +
          '</td><td class="n">' + (ls ? pt : pctTxt) + '</td><td class="n">' + bs(l.precio_unitario_bs) + '</td><td class="n">' + bs(l.total_bs) + "</td></tr>"; }).join("") + "</tbody></table></div>" +
      '<table class="tot"><tr><td>Subtotal a precio de lista</td><td class="n">' + bs(q.subtotal_bs) + "</td></tr>" +
      '<tr><td>Descuento por cantidad</td><td class="n">' + (q.descuento_bs ? "− " + bs(q.descuento_bs) : bs(0)) + "</td></tr>" +
      '<tr class="t"><td>Total</td><td class="n">' + bs(q.total_bs) + "</td></tr></table>" +
      '<p class="tc">Precios en bolivianos con el dólar oficial del Banco Central de Bolivia: <b>' + nf(q.tc, 2) + " Bs por dólar</b>, vigente el " + fecha(q.tc_fecha) + ".</p>" +
      "<h3>Descuento por cantidad</h3><table class=\"tr\">" + tramosTxt(op.tramos, q.pct_aplicado) + "</table>" +
      '<div class="cond"><p><b>Validez:</b> esta cotización vale hasta el ' + vence + ". Pasada esa fecha, el precio se recalcula con el dólar oficial del día.</p>" +
      "<p><b>Disponibilidad:</b> sujeta al stock al momento del pedido; lo que falte llega en el plazo del proveedor.</p>" +
      "<p><b>Cómo pedir:</b> presente el número de cotización en la tienda.</p></div>" +
      '<p class="pie">' + NOTA + ' Base de datos de ventas: <a href="' + DATASET + '">' + DATASET + "</a>.</p>" +
      '</div></div><div class="acc"><button type="button" onclick="window.print()">Imprimir o guardar en PDF</button></div></body></html>';
  }

  function abrir(html) {
    var url = URL.createObjectURL(new Blob([html], {type: "text/html"}));
    var w = window.open(url, "_blank", "noopener");
    setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
    return !!w;
  }

  return {documento: documento, correo: correo, abrir: abrir, correoValido: correoValido, NOTA: NOTA, DATASET: DATASET, _completar: completar};
})();
if (typeof module !== "undefined" && module.exports) module.exports = CotizacionDoc;
