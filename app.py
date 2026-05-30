"""
RTR Online Downloader - Aplikasi Desktop
Framework: PyQt5 (support Windows 7 SP1 / 10 / 11)

Instalasi:
    pip install PyQt5 requests geopandas shapely

Jalankan:
    python app.py
"""

import sys
import os
import textwrap
import warnings
import subprocess
warnings.filterwarnings("ignore")

# ── PyInstaller frozen: set PROJ/GDAL data paths sebelum import geopandas ────
if getattr(sys, "frozen", False):
    _base = sys._MEIPASS
    _proj = os.path.join(_base, "pyproj", "proj_dir", "share", "proj")
    os.environ.setdefault("PROJ_DATA", _proj)
    os.environ.setdefault("PROJ_LIB",  _proj)
    for _gdal_candidate in [
        os.path.join(_base, "pyogrio", "gdal_data"),
        os.path.join(_base, "gdal_data"),
        os.path.join(_base, "Library", "share", "gdal"),
    ]:
        if os.path.isdir(_gdal_candidate):
            os.environ.setdefault("GDAL_DATA", _gdal_candidate)
            break
    for _drv_candidate in [
        os.path.join(_base, "pyogrio", "gdal_plugins"),
        os.path.join(_base, "gdal_plugins"),
    ]:
        if os.path.isdir(_drv_candidate):
            os.environ.setdefault("GDAL_DRIVER_PATH", _drv_candidate)
            break

import requests
import geopandas as gpd
from shapely.geometry import shape

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QComboBox, QPushButton, QListWidget, QListWidgetItem,
    QProgressBar, QTextEdit, QFileDialog, QSplitter, QGroupBox,
    QStatusBar, QFrame, QLineEdit, QMessageBox,
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QTextCursor, QIcon


# ==============================================================================
# KONSTANTA
# ==============================================================================
PROXY    = "https://gistaru.atrbpn.go.id/proxy_rtronline/run.ashx?"
LISTDATA = "https://gistaru.atrbpn.go.id/rtronline/data/listdata_v1.json?wab_dv=2.27"
def _default_output():
    # Gunakan Documents user agar selalu writable, termasuk saat diinstall di Program Files
    docs = os.path.join(os.path.expanduser("~"), "Documents", "RTR_Output")
    return docs

DEFAULT_OUTPUT = _default_output()
TIMEOUT  = 60
BATCH    = 1000


# ==============================================================================
# BACKEND
# ==============================================================================
def api_get(url, proxy=False):
    full = (PROXY + url) if proxy else url
    r = requests.get(full, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"].get("message", str(data["error"])))
    return data


def parse_listdata(entries):
    result, kat, lok = [], "", ""
    for e in entries:
        if e.get("kategori"):   kat = e["kategori"].strip()
        elif e.get("lokasi"):   lok = e["lokasi"].strip()
        elif e.get("nama") and e.get("url"):
            result.append({"kategori": kat, "lokasi": lok,
                           "nama": e["nama"].strip(), "url": e["url"].strip()})
    return result


def get_feature_layers(url):
    data = api_get("%s?f=json" % url, proxy=True)
    return [l for l in data.get("layers", []) if l.get("type") == "Feature Layer"]


def esri_geom(geom):
    if not geom: return None
    if "rings" in geom: return shape({"type": "Polygon",         "coordinates": geom["rings"]})
    if "paths" in geom: return shape({"type": "MultiLineString", "coordinates": geom["paths"]})
    if "x"    in geom: return shape({"type": "Point",            "coordinates": [geom["x"], geom["y"]]})
    return None


def rgba(c):
    return "%d,%d,%d,%d" % (int(c[0]), int(c[1]), int(c[2]), int(c[3]) if len(c) > 3 else 255)


def sym_xml(idx, fill, oc, ow=0.4):
    fc = rgba(fill); oc = rgba(oc); ow = round(float(ow) * 0.264583, 4)
    return textwrap.dedent("""\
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
        </symbol>""".format(idx=idx, fc=fc, oc=oc, ow=ow))


def build_qml(renderer):
    rtype = renderer.get("type", "simple")
    ind   = "      "

    if rtype == "uniqueValue":
        field = renderer.get("field1", "NAMOBJ")
        uvs   = renderer.get("uniqueValueInfos", [])
        dsym  = renderer.get("defaultSymbol") or {}
        d_f   = dsym.get("color", [204, 204, 204, 255])
        d_oc  = (dsym.get("outline") or {}).get("color", [0, 0, 0, 255])
        syms, cats = [], []
        for i, uv in enumerate(uvs):
            val  = str(uv.get("value", "")).replace('"', "&quot;")
            lbl  = str(uv.get("label",  val)).replace('"', "&quot;")
            s    = uv.get("symbol", {})
            fill = s.get("color", d_f)
            ol   = s.get("outline") or {}
            oc   = ol.get("color", [0, 0, 0, 255]); ow = ol.get("width", 0.4)
            syms.append(sym_xml(i, fill, oc, ow))
            cats.append('      <category render="true" symbol="%d" value="%s" label="%s"/>' % (i, val, lbl))
        syms.append(sym_xml(len(uvs), d_f, d_oc))
        syms_str = "\n".join(ind + l for blk in syms for l in blk.splitlines())
        renderer_xml = (
            '  <renderer-v2 type="categorizedSymbol" attr="%s" forceraster="0" symbollevels="0" enableorderby="0">\n' % field +
            '    <categories>\n' + "\n".join(cats) + "\n    </categories>\n"
            '    <symbols>\n' + syms_str + "\n    </symbols>\n  </renderer-v2>"
        )
    else:
        s    = renderer.get("symbol", {})
        fill = s.get("color", [204, 204, 204, 255])
        ol   = s.get("outline") or {}
        oc   = ol.get("color", [0, 0, 0, 255]); ow = ol.get("width", 0.4)
        syms_str = "\n".join(ind + l for l in sym_xml(0, fill, oc, ow).splitlines())
        renderer_xml = (
            '  <renderer-v2 type="singleSymbol" forceraster="0" symbollevels="0" enableorderby="0">\n'
            '    <symbols>\n' + syms_str + "\n    </symbols>\n  </renderer-v2>"
        )
    return (
        "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n"
        '<qgis version="3.28" styleCategories="Symbology">\n'
        "  <flags><Identifiable>1</Identifiable><Removable>1</Removable><Searchable>1</Searchable></flags>\n"
        + renderer_xml + "\n</qgis>\n"
    )


# ==============================================================================
# WORKERS (QThread)
# ==============================================================================
class ListdataLoader(QThread):
    done  = pyqtSignal(list)
    error = pyqtSignal(str)

    def run(self):
        try:
            r = requests.get(LISTDATA, timeout=TIMEOUT)
            r.raise_for_status()
            self.done.emit(parse_listdata(r.json()))
        except Exception as e:
            self.error.emit(str(e))


class LayerLoader(QThread):
    done  = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, url):
        super(LayerLoader, self).__init__()
        self.url = url

    def run(self):
        try:
            self.done.emit(get_feature_layers(self.url))
        except Exception as e:
            self.error.emit(str(e))


class DownloadWorker(QThread):
    log            = pyqtSignal(str, str)
    layer_start    = pyqtSignal(str, int, int)
    layer_progress = pyqtSignal(int)
    layer_done     = pyqtSignal(bool, str, int)
    finished       = pyqtSignal(int, int)

    def __init__(self, url, layers, out_dir):
        super(DownloadWorker, self).__init__()
        self.url = url
        self.layers = layers
        self.out_dir = out_dir
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        os.makedirs(self.out_dir, exist_ok=True)
        ok    = 0
        total = len(self.layers)

        for i, layer in enumerate(self.layers):
            if self._cancel:
                self.log.emit("  Download dibatalkan.", "warn")
                break

            lid   = layer["id"]
            lname = layer["name"].replace("/", "_").replace(" ", "_")
            self.layer_start.emit(layer["name"], i, total)
            self.log.emit("[%s] %s" % (lid, layer["name"]), "header")

            try:
                rows, offset = [], 0
                while not self._cancel:
                    url  = ("%s/%s/query"
                            "?where=1%%3D1&outFields=*&returnGeometry=true&outSR=4326"
                            "&resultOffset=%s&resultRecordCount=%s&f=json"
                            % (self.url, lid, offset, BATCH))
                    data = api_get(url, proxy=True)
                    feats = data.get("features", [])
                    for f in feats:
                        row = (f.get("attributes") or {}).copy()
                        row["geometry"] = esri_geom(f.get("geometry"))
                        rows.append(row)
                    self.layer_progress.emit(len(rows))
                    if len(feats) < BATCH:
                        break
                    offset += BATCH
                    self.log.emit("  %d fitur diambil..." % len(rows), "info")

                if self._cancel:
                    break
                if not rows:
                    self.log.emit("  Tidak ada fitur.", "warn")
                    self.layer_done.emit(False, layer["name"], 0)
                    continue

                gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")
                gdf = gdf[gdf["geometry"].notna() & ~gdf["geometry"].is_empty]
                shp_path = os.path.join(self.out_dir, "%s.shp" % lname)
                gdf.to_file(shp_path, driver="ESRI Shapefile", encoding="UTF-8")
                self.log.emit("  SHP disimpan  (%d fitur)" % len(gdf), "success")

                rdata    = api_get("%s/%s?f=json" % (self.url, lid), proxy=True)
                renderer = rdata.get("drawingInfo", {}).get("renderer", {})
                with open(os.path.join(self.out_dir, "%s.qml" % lname), "w", encoding="utf-8") as fh:
                    fh.write(build_qml(renderer))
                nval = len(renderer.get("uniqueValueInfos", []))
                self.log.emit("  QML disimpan  (%d nilai warna)" % nval, "success")

                self.layer_done.emit(True, layer["name"], len(gdf))
                ok += 1

            except Exception as e:
                self.log.emit("  GAGAL: %s" % e, "error")
                self.layer_done.emit(False, layer["name"], 0)

        self.finished.emit(ok, total)


# ==============================================================================
# STYLESHEET
# ==============================================================================
STYLE = """
* { font-family: 'Segoe UI', Arial, sans-serif; font-size: 13px; color: #1e293b; }
QMainWindow, QWidget { background: #f0f4f8; }

QGroupBox {
    background: white; border: 1px solid #e2e8f0; border-radius: 10px;
    margin-top: 14px; padding: 14px 12px 12px 12px;
    font-weight: 600; font-size: 13px; color: #1a3a5c;
}
QGroupBox::title {
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 12px; padding: 0 6px; background: transparent;
}

QPushButton {
    background: #1a3a5c; color: white; border: none;
    border-radius: 7px; padding: 8px 18px;
    font-weight: 600; font-size: 13px; min-height: 34px;
}
QPushButton:hover   { background: #264d7a; }
QPushButton:pressed { background: #0f2540; }
QPushButton:disabled { background: #94a3b8; color: #e2e8f0; }

QPushButton#btn_download { background: #16a34a; font-size: 14px; padding: 10px 24px; }
QPushButton#btn_download:hover { background: #15803d; }
QPushButton#btn_cancel  { background: #dc2626; }
QPushButton#btn_cancel:hover  { background: #b91c1c; }
QPushButton#btn_sm {
    background: #475569; padding: 5px 12px;
    font-size: 12px; min-height: 28px;
}
QPushButton#btn_sm:hover { background: #334155; }

QComboBox {
    border: 1.5px solid #cbd5e1; border-radius: 7px;
    padding: 6px 12px; background: white; min-height: 34px;
}
QComboBox:focus { border-color: #1a3a5c; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background: white; border: 1px solid #cbd5e1;
    selection-background-color: #dbeafe; color: #1e293b;
}

QListWidget {
    border: 1.5px solid #e2e8f0; border-radius: 7px;
    background: white; padding: 4px; alternate-background-color: #f8fafc;
}
QListWidget::item { padding: 5px 8px; border-radius: 4px; }
QListWidget::item:hover { background: #f1f5f9; }
QListWidget::item:selected { background: #dbeafe; color: #1a3a5c; }

QProgressBar {
    border: none; border-radius: 5px; background: #e2e8f0;
    height: 12px; text-align: center; font-size: 11px; color: #475569;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #1a3a5c,stop:1 #3b82f6);
    border-radius: 5px;
}
QProgressBar#pb_layer::chunk { background: #16a34a; }

QTextEdit {
    border: 1.5px solid #e2e8f0; border-radius: 7px;
    background: #0f172a; color: #e2e8f0;
    font-family: 'Consolas', 'Courier New', monospace; font-size: 11.5px; padding: 6px;
}
QLineEdit {
    border: 1.5px solid #cbd5e1; border-radius: 7px;
    padding: 6px 12px; background: white; min-height: 34px;
}
QLineEdit:focus { border-color: #1a3a5c; }

QLabel          { color: #475569; font-size: 12px; }
QLabel#lbl_h    { color: #1a3a5c; font-weight: 700; font-size: 13px; }
QLabel#lbl_url  { color: #94a3b8; font-size: 10px; font-style: italic; }
QLabel#lbl_cnt  { color: #64748b; font-style: italic; font-size: 12px; }

QSplitter::handle { background: #e2e8f0; }
QSplitter::handle:horizontal { width: 5px; }
QSplitter::handle:vertical   { height: 5px; }

QStatusBar { background: #1a3a5c; color: white; font-size: 12px; padding: 2px 8px; }
QScrollBar:vertical { border:none; background:#f1f5f9; width:8px; border-radius:4px; }
QScrollBar::handle:vertical { background:#cbd5e1; border-radius:4px; min-height:20px; }
QScrollBar::handle:vertical:hover { background:#94a3b8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0; }
"""


# ==============================================================================
# MAIN WINDOW
# ==============================================================================
class MainWindow(QMainWindow):

    def __init__(self):
        super(MainWindow, self).__init__()
        self.items          = []
        self.current_layers = []
        self.worker         = None
        self._layer_loader  = None
        self._dl_ok         = 0
        self._dl_total      = 0

        self.setWindowTitle("RTR Online Downloader")
        self.setMinimumSize(1100, 720)
        self.resize(1300, 820)

        self._build_ui()
        self._load_listdata()

    # ── UI Builder ─────────────────────────────────────────────────────────────
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 8)
        root.setSpacing(8)

        root.addWidget(self._make_header())

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)
        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_right())
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 5)
        splitter.setSizes([310, 860])
        root.addWidget(splitter, 1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Memuat daftar layanan...")

    def _make_header(self):
        frame = QFrame()
        frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                            stop:0 #1a3a5c, stop:1 #1d4ed8);
                border-radius: 10px;
            }
            QLabel { color: white; }
        """)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(18, 12, 18, 12)

        title    = QLabel("  RTR Online Downloader")
        title.setStyleSheet("font-size: 19px; font-weight: 700; color: white;")
        subtitle = QLabel("Unduh Shapefile + QGIS Style dari gistaru.atrbpn.go.id")
        subtitle.setStyleSheet("font-size: 12px; color: rgba(255,255,255,0.75);")

        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(title)
        col.addWidget(subtitle)
        layout.addLayout(col)
        layout.addStretch()

        self.lbl_stats = QLabel("Memuat...")
        self.lbl_stats.setStyleSheet("font-size:12px; font-weight:600; color:rgba(255,255,255,0.85);")
        layout.addWidget(self.lbl_stats)
        return frame

    def _build_left(self):
        grp = QGroupBox("  Pilih Daerah")
        lay = QVBoxLayout(grp)
        lay.setSpacing(8)

        lay.addWidget(self._lbl("Kategori"))
        self.cb_kategori = QComboBox()
        self.cb_kategori.currentIndexChanged.connect(self._on_kat)
        lay.addWidget(self.cb_kategori)

        lay.addWidget(self._lbl("Lokasi"))
        self.cb_lokasi = QComboBox()
        self.cb_lokasi.setEnabled(False)
        self.cb_lokasi.currentIndexChanged.connect(self._on_lok)
        lay.addWidget(self.cb_lokasi)

        lay.addWidget(self._lbl("Layanan"))
        self.cb_layanan = QComboBox()
        self.cb_layanan.setEnabled(False)
        self.cb_layanan.currentIndexChanged.connect(self._on_svc)
        lay.addWidget(self.cb_layanan)

        self.lbl_url = QLabel("")
        self.lbl_url.setObjectName("lbl_url")
        self.lbl_url.setWordWrap(True)
        lay.addWidget(self.lbl_url)

        self.btn_load = QPushButton("  Muat Layer")
        self.btn_load.setEnabled(False)
        self.btn_load.clicked.connect(self._load_layers)
        lay.addWidget(self.btn_load)

        lay.addStretch()

        grp2 = QGroupBox("  Folder Output")
        lay2  = QVBoxLayout(grp2)
        self.edit_output = QLineEdit(DEFAULT_OUTPUT)
        lay2.addWidget(self.edit_output)
        btn_br = QPushButton("  Browse...")
        btn_br.setObjectName("btn_sm")
        btn_br.clicked.connect(self._browse)
        lay2.addWidget(btn_br)
        lay.addWidget(grp2)

        grp.setMinimumWidth(290)
        return grp

    def _build_right(self):
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(8)

        vs = QSplitter(Qt.Vertical)
        vs.setHandleWidth(6)

        # Top: layer list
        top = QGroupBox("  Layer Tersedia")
        tl  = QVBoxLayout(top)

        ctrl = QHBoxLayout()
        self.lbl_cnt = QLabel("Pilih layanan lalu klik 'Muat Layer'")
        self.lbl_cnt.setObjectName("lbl_cnt")
        ctrl.addWidget(self.lbl_cnt)
        ctrl.addStretch()

        self.btn_all  = QPushButton("Pilih Semua")
        self.btn_none = QPushButton("Batalkan Semua")
        for b in (self.btn_all, self.btn_none):
            b.setObjectName("btn_sm")
            b.setEnabled(False)
        self.btn_all.clicked.connect(lambda: self._toggle_all(True))
        self.btn_none.clicked.connect(lambda: self._toggle_all(False))
        ctrl.addWidget(self.btn_all)
        ctrl.addWidget(self.btn_none)
        tl.addLayout(ctrl)

        self.list_layers = QListWidget()
        self.list_layers.setAlternatingRowColors(True)
        self.list_layers.setMinimumHeight(130)
        tl.addWidget(self.list_layers)

        br = QHBoxLayout()
        self.btn_dl = QPushButton("  Download")
        self.btn_dl.setObjectName("btn_download")
        self.btn_dl.setEnabled(False)
        self.btn_dl.clicked.connect(self._start_download)

        self.btn_cancel = QPushButton("  Batalkan")
        self.btn_cancel.setObjectName("btn_cancel")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_download)

        br.addWidget(self.btn_dl, 4)
        br.addWidget(self.btn_cancel, 1)
        tl.addLayout(br)
        vs.addWidget(top)

        # Bottom: progress + log
        bot = QGroupBox("  Progress & Log")
        bl  = QVBoxLayout(bot)

        pg = QHBoxLayout()
        pg.setSpacing(16)

        col1 = QVBoxLayout()
        self.lbl_pl = QLabel("Layer: -")
        col1.addWidget(self.lbl_pl)
        self.pb_layer = QProgressBar()
        self.pb_layer.setObjectName("pb_layer")
        self.pb_layer.setRange(0, 100)
        self.pb_layer.setFormat("%v%")
        col1.addWidget(self.pb_layer)

        col2 = QVBoxLayout()
        self.lbl_pt = QLabel("Total: 0/0 layer")
        col2.addWidget(self.lbl_pt)
        self.pb_total = QProgressBar()
        self.pb_total.setRange(0, 100)
        self.pb_total.setFormat("%v%")
        col2.addWidget(self.pb_total)

        pg.addLayout(col1, 3)
        pg.addLayout(col2, 2)
        bl.addLayout(pg)

        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setPlaceholderText("Log download akan muncul di sini...")
        bl.addWidget(self.log_edit)

        lc = QHBoxLayout()
        lc.addStretch()
        btn_clr = QPushButton("  Hapus Log")
        btn_clr.setObjectName("btn_sm")
        btn_clr.clicked.connect(self.log_edit.clear)
        btn_opn = QPushButton("  Buka Folder")
        btn_opn.setObjectName("btn_sm")
        btn_opn.clicked.connect(self._open_folder)
        lc.addWidget(btn_clr)
        lc.addWidget(btn_opn)
        bl.addLayout(lc)

        vs.addWidget(bot)
        vs.setSizes([320, 420])
        vbox.addWidget(vs)
        return container

    # ── Data loading ───────────────────────────────────────────────────────────
    def _load_listdata(self):
        self._ld = ListdataLoader()
        self._ld.done.connect(self._on_listdata)
        self._ld.error.connect(lambda e: self._log("Gagal memuat listdata: %s" % e, "error"))
        self._ld.start()

    def _on_listdata(self, items):
        self.items = items
        cats = list(dict.fromkeys(i["kategori"] for i in items))
        self.cb_kategori.clear()
        self.cb_kategori.addItems(cats)
        self.cb_kategori.setEnabled(True)
        self.lbl_stats.setText("%d layanan tersedia" % len(items))
        self.status_bar.showMessage("%d layanan berhasil dimuat." % len(items))

    # ── Cascade dropdowns ──────────────────────────────────────────────────────
    def _on_kat(self, idx):
        if idx < 0 or not self.items: return
        kat  = self.cb_kategori.currentText()
        loks = list(dict.fromkeys(i["lokasi"] for i in self.items if i["kategori"] == kat))
        self.cb_lokasi.blockSignals(True)
        self.cb_lokasi.clear()
        self.cb_lokasi.addItems(loks)
        self.cb_lokasi.blockSignals(False)
        self.cb_lokasi.setEnabled(True)
        self._on_lok(0)

    def _on_lok(self, idx):
        if idx < 0 or not self.items: return
        kat  = self.cb_kategori.currentText()
        lok  = self.cb_lokasi.currentText()
        svcs = [i for i in self.items if i["kategori"] == kat and i["lokasi"] == lok]
        self.cb_layanan.blockSignals(True)
        self.cb_layanan.clear()
        for s in svcs:
            self.cb_layanan.addItem(s["nama"], s)
        self.cb_layanan.blockSignals(False)
        self.cb_layanan.setEnabled(True)
        self._on_svc(0)

    def _on_svc(self, idx):
        svc = self.cb_layanan.itemData(self.cb_layanan.currentIndex())
        if not svc: return
        short = svc["url"].replace("https://gistaru.atrbpn.go.id/arcgis/rest/services/", ".../")
        self.lbl_url.setText(short)
        self.btn_load.setEnabled(True)

    # ── Load layers ────────────────────────────────────────────────────────────
    def _load_layers(self):
        svc = self.cb_layanan.itemData(self.cb_layanan.currentIndex())
        if not svc: return

        self.btn_load.setEnabled(False)
        self.btn_load.setText("Memuat...")
        self.list_layers.clear()
        self.lbl_cnt.setText("Mengambil daftar layer...")
        self.status_bar.showMessage("Memuat: %s..." % svc["nama"])

        self._layer_loader = LayerLoader(svc["url"])
        self._layer_loader.done.connect(self._on_layers_ok)
        self._layer_loader.error.connect(self._on_layers_err)
        self._layer_loader.start()

    def _on_layers_ok(self, layers):
        self.current_layers = layers
        self.list_layers.clear()
        for l in layers:
            item = QListWidgetItem("   [%3d]   %s" % (l["id"], l["name"]))
            item.setCheckState(Qt.Checked)
            item.setData(Qt.UserRole, l)
            self.list_layers.addItem(item)

        n = len(layers)
        self.lbl_cnt.setText("%d feature layer ditemukan" % n)
        self.btn_all.setEnabled(True)
        self.btn_none.setEnabled(True)
        self.btn_dl.setEnabled(n > 0)
        self.btn_load.setText("  Muat Layer")
        self.btn_load.setEnabled(True)
        self._log("Layanan: %s" % self.cb_layanan.currentText(), "header")
        self._log("  %d feature layer tersedia." % n, "info")
        self.status_bar.showMessage("%d layer dimuat." % n)

    def _on_layers_err(self, msg):
        self.lbl_cnt.setText("Gagal memuat layer")
        self.btn_load.setText("  Muat Layer")
        self.btn_load.setEnabled(True)
        self._log("Error: %s" % msg, "error")
        self.status_bar.showMessage("Gagal memuat layer.")
        if "not started" in msg.lower() or "not available" in msg.lower():
            QMessageBox.warning(self, "Layanan Tidak Aktif",
                "Layanan ini tidak aktif di server:\n\n%s\n\nSilakan pilih layanan lain." % msg)

    def _toggle_all(self, checked):
        s = Qt.Checked if checked else Qt.Unchecked
        for i in range(self.list_layers.count()):
            self.list_layers.item(i).setCheckState(s)

    def _selected_layers(self):
        res = []
        for i in range(self.list_layers.count()):
            item = self.list_layers.item(i)
            if item.checkState() == Qt.Checked:
                res.append(item.data(Qt.UserRole))
        return res

    # ── Download ───────────────────────────────────────────────────────────────
    def _start_download(self):
        sel = self._selected_layers()
        if not sel:
            QMessageBox.information(self, "Tidak Ada Layer",
                "Centang minimal satu layer untuk didownload.")
            return

        svc = self.cb_layanan.itemData(self.cb_layanan.currentIndex())
        out = self.edit_output.text().strip()
        if not out:
            QMessageBox.warning(self, "Folder Kosong",
                "Tentukan folder output terlebih dahulu.")
            return

        out_dir = os.path.join(out, svc["nama"].replace("/", "_").replace(" ", "_"))

        self._log("\n" + "-"*54, "header")
        self._log("Mulai download: %s" % svc["nama"], "header")
        self._log("Output        : %s" % out_dir, "info")
        self._log("Layer dipilih : %d" % len(sel), "info")

        self._set_ui_downloading(True)
        self.pb_total.setValue(0)
        self.pb_layer.setValue(0)
        self.lbl_pt.setText("Total: 0/%d layer" % len(sel))
        self.lbl_pl.setText("Layer: -")
        self._dl_ok = 0
        self._dl_total = len(sel)

        self.worker = DownloadWorker(svc["url"], sel, out_dir)
        self.worker.log.connect(self._log)
        self.worker.layer_start.connect(self._on_layer_start)
        self.worker.layer_progress.connect(self._on_layer_progress)
        self.worker.layer_done.connect(self._on_layer_done)
        self.worker.finished.connect(self._on_finished)
        self.worker.start()

        self.status_bar.showMessage("Mengunduh %d layer..." % len(sel))

    def _cancel_download(self):
        if self.worker:
            self.worker.cancel()
            self.btn_cancel.setEnabled(False)
            self.status_bar.showMessage("Membatalkan...")

    def _set_ui_downloading(self, active):
        for w in (self.cb_kategori, self.cb_lokasi, self.cb_layanan,
                  self.btn_load, self.btn_dl, self.btn_all, self.btn_none):
            w.setEnabled(not active)
        self.btn_cancel.setEnabled(active)

    # ── Worker signals ─────────────────────────────────────────────────────────
    def _on_layer_start(self, name, idx, total):
        self.lbl_pl.setText("Layer: %s" % name)
        pct = int(idx / total * 100) if total else 0
        self.pb_total.setValue(pct)
        self.lbl_pt.setText("Total: %d/%d layer" % (idx, total))
        self.pb_layer.setValue(0)
        self.status_bar.showMessage("[%d/%d] %s" % (idx + 1, total, name))

    def _on_layer_progress(self, count):
        v = (self.pb_layer.value() + 5) % 95
        self.pb_layer.setValue(v)

    def _on_layer_done(self, success, name, count):
        self.pb_layer.setValue(100 if success else 0)
        if success:
            self._dl_ok += 1

    def _on_finished(self, ok, total):
        self.pb_total.setValue(100)
        self.pb_layer.setValue(0)
        self.lbl_pt.setText("Total: %d/%d layer selesai" % (ok, total))
        self.lbl_pl.setText("Selesai")
        self._log("-"*54, "header")
        lvl = "success" if ok == total else "warn"
        self._log("SELESAI: %d/%d layer berhasil didownload." % (ok, total), lvl)
        self._set_ui_downloading(False)
        self.btn_dl.setEnabled(True)
        self.status_bar.showMessage("Selesai: %d/%d layer berhasil." % (ok, total))

        if ok > 0:
            mb = QMessageBox(self)
            mb.setWindowTitle("Download Selesai")
            mb.setText("%d/%d layer berhasil didownload." % (ok, total))
            mb.setInformativeText(
                "File tersimpan di:\n%s\n\n"
                "Drag & drop file .shp ke QGIS - style .qml otomatis teraplikasi."
                % self.edit_output.text()
            )
            mb.addButton("OK", QMessageBox.AcceptRole)
            open_btn = mb.addButton("  Buka Folder", QMessageBox.ActionRole)
            mb.exec_()
            if mb.clickedButton() == open_btn:
                self._open_folder()

    # ── Helpers ────────────────────────────────────────────────────────────────
    def _browse(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Pilih Folder Output", self.edit_output.text())
        if folder:
            self.edit_output.setText(folder)

    def _open_folder(self):
        path = self.edit_output.text()
        if os.path.exists(path):
            subprocess.Popen('explorer "%s"' % path)
        else:
            QMessageBox.information(self, "Folder Belum Ada",
                "Folder output belum dibuat. Mulai download terlebih dahulu.")

    def _log(self, msg, level="info"):
        colors = {
            "info":    "#94a3b8",
            "success": "#4ade80",
            "error":   "#f87171",
            "warn":    "#fbbf24",
            "header":  "#60a5fa",
        }
        color = colors.get(level, "#e2e8f0")
        self.log_edit.moveCursor(QTextCursor.End)
        self.log_edit.insertHtml('<span style="color:%s;">%s</span><br>' % (color, msg))
        self.log_edit.moveCursor(QTextCursor.End)

    @staticmethod
    def _lbl(text):
        l = QLabel(text)
        l.setObjectName("lbl_h")
        return l


# ==============================================================================
# ENTRY POINT
# ==============================================================================
def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setFont(QFont("Segoe UI", 10))

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        try:
            from PyQt5.QtWidgets import QApplication, QMessageBox
            _app = QApplication.instance() or QApplication(sys.argv)
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Critical)
            msg.setWindowTitle("Error Startup")
            msg.setText("Aplikasi gagal start:\n\n%s" % e)
            msg.setDetailedText(traceback.format_exc())
            msg.exec_()
        except Exception:
            pass
        sys.exit(1)
