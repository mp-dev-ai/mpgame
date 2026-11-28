// 把 assets/Soldier.glb 以 base64 内嵌进 index.html，
// 这样即使用 file:// 双击打开（浏览器禁止 fetch 本地文件）也能加载角色模型。
// 可重复运行：  node inject_model.js
const fs = require('fs');
const path = require('path');

const dir = __dirname;
const targets = [
  { glb: 'assets/Soldier.glb', re: /let CHAR_B64 = '[^']*';/, name: 'CHAR_B64' },
  { glb: 'assets/gun.glb',     re: /let GUN_B64 = '[^']*';/,  name: 'GUN_B64' }
];
let html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');

for (const t of targets){
  const p = path.join(dir, t.glb);
  if (!fs.existsSync(p)){ console.log('⚠️  跳过（不存在）:', t.glb); continue; }
  const glb = fs.readFileSync(p);
  const b64 = glb.toString('base64');
  if (!t.re.test(html)){ console.error('❌ 没找到占位行:', t.name); continue; }
  html = html.replace(t.re, "let " + t.name + " = '" + b64 + "';");
  console.log('✅ 注入', t.name, ':', glb.length, 'bytes →', b64.length, 'chars');
}
fs.writeFileSync(path.join(dir, 'index.html'), html, 'utf8');
console.log('   index.html 现在', (fs.statSync(path.join(dir, 'index.html')).size / 1048576).toFixed(2), 'MB');

