// 從網站原始碼取出車型、機型尺寸，給 Blender 建模用（模型才會跟網站的擺放位置完全對齊）
// 用法：node tools/blender/specs.mjs > tools/blender/specs.json
import { readFileSync } from 'fs';
const src = ['scene.js', 'air.js'].map(f => readFileSync(new URL('../../src/' + f, import.meta.url), 'utf8')).join('\n');
function grab(name) {
  const i = src.indexOf('const ' + name + ' =');
  if (i < 0) throw new Error(name);
  let j = src.indexOf('=', i) + 1;
  while (src[j] === ' ') j++;
  if (src[j] !== '{') { const e = src.indexOf(';', j); return Function('return ' + src.slice(j, e))(); }
  let d = 0, k = j;
  for (; k < src.length; k++) { if (src[k] === '{') d++; else if (src[k] === '}' && --d === 0) break; }
  return Function('return ' + src.slice(j, k + 1))();
}
const out = {};
for (const n of ['EX', 'LIFT', 'NOSE_SHAPE', 'DOORS', 'LIVERY', 'PANTO', 'AC_TYPES', 'PLATFORM']) out[n] = grab(n);
console.log(JSON.stringify(out, null, 1));
