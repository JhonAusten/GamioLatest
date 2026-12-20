# PyInstaller recipe for the camera program:   pyinstaller camera_bridge.spec --noconfirm
# Output: dist/camera_bridge/camera_bridge.exe  (+ _internal). camera_config.json is placed next to the exe by the installer.
a = Analysis(
    ["camera_bridge.py"],
    pathex=["."],
    datas=[("camera_config.json", ".")],
    hiddenimports=["detector", "tracker"],
    excludes=["tkinter", "pytest", "matplotlib", "scipy", "pandas"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="camera_bridge",
    console=True,       # the Godot game starts it hidden; the "Camera test" shortcut wants to see the output
)
coll = COLLECT(exe, a.binaries, a.datas, name="camera_bridge")
