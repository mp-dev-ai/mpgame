# -*- coding: utf-8 -*-
"""
中型搜打撤灰盒地图生成器
================================
一份几何数据 -> 同时产出：
  1) map.obj + map.mtl   （Unity 可直接导入的 Mesh，含材质颜色）
  2) ExtractionGreyboxBuilder.cs （Unity Editor 脚本，在场景中一键生成预制体布局）

坐标约定：
  - Y 轴向上，y=0 为地面平面。
  - 盒体以“地面角点”方式定义：cx/cz 为中心，y0~y1 为底部/顶部高度。
  - 环形分区围绕原点 (0,0)：外圈 绿 / 中圈 黄 / 内圈 红 / 撤离点 蓝。
"""

import math
import random

random.seed(20261120)

# ----------------------------------------------------------------------------
# 全局缩放（重生成 map.obj / map.mtl / Unity 脚本 / 网页几何 时统一生效）
#   SCALE_XZ = 2.0 -> 地图水平直径由 ~240m 放大到 ~480m
#   SCALE_Y  = 1.0 -> 高度保持不变，以保留"外圈开阔低掩体"的设计手感
# ----------------------------------------------------------------------------
SCALE_XZ = 2.0
SCALE_Y = 1.0

# ----------------------------------------------------------------------------
# 数据容器
# ----------------------------------------------------------------------------
boxes = []  # list[dict]


def box(name, cx, cz, sx, sz, y0, y1, mat, group):
    boxes.append(dict(name=name,
                      cx=cx * SCALE_XZ, cz=cz * SCALE_XZ,
                      sx=sx * SCALE_XZ, sz=sz * SCALE_XZ,
                      y0=y0 * SCALE_Y, y1=y1 * SCALE_Y,
                      mat=mat, group=group))


# 材质：键 -> (R,G,B) 线性空间近似值
MATS = [
    ("M_Ground",  (0.22, 0.22, 0.24)),   # 地面 深灰
    ("M_Outer",   (0.16, 0.62, 0.26)),   # 外圈 绿
    ("M_Mid",     (0.90, 0.76, 0.14)),   # 中圈 黄
    ("M_Inner",   (0.82, 0.18, 0.16)),   # 内圈 红
    ("M_Extract", (0.16, 0.42, 0.92)),   # 撤离点 蓝
    ("M_Target",  (1.00, 0.52, 0.05)),   # 高价值目标 橙（独立高亮，便于识别）
    ("M_Spawn",   (0.95, 0.95, 0.95)),   # 出生点 白（标记用）
]


# ----------------------------------------------------------------------------
# 几何工具
# ----------------------------------------------------------------------------
def split_span(lo, hi, gaps):
    """在 [lo,hi] 上挖掉若干 gap，返回剩余区段。"""
    segs = []
    cur = lo
    valid = []
    for (g0, g1) in gaps:
        a, b = max(lo, g0), min(hi, g1)
        if b > a:
            valid.append((a, b))
    valid.sort()
    for (a, b) in valid:
        if a > cur:
            segs.append((cur, a))
        cur = max(cur, b)
    if cur < hi:
        segs.append((cur, hi))
    return [(a, b) for (a, b) in segs if b - a > 0.05]


def hollow_square(prefix, cx, cz, half, t, h, mat, group, doors=None, y0=0.0):
    """带门洞的方形房间：四面墙 + 每面可有若干门洞。doors: {'N':[(offset,width)...], ...}"""
    doors = doors or {}

    def emit(side, gaps):
        pairs = [(c - w / 2.0, c + w / 2.0) for (c, w) in gaps]
        if side in ('N', 'S'):
            z = cz + (half - t / 2.0) if side == 'N' else cz - (half - t / 2.0)
            segs = split_span(-half, half, pairs)
            for i, (a, b) in enumerate(segs):
                box("%s_%s%d" % (prefix, side, i), cx + (a + b) / 2.0, z, (b - a), t, y0, y0 + h, mat, group)
        else:
            x = cx + (half - t / 2.0) if side == 'E' else cx - (half - t / 2.0)
            segs = split_span(-half, half, pairs)
            for i, (a, b) in enumerate(segs):
                box("%s_%s%d" % (prefix, side, i), x, cz + (a + b) / 2.0, t, (b - a), y0, y0 + h, mat, group)

    emit('N', doors.get('N', []))
    emit('S', doors.get('S', []))
    emit('E', doors.get('E', []))
    emit('W', doors.get('W', []))


# ----------------------------------------------------------------------------
# 1) 地面
# ----------------------------------------------------------------------------
box("Ground", 0, 0, 300, 300, -0.5, 0.0, "M_Ground", "Ground")

# ----------------------------------------------------------------------------
# 2) 出生点（南侧外圈）  (0, -108)
# ----------------------------------------------------------------------------
SPAWN = (0.0, -108.0)
box("Spawn_Pad", SPAWN[0], SPAWN[1], 9, 9, 0, 0.4, "M_Spawn", "Spawn")
box("Spawn_Marker", SPAWN[0], SPAWN[1], 1.2, 1.2, 0, 5.0, "M_Spawn", "Spawn")

# ----------------------------------------------------------------------------
# 3) 撤离点 A（外圈西侧边缘）  (-98, -66)  直行可达，无强制暴露段
# ----------------------------------------------------------------------------
EXA = (-98.0, -66.0)
box("ExtractA_Pad", EXA[0], EXA[1], 12, 12, 0, 0.4, "M_Extract", "ExtractA")
box("ExtractA_Marker", EXA[0], EXA[1], 1.4, 1.4, 0, 6.0, "M_Extract", "ExtractA")

# ----------------------------------------------------------------------------
# 4) 撤离点 B（靠近内圈东侧）  (28, 0)
#    三面矮墙围合，东侧整面敞开 = 可被外部俯瞰的“开口”
#    激活规则：区域内停留 5 秒（由玩法脚本实现，几何上留出 5s 标记柱）
# ----------------------------------------------------------------------------
EXB = (84.0, 84.0)   # 地图最东北角（右上角）
hb, tb, wh = 8.0, 1.0, 3.0
box("ExtractB_WallN", EXB[0], EXB[1] + hb - tb / 2.0, 2 * hb, tb, 0, wh, "M_Extract", "ExtractB")
box("ExtractB_WallE", EXB[0] + hb - tb / 2.0, EXB[1], tb, 2 * hb, 0, wh, "M_Extract", "ExtractB")
box("ExtractB_WallW", EXB[0] - hb + tb / 2.0, EXB[1], tb, 2 * hb, 0, wh, "M_Extract", "ExtractB")
# 南侧不建墙 -> 开口（朝向地图内侧 / 玩家来向，可被俯瞰）
box("ExtractB_Pad", EXB[0], EXB[1], 12, 12, 0, 0.4, "M_Extract", "ExtractB")
box("ExtractB_Marker", EXB[0], EXB[1], 1.4, 1.4, 0, 6.0, "M_Extract", "ExtractB")
# 5 秒激活点位（视觉锚点，正方形基座）
box("ExtractB_Point5s", EXB[0], EXB[1], 5.0, 5.0, 0.4, 0.7, "M_Extract", "ExtractB")

# ----------------------------------------------------------------------------
# 5) 俯瞰高台（B 点东侧，朝西开窗）  (64, 0)
#    E/N/S 满墙，W 墙上下分段 -> 6~8m 高处的窗口正对 B，形成外部俯瞰开口
# ----------------------------------------------------------------------------
TX, TZ = 84.0, 64.0   # B 点正南 20m；朝北开窗，正对 B 的南侧开口
TH, TT, THH = 5.0, 1.0, 14.0
box("Overlook_S", TX, TZ - TH + TT / 2.0, 2 * TH, TT, 0, THH, "M_Mid", "Overlook")
box("Overlook_E", TX + TH - TT / 2.0, TZ, TT, 2 * TH, 0, THH, "M_Mid", "Overlook")
box("Overlook_W", TX - TH + TT / 2.0, TZ, TT, 2 * TH, 0, THH, "M_Mid", "Overlook")
box("Overlook_N_Low", TX, TZ + TH - TT / 2.0, 2 * TH, TT, 0, 9.0, "M_Mid", "Overlook")
box("Overlook_N_High", TX, TZ + TH - TT / 2.0, 2 * TH, TT, 11.0, THH, "M_Mid", "Overlook")

# 路线俯瞰（中圈->B 的开阔走廊西北侧），朝东/南开窗 -> 玩家穿越外圈时被俯瞰
RX, RZ = 58.0, 96.0
RH, RT, RHH = 5.0, 1.0, 13.0
box("RouteOverwatch_N", RX, RZ + RH - RT / 2.0, 2 * RH, RT, 0, RHH, "M_Mid", "RouteOverwatch")
box("RouteOverwatch_W", RX - RH + RT / 2.0, RZ, RT, 2 * RH, 0, RHH, "M_Mid", "RouteOverwatch")
box("RouteOverwatch_E_Low", RX + RH - RT / 2.0, RZ, RT, 2 * RH, 0, 8.0, "M_Mid", "RouteOverwatch")
box("RouteOverwatch_E_High", RX + RH - RT / 2.0, RZ, RT, 2 * RH, 10.0, RHH, "M_Mid", "RouteOverwatch")
box("RouteOverwatch_S_Low", RX, RZ - RH + RT / 2.0, 2 * RH, RT, 0, 8.0, "M_Mid", "RouteOverwatch")
box("RouteOverwatch_S_High", RX, RZ - RH + RT / 2.0, 2 * RH, RT, 10.0, RHH, "M_Mid", "RouteOverwatch")

# ----------------------------------------------------------------------------
# 6) 中圈：带门洞的建筑群（8 栋，环形分布，半径 48）
#    每栋 = 带 2 个门洞的方形建筑（朝向圆心的内墙 1 门 + 相邻墙 1 门 = 可穿行）
# ----------------------------------------------------------------------------
N_BLDG = 8
R_BLDG = 48.0
PERP = {'N': 'E', 'E': 'S', 'S': 'W', 'W': 'N'}
building_centers = []
for i in range(N_BLDG):
    ang = math.radians(i * 360.0 / N_BLDG)
    cx, cz = R_BLDG * math.cos(ang), R_BLDG * math.sin(ang)
    building_centers.append((cx, cz))
    if abs(cx) >= abs(cz):
        in_side = 'W' if cx > 0 else 'E'
    else:
        in_side = 'S' if cz > 0 else 'N'
    doors = {in_side: [(0.0, 3.0)], PERP[in_side]: [(0.0, 3.0)]}
    hollow_square("MidBldg%d" % i, cx, cz, 9.0, 1.0, 6.0, "M_Mid", "MidRing", doors)

# 中圈内街矮掩体（黄）——不落在 B 点方向
for k, ang_deg in enumerate([55, 110, 165, 215, 265, 305]):
    a = math.radians(ang_deg)
    cx, cz = 26.0 * math.cos(a), 26.0 * math.sin(a)
    box("MidCourtCover%d" % k, cx, cz, 4.5, 3.0, 0, 1.8, "M_Mid", "MidRing")

# 中圈外沿散块（黄）
for k, ang_deg in enumerate([20, 70, 130, 200, 250, 320]):
    a = math.radians(ang_deg)
    cx, cz = 63.0 * math.cos(a), 63.0 * math.sin(a)
    box("MidOuterBlock%d" % k, cx, cz, 5.0, 4.0, 0, 2.2, "M_Mid", "MidRing")

# ----------------------------------------------------------------------------
# 7) 内圈：封闭小房间（红）+ 高价值目标方块
#    四面墙围合，南墙 / 西墙各留 1 个 3m 门洞（=2 条进入路线，均可原路回撤）
# ----------------------------------------------------------------------------
hollow_square("InnerRoom", 0.0, 0.0, 12.0, 1.0, 4.0, "M_Inner", "InnerRing",
              doors={'S': [(0.0, 3.0)], 'W': [(0.0, 3.0)]})
box("InnerRoom_Roof", 0.0, 0.0, 24, 24, 4.0, 4.6, "M_Inner", "InnerRing")   # 顶盖 -> 封闭
box("HighValue_Target", 0.0, 0.0, 2.6, 2.6, 0, 2.6, "M_Target", "InnerRing")  # 目标方块

# ----------------------------------------------------------------------------
# 8) 外圈：开阔低掩体（绿），环带 74~116
#    避开出生点 / A / B 三个特殊区域
# ----------------------------------------------------------------------------
SPECIAL = [(SPAWN[0], SPAWN[1], 15.0), (EXA[0], EXA[1], 15.0), (EXB[0], EXB[1], 22.0),
           (TX, TZ, 16.0), (RX, RZ, 16.0)]
placed, attempts = 0, 0
while placed < 56 and attempts < 8000:
    attempts += 1
    r = random.uniform(74.0, 116.0)
    a = random.uniform(0, 2 * math.pi)
    x, z = r * math.cos(a), r * math.sin(a)
    if any((x - sx) ** 2 + (z - sz) ** 2 < rad ** 2 for (sx, sz, rad) in SPECIAL):
        continue
    sx = random.uniform(2.0, 6.0)
    sz = random.uniform(2.0, 6.0)
    h = random.uniform(1.8, 2.2) if random.random() < 0.15 else random.uniform(1.0, 1.6)
    box("OuterCover%d" % placed, x, z, sx, sz, 0, h, "M_Outer", "OuterRing")
    placed += 1

# ============================================================================
# 输出 1：OBJ + MTL
# ============================================================================
import os

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def write_mtl(path):
    lines = ["# 搜打撤灰盒地图 材质库", ""]
    for name, (r, g, b) in MATS:
        lines += [
            "newmtl %s" % name,
            "Ka 0.200 0.200 0.200",
            "Kd %.4f %.4f %.4f" % (r, g, b),
            "Ks 0.000 0.000 0.000",
            "d 1.0",
            "illum 1",
            "",
        ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_obj(path, mtl_name):
    L = []
    L.append("# 搜打撤灰盒地图 - 中型 (约240m 直径)")
    L.append("# 坐标: Y 向上, y=0 为地面平面; 单位: 米")
    L.append("# 分区: 绿=外圈 / 黄=中圈 / 红=内圈 / 蓝=撤离点 / 橙=目标 / 白=出生点")
    L.append("mtllib %s" % mtl_name)
    L.append("")
    vbase = 1
    cur_group = None
    cur_mat = None
    for b in boxes:
        if b["group"] != cur_group:
            cur_group = b["group"]
            L.append("g %s" % cur_group)
        if b["mat"] != cur_mat:
            cur_mat = b["mat"]
            L.append("usemtl %s" % cur_mat)
        cx, cz, sx, sz, y0, y1 = b["cx"], b["cz"], b["sx"], b["sz"], b["y0"], b["y1"]
        x1, x2 = cx - sx / 2.0, cx + sx / 2.0
        z1, z2 = cz - sz / 2.0, cz + sz / 2.0
        verts = [
            (x1, y0, z1), (x2, y0, z1), (x2, y0, z2), (x1, y0, z2),
            (x1, y1, z1), (x2, y1, z1), (x2, y1, z2), (x1, y1, z2),
        ]
        for (vx, vy, vz) in verts:
            L.append("v %.4f %.4f %.4f" % (vx, vy, vz))
        # 以 quad 输出（导入器自动三角化）
        quads = [
            (1, 4, 3, 2),  # 底 -Y
            (5, 6, 7, 8),  # 顶 +Y
            (1, 2, 6, 5),  # 前 -Z
            (3, 4, 8, 7),  # 后 +Z
            (4, 1, 5, 8),  # 左 -X
            (2, 3, 7, 6),  # 右 +X
        ]
        for (a, bb, c, d) in quads:
            L.append("f %d %d %d %d" % (vbase + a - 1, vbase + bb - 1, vbase + c - 1, vbase + d - 1))
        vbase += 8
        L.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def f3(v):
    return ("%.3f" % v).rstrip("0").rstrip(".") + "f"


def write_cs(path):
    head = '''// 搜打撤灰盒地图 · Unity Editor 场景生成脚本
// ============================================
// 用法：
//   1. 把本文件放到 Unity 工程的 Assets/ 下任意 Editor 目录（路径含 "Editor"）。
//   2. 菜单栏 Tools ► 搜打撤灰盒地图 ► 生成地图
//   3. 场景中会自动创建根对象 "ExtractionGreybox"，按分区生成盒体布局与材质。
// 坐标约定：Y 向上，y=0 为地面平面，单位米。材质按 绿/黄/红/蓝 分区着色。
// 兼容 Built-in / URP / HDRP 渲染管线（自动挑选可用 Shader）。
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class ExtractionGreyboxBuilder
{
    const string RootName    = "ExtractionGreybox";
    const string AssetFolder = "Assets/ExtractionGreybox";
    const string MatFolder   = AssetFolder + "/Materials";

    class B
    {
        public string n, m, g;
        public float cx, cz, sx, sz, y0, y1;
        public B(string n, float cx, float cz, float sx, float sz, float y0, float y1, string m, string g)
        { this.n = n; this.cx = cx; this.cz = cz; this.sx = sx; this.sz = sz; this.y0 = y0; this.y1 = y1; this.m = m; this.g = g; }
    }

    static readonly B[] Boxes = new B[]
    {
'''
    body = []
    for b in boxes:
        body.append('        new B("%s", %s, %s, %s, %s, %s, %s, "%s", "%s"),' % (
            b["name"], f3(b["cx"]), f3(b["cz"]), f3(b["sx"]), f3(b["sz"]),
            f3(b["y0"]), f3(b["y1"]), b["mat"], b["group"]))
    mid = '''    };

    static readonly Dictionary<string, Color> Colors = new Dictionary<string, Color>
    {
'''
    for name, (r, g, b) in MATS:
        mid += '        { "%s", new Color(%sf, %sf, %sf) },\n' % (name, f3(r)[:-1], f3(g)[:-1], f3(b)[:-1])

    tail = '''    };

    [MenuItem("Tools/搜打撤灰盒地图/生成地图")]
    static void Build()
    {
        if (!AssetDatabase.IsValidFolder(AssetFolder))
            AssetDatabase.CreateFolder("Assets", "ExtractionGreybox");
        if (!AssetDatabase.IsValidFolder(MatFolder))
            AssetDatabase.CreateFolder(AssetFolder, "Materials");

        Shader sh = Shader.Find("Universal Render Pipeline/Lit");
        if (sh == null) sh = Shader.Find("Standard");
        if (sh == null) sh = Shader.Find("HDRP/Lit");

        Dictionary<string, Material> mats = new Dictionary<string, Material>();
        foreach (KeyValuePair<string, Color> kv in Colors)
        {
            string matPath = MatFolder + "/" + kv.Key + ".mat";
            Material mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat == null)
            {
                mat = new Material(sh);
                if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", kv.Value);
                if (mat.HasProperty("_Color"))     mat.SetColor("_Color", kv.Value);
                mat.color = kv.Value;
                AssetDatabase.CreateAsset(mat, matPath);
            }
            mats[kv.Key] = mat;
        }
        AssetDatabase.SaveAssets();

        GameObject root = GameObject.Find(RootName);
        if (root == null) root = new GameObject(RootName);
        else ClearChildren(root);

        Dictionary<string, Transform> groups = new Dictionary<string, Transform>();
        foreach (B b in Boxes)
        {
            Transform gp;
            if (!groups.TryGetValue(b.g, out gp))
            {
                GameObject g = new GameObject(b.g);
                g.transform.SetParent(root.transform, false);
                gp = g.transform;
                groups[b.g] = gp;
            }

            GameObject go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = b.n;
            go.transform.SetParent(gp, false);
            go.transform.localPosition = new Vector3(b.cx, (b.y0 + b.y1) * 0.5f, b.cz);
            go.transform.localScale    = new Vector3(b.sx, (b.y1 - b.y0), b.sz);

            MeshRenderer mr = go.GetComponent<MeshRenderer>();
            Material mm;
            if (mr != null && mats.TryGetValue(b.m, out mm)) mr.sharedMaterial = mm;

            GameObjectUtility.SetStaticEditorFlags(go,
                StaticEditorFlags.ContributeGI | StaticEditorFlags.OccluderStatic |
                StaticEditorFlags.OccludeeStatic | StaticEditorFlags.BatchingStatic);
        }

        Debug.Log("[ExtractionGreybox] 已生成 " + Boxes.Length + " 个盒体。");
        Selection.activeGameObject = root;
    }

    [MenuItem("Tools/搜打撤灰盒地图/清除地图")]
    static void ClearMap()
    {
        GameObject root = GameObject.Find(RootName);
        if (root != null) Object.DestroyImmediate(root);
        Debug.Log("[ExtractionGreybox] 已清除场景中的灰盒布局。");
    }

    static void ClearChildren(GameObject go)
    {
        for (int i = go.transform.childCount - 1; i >= 0; i--)
            Object.DestroyImmediate(go.transform.GetChild(i).gameObject);
    }
}
'''
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(body) + "\n" + mid + tail)


write_mtl(os.path.join(OUT_DIR, "map.mtl"))
write_obj(os.path.join(OUT_DIR, "map.obj"), "map.mtl")
write_cs(os.path.join(OUT_DIR, "ExtractionGreyboxBuilder.cs"))

# ----------------------------------------------------------------------------
# 统计
# ----------------------------------------------------------------------------
groups = {}
for b in boxes:
    groups.setdefault(b["group"], []).append(b)
xs = [b["cx"] for b in boxes]
zs = [b["cz"] for b in boxes]
print("box_count =", len(boxes))
for gname in sorted(groups):
    print("  %-12s %d" % (gname, len(groups[gname])))
print("x_range = %.1f ~ %.1f" % (min(xs), max(xs)))
print("z_range = %.1f ~ %.1f" % (min(zs), max(zs)))
print("scale(XZ) =", SCALE_XZ, " scale(Y) =", SCALE_Y)
print("A dist = %.1f m, B dist = %.1f m" % (
    math.hypot(EXA[0] - SPAWN[0], EXA[1] - SPAWN[1]) * SCALE_XZ,
    math.hypot(EXB[0] - SPAWN[0], EXB[1] - SPAWN[1]) * SCALE_XZ))
