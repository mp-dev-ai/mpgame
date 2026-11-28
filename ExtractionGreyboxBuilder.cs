// 搜打撤灰盒地图 · Unity Editor 场景生成脚本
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
        new B("Ground", 0f, 0f, 600f, 600f, -0.5f, 0f, "M_Ground", "Ground"),
        new B("Spawn_Pad", 0f, -216f, 18f, 18f, 0f, 0.4f, "M_Spawn", "Spawn"),
        new B("Spawn_Marker", 0f, -216f, 2.4f, 2.4f, 0f, 5f, "M_Spawn", "Spawn"),
        new B("ExtractA_Pad", -196f, -132f, 24f, 24f, 0f, 0.4f, "M_Extract", "ExtractA"),
        new B("ExtractA_Marker", -196f, -132f, 2.8f, 2.8f, 0f, 6f, "M_Extract", "ExtractA"),
        new B("ExtractB_WallN", 168f, 183f, 32f, 2f, 0f, 3f, "M_Extract", "ExtractB"),
        new B("ExtractB_WallE", 183f, 168f, 2f, 32f, 0f, 3f, "M_Extract", "ExtractB"),
        new B("ExtractB_WallW", 153f, 168f, 2f, 32f, 0f, 3f, "M_Extract", "ExtractB"),
        new B("ExtractB_Pad", 168f, 168f, 24f, 24f, 0f, 0.4f, "M_Extract", "ExtractB"),
        new B("ExtractB_Marker", 168f, 168f, 2.8f, 2.8f, 0f, 6f, "M_Extract", "ExtractB"),
        new B("ExtractB_Point5s", 168f, 168f, 10f, 10f, 0.4f, 0.7f, "M_Extract", "ExtractB"),
        new B("Overlook_S", 168f, 119f, 20f, 2f, 0f, 14f, "M_Mid", "Overlook"),
        new B("Overlook_E", 177f, 128f, 2f, 20f, 0f, 14f, "M_Mid", "Overlook"),
        new B("Overlook_W", 159f, 128f, 2f, 20f, 0f, 14f, "M_Mid", "Overlook"),
        new B("Overlook_N_Low", 168f, 137f, 20f, 2f, 0f, 9f, "M_Mid", "Overlook"),
        new B("Overlook_N_High", 168f, 137f, 20f, 2f, 11f, 14f, "M_Mid", "Overlook"),
        new B("RouteOverwatch_N", 116f, 201f, 20f, 2f, 0f, 13f, "M_Mid", "RouteOverwatch"),
        new B("RouteOverwatch_W", 107f, 192f, 2f, 20f, 0f, 13f, "M_Mid", "RouteOverwatch"),
        new B("RouteOverwatch_E_Low", 125f, 192f, 2f, 20f, 0f, 8f, "M_Mid", "RouteOverwatch"),
        new B("RouteOverwatch_E_High", 125f, 192f, 2f, 20f, 10f, 13f, "M_Mid", "RouteOverwatch"),
        new B("RouteOverwatch_S_Low", 116f, 183f, 20f, 2f, 0f, 8f, "M_Mid", "RouteOverwatch"),
        new B("RouteOverwatch_S_High", 116f, 183f, 20f, 2f, 10f, 13f, "M_Mid", "RouteOverwatch"),
        new B("MidBldg0_N0", 85.5f, 17f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg0_N1", 106.5f, 17f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg0_S0", 96f, -17f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg0_E0", 113f, 0f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg0_W0", 79f, -10.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg0_W1", 79f, 10.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_N0", 57.382f, 84.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_N1", 78.382f, 84.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_S0", 67.882f, 50.882f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_E0", 84.882f, 67.882f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_W0", 50.882f, 57.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg1_W1", 50.882f, 78.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_N0", 0f, 113f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_S0", -10.5f, 79f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_S1", 10.5f, 79f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_E0", 17f, 96f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_W0", -17f, 85.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg2_W1", -17f, 106.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_N0", -67.882f, 84.882f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_S0", -78.382f, 50.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_S1", -57.382f, 50.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_E0", -50.882f, 67.882f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_W0", -84.882f, 57.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg3_W1", -84.882f, 78.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_N0", -96f, 17f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_S0", -106.5f, -17f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_S1", -85.5f, -17f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_E0", -79f, -10.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_E1", -79f, 10.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg4_W0", -113f, 0f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_N0", -67.882f, -50.882f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_S0", -78.382f, -84.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_S1", -57.382f, -84.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_E0", -50.882f, -78.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_E1", -50.882f, -57.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg5_W0", -84.882f, -67.882f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_N0", -10.5f, -79f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_N1", 10.5f, -79f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_S0", -0f, -113f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_E0", 17f, -106.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_E1", 17f, -85.5f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg6_W0", -17f, -96f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_N0", 57.382f, -50.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_N1", 78.382f, -50.882f, 15f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_S0", 67.882f, -84.882f, 36f, 2f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_E0", 84.882f, -78.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_E1", 84.882f, -57.382f, 2f, 15f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidBldg7_W0", 50.882f, -67.882f, 2f, 36f, 0f, 6f, "M_Mid", "MidRing"),
        new B("MidCourtCover0", 29.826f, 42.596f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidCourtCover1", -17.785f, 48.864f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidCourtCover2", -50.228f, 13.459f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidCourtCover3", -42.596f, -29.826f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidCourtCover4", -4.532f, -51.802f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidCourtCover5", 29.826f, -42.596f, 9f, 6f, 0f, 1.8f, "M_Mid", "MidRing"),
        new B("MidOuterBlock0", 118.401f, 43.095f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("MidOuterBlock1", 43.095f, 118.401f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("MidOuterBlock2", -80.991f, 96.522f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("MidOuterBlock3", -118.401f, -43.095f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("MidOuterBlock4", -43.095f, -118.401f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("MidOuterBlock5", 96.522f, -80.991f, 10f, 8f, 0f, 2.2f, "M_Mid", "MidRing"),
        new B("InnerRoom_N0", 0f, 23f, 48f, 2f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_S0", -13.5f, -23f, 21f, 2f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_S1", 13.5f, -23f, 21f, 2f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_E0", 23f, 0f, 2f, 48f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_W0", -23f, -13.5f, 2f, 21f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_W1", -23f, 13.5f, 2f, 21f, 0f, 4f, "M_Inner", "InnerRing"),
        new B("InnerRoom_Roof", 0f, 0f, 48f, 48f, 4f, 4.6f, "M_Inner", "InnerRing"),
        new B("HighValue_Target", 0f, 0f, 5.2f, 5.2f, 0f, 2.6f, "M_Target", "InnerRing"),
        new B("OuterCover0", -183.911f, -22.22f, 6.349f, 5.703f, 0f, 1.842f, "M_Outer", "OuterRing"),
        new B("OuterCover1", 32.135f, 155.317f, 7.736f, 10.818f, 0f, 1.394f, "M_Outer", "OuterRing"),
        new B("OuterCover2", -52.514f, 164.949f, 4.93f, 6.767f, 0f, 1.241f, "M_Outer", "OuterRing"),
        new B("OuterCover3", -64.383f, -162.129f, 6.949f, 10.208f, 0f, 1.212f, "M_Outer", "OuterRing"),
        new B("OuterCover4", 173.704f, 61.807f, 7.372f, 4.352f, 0f, 1.314f, "M_Outer", "OuterRing"),
        new B("OuterCover5", -210.459f, 55.423f, 11.891f, 6.182f, 0f, 1.002f, "M_Outer", "OuterRing"),
        new B("OuterCover6", 193.535f, -33.26f, 4.312f, 6.459f, 0f, 1.122f, "M_Outer", "OuterRing"),
        new B("OuterCover7", 71.801f, -145.574f, 5.234f, 10.311f, 0f, 1.202f, "M_Outer", "OuterRing"),
        new B("OuterCover8", 152.224f, 45.615f, 10.25f, 6.069f, 0f, 1.045f, "M_Outer", "OuterRing"),
        new B("OuterCover9", 184.602f, -97.517f, 4.47f, 6.2f, 0f, 1.589f, "M_Outer", "OuterRing"),
        new B("OuterCover10", 189.269f, 65.591f, 8.412f, 5.083f, 0f, 1.813f, "M_Outer", "OuterRing"),
        new B("OuterCover11", 74.821f, 128.506f, 4.102f, 8.324f, 0f, 1.396f, "M_Outer", "OuterRing"),
        new B("OuterCover12", 206.559f, -91.783f, 8.03f, 8.472f, 0f, 1.193f, "M_Outer", "OuterRing"),
        new B("OuterCover13", 190.948f, -29.956f, 6.941f, 7.572f, 0f, 1.199f, "M_Outer", "OuterRing"),
        new B("OuterCover14", 115.601f, -179.214f, 11.042f, 9.983f, 0f, 1.252f, "M_Outer", "OuterRing"),
        new B("OuterCover15", 175.889f, -137.791f, 9.18f, 6.796f, 0f, 1.327f, "M_Outer", "OuterRing"),
        new B("OuterCover16", -57.022f, 175.627f, 11.563f, 9.386f, 0f, 1.248f, "M_Outer", "OuterRing"),
        new B("OuterCover17", -50.987f, -160.055f, 10.467f, 6.772f, 0f, 1.497f, "M_Outer", "OuterRing"),
        new B("OuterCover18", -151.419f, -1.293f, 5.729f, 8.015f, 0f, 1.366f, "M_Outer", "OuterRing"),
        new B("OuterCover19", 78.505f, -127.974f, 9.779f, 9.291f, 0f, 1.412f, "M_Outer", "OuterRing"),
        new B("OuterCover20", -151.225f, -46.705f, 6.546f, 9.979f, 0f, 1.17f, "M_Outer", "OuterRing"),
        new B("OuterCover21", -94.168f, -174.171f, 4.246f, 6.183f, 0f, 1.379f, "M_Outer", "OuterRing"),
        new B("OuterCover22", 16.482f, 158.131f, 8.61f, 9.18f, 0f, 1.503f, "M_Outer", "OuterRing"),
        new B("OuterCover23", -144.027f, -129.605f, 9.091f, 8.09f, 0f, 1.103f, "M_Outer", "OuterRing"),
        new B("OuterCover24", 54.051f, -157.184f, 8.59f, 7.984f, 0f, 1.411f, "M_Outer", "OuterRing"),
        new B("OuterCover25", -196.118f, 50.118f, 7.446f, 11.6f, 0f, 2.039f, "M_Outer", "OuterRing"),
        new B("OuterCover26", 132.653f, -77.272f, 8.099f, 5.589f, 0f, 1.367f, "M_Outer", "OuterRing"),
        new B("OuterCover27", 205.23f, -25.724f, 6.519f, 8.477f, 0f, 1.406f, "M_Outer", "OuterRing"),
        new B("OuterCover28", 156.407f, -95.334f, 6.083f, 5.137f, 0f, 1.33f, "M_Outer", "OuterRing"),
        new B("OuterCover29", 151.79f, -36.168f, 7.591f, 8.224f, 0f, 1.589f, "M_Outer", "OuterRing"),
        new B("OuterCover30", -50.757f, 141.873f, 10.271f, 10.458f, 0f, 1.418f, "M_Outer", "OuterRing"),
        new B("OuterCover31", -119.633f, -191.417f, 11.751f, 11.453f, 0f, 1.303f, "M_Outer", "OuterRing"),
        new B("OuterCover32", 196.144f, -15.853f, 7.902f, 9.633f, 0f, 1.056f, "M_Outer", "OuterRing"),
        new B("OuterCover33", -61.874f, -197.103f, 6.069f, 11.713f, 0f, 1.252f, "M_Outer", "OuterRing"),
        new B("OuterCover34", -127.24f, 191.344f, 6.172f, 7.824f, 0f, 1.204f, "M_Outer", "OuterRing"),
        new B("OuterCover35", -51.234f, -188.528f, 6.973f, 9.507f, 0f, 1.459f, "M_Outer", "OuterRing"),
        new B("OuterCover36", -152.631f, 90.719f, 6.691f, 7.116f, 0f, 1.188f, "M_Outer", "OuterRing"),
        new B("OuterCover37", 167.75f, 8.549f, 8.992f, 10.79f, 0f, 1.415f, "M_Outer", "OuterRing"),
        new B("OuterCover38", 148.738f, -82.679f, 9.513f, 7.197f, 0f, 1.192f, "M_Outer", "OuterRing"),
        new B("OuterCover39", 203.12f, -52.316f, 10.127f, 10.166f, 0f, 1.533f, "M_Outer", "OuterRing"),
        new B("OuterCover40", 84.218f, -195.469f, 10.957f, 5.097f, 0f, 1.457f, "M_Outer", "OuterRing"),
        new B("OuterCover41", 93.859f, -183.429f, 11.644f, 6.341f, 0f, 1.148f, "M_Outer", "OuterRing"),
        new B("OuterCover42", 0.475f, 167.328f, 4.64f, 4.679f, 0f, 1.182f, "M_Outer", "OuterRing"),
        new B("OuterCover43", -143.482f, 69.037f, 6.531f, 7.344f, 0f, 2.123f, "M_Outer", "OuterRing"),
        new B("OuterCover44", 74.79f, 150.596f, 5.409f, 8.259f, 0f, 1.226f, "M_Outer", "OuterRing"),
        new B("OuterCover45", 119.296f, 90.108f, 6.327f, 11.816f, 0f, 1.503f, "M_Outer", "OuterRing"),
        new B("OuterCover46", 150.09f, 10.529f, 9.302f, 10.454f, 0f, 1.383f, "M_Outer", "OuterRing"),
        new B("OuterCover47", -219.278f, 47.332f, 10.7f, 10.261f, 0f, 1.358f, "M_Outer", "OuterRing"),
        new B("OuterCover48", 176.329f, 35.751f, 5.564f, 5.86f, 0f, 1.096f, "M_Outer", "OuterRing"),
        new B("OuterCover49", -60.537f, -180.121f, 5.261f, 6.557f, 0f, 2.059f, "M_Outer", "OuterRing"),
        new B("OuterCover50", -76.364f, -142.437f, 4.735f, 10.629f, 0f, 1.524f, "M_Outer", "OuterRing"),
        new B("OuterCover51", 206.454f, -77.357f, 8.179f, 11.819f, 0f, 1.902f, "M_Outer", "OuterRing"),
        new B("OuterCover52", -200.284f, -29.419f, 10.447f, 6.981f, 0f, 1.141f, "M_Outer", "OuterRing"),
        new B("OuterCover53", -155.084f, -48.064f, 11.878f, 8.894f, 0f, 1.029f, "M_Outer", "OuterRing"),
        new B("OuterCover54", -41.617f, 181.225f, 5.302f, 8.79f, 0f, 1.157f, "M_Outer", "OuterRing"),
        new B("OuterCover55", -105.403f, -109.499f, 9.329f, 6.954f, 0f, 1.524f, "M_Outer", "OuterRing"),
    };

    static readonly Dictionary<string, Color> Colors = new Dictionary<string, Color>
    {
        { "M_Ground", new Color(0.22f, 0.22f, 0.24f) },
        { "M_Outer", new Color(0.16f, 0.62f, 0.26f) },
        { "M_Mid", new Color(0.9f, 0.76f, 0.14f) },
        { "M_Inner", new Color(0.82f, 0.18f, 0.16f) },
        { "M_Extract", new Color(0.16f, 0.42f, 0.92f) },
        { "M_Target", new Color(1f, 0.52f, 0.05f) },
        { "M_Spawn", new Color(0.95f, 0.95f, 0.95f) },
    };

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
