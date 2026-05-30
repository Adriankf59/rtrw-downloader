"""
Download Shapefile (.shp) + QGIS Style (.qml) dari gistaru.atrbpn.go.id
Mendukung semua daerah yang tersedia di RTR Online.

Dependencies:
    pip install requests geopandas shapely
Jalankan:
    python download_shp.py
"""

import os
import sys
import textwrap
import requests
import geopandas as gpd
from shapely.geometry import shape

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ── Konstanta ─────────────────────────────────────────────────────────────────
PROXY      = "https://gistaru.atrbpn.go.id/proxy_rtronline/run.ashx?"
LISTDATA   = "https://gistaru.atrbpn.go.id/rtronline/data/listdata_v1.json?wab_dv=2.27"
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output_shp")
BATCH_SIZE = 1000
TIMEOUT    = 60


# ── Fetch helpers ─────────────────────────────────────────────────────────────
def get(url: str, via_proxy: bool = False) -> dict | list:
    full = (PROXY + url) if via_proxy else url
    r = requests.get(full, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"].get("message", str(data["error"])))
    return data


# ── Parse listdata ────────────────────────────────────────────────────────────
def parse_listdata(entries: list) -> list[dict]:
    """
    Kembalikan list flat:
    [{ kategori, lokasi, nama, url }, ...]
    Hanya entry yang punya url non-kosong.
    """
    result, cur_kat, cur_lok = [], "", ""
    for e in entries:
        if e.get("kategori"):
            cur_kat = e["kategori"].strip()
        elif e.get("lokasi"):
            cur_lok = e["lokasi"].strip()
        elif e.get("nama") and e.get("url"):
            result.append({
                "kategori": cur_kat,
                "lokasi":   cur_lok,
                "nama":     e["nama"].strip(),
                "url":      e["url"].strip(),
            })
    return result


# ── Interactive menu ──────────────────────────────────────────────────────────
def ask_yn(prompt: str) -> bool:
    """Tanya y/n, ulangi jika input salah."""
    while True:
        raw = input(f"{prompt} [y/n]: ").strip().lower()
        if raw == "y":
            return True
        if raw == "n":
            return False
        print("       Ketik 'y' untuk ya atau 'n' untuk tidak.")


def choose(prompt: str, options: list[str]) -> int:
    """Tampilkan numbered list, return index (0-based)."""
    print()
    for i, o in enumerate(options, 1):
        print(f"  [{i:>3}] {o}")
    print()
    while True:
        try:
            raw = input(f"{prompt} [1-{len(options)}]: ").strip()
            idx = int(raw) - 1
            if 0 <= idx < len(options):
                return idx
            print(f"       Masukkan angka 1–{len(options)}.")
        except (ValueError, EOFError):
            print("       Input tidak valid.")


def choose_layers(layers: list[dict]) -> list[dict]:
    """Pilih layer mana yang akan didownload."""
    print()
    for l in layers:
        print(f"    [{l['id']:>3}] {l['name']}")
    print()
    print("  Pilihan:")
    print("    [A] Semua layer")
    print("    [N] Masukkan nomor layer (contoh: 0,2  atau  1-3)")
    print()
    while True:
        raw = input("  Pilih layer [A/nomor]: ").strip().upper()
        if raw == "A" or raw == "":
            return layers
        try:
            selected_ids = set()
            for part in raw.split(","):
                part = part.strip()
                if "-" in part:
                    a, b = part.split("-", 1)
                    selected_ids.update(range(int(a), int(b) + 1))
                else:
                    selected_ids.add(int(part))
            result = [l for l in layers if l["id"] in selected_ids]
            if result:
                print(f"  → {len(result)} layer dipilih: {[l['name'] for l in result]}")
                return result
            print("  Tidak ada layer yang cocok, coba lagi.")
        except ValueError:
            print("  Format tidak valid. Contoh: 0,2  atau  1-3  atau  A")


def select_service(items: list[dict]) -> dict:
    """3-level menu: Kategori → Lokasi → Layanan."""
    # Level 1: Kategori
    cats = list(dict.fromkeys(i["kategori"] for i in items))
    print("\n" + "═" * 60)
    print("  KATEGORI")
    print("═" * 60)
    ci = choose("Pilih kategori", cats)
    selected_kat = cats[ci]

    # Level 2: Lokasi dalam kategori terpilih
    loks = list(dict.fromkeys(
        i["lokasi"] for i in items if i["kategori"] == selected_kat
    ))
    print("\n" + "═" * 60)
    print(f"  LOKASI  –  {selected_kat}")
    print("═" * 60)
    li = choose("Pilih lokasi", loks)
    selected_lok = loks[li]

    # Level 3: Layanan (nama + url)
    svcs = [i for i in items
            if i["kategori"] == selected_kat and i["lokasi"] == selected_lok]
    if len(svcs) == 1:
        print(f"\n  → Layanan: {svcs[0]['nama']}")
        return svcs[0]

    print("\n" + "═" * 60)
    print(f"  LAYANAN  –  {selected_lok}")
    print("═" * 60)
    si = choose("Pilih layanan", [s["nama"] for s in svcs])
    return svcs[si]


# ── Layers dari MapServer ─────────────────────────────────────────────────────
def get_feature_layers(mapserver_url: str) -> list[dict]:
    """Ambil daftar Feature Layer dari MapServer (skip Group/Raster layer)."""
    data = get(f"{mapserver_url}?f=json", via_proxy=True)
    layers = data.get("layers", [])
    return [
        l for l in layers
        if l.get("type") == "Feature Layer"
    ]


# ── Fetch fitur ───────────────────────────────────────────────────────────────
def esri_geom(geom: dict):
    if not geom:
        return None
    if "rings"  in geom: return shape({"type": "Polygon",          "coordinates": geom["rings"]})
    if "paths"  in geom: return shape({"type": "MultiLineString",  "coordinates": geom["paths"]})
    if "x"      in geom: return shape({"type": "Point",            "coordinates": [geom["x"], geom["y"]]})
    return None


def fetch_layer(mapserver_url: str, layer_id: int) -> gpd.GeoDataFrame:
    rows, offset = [], 0
    while True:
        url = (
            f"{mapserver_url}/{layer_id}/query"
            f"?where=1%3D1&outFields=*&returnGeometry=true&outSR=4326"
            f"&resultOffset={offset}&resultRecordCount={BATCH_SIZE}&f=json"
        )
        print(f"    offset={offset} …", end=" ", flush=True)
        data = get(url, via_proxy=True)
        feats = data.get("features", [])
        print(f"{len(feats)} fitur")

        for f in feats:
            row = (f.get("attributes") or {}).copy()
            row["geometry"] = esri_geom(f.get("geometry"))
            rows.append(row)

        if len(feats) < BATCH_SIZE:
            break
        offset += BATCH_SIZE

    if not rows:
        return gpd.GeoDataFrame()

    gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
    gdf = gdf[gdf["geometry"].notna() & ~gdf["geometry"].is_empty]
    return gdf


# ── QML generator ─────────────────────────────────────────────────────────────
def rgba(c: list) -> str:
    return f"{int(c[0])},{int(c[1])},{int(c[2])},{int(c[3]) if len(c) > 3 else 255}"


def sym_xml(idx, fill, outline_c, outline_w=0.4) -> str:
    fc = rgba(fill)
    oc = rgba(outline_c)
    ow = round(float(outline_w) * 0.264583, 4)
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
    ind   = "      "

    if rtype == "uniqueValue":
        field   = renderer.get("field1", "NAMOBJ")
        uvs     = renderer.get("uniqueValueInfos", [])
        dsym    = renderer.get("defaultSymbol") or {}
        d_fill  = dsym.get("color",   [204, 204, 204, 255])
        d_oc    = (dsym.get("outline") or {}).get("color", [0, 0, 0, 255])

        syms, cats = [], []
        for i, uv in enumerate(uvs):
            val  = str(uv.get("value", "")).replace('"', "&quot;")
            lbl  = str(uv.get("label",  val)).replace('"', "&quot;")
            s    = uv.get("symbol", {})
            fill = s.get("color", d_fill)
            ol   = s.get("outline") or {}
            oc   = ol.get("color", [0, 0, 0, 255])
            ow   = ol.get("width", 0.4)
            syms.append(sym_xml(i, fill, oc, ow))
            cats.append(f'      <category render="true" symbol="{i}" value="{val}" label="{lbl}"/>')

        syms.append(sym_xml(len(uvs), d_fill, d_oc))
        syms_str = "\n".join(ind + l for blk in syms for l in blk.splitlines())

        renderer_xml = (
            f'  <renderer-v2 type="categorizedSymbol" attr="{field}" forceraster="0" symbollevels="0" enableorderby="0">\n'
            f'    <categories>\n' + "\n".join(cats) + "\n    </categories>\n"
            f'    <symbols>\n' + syms_str + "\n    </symbols>\n"
            f'  </renderer-v2>'
        )
    else:
        s    = renderer.get("symbol", {})
        fill = s.get("color", [204, 204, 204, 255])
        ol   = s.get("outline") or {}
        oc   = ol.get("color", [0, 0, 0, 255])
        ow   = ol.get("width", 0.4)
        syms_str = "\n".join(ind + l for l in sym_xml(0, fill, oc, ow).splitlines())
        renderer_xml = (
            '  <renderer-v2 type="singleSymbol" forceraster="0" symbollevels="0" enableorderby="0">\n'
            '    <symbols>\n' + syms_str + "\n    </symbols>\n"
            '  </renderer-v2>'
        )

    return (
        "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n"
        '<qgis version="3.28" styleCategories="Symbology">\n'
        "  <flags><Identifiable>1</Identifiable><Removable>1</Removable><Searchable>1</Searchable></flags>\n"
        + renderer_xml + "\n</qgis>\n"
    )


# ── Download satu layanan ─────────────────────────────────────────────────────
def download_service(service: dict):
    mapserver_url = service["url"]
    safe_name     = service["nama"].replace("/", "_").replace(" ", "_")
    out_dir       = os.path.join(OUTPUT_DIR, safe_name)
    os.makedirs(out_dir, exist_ok=True)

    print(f"\n{'═'*60}")
    print(f"  Layanan : {service['nama']}")
    print(f"  URL     : {mapserver_url}")
    print(f"  Output  : {out_dir}")
    print(f"{'═'*60}")

    # Ambil daftar layer
    print("\nMengambil daftar layer …")
    try:
        layers = get_feature_layers(mapserver_url)
    except RuntimeError as e:
        msg = str(e).lower()
        if "not started" in msg or "not available" in msg:
            print(f"  [!] Layanan tidak aktif di server: {e}")
            print("      Coba pilih layanan lain.")
        else:
            print(f"  [!] Error: {e}")
        return False

    if not layers:
        print("  Tidak ada Feature Layer yang ditemukan.")
        return False

    print(f"  {len(layers)} feature layer ditemukan:")

    # Pilih layer yang akan didownload
    selected = choose_layers(layers)

    # Download tiap layer
    ok = 0
    for layer in selected:
        lid   = layer["id"]
        lname = layer["name"].replace("/", "_").replace(" ", "_")
        print(f"\n  [{lid:>3}] {layer['name']}")

        try:
            # SHP
            gdf = fetch_layer(mapserver_url, lid)
            if gdf.empty:
                print("    [SKIP] Tidak ada fitur.")
                continue

            shp_path = os.path.join(out_dir, f"{lname}.shp")
            gdf.to_file(shp_path, driver="ESRI Shapefile", encoding="UTF-8")
            print(f"    ✓ SHP disimpan  ({len(gdf)} fitur)")

            # QML
            renderer_data = get(f"{mapserver_url}/{lid}?f=json", via_proxy=True)
            renderer      = renderer_data.get("drawingInfo", {}).get("renderer", {})
            qml_path = os.path.join(out_dir, f"{lname}.qml")
            with open(qml_path, "w", encoding="utf-8") as f:
                f.write(build_qml(renderer))

            rtype = renderer.get("type", "simple")
            nval  = len(renderer.get("uniqueValueInfos", []))
            print(f"    ✓ QML disimpan  (renderer={rtype}, {nval} nilai warna)")
            ok += 1

        except Exception as e:
            print(f"    ✗ GAGAL: {e}")

    print(f"\n{'═'*60}")
    print(f"  Selesai: {ok}/{len(selected)} layer berhasil.")
    print(f"  File di: {out_dir}")
    print(f"{'═'*60}")
    print("\nCara load di QGIS: drag & drop .shp — style .qml otomatis teraplikasi.")
    return True


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("╔══════════════════════════════════════════════════════════╗")
    print("║   RTR Online — Download Shapefile + QGIS Style          ║")
    print("║   Sumber: gistaru.atrbpn.go.id                          ║")
    print("╚══════════════════════════════════════════════════════════╝")

    print("\nMengambil daftar layanan …", end=" ", flush=True)
    raw   = get(LISTDATA)
    items = parse_listdata(raw)
    print(f"{len(items)} layanan ditemukan.")

    while True:
        service = select_service(items)
        success = download_service(service)

        # Jika layanan tidak aktif/gagal, tawarkan pilih ulang dulu
        if not success:
            if ask_yn("\nPilih layanan lain?"):
                continue

        if not ask_yn("\nDownload daerah lain?"):
            break

    print("\nTerima kasih. File tersimpan di:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
