# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec untuk RTR Online Downloader (app.py)
Dibuild dengan: python -m PyInstaller app.spec --clean --noconfirm
"""

import sys
import pyproj
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

block_cipher = None

# ── Hidden imports ────────────────────────────────────────────────────────────
hidden_imports = [
    # geopandas stack
    "geopandas",
    "geopandas.io",
    "geopandas.io.file",
    "geopandas.array",
    "geopandas._compat",
    "geopandas.tools",
    # pyogrio (GDAL backend untuk geopandas)
    "pyogrio",
    "pyogrio._geometry",
    "pyogrio.raw",
    "pyogrio._err",
    # pyproj
    "pyproj",
    "pyproj.datadir",
    "pyproj._datadir",
    "pyproj.crs",
    "pyproj.crs.crs",
    "pyproj.transformer",
    # shapely
    "shapely",
    "shapely.geometry",
    "shapely.geometry.base",
    "shapely.geometry.polygon",
    "shapely.geometry.linestring",
    "shapely.geometry.point",
    "shapely.ops",
    "shapely.prepared",
    "shapely.strtree",
    "shapely.validation",
    "shapely.affinity",
    # pandas / numpy
    "pandas",
    "pandas.core",
    "pandas.core.frame",
    "pandas.io",
    "pandas.io.formats",
    "numpy",
    "numpy.core",
    "numpy.core._multiarray_umath",
    # network / misc
    "requests",
    "certifi",
    "charset_normalizer",
    "urllib3",
    "idna",
    "packaging",
    # PyQt5 — modul yang sering tidak terdeteksi otomatis
    "PyQt5.QtPrintSupport",
    "PyQt5.QtNetwork",
    "PyQt5.QtSvg",
    "PyQt5.QtXml",
    "PyQt5.sip",
]

# ── Data files ────────────────────────────────────────────────────────────────
datas = [
    # PROJ datum/grid files — WAJIB agar pyproj CRS berfungsi
    (pyproj.datadir.get_data_dir(), "pyproj/proj_dir/share/proj"),
    # Data bawaan library
    *collect_data_files("pyogrio"),
    *collect_data_files("shapely"),
    *collect_data_files("geopandas"),
    *collect_data_files("certifi"),
]

# ── Native libs ───────────────────────────────────────────────────────────────
binaries = [
    *collect_dynamic_libs("pyogrio"),
    *collect_dynamic_libs("shapely"),
]

# ── Analysis ──────────────────────────────────────────────────────────────────
a = Analysis(
    ["app.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "_tkinter",
        "matplotlib", "scipy", "IPython",
        "notebook", "jupyter",
        "wx", "gi",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ── EXE (windowed, tanpa konsol) ──────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="RTR_Online_Downloader",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,               # True sementara untuk debug - lihat error di cmd
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="app.ico",
)

# ── COLLECT (--onedir) ────────────────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=["vcruntime140.dll", "msvcp140.dll"],
    name="RTR_Online_Downloader",
)
