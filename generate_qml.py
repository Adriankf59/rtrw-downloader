"""
Generate file QGIS Style (.qml) untuk SHP yang sudah ada di output_shp/
Mengambil warna langsung dari renderer di gistaru.atrbpn.go.id

Jalankan:
    python generate_qml.py
"""

import os
import sys
import textwrap
import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ── Konfigurasi ───────────────────────────────────────────────────────────────
PROXY     = "https://gistaru.atrbpn.go.id/proxy_rtronline/run.ashx?"
MAPSERVER = (
    "https://gistaru.atrbpn.go.id/arcgis/rest/services/"
    "037_RTR_KABUPATEN_KOTA_PROVINSI_SULAWESI_TENGGARA/"
    "_7400_SULAWESI_TENGGARA_PR_PERDA/MapServer"
)

LAYERS = [
    (0,  "Kabupaten_Kolaka"),
    (1,  "Kabupaten_Konawe"),
    (2,  "Kabupaten_Muna"),
    (3,  "Kabupaten_Buton"),
    (4,  "Kabupaten_Konawe_Selatan"),
    (5,  "Kabupaten_Bombana"),
    (6,  "Kabupaten_Wakatobi"),
    (7,  "Kabupaten_Kolaka_Utara"),
    (8,  "Kabupaten_Konawe_Utara"),
    (9,  "Kabupaten_Buton_Utara"),
    (10, "Kabupaten_Kolaka_Timur"),
    (11, "Kabupaten_Konawe_Kepulauan"),
    (12, "Kabupaten_Muna_Barat"),
    (13, "Kabupaten_Buton_Tengah"),
    (14, "Kota_Kendari"),
    (15, "Kota_Bau_Bau"),
]

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output_shp")
TIMEOUT    = 60


# ── Fetch renderer ────────────────────────────────────────────────────────────
def fetch_renderer(layer_id: int) -> dict:
    url  = PROXY + f"{MAPSERVER}/{layer_id}?f=json"
    resp = requests.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("message", str(data["error"])))
    return data.get("drawingInfo", {}).get("renderer", {})


# ── QML Builder ───────────────────────────────────────────────────────────────
def rgba(color: list) -> str:
    r, g, b = int(color[0]), int(color[1]), int(color[2])
    a = int(color[3]) if len(color) > 3 else 255
    return f"{r},{g},{b},{a}"


def symbol_xml(idx, fill_color, outline_color, outline_width=0.4) -> str:
    fc = rgba(fill_color)
    oc = rgba(outline_color)
    ow = round(float(outline_width) * 0.264583, 4)  # pt → mm
    return textwrap.dedent(f"""\
        <symbol name="{idx}" type="fill" alpha="1" clip_to_extent="1" force_rhr="0">
          <layer class="SimpleFill" enabled="1" locked="0" pass="0">
            <Option type="Map">
              <Option name="color"              value="{fc}"   type="QString"/>
              <Option name="style"              value="solid"  type="QString"/>
              <Option name="outline_color"      value="{oc}"   type="QString"/>
              <Option name="outline_style"      value="solid"  type="QString"/>
              <Option name="outline_width"      value="{ow}"   type="QString"/>
              <Option name="outline_width_unit" value="MM"     type="QString"/>
              <Option name="joinstyle"          value="miter"  type="QString"/>
              <Option name="offset"             value="0,0"    type="QString"/>
            </Option>
          </layer>
        </symbol>""")


def build_qml(renderer: dict) -> str:
    rtype = renderer.get("type", "simple")

    # ── uniqueValue ───────────────────────────────────────────────────────────
    if rtype == "uniqueValue":
        field   = renderer.get("field1", "NAMOBJ")
        uv_list = renderer.get("uniqueValueInfos", [])

        default_sym = renderer.get("defaultSymbol") or {}
        def_fill    = default_sym.get("color",   [204, 204, 204, 255])
        def_oc      = (default_sym.get("outline") or {}).get("color", [0, 0, 0, 255])

        sym_blocks  = []
        cat_lines   = []

        for i, uvi in enumerate(uv_list):
            val  = str(uvi.get("value", "")).replace('"', "&quot;")
            lbl  = str(uvi.get("label",  val)).replace('"', "&quot;")
            sym  = uvi.get("symbol", {})
            fill = sym.get("color", def_fill)
            ol   = sym.get("outline") or {}
            oc   = ol.get("color", [0, 0, 0, 255])
            ow   = ol.get("width", 0.4)

            sym_blocks.append(symbol_xml(i, fill, oc, ow))
            cat_lines.append(
                f'      <category render="true" symbol="{i}" '
                f'value="{val}" label="{lbl}"/>'
            )

        # fallback symbol (index = len)
        sym_blocks.append(symbol_xml(len(uv_list), def_fill, def_oc, 0.4))

        indent = "      "
        syms_str = "\n".join(
            indent + line
            for blk in sym_blocks
            for line in blk.splitlines()
        )

        renderer_xml = (
            f'  <renderer-v2 type="categorizedSymbol" attr="{field}"\n'
            f'               forceraster="0" symbollevels="0" enableorderby="0">\n'
            f'    <categories>\n'
            + "\n".join(cat_lines) + "\n"
            f'    </categories>\n'
            f'    <symbols>\n'
            + syms_str + "\n"
            f'    </symbols>\n'
            f'  </renderer-v2>'
        )

    # ── simple ────────────────────────────────────────────────────────────────
    else:
        sym  = renderer.get("symbol", {})
        fill = sym.get("color", [204, 204, 204, 255])
        ol   = sym.get("outline") or {}
        oc   = ol.get("color", [0, 0, 0, 255])
        ow   = ol.get("width", 0.4)

        indent = "      "
        s = "\n".join(indent + l for l in symbol_xml(0, fill, oc, ow).splitlines())

        renderer_xml = (
            '  <renderer-v2 type="singleSymbol"\n'
            '               forceraster="0" symbollevels="0" enableorderby="0">\n'
            '    <symbols>\n'
            + s + "\n"
            '    </symbols>\n'
            '  </renderer-v2>'
        )

    return (
        "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n"
        '<qgis version="3.28" styleCategories="Symbology">\n'
        "  <flags>\n"
        "    <Identifiable>1</Identifiable>\n"
        "    <Removable>1</Removable>\n"
        "    <Searchable>1</Searchable>\n"
        "  </flags>\n"
        + renderer_xml + "\n"
        "</qgis>\n"
    )


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print(f"Output folder : {OUTPUT_DIR}\n")

    ok = 0
    for layer_id, layer_name in LAYERS:
        qml_path = os.path.join(OUTPUT_DIR, f"{layer_name}.qml")
        print(f"[{layer_id:02d}] {layer_name} … ", end="", flush=True)
        try:
            renderer = fetch_renderer(layer_id)
            rtype    = renderer.get("type", "simple")
            n_val    = len(renderer.get("uniqueValueInfos", []))

            qml = build_qml(renderer)
            with open(qml_path, "w", encoding="utf-8") as f:
                f.write(qml)

            print(f"✓  (renderer={rtype}, {n_val} nilai warna)")
            ok += 1
        except Exception as e:
            print(f"✗  GAGAL: {e}")

    print(f"\nSelesai. {ok}/{len(LAYERS)} file QML berhasil dibuat.")
    print()
    print("Cara load di QGIS (OTOMATIS):")
    print("  Nama .qml harus sama dengan .shp — QGIS akan load style otomatis saat buka layer.")
    print("  Contoh: Kabupaten_Kolaka.shp  ←→  Kabupaten_Kolaka.qml")
    print()
    print("Cara load manual:")
    print("  Klik kanan layer → Properties → Symbology → (bawah) Load Style → pilih .qml")


if __name__ == "__main__":
    main()
