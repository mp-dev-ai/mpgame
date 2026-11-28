// 去掉 index.html 里内嵌的模型 base64（改回异步加载 .glb）
const fs = require('fs');
const path = require('path');
const p = path.join(__dirname, 'index.html');
let h = fs.readFileSync(p, 'utf8');
const before = Buffer.byteLength(h) / 1048576;
h = h.replace(/let CHAR_B64 = '[^']*';/, "let CHAR_B64 = '';");
h = h.replace(/let GUN_B64 = '[^']*';/, "let GUN_B64 = '';");
fs.writeFileSync(p, h, 'utf8');
console.log('index.html:', before.toFixed(2), 'MB ->', (Buffer.byteLength(h) / 1048576).toFixed(2), 'MB');