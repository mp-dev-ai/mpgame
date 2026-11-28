# -*- coding: utf-8 -*-
"""把 generator.py 里的盒体数据注入 index.html（保证网页几何与 map.obj 完全一致）。
可重复运行：每次都会替换 /*MAP_DATA_START*/ ... /*MAP_DATA_END*/ 之间的内容。"""
import os
import re
import json

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "index.html")

# 运行生成器，拿到 boxes / MATS
ns = {"__file__": os.path.join(HERE, "generator.py"), "__name__": "generator"}
with open(os.path.join(HERE, "generator.py"), encoding="utf-8") as f:
    exec(compile(f.read(), "generator.py", "exec"), ns)
boxes = ns["boxes"]
MATS = ns["MATS"]


def num(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("", "-") else s


rows = []
for b in boxes:
    rows.append('["%s",%s,%s,%s,%s,%s,%s,"%s"]' % (
        b["name"], num(b["cx"]), num(b["cz"]), num(b["sx"]), num(b["sz"]),
        num(b["y0"]), num(b["y1"]), b["mat"]))
data_block = "const MAP = [\n  " + ",\n  ".join(rows) + "\n];"

matcolor = {k: "#%02x%02x%02x" % tuple(int(round(255 * c)) for c in v) for (k, v) in MATS}
matcolor_js = "const MATCOLOR = " + json.dumps(matcolor) + ";"

with open(INDEX, encoding="utf-8") as f:
    html = f.read()

html, n1 = re.subn(r"/\*MAP_DATA_START\*/.*?/\*MAP_DATA_END\*/",
                   "/*MAP_DATA_START*/\n" + data_block + "\n/*MAP_DATA_END*/",
                   html, flags=re.S)
html, n2 = re.subn(r"const MATCOLOR = \{.*?\};", matcolor_js, html, flags=re.S)

with open(INDEX, "w", encoding="utf-8") as f:
    f.write(html)

print("injected boxes:", len(boxes), "| map block replaced:", n1, "| colors replaced:", n2)
print("index.html size:", os.path.getsize(INDEX), "bytes")
