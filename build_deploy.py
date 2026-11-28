# -*- coding: utf-8 -*-
"""
打包「单文件自包含」版本：dist/index.html

为什么需要：
  线上（Fly / Render 等）如果仓库里没有带上 assets/ 目录，贴图和 .glb 模型会全部 404，
  表现为「建模加载失败、退回程序化方块人」。本脚本把需要的资源全部内嵌进 index.html，
  这样只上传一个 index.html 就能跑，既不怕资源漏传，也支持双击 file:// 打开。

做法：
  - 贴图（asphalt / container / concrete）压到 512px、JPEG 质量 82~85，转 data URI
  - man.glb（Quaternius 角色，含 Idle/Walk/Run/Death）转 data URI
  - gun.glb（AK-47，meshopt+webp）转 data URI
  - map.obj 转 data URI（只有「同源校验」用，避免离线时控制台报错）

源文件 index.html 保持「外链 assets/」不变；本脚本只读取它，然后输出到 dist/index.html。
可重复运行（幂等）。
"""

import base64
import io
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "index.html")
ASSETS = os.path.join(HERE, "assets")
OUT_DIR = os.path.join(HERE, "dist")
OUT = os.path.join(OUT_DIR, "index.html")

TEX_SUFFIXES = ["_diff.jpg", "_nor.jpg", "_rough.jpg"]
TEX_KINDS = ["asphalt", "container", "concrete"]
TEX_MAX = 512


def data_uri_jpeg(path, quality):
    im = Image.open(path).convert("RGB")
    if max(im.size) > TEX_MAX:
        r = TEX_MAX / max(im.size)
        im = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    b = buf.getvalue()
    return "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii"), len(b)


def data_uri_file(path, mime):
    b = open(path, "rb").read()
    return "data:%s;base64,%s" % (mime, base64.b64encode(b).decode("ascii")), len(b)


def main():
    if not os.path.exists(SRC):
        sys.exit("找不到 index.html：%s" % SRC)

    html = open(SRC, encoding="utf-8").read()

    # ---------- 1. 贴图 ----------
    tex = {}
    raw_total = 0
    new_total = 0
    for kind in TEX_KINDS:
        for suf in TEX_SUFFIXES:
            p = os.path.join(ASSETS, kind + suf)
            if not os.path.exists(p):
                print("  ! 缺少贴图，跳过：%s" % p)
                continue
            q = 85 if "_nor" in suf else 82
            uri, n = data_uri_jpeg(p, q)
            tex[kind + suf] = uri
            raw_total += os.path.getsize(p)
            new_total += n
    print("贴图：%d 张，%.1f MB -> %.0f KB" % (len(tex), raw_total / 1048576, new_total / 1024))

    # ---------- 2. 模型 / map.obj ----------
    man_p = os.path.join(ASSETS, "man.glb")
    gun_p = os.path.join(ASSETS, "gun.glb")
    obj_p = os.path.join(HERE, "map.obj")
    man_uri, man_n = data_uri_file(man_p, "model/gltf-binary")
    gun_uri, gun_n = data_uri_file(gun_p, "model/gltf-binary")
    obj_uri, obj_n = data_uri_file(obj_p, "text/plain")
    print("man.glb %.0f KB | gun.glb %.0f KB | map.obj %.0f KB" % (man_n / 1024, gun_n / 1024, obj_n / 1024))

    # ---------- 3. 生成内嵌资源脚本 ----------
    lines = ['<script id="inline-assets">',
             '/* 由 build_deploy.py 自动生成：资源全部内嵌，不依赖 assets/ 目录 */',
             'window.TEX_DATA = {']
    for k in tex:
        lines.append('  %s: "%s",' % (repr(k), tex[k]))
    lines.append('};')
    lines.append('window.MODEL_MAN = "%s";' % man_uri)
    lines.append('window.MODEL_GUN = "%s";' % gun_uri)
    lines.append('window.MAP_OBJ_URI = "%s";' % obj_uri)
    lines.append('</script>')
    inline = "\n".join(lines)

    # ---------- 4. 打补丁 ----------
    def sub_once(pattern, repl, text, label):
        new, n = re.subn(pattern, repl, text, count=1)
        if n == 0:
            print("  ! 未匹配到：%s" % label)
        return new

    # 4.1 在 importmap 之前插入内嵌资源（保证模块脚本运行前已就绪）
    html = sub_once(r'(<script type="importmap">)',
                    lambda m: inline + "\n" + m.group(1),
                    html, "importmap 插入点")

    # 4.2 贴图优先用内嵌 data URI
    html = sub_once(
        r"const grab = \(suffix, key, srgb\) => TEXL\.load\(base \+ suffix, \(t\) => \{",
        "const grab = (suffix, key, srgb) => TEXL.load("
        "((window.TEX_DATA && window.TEX_DATA[kind + suffix]) ? window.TEX_DATA[kind + suffix] : (base + suffix)), (t) => {",
        html, "loadPBR grab")

    # 4.3 模型优先用内嵌 data URI
    html = sub_once(
        r"loader\.load\('assets/gun\.glb', onLoad, undefined, onErr\);",
        "loader.load(window.MODEL_GUN || 'assets/gun.glb', onLoad, undefined, onErr);",
        html, "gun.glb 加载")
    html = sub_once(
        r"loader\.load\('assets/man\.glb', onLoad, undefined, onErr\);",
        "loader.load(window.MODEL_MAN || 'assets/man.glb', onLoad, undefined, onErr);",
        html, "man.glb 加载")

    # 4.4 map.obj 同源校验也走内嵌
    html = sub_once(r"fetch\('map\.obj', \{ cache:'no-cache' \}\)",
                    "fetch(window.MAP_OBJ_URI || 'map.obj', { cache:'no-cache' })",
                    html, "map.obj 校验")

    # ---------- 5. 输出 ----------
    os.makedirs(OUT_DIR, exist_ok=True)
    open(OUT, "w", encoding="utf-8", newline="\n").write(html)
    print("\n输出：%s" % OUT)
    print("体积：%.2f MB（源文件 %.2f MB）" % (os.path.getsize(OUT) / 1048576, os.path.getsize(SRC) / 1048576))


if __name__ == "__main__":
    main()