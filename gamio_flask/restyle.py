import glob, re, shutil

shutil.copy("static/css/style.css", "static/css/style.css.bak")
files = ["static/css/style.css"] + glob.glob("templates/*.html") + glob.glob("templates/partials/*.html")

def bump(m):
    v = float(m.group(2))
    return f"{m.group(1)}{v + 2:g}px" if v < 30 else m.group(0)

rules = [
    (r"(font-size:\s*)([0-9]+(?:\.[0-9]+)?)px", bump),
    (r"(background(?:-color)?:\s*)#(?:FFFFFF|fff)\b", r"\1var(--card)"),
    (r"(?<![\w-])color:\s*#(?:111827|1F2937|374151|4B5563)\b", "color:var(--text)"),
    (r"(?<![\w-])color:\s*#6B7280\b", "color:var(--muted)"),
    (r"(border(?:-top|-bottom)?:[^;]*?)#E5E7EB\b", r"\1var(--border)"),
]
for path in files:
    text = open(path, encoding="utf-8", newline="").read()
    for pattern, repl in rules:
        text = re.sub(pattern, repl, text, flags=re.I)
    open(path, "w", encoding="utf-8", newline="").write(text)
print("done")