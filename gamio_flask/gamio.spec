# PyInstaller build recipe:  pyinstaller gamio.spec --noconfirm
from PyInstaller.utils.hooks import collect_all

datas = [
    ("templates", "templates"),
    ("static", "static"),
    ("schema.sql", "."),
    (".env.example", "."),
]
binaries = []
hiddenimports = ["pymysql", "dotenv"]

# Packages that load data files or submodules dynamically.
for package in ("google.genai", "pptx", "docx", "pypdf"):
    d, b, h = collect_all(package)
    # drop the libraries' own test suites: they only add size
    datas += [item for item in d if "tests" not in item[1].replace("\\", "/").split("/")]
    binaries += b
    hiddenimports += [name for name in h if ".tests" not in name]

a = Analysis(
    ["launcher.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Gamio",
    console=True,        # keep the window: it shows the address, the logs and any error
    icon=None,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Gamio")
