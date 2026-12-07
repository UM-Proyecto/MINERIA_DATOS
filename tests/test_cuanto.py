"""Piezta fase 6: «¿Cuánto pido y a quién?» junta «Comparar proveedores» y el «Simulador de compra».

El motor no cambia: la pantalla usa Motor.compararProveedores, simular, quiebreDolar y sensibilidad tal como están.
Estas pruebas revisan la plantilla:
- la pregunta tiene una sola sección nueva (v-cuanto); «Comparar proveedores» se quitó y el simulador de antes queda
  solo en «Cómo funciona por dentro»; #simulador y #proveedores llevan a la pregunta (ver test_menu_preguntas);
- los nombres simples de las cuatro opciones y de los supuestos coinciden con las claves del motor;
- «X de cada 10» sale del «de cada 100» del motor, redondeado;
- las frases y rótulos fijos no usan términos técnicos;
- controles deslizantes con los rangos pedidos, botones de 44 px y barras SVG con role="img" y aria-label.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.path.dirname(__file__))
from test_almacen import DICCIONARIO  # noqa: E402
from test_lenguaje_simple import RX  # noqa: E402

PLANTILLA = RAIZ / "src/simulador/plantilla_app.html"
MOTOR = RAIZ / "src/simulador/motor.js"
DATOS = RAIZ / "data/processed/simulador/datos_app.json"


def node():
    return shutil.which("node") is not None


class Plantilla(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        h = PLANTILLA.read_text(encoding="utf-8")
        cls.html = h
        i = h.index('<section class="vista cu" id="v-cuanto"')
        cls.sec = h[i:h.index('<section class="vista" id="v-simulador"', i)]
        j = h.index("/* ==================== ¿CUÁNTO PIDO Y A QUIÉN? (Piezta fase 6)")
        cls.js = h[j:h.index("/* ==================== DASHBOARD (SCRUM-79)", j)]

    def test_una_seccion_nueva_y_sin_comparar_proveedores(self):
        self.assertIn('{k:"cuanto-y-a-quien", t:"¿Cuánto pido y a quién?", ic:"sim", vistas:["cuanto"], propia:true}', self.html)
        self.assertIn('simulador:"cuanto", proveedores:"cuanto",', self.html)
        for x in ('id="v-proveedores"', "pintarProveedoresVista", 'id="t-pv"', '"proveedores","Comparar proveedores"'):
            self.assertNotIn(x, self.html)
        # El simulador de antes sigue, mostrado en «Cómo funciona por dentro» (técnica de Monte Carlo).
        self.assertIn('id="v-simulador"', self.html)
        self.assertRegex(self.html, r'\{k:"mc",[^\n]*prest:\["simulador"\]')

    def test_usa_el_motor_tal_cual(self):
        for f in ("Motor.compararProveedores(D, S.cuRep, tcHoy())", "Motor.simular(datosComprar(), rep, prov, s, opcHoy())",
                  "Motor.quiebreDolar(datosComprar(), rep, prov, s, opcHoy())", "Motor.sensibilidad(datosComprar(), rep, prov, s, opcHoy())"):
            self.assertIn(f, self.js)
        self.assertIn('api("/api/pedidos", {method:"POST", body:PEDIR_CU})', self.js)
        self.assertIn("PEDIR_CU = {repuesto_id: S.cuRep, cantidad: o.cantidad_hoy, proveedor_id: S.cuProv};", self.js)

    def test_partes_de_la_pantalla(self):
        for id_ in ("cu-rep", "h1-cu", "cu-provs", "cu-ops", "b-cu-pedir", "cu-tc", "cu-ven", "cu-atr", "cu-sens", "cu-como", "cu-pie", "cu-ped-dlg"):
            self.assertIn(f'id="{id_}"', self.sec, id_)
        for t in ("Paso 1", "¿A quién?", "Paso 2", "¿Cuánto?", "¿Y si cambia algo?", "<summary>Cómo lo calculamos</summary>", "Pedir esta opción"):
            self.assertIn(t, self.sec)
        self.assertIn('const OPCIONES = {A:"Lo justo", B:"Para 1 mes más", C:"Para 2 meses más", D:"En dos partes"};', self.js)
        for f in ("Te conviene pedir ${unid(o.cantidad)} a ${nombreProv(prov)}", 'Si el dólar ${sube ? "pasa de" : "baja de"} ${nf(Q.valor, 2)} Bs, ${x.cantidad ? `pide',
                  "Lo que más cambia tu ganancia es", "cumple a tiempo ${deCada10(x.pct_entregas_a_tiempo)} de cada 10 veces",
                  "${deCada10(o.riesgo_quiebre)} de cada 10 veces te quedarías sin stock", "Gana en ${nf(o.puntaje)} de cada 100 futuros",
                  "Probamos ${nf(OPC.n)} futuros posibles con las ventas reales, el plazo del proveedor y el dólar.", 'href="#como-funciona" id="cu-ir-mc"'):
            self.assertIn(f, self.js)

    def test_rangos_de_los_controles(self):
        self.assertIn('<input id="cu-tc" type="range" min="9" max="15" step="0.05">', self.sec)
        self.assertIn('<input id="cu-ven" type="range" min="-30" max="30" step="5">', self.sec)
        self.assertIn('<input id="cu-atr" type="range" min="0" max="30" step="1">', self.sec)

    def test_sin_terminos_tecnicos(self):
        texto = re.sub(r"/\*.*?\*/|//[^\n]*|<!--.*?-->", " ", self.sec + self.js, flags=re.S)
        self.assertIsNone(DICCIONARIO.search(texto), DICCIONARIO.search(texto))
        self.assertIsNone(RX.search(re.sub(r"<[^>]+>", " ", texto)))

    def test_accesible_y_44_px(self):
        self.assertIn('<svg class="cu-barra" height="10" role="img" aria-label="${esc(nombreProv(x))}: ${bs(x.total_bs)} por unidad', self.js)
        for r in ("#cu-rep{min-height:44px", ".cu-prov{display:grid;grid-template-columns:1fr auto;gap:6px 12px;align-items:center;text-align:left;min-height:44px",
                  ".cu-elegir{margin-top:auto;min-height:44px}", ".cu-acc .btn1{min-height:44px}", "accent-color:var(--pz-azul)}",
                  ".cu-ctrl input[type=range]{grid-column:1/-1;width:100%;min-height:44px", ".cu-como a{display:inline-flex;align-items:center;min-height:44px"):
            self.assertIn(r, self.html)


@unittest.skipUnless(node(), "hace falta Node")
class ConElMotor(unittest.TestCase):
    """Los nombres simples cubren todo lo que devuelve el motor, y «de cada 10» redondea el «de cada 100»."""

    @classmethod
    def setUpClass(cls):
        js = ("const M=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
              "const s={tc_base:11.85,tc_90:11.85,venta_pct:0,atraso_dias:0,precio_sigue_dolar:true},o={n:300,semilla:d.parametros.semilla,horizonte_dias:90};"
              "const R=M.simular(d,'REP-0022','PROV-BR-03',s,o);"
              "process.stdout.write(JSON.stringify({alts:Object.keys(R).filter(k=>/^[A-D]$/.test(k)),mejor:R.mejor,"
              "riesgo:['A','B','C','D'].map(k=>R[k].riesgo_quiebre),sens:M.sensibilidad(d,'REP-0022','PROV-BR-03',s,o).map(x=>x.supuesto),"
              "prov:M.compararProveedores(d,'REP-0022',11.85).map(p=>p.pct_entregas_a_tiempo)}))")
        cls.r = json.loads(subprocess.run(["node", "-e", js, str(MOTOR), str(DATOS)], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        cls.html = PLANTILLA.read_text(encoding="utf-8")

    def test_claves(self):
        self.assertEqual(self.r["alts"], ["A", "B", "C", "D"])
        self.assertIn(self.r["mejor"], "ABCD")
        sup = re.search(r"const SUPUESTO = \{([^}]*)\}", self.html).group(1)
        self.assertEqual(sorted(re.findall(r"(\w+):", sup)), sorted(self.r["sens"]))

    def test_de_cada_10(self):
        f = re.search(r"const deCada10 = (x => [^;]+);", self.html).group(1)
        out = json.loads(subprocess.run(["node", "-e", f"const f = {f}; process.stdout.write(JSON.stringify(JSON.parse(process.argv[1]).map(f)))",
                                         json.dumps(self.r["riesgo"] + self.r["prov"] + [0, 4, 5, 95, 100])], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out, [round(x / 10 + 1e-9) for x in self.r["riesgo"] + self.r["prov"]] + [0, 0, 1, 10, 10])


if __name__ == "__main__":
    unittest.main()
