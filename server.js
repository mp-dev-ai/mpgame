/**
 * 搜打撤灰盒地图 · 联机服务端（Node + ws）
 * ============================================================
 *  - 全服同图，单房间，最多 10 人
 *  - 服务端权威：血量 / 背包价值 / 物资箱生成与归属 / 死亡与重生
 *  - 客户端权威：移动、命中判定（服务端做距离 + 朝向校验，挡住明显的假命中）
 *  - 顺带当静态服务器：浏览器直接访问 http://localhost:8080
 *
 * 运行：
 *    npm i ws
 *    node server.js
 *  然后开两个浏览器窗口访问 http://localhost:8080 即可互相打死对方。
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const { WebSocketServer } = require('ws');

const PORT = process.env.PORT || 8080;
const MAX_PLAYERS = 10;          // 单房间上限
const TICK_MS = 50;              // 20 Hz 广播
const LOOT_TARGET = 16;          // 黄区普通物资箱数量（被捡后自动补）
const BIG_TARGET = 2;            // 红区中心"终极物资箱"数量（每个 10000）
const MED_TARGET = 4;            // 黄区医疗包数量
const POISON_R = 44;             // ☢ 辐射毒区半径（地图中心红区）
const POISON_DPS = 5;            // 辐射每秒掉血（无视护甲）
const BIG_VALUE = 10000;         // 终极物资箱价值
const MED_HEAL = 50;             // 医疗包回血
const RESPAWN_MS = 3000;         // 死亡后多久在出生点复活（3 秒重新部署）
const PLAYER_MAX_HP = 100;
const STEP_H = 0.9;              // 与客户端一致的"可跨越高度"

/* ================= 装备预设（服务端权威：伤害 / 护甲 / 射速都由这里说了算） ================= */
const HEAD_MUL = 2;              // 爆头倍率（全装大佬 80×2=160 ⇒ 爆头必杀）
const PRESETS = {
  knife: { id:'knife', name:'跑刀仔',   cost:0,    weapon:'手枪',   dmg:12, auto:false, mag:12, reload:1.1, fireIv:0.30, armor:0,   speed:1.00 },
  std:   { id:'std',   name:'标准兵',   cost:2000, weapon:'步枪',   dmg:25, auto:true,  mag:30, reload:1.6, fireIv:0.11, armor:50,  speed:1.00 },
  heavy: { id:'heavy', name:'全装大佬', cost:8000, weapon:'狙击枪', dmg:80, auto:false, mag:5,  reload:2.2, fireIv:0.55, armor:100, speed:0.88 }
};

/* ================= 1. 静态文件服务 ================= */
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.obj': 'text/plain; charset=utf-8', '.mtl': 'text/plain; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.ico': 'image/x-icon',
  '.css': 'text/css; charset=utf-8',
  '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json', '.bin': 'application/octet-stream',
  '.hdr': 'image/vnd.radiance'
};
const server = http.createServer((req, res) => {
  let url = decodeURIComponent((req.url || '/').split('?')[0]);
  if (url === '/health'){ res.writeHead(200, { 'Content-Type': 'text/plain' }); return res.end('ok'); }   // 云平台健康检查
  if (url === '/') url = '/index.html';
  const file = path.normalize(path.join(__dirname, url));
  if (!file.startsWith(__dirname)) { res.writeHead(403); return res.end('forbidden'); }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); return res.end('404'); }
    res.writeHead(200, { 'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream' });
    res.end(data);
  });
});

/* ================= 2. 从 map.obj 解析碰撞盒（每 8 个 v = 一个盒子） ================= */
function loadBoxes(){
  try {
    const txt = fs.readFileSync(path.join(__dirname, 'map.obj'), 'utf8');
    const v = [];
    for (const line of txt.split(/\r?\n/)){
      if (line[0] === 'v' && line[1] === ' '){
        const p = line.trim().split(/\s+/);
        v.push([+p[1], +p[2], +p[3]]);
      }
    }
    const out = [];
    for (let i = 0; i + 8 <= v.length; i += 8){
      const g = v.slice(i, i + 8);
      const xs = g.map(a => a[0]), ys = g.map(a => a[1]), zs = g.map(a => a[2]);
      out.push({
        x0: Math.min(...xs), x1: Math.max(...xs),
        y0: Math.min(...ys), y1: Math.max(...ys),
        z0: Math.min(...zs), z1: Math.max(...zs)
      });
    }
    return out;
  } catch (e){ console.warn('[warn] 读取 map.obj 失败（将不做落点校验）：', e.message); return []; }
}
/* 红区封锁线（破损混凝土墙）—— 与客户端 dangerRingChunks/dangerRingBoxes 用同一套固定种子算法，
   保证人机与玩家的碰撞一致（不会出现"人机穿墙"）。 */
function dangerRingBoxes(){
  let seed = 5150;
  const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
  const DANGER_R = 50, N = 34, out = [];
  for (let i = 0; i < N; i++){
    const a = (i / N) * Math.PI * 2;
    const rr = DANGER_R + (rnd() - 0.5) * 3;
    const len = 5 + rnd() * 6, h = 2.2 + rnd() * 1.6;
    const ry = -a + Math.PI / 2 + (rnd() - 0.5) * 0.25;
    const tilt = (rnd() - 0.5) * 0.07;
    const drop = (rnd() < 0.3) ? 0.35 : 0;
    const gap = rnd() < 0.22;
    if (gap) continue;
    const x = Math.cos(a) * rr, z = Math.sin(a) * rr;
    const ux = Math.cos(ry), uz = -Math.sin(ry);
    const segs = 5, step = len / segs;
    for (let k = 0; k < segs; k++){
      const t = (k + 0.5) * step - len / 2;
      const bx = x + ux * t, bz = z + uz * t;
      const r = step / 2 + 0.12;
      out.push({ x0: bx - r, x1: bx + r, y0: 0, y1: h - drop, z0: bz - r, z1: bz + r });
    }
  }
  return out;
}
const BOXES = loadBoxes().concat(dangerRingBoxes());
const W = b => b.x1 - b.x0, D = b => b.z1 - b.z0;
const CX = b => (b.x0 + b.x1) / 2, CZ = b => (b.z0 + b.z1) / 2;

const ground = BOXES.slice().sort((a, b) => W(b) * D(b) - W(a) * D(a))[0];
const WORLD_HALF = ground ? (W(ground) + D(ground)) / 4 : 300;

// 出生点：18×18 的出生台，中心偏北 sz/3（与客户端一致）
const spawnPad = BOXES.find(b => Math.abs(W(b) - 18) < 0.6 && Math.abs(D(b) - 18) < 0.6 && b.y1 < 1);
const SPAWN = spawnPad ? { x: CX(spawnPad), z: CZ(spawnPad) + D(spawnPad) / 3 } : { x: 0, z: -210 };

// 撤离圈：24×24 的撤离台，半径 = 边长 * 0.75
const EXTRACTS = BOXES
  .filter(b => Math.abs(W(b) - 24) < 0.6 && Math.abs(D(b) - 24) < 0.6 && b.y1 < 1)
  .map(b => ({ x: CX(b), z: CZ(b), r: W(b) * 0.75 }));

/* ================= 3. 物资箱（服务端统一生成） ================= */
function blockedAt(x, z, R){
  for (const b of BOXES){
    if (b.y1 <= STEP_H) continue;         // 可踩上 / 低矮
    if (b.y0 >= 1.8) continue;            // 头顶以上
    if (x + R > b.x0 && x - R < b.x1 && z + R > b.z0 && z - R < b.z1) return true;
  }
  return false;
}
let lootSeq = 1;
const loot = [];
// 黄区（中圈）普通物资箱 500~1000；医疗包价值 0、回血
function makeLoot(kind){
  const isMed = kind === 'med';
  for (let i = 0; i < 400; i++){
    const r = 62 + Math.random() * 70;                   // 只刷在中圈（黄区），不再进红区
    const a = Math.random() * Math.PI * 2;
    const x = r * Math.cos(a), z = r * Math.sin(a);
    if (blockedAt(x, z, 1.7)) continue;
    if (Math.hypot(x - SPAWN.x, z - SPAWN.z) < 25) continue;
    if (loot.some(l => (l.x - x) ** 2 + (l.z - z) ** 2 < 100)) continue;
    const value = isMed ? 0 : (500 + Math.round(Math.random() * 5) * 100);
    return { id: lootSeq++, x: +x.toFixed(2), z: +z.toFixed(2), value, kind: isMed ? 'med' : 'loot' };
  }
  return null;
}
// 红区正中心的终极物资箱（10000）
let bigSeq = 0;
function makeBigLoot(){
  const offs = [[10, 0], [-10, 0], [0, 10], [0, -10]];
  for (let k = 0; k < offs.length; k++){
    const o = offs[(bigSeq + k) % offs.length];
    if (blockedAt(o[0], o[1], 1.2)) continue;
    if (loot.some(l => l.kind === 'big' && l.x === o[0] && l.z === o[1])) continue;
    bigSeq++;
    return { id: lootSeq++, x: o[0], z: o[1], value: BIG_VALUE, kind: 'big' };
  }
  return null;
}
function fillLoot(){
  const added = [];
  let guard;
  const count = k => loot.filter(l => l.kind === k).length;
  guard = 0; while (count('loot') < LOOT_TARGET && guard++ < 300){ const it = makeLoot('loot'); if (!it) break; loot.push(it); added.push(it); }
  guard = 0; while (count('med')  < MED_TARGET  && guard++ < 300){ const it = makeLoot('med');  if (!it) break; loot.push(it); added.push(it); }
  guard = 0; while (count('big')  < BIG_TARGET  && guard++ < 60 ){ const it = makeBigLoot();   if (!it) break; loot.push(it); added.push(it); }
  return added;
}
fillLoot();

/* ================= 4. 玩家 ================= */
const players = new Map();
let nextId = 1;

/* 出生点错位：优先用出生台；若 5m 内已有人，则在外围 3~5m 的圆环内随机取点
   （逐圈向外扩，仍找不到就退而求其次选最空的点） */
function pickSpawn(exceptId){
  const cands = [[0, 0]];
  for (let ring = 0; ring < 6; ring++){
    const rMin = 3 + ring * 2, rMax = 5 + ring * 2;
    for (let i = 0; i < 14; i++){
      const a = Math.random() * Math.PI * 2;
      const r = rMin + Math.random() * (rMax - rMin);
      cands.push([Math.cos(a) * r, Math.sin(a) * r]);
    }
  }
  let best = { x: SPAWN.x, z: SPAWN.z }, bestD = -1;
  for (const [ox, oz] of cands){
    const x = SPAWN.x + ox, z = SPAWN.z + oz;
    if (blockedAt(x, z, 1.0)) continue;                 // 别落进墙里
    let d = Infinity;
    for (const p of players.values()){
      if (p.dead || p.id === exceptId) continue;
      d = Math.min(d, Math.hypot(p.x - x, p.z - z));
    }
    const need = (ox === 0 && oz === 0) ? 5 : 2.5;      // 出厂点要空 5m，外围点要空 2.5m
    if (d >= need) return { x: +x.toFixed(2), z: +z.toFixed(2) };
    if (d > bestD){ bestD = d; best = { x: +x.toFixed(2), z: +z.toFixed(2) }; }
  }
  return best;
}

/* 死亡掉落：在尸体位置丢一个金色高价值物资箱（3000） */
// 在指定位置掉落一件物品（gold=击杀金匣 3000 / med=医疗包 / loot=普通弹药箱）
function dropLootAt(kind, x, z){
  const value = kind === 'med' ? 0 : (kind === 'gold' ? 3000 : (500 + Math.round(Math.random() * 5) * 100));
  const it = { id: lootSeq++, x: +x.toFixed(2), z: +z.toFixed(2), value, kind };
  loot.push(it);
  broadcast({ t: 'lootAdd', item: it });
  return it;
}
function dropGoldLoot(x, z){ return dropLootAt('gold', x, z); }

function hslHex(h, s, l){
  s /= 100; l /= 100;
  const k = n => (n + h / 30) % 12;
  const a = s * Math.min(l, 1 - l);
  const f = n => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
  const to = x => Math.round(255 * x).toString(16).padStart(2, '0');
  return parseInt(to(f(0)) + to(f(8)) + to(f(4)), 16);
}
const colorFor = id => hslHex((id * 137.5) % 360, 68, 56);


/* 2D 坐标 → 可站立面高度（塔顶/楼梯都能算对）：取该点上方 8.4m 内最高的盒子顶面 */
function groundY(x, z){
  // 只对瞭望塔区域做高度补偿（塔/楼梯）；其他区域一律按地面 0，
  // 否则集装箱屋顶（4~6m）会被当成"地面"把人机抬上去
  if (x < TOWER_ZONE.x0 - 1 || x > TOWER_ZONE.x1 + 1 ||
      z < TOWER_ZONE.z0 - 1 || z > TOWER_ZONE.z1 + 1) return 0;
  let best = 0;
  for (const b of BOXES){
    if (b.y1 > 8.4) continue;
    if (x > b.x0 && x < b.x1 && z > b.z0 && z < b.z1 && b.y1 > best) best = b.y1;
  }
  return best;
}

function snapshot(){
  const arr = [];
  for (const p of players.values()){
    arr.push({
      id: p.id, name: p.name, color: p.color,
      x: +p.x.toFixed(2), z: +p.z.toFixed(2), y: +(p.y || 0).toFixed(2), yaw: +p.yaw.toFixed(2),
      hp: p.hp, armor: p.armor, weapon: p.preset.weapon, weaponKey: p.preset.weaponKey || 'rifle', preset: p.preset.id,
      dead: p.dead, firing: p.firing,
      kills: p.kills, value: p.value, banked: p.banked, wealth: p.wealth
    });
  }
  for (const b of BOTS){                                   // AI 人机也进快照
    arr.push({
      id: b.id, name: b.name, color: 0xff4d4d, bot: true,
      x: +b.x.toFixed(2), z: +b.z.toFixed(2), y: +groundY(b.x, b.z).toFixed(2), yaw: +b.yaw.toFixed(2),
      hp: b.hp, armor: 0, weapon: '步枪', preset: 'bot',
      dead: b.dead, firing: b.firing,
      kills: b.kills, value: 0, banked: 0, wealth: 0
    });
  }
  return arr;
}
function send(p, obj){ if (p && p.ws.readyState === 1) p.ws.send(JSON.stringify(obj)); }
function broadcast(obj, except){
  const s = JSON.stringify(obj);
  for (const p of players.values()) if (p.ws.readyState === 1 && p.ws !== except) p.ws.send(s);
}
const youPacket = p => ({ t: 'you', hp: p.hp, value: p.value, banked: p.banked, dead: p.dead,
                          kills: p.kills, armor: p.armor, armorMax: p.preset.armor,
                          weapon: p.preset.weapon, preset: p.preset.id });

/* 受伤：先扣护甲，护甲碎了再扣血 */
function applyDamage(v, dmg){
  let d = dmg;
  if (v.armor > 0){
    const absorbed = Math.min(v.armor, d);
    v.armor -= absorbed; d -= absorbed;
  }
  if (d > 0) v.hp = Math.max(0, v.hp - d);
}

function respawnPlayer(p){
  p.dead = false; p.hp = PLAYER_MAX_HP; p.armor = p.preset.armor; p.value = 0; p.respawnAt = 0;
  const sp = pickSpawn(p.id);                    // 复活也错开，避免和别人重叠
  p.x = sp.x; p.z = sp.z; p.yaw = Math.PI;
  send(p, { t: 'respawn', id: p.id, x: p.x, z: p.z });
  send(p, youPacket(p));
  broadcast({ t: 'respawn', id: p.id, x: p.x, z: p.z }, p.ws);
}

function killPlayer(victim, killer, head){
  if (victim.dead) return;
  const dx = victim.x, dz = victim.z;
  victim.dead = true; victim.hp = 0; victim.value = 0;      // 死亡惩罚：物资清零
  victim.respawnAt = Date.now() + RESPAWN_MS;
  dropGoldLoot(dx, dz);                                     // 尸体处掉落金色物资箱（3000）
  if (killer && killer !== victim) killer.kills++;
  const kName = killer ? killer.name : '环境';
  broadcast({ t: 'kill', victim: victim.id, killer: killer ? killer.id : null,
              victimName: victim.name, killerName: kName, weapon: '步枪', head: !!head });
  // 📢 击杀播报（全服可见）
  broadcast({ t: 'feed', killer: kName, killerId: killer ? killer.id : null,
              victim: victim.name, victimId: victim.id, weapon: '步枪', head: !!head });
  send(victim, { t: 'died', killer: killer ? killer.id : null, killerName: kName,
                 head: !!head, respawnMs: RESPAWN_MS });
  send(victim, youPacket(victim));
  if (killer && killer.ws) send(killer, youPacket(killer));   // 只有真玩家才发 you 包（人机没有 ws）
  console.log('[kill]', kName, head ? '(爆头)' : '', '→', victim.name);
}

/* ================= 4.5 AI 人机（服务端权威，所有玩家都能看到） ================= */
const BOTS = [];
const BOT_COUNT = 4;
const BOT_HP = 100, BOT_DMG = 15, BOT_FIRE_CD = 1.2, BOT_VIEW = 42, BOT_FIRE_RANGE = 30;
const SIGHT = BOXES.filter(b => b.y1 > 1.6 && b.y0 < 1.7);   // 挡视线的墙

function losBlocked(x0, z0, x1, z1){
  const dx = x1 - x0, dz = z1 - z0;
  const dist = Math.hypot(dx, dz);
  const steps = Math.max(2, Math.ceil(dist / 0.6));
  for (let i = 1; i < steps; i++){
    const t = i / steps, px = x0 + dx * t, pz = z0 + dz * t;
    for (const b of SIGHT) if (px > b.x0 && px < b.x1 && pz > b.z0 && pz < b.z1) return true;
  }
  return false;
}
// 瞭望塔区域（塔体 + 楼梯）：人机在这里把台阶/楼板视为可通行，
// 于是能跟着玩家"走"上塔（客户端会用地面高度把人机抬到台阶/平台上）
const TOWER_ZONE = { x0: 129, x1: 141, z0: 88, z1: 119, top: 8.35 };

function botBlocked(x, z){
  const R = 1.0;
  const inTower = x > TOWER_ZONE.x0 - R && x < TOWER_ZONE.x1 + R &&
                  z > TOWER_ZONE.z0 - R && z < TOWER_ZONE.z1 + R;
  for (const b of BOXES){
    if (b.y1 <= STEP_H) continue;
    if (inTower && b.y1 <= TOWER_ZONE.top) continue;   // 塔内：台阶与楼板放行（女儿墙仍阻挡）
    if (b.y0 >= 1.6) continue;
    if (x + R > b.x0 && x - R < b.x1 && z + R > b.z0 && z - R < b.z1) return true;
  }
  return false;
}
function botSpawnPoint(){
  for (let i = 0; i < 300; i++){
    const r = 62 + Math.random() * 70;
    const a = Math.random() * Math.PI * 2;
    const x = r * Math.cos(a), z = r * Math.sin(a);
    if (botBlocked(x, z)) continue;
    if (Math.hypot(x - SPAWN.x, z - SPAWN.z) < 40) continue;
    return { x: +x.toFixed(2), z: +z.toFixed(2) };
  }
  return { x: 120, z: -120 };
}
let botSeq = 1;
function spawnBots(){
  for (let i = 0; i < BOT_COUNT; i++){
    const sp = botSpawnPoint();
    const id = -(botSeq);
    // 最后一只安排成「塔基巡逻兵」：在瞭望塔 (135,95) 附近晃，方便玩家在塔上遭遇
    const isTowerGuard = (i === BOT_COUNT - 1);
    const hx = isTowerGuard ? 135 : sp.x;
    const hz = isTowerGuard ? 108 : sp.z;
    BOTS.push({ id, name: 'AI-' + botSeq, x: hx, z: hz, yaw: Math.PI,
                hp: BOT_HP, armor: 0, kills: 0, alert: 0, cd: 1 + Math.random() * 1.2,
                tgt: null, repathT: 0, dead: false, respawnAt: 0, firing: false, fireT: 0,
                home: isTowerGuard ? { x: 135, z: 108 } : null });
    botSeq++;
  }
}
spawnBots();

function updateBots(dt){
  for (const b of BOTS){
    if (b.dead){
      if (b.respawnAt && Date.now() >= b.respawnAt){
        const sp = botSpawnPoint(); b.x = sp.x; b.z = sp.z; b.hp = BOT_HP; b.dead = false; b.respawnAt = 0;
      }
      continue;
    }
    // 找视野内最近的玩家（有墙挡视线就看不见）
    let best = null, bestD = 1e9;
    for (const p of players.values()){
      if (p.dead) continue;
      const d = Math.hypot(p.x - b.x, p.z - b.z);
      if (d < BOT_VIEW && d < bestD && !losBlocked(b.x, b.z, p.x, p.z)){ best = p; bestD = d; }
    }
    b.alert = best ? 3.5 : Math.max(0, b.alert - dt);   // 丢失视野后还会继续追 3.5 秒

    let tx, tz, spd;
    if (best){ tx = best.x; tz = best.z; spd = 4.6; b.tgt = { x: tx, z: tz }; }
    else if (b.alert > 0 && b.tgt){ tx = b.tgt.x; tz = b.tgt.z; spd = 3.0; }
    else {
      spd = 1.6; b.repathT -= dt;
      if (!b.tgt || b.repathT <= 0 || Math.hypot(b.tgt.x - b.x, b.tgt.z - b.z) < 2){
        for (let i = 0; i < 14; i++){
          const a = Math.random() * Math.PI * 2, r = 6 + Math.random() * 16;
          const bx0 = b.home ? b.home.x : b.x, bz0 = b.home ? b.home.z : b.z;
          const nx = bx0 + r * Math.cos(a), nz = bz0 + r * Math.sin(a);
          if (!botBlocked(nx, nz)){ b.tgt = { x:nx, z:nz }; break; }
        }
        b.repathT = 3 + Math.random() * 3;
      }
      tx = b.tgt.x; tz = b.tgt.z;
    }
    const dx = tx - b.x, dz = tz - b.z;
    const len = Math.hypot(dx, dz) || 1;
    const sx = dx / len * spd * dt, sz = dz / len * spd * dt;
    if (!botBlocked(b.x + sx, b.z)) b.x += sx;
    if (!botBlocked(b.x, b.z + sz)) b.z += sz;
    if (best) b.yaw = Math.atan2(best.x - b.x, best.z - b.z);
    else if (len > 0.2) b.yaw = Math.atan2(dx, dz);

    b.cd -= dt;
    if (best && bestD < BOT_FIRE_RANGE && b.cd <= 0){       // 开火（护甲照常生效）
      b.cd = BOT_FIRE_CD; b.firing = true; b.fireT = 0.12;
      let d = BOT_DMG;
      if (best.armor > 0){ const ab = Math.min(best.armor, d); best.armor -= ab; d -= ab; }
      if (d > 0) best.hp = Math.max(0, best.hp - d);
      broadcast({ t: 'hit', id: best.id, hp: best.hp, armor: best.armor, by: b.id });
      send(best, youPacket(best));
      if (best.hp <= 0) killPlayer(best, b, false);
    }
    if (b.fireT > 0){ b.fireT -= dt; if (b.fireT <= 0) b.firing = false; }
  }
}


/* ===== V4 自由配装：武器 / 护甲 / 道具（服务端权威数值） ===== */
const WEAPONS = {
  pistol: { key:'pistol', name:'手枪',   dmg:12, auto:false, mag:12, reload:1.1, fireIv:0.30, speed:1.00, cost:0 },
  rifle:  { key:'rifle',  name:'步枪',   dmg:25, auto:true,  mag:30, reload:1.6, fireIv:0.11, speed:1.00, cost:1500 },
  sniper: { key:'sniper', name:'狙击枪', dmg:80, auto:false, mag:5,  reload:2.2, fireIv:0.55, speed:0.94, cost:4000 }
};
const ARMORS = {
  none:  { key:'none',  name:'无甲', armor:0,   speed:1.00, cost:0 },
  light: { key:'light', name:'轻甲', armor:35,  speed:0.98, cost:800 },
  heavy: { key:'heavy', name:'重甲', armor:100, speed:0.90, cost:2500 }
};
const GADGETS = {
  none:    { key:'none',    name:'无道具', cost:0 },
  med:     { key:'med',     name:'医疗包', cost:400 },
  grenade: { key:'grenade', name:'手雷',   cost:600 }
};

/* 把 "rifle.light.med" 或旧预设 id 解析成一套配装 */
function parseLoadout(raw){
  if (raw && raw.indexOf('.') > 0){
    const [w, a, g] = raw.split('.');
    if (WEAPONS[w] && ARMORS[a] && (GADGETS[g] || !g)){
      const wp = WEAPONS[w], ar = ARMORS[a], gd = GADGETS[g] || GADGETS.med;
      return {
        id: w + '.' + a + '.' + (g || 'none'),
        name: wp.name + ' / ' + ar.name,
        weapon: wp.name, weaponKey: w, dmg: wp.dmg, auto: wp.auto, mag: wp.mag,
        reload: wp.reload, fireIv: wp.fireIv,
        armor: ar.armor, speed: Math.min(wp.speed, ar.speed),
        gadgetKey: gd.key, gadget: gd.name,
        cost: wp.cost + ar.cost + gd.cost
      };
    }
  }
  return null;
}

function cleanName(s){
  return String(s || '').replace(/[<>&"']/g, '').trim().slice(0, 12);
}

/* ================= 5. 连接与消息 ================= */
const wss = new WebSocketServer({ server });

wss.on('connection', (ws, req) => {
  if (players.size >= MAX_PLAYERS){
    ws.send(JSON.stringify({ t: 'full', max: MAX_PLAYERS }));
    ws.close();
    return;
  }
  // 配装与昵称由连接 URL 带入： ws://host/?loadout=rifle.light.med&name=老王
  let preset = PRESETS.knife;
  let customName = '';
  try {
    const u = new URL(req.url, 'http://localhost');
    const raw = u.searchParams.get('loadout');
    const nm = cleanName(u.searchParams.get('name'));
    if (nm) customName = nm;
    const parsed = parseLoadout(raw);
    if (parsed) preset = parsed;
    else if (raw && PRESETS[raw]) preset = PRESETS[raw];
  } catch (e) {}

  const id = nextId++;
  const sp = pickSpawn();                                   // 出生点错开，避免和别人重叠
  const p = {
    id, name: customName || ('P' + id), ws, color: colorFor(id),
    x: sp.x, z: sp.z, yaw: Math.PI,
    hp: PLAYER_MAX_HP, armor: preset.armor, preset,
    value: 0, banked: 0, kills: 0, wealth: 0,
    dead: false, respawnAt: 0, firing: false
  };
  players.set(id, p);
  for (const l of loot) if (l.y === undefined) l.y = +groundY(l.x, l.z).toFixed(2);
  send(p, { t: 'init', id, name: p.name, spawn: { x: sp.x, z: sp.z },
            players: snapshot(), loot, extracts: EXTRACTS, max: MAX_PLAYERS,
            poisonR: POISON_R, loadout: preset });          // 客户端据此设置武器/护甲/移速 + 毒区半径
  broadcast({ t: 'join', id, name: p.name, color: p.color }, ws);
  console.log('[+] ' + p.name + ' 加入（' + preset.name + '），在线 ' + players.size + '/' + MAX_PLAYERS);

  ws.on('message', raw => {
    let m; try { m = JSON.parse(raw); } catch (e) { return; }
    const me = players.get(id);
    if (!me) return;

    if (m.t === 'leave'){                     // 客户端主动离开：立刻移除，避免地图里留"幽灵"
      players.delete(id);
      broadcast({ t: 'leave', id });
      try { ws.close(); } catch (e) {}
      return;
    }

    if (m.t === 'state'){
      me.x = +m.x || 0; me.z = +m.z || 0; me.y = +m.y || 0; me.yaw = +m.yaw || 0;
      me.lastSeen = Date.now();
      me.firing = !!m.firing;
      return;
    }

    if (m.t === 'profile'){                     // 客户端上报局外总资产（给排行榜显示）
      me.wealth = Math.max(0, +m.wealth || 0);
      return;
    }


    if (m.t === 'rename'){
      const nm = cleanName(m.name);
      if (nm){
        me.name = nm;
        broadcast({ t: 'rename', id: me.id, name: nm });
      }
      return;
    }

    if (m.t === 'heal'){                        // 医疗包：+50 血，每种配装一次
      if (me.dead) return;
      me.hp = Math.min(PLAYER_MAX_HP, me.hp + 50);
      me.usedGadget = true;
      send(me, { t: 'you', hp: me.hp, armor: me.armor, weapon: me.preset.weapon, kills: me.kills,
                 armorMax: me.preset.armor, value: me.value, banked: me.banked });
      broadcast({ t: 'hit', id: me.id, hp: me.hp, armor: me.armor, by: me.id });
      return;
    }

    if (m.t === 'nade'){                        // 手雷：落点 6 米内造成 70 伤害
      if (me.dead) return;
      const gx = +m.x || 0, gz = +m.z || 0;
      broadcast({ t: 'nade', x: gx, z: gz });
      for (const p of players.values()){
        if (p.id === me.id || p.dead) continue;
        if (Math.hypot(p.x - gx, p.z - gz) <= 6) applyDamage(p, 70);
      }
      for (const b of BOTS){
        if (b.dead) continue;
        if (Math.hypot(b.x - gx, b.z - gz) <= 6){
          b.hp -= 70;
          if (b.hp <= 0){ b.dead = true; b.respawnAt = Date.now() + 6000; broadcast({ t:'botDown', id: b.id, by: me.id }); }
        }
      }
      return;
    }

    if (m.t === 'shoot'){
      if (me.dead) return;
      // 广播给其他人做枪口/曳光表现
      broadcast({ t: 'shot', id: me.id, x: +me.x.toFixed(2), z: +me.z.toFixed(2),
                  dx: +m.dx || 0, dy: +m.dy || 0, dz: +m.dz || 0 }, ws);
      // 命中校验（距离 + 朝向夹角）
      if (m.hit != null){
        const tx0 = me.x, tz0 = me.z;
        const dl0 = Math.hypot(m.dx || 0, m.dz || 0) || 1;
        const aimCheck = (ox, oz) => {
          const dist = Math.hypot(ox - tx0, oz - tz0);
          const dx = ox - tx0, dz = oz - tz0;
          const tl = Math.hypot(dx, dz) || 1;
          const dot = (dx / tl) * ((m.dx || 0) / dl0) + (dz / tl) * ((m.dz || 0) / dl0);
          return dist <= 140 && dot > 0.93;
        };
        // —— 打到 AI 人机 ——
        if (m.hit < 0){
          const b = BOTS.find(x => x.id === m.hit);
          if (b && !b.dead && aimCheck(b.x, b.z)){
            const base = me.preset.dmg;
            b.hp -= (m.head ? base * HEAD_MUL : base);
            broadcast({ t: 'hit', id: b.id, hp: Math.max(0, b.hp), armor: 0, by: me.id });
            if (b.hp <= 0){
              b.dead = true; b.hp = 0; b.respawnAt = Date.now() + 9000;
              dropLootAt('gold', b.x, b.z);                       // 人机掉落：金匣 + 医疗包 + 弹药箱
              dropLootAt('med',  b.x + 1.3, b.z + 0.5);
              dropLootAt('loot', b.x - 1.3, b.z - 0.5);
              me.kills++;
              broadcast({ t: 'feed', killer: me.name, killerId: me.id, victim: b.name, victimId: b.id,
                          weapon: me.preset.weapon, head: !!m.head });
              broadcast({ t: 'kill', victim: b.id, killer: me.id, victimName: b.name, killerName: me.name,
                          weapon: me.preset.weapon, head: !!m.head });
              send(me, youPacket(me));
            }
          }
          return;
        }
        // —— 打到玩家 ——
        const v = players.get(m.hit);
        if (v && !v.dead && v !== me){
          const dist = Math.hypot(v.x - me.x, v.z - me.z);
          const tx = v.x - me.x, tz = v.z - me.z;
          const tl = Math.hypot(tx, tz) || 1;
          const dl = Math.hypot(m.dx || 0, m.dz || 0) || 1;
          const dot = (tx / tl) * ((m.dx || 0) / dl) + (tz / tl) * ((m.dz || 0) / dl);
          if (dist <= 140 && dot > 0.93){
            const base = me.preset.dmg;
            const dmg = m.head ? base * HEAD_MUL : base;      // 伤害由武器决定
            applyDamage(v, dmg);                              // 先扣护甲再扣血
            broadcast({ t: 'hit', id: v.id, hp: v.hp, armor: v.armor, by: me.id });
            send(v, youPacket(v));
            if (v.hp <= 0) killPlayer(v, me, !!m.head);
          }
        }
      }
      return;
    }

    if (m.t === 'pickup'){
      if (me.dead) return;
      const i = loot.findIndex(l => l.id === m.id);
      if (i < 0) return;
      const it = loot[i];
      if (Math.hypot(it.x - me.x, it.z - me.z) > 4) return;      // 距离校验
      loot.splice(i, 1);
      if (it.kind === 'med'){
        me.hp = Math.min(PLAYER_MAX_HP, me.hp + MED_HEAL);       // 医疗包回血
        send(me, { t: 'heal', hp: me.hp, amount: MED_HEAL });
      } else {
        me.value += it.value;                                    // 物资箱加钱
      }
      broadcast({ t: 'lootRemove', id: it.id, by: me.id });
      send(me, youPacket(me));
      for (const n of fillLoot()) broadcast({ t: 'lootAdd', item: n });   // 补货并广播
      return;
    }

    if (m.t === 'extract'){
      if (me.dead) return;
      // 容错 5m：丢包/延迟导致服务端位置略滞后时，仍判定为进圈
      const inZone = EXTRACTS.some(z => Math.hypot(z.x - me.x, z.z - me.z) < z.r + 5);
      if (!inZone){
        send(me, { t: 'extractFail', x: +me.x.toFixed(1), z: +me.z.toFixed(1) });   // 明确回执，别装作成功
        return;
      }
      me.banked += me.value;
      const got = me.value;
      me.value = 0;
      send(me, { t: 'extracted', got, banked: me.banked });
      send(me, youPacket(me));
      respawnPlayer(me);
      return;
    }
  });

  ws.on('close', () => {
    players.delete(id);
    broadcast({ t: 'leave', id });
    console.log('[-] ' + p.name + ' 离开，在线 ' + players.size + '/' + MAX_PLAYERS);
  });
});

/* ================= 6. 主循环 ================= */
setInterval(() => {
  const now = Date.now();
  const dt = TICK_MS / 1000;
  updateBots(dt);                                            // AI 人机
  for (const p of players.values()){
    if (p.dead && p.respawnAt && now >= p.respawnAt) respawnPlayer(p);
    // ☢ 辐射毒区：站进红区就每秒掉 5 血（无视护甲，重甲也扛不住）
    if (!p.dead && Math.hypot(p.x, p.z) < POISON_R){
      p.poisonAcc = (p.poisonAcc || 0) + POISON_DPS * TICK_MS / 1000;
      let lost = 0;
      while (p.poisonAcc >= 1){ p.poisonAcc -= 1; p.hp = Math.max(0, p.hp - 1); lost++; }
      if (lost){
        send(p, youPacket(p));
        if (p.hp <= 0) killPlayer(p, null);                      // 被毒死（无凶手）
      }
    } else {
      p.poisonAcc = 0;
    }
  }
  // 心跳超时清理：崩溃/断网没触发 close 的"幽灵玩家"，20 秒没消息就移除
  for (const [pid, p] of [...players.entries()]){
    const last = p.lastSeen || p.joinedAt || now;
    if (now - last > 45000){
      players.delete(pid);
      broadcast({ t: 'leave', id: pid });
      console.log('[退出] ' + p.name + ' 心跳超时，已移除（在线 ' + players.size + '/' + MAX_PLAYERS + '）');
    }
  }

  if (players.size) broadcast({ t: 'state', players: snapshot() });
}, TICK_MS);

server.listen(PORT, '0.0.0.0', () => {
  const where = process.env.FLY_APP_NAME ? ('https://' + process.env.FLY_APP_NAME + '.fly.dev') : ('http://localhost:' + PORT);
  console.log('==================================================');
  console.log('  搜打撤联机服务端已启动 ✔');
  console.log('--------------------------------------------------');
  console.log('  本机开玩：  http://localhost:' + PORT);
  console.log('  云端地址：  ' + where);
  console.log('  联机开黑：  http://<你的本机IP>:' + PORT + '   (同一局域网)');
  console.log('  · 想联机就多开几个浏览器窗口，都访问上面的地址');
  console.log('  · 关闭这个黑窗口即可停止服务');
  console.log('--------------------------------------------------');
  console.log('  盒子数：' + BOXES.length + '   出生点：(' + SPAWN.x + ', ' + SPAWN.z + ')');
  console.log('  撤离圈：' + EXTRACTS.map(z => '(' + z.x + ',' + z.z + ') 半径' + z.r).join('   '));
  console.log('  房间上限：' + MAX_PLAYERS + ' 人');
  console.log('==================================================');
});
