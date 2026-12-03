/* ===== Blender 模型：載入、上色 =====
   列車、飛機、旅客、樹、路燈、水塔、電車線桿、橋墩、塔台……都改用 Blender 建的模型（建模腳本在 tools/blender/）。
   模型檔在 models/ 底下，依車型、機型分開，用到才下載（gzip 壓縮的網格：位置 int16、法向量 int8、每個頂點一個「角色」）。
   角色是像 body（車身）、stripe（腰帶）、pane（車窗）這樣的名字，這裡依塗裝、日夜決定顏色，
   所以同一個模型可以畫成不同航空公司、晚上亮窗。
   模型還沒下載完之前，先用原本程式產生的模型，下載好再換上（各圖層的模型快取會清掉重建）。 */
const Blend = {
  base: (() => { try { const q = new URLSearchParams(location.search).get('models'); return q != null ? q : 'models/'; } catch { return 'models/'; } })(),
  off: (() => { try { return new URLSearchParams(location.search).get('blend') === '0'; } catch { return false; } })(),
  groups: new Map(), // 組名 → { state: 'loading' | 'ok' | 'fail', models: Map }
  listeners: [],
  ver: 0,
  onload(fn) { this.listeners.push(fn); },
  // 取得一組模型；還沒載入就開始下載並回傳 null
  group(name) {
    if (this.off) return null;
    let g = this.groups.get(name);
    if (!g) { g = { state: 'loading', models: null }; this.groups.set(name, g); this.fetch(name, g); }
    return g.state === 'ok' ? g : null;
  },
  async fetch(name, g) {
    try {
      const r = await fetch(this.base + name + '.bin', { cache: 'force-cache' });
      if (!r.ok) throw new Error(r.status);
      let buf = new Uint8Array(await r.arrayBuffer());
      // 檔案是 gzip；有些主機會自動解壓（Content-Encoding），開頭不是 gzip 標記就直接用
      if (buf[0] === 0x1f && buf[1] === 0x8b) buf = new Uint8Array(await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
      g.models = this.parse(buf.buffer);
      g.state = 'ok';
      this.ver++;
      for (const fn of this.listeners) try { fn(name); } catch (e) { console.warn(e); }
    } catch (e) {
      g.state = 'fail';
      console.warn('模型載入失敗', name, e);
    }
  },
  parse(ab) {
    const dv = new DataView(ab);
    if (dv.getUint32(0, true) !== 0x314d5052) throw new Error('格式不對'); // 'RPM1'
    const hl = dv.getUint32(4, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(ab, 8, hl)));
    let off = 8 + hl;
    const out = new Map();
    for (const m of head.models) {
      const nv = m.nv, ni = m.ni;
      const pos = new Int16Array(ab, off, nv * 3), nor = new Int8Array(ab, off + nv * 6, nv * 3), rol = new Uint8Array(ab, off + nv * 9, nv);
      const aux = m.aux ? new Uint8Array(ab, off + nv * 10, nv).slice() : null;
      const io = off + Math.ceil(nv * (m.aux ? 11 : 10) / 4) * 4;
      const idx = nv < 65536 ? new Uint16Array(ab, io, ni) : new Uint32Array(ab, io, ni);
      // 還原成公尺與單位法向量
      const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3);
      for (let i = 0; i < nv; i++) for (let k = 0; k < 3; k++) {
        P[i * 3 + k] = m.lo[k] + (pos[i * 3 + k] + 32768) * m.sc[k];
        N[i * 3 + k] = nor[i * 3 + k] / 127;
      }
      for (let i = 0; i < nv; i++) { const x = N[i * 3], y = N[i * 3 + 1], z = N[i * 3 + 2], l = Math.hypot(x, y, z) || 1; N[i * 3] = x / l; N[i * 3 + 1] = y / l; N[i * 3 + 2] = z / l; }
      out.set(m.name, { P, N, R: rol.slice(), A: aux, I: idx.slice(), nv, roles: head.roles, lo: m.lo, hi: m.lo.map((v, k) => v + 65535 * m.sc[k]) });
      off += m.bytes;
    }
    return out;
  },
  get(group, name) { const g = this.group(group); return g ? g.models.get(name) || null : null; },
  /* 上色：col(角色, x, y, z) 回傳 [r, g, b, 自發光]；同一個角色的顏色先算一次（除非 perVertex） */
  paint(M, col, o = {}) {
    const n = M.nv, C = new Float32Array(n * 4), cache = new Map();
    const P = o.flip || o.dz ? M.P.slice() : M.P, N = o.flip ? M.N.slice() : M.N;
    if (o.flip) for (let i = 0; i < n; i++) { P[i * 3] *= -1; P[i * 3 + 1] *= -1; N[i * 3] *= -1; N[i * 3 + 1] *= -1; }
    if (o.dz) for (let i = 0; i < n; i++) P[i * 3 + 2] += o.dz;
    for (let i = 0; i < n; i++) {
      const role = M.roles[M.R[i]];
      let c;
      if (o.perVertex && o.perVertex.has(role)) c = col(role, P[i * 3], P[i * 3 + 1], P[i * 3 + 2], M.A ? M.A[i] : 0);
      else { c = cache.get(role); if (!c) { c = col(role) || mcol('#FF00FF'); cache.set(role, c); } }
      C[i * 4] = c[0]; C[i * 4 + 1] = c[1]; C[i * 4 + 2] = c[2]; C[i * 4 + 3] = c[3];
    }
    return { P, N, C, I: M.I, n: M.I.length, indexed: true };
  },
  // 兩個上好色的網格接成一個（飛機＋放下的起落架）
  merge(a, b) {
    const nv = a.P.length / 3, I = new (nv + b.P.length / 3 < 65536 ? Uint16Array : Uint32Array)(a.I.length + b.I.length);
    I.set(a.I); for (let i = 0; i < b.I.length; i++) I[a.I.length + i] = b.I[i] + nv;
    const cat = (x, y) => { const o = new Float32Array(x.length + y.length); o.set(x); o.set(y, x.length); return o; };
    return { P: cat(a.P, b.P), N: cat(a.N, b.N), C: cat(a.C, b.C), I, n: I.length, indexed: true };
  },
  // 把模型複製一份接到合併的大網格 mb 裡（樹、路燈這類大量的小東西）：(x, y, z) 位置、rot 繞 z 旋轉、s 縮放（數字或 [sx, sy, sz]）
  into(mb, M, x, y, z, rot, s, col) {
    const c0 = Math.cos(rot), s0 = Math.sin(rot), [sx, sy, sz] = typeof s === 'number' ? [s, s, s] : s;
    const P = mb.P, Nn = mb.N, C = mb.C, cache = new Map();
    const col4 = r => { let c = cache.get(r); if (!c) { c = col(M.roles[r]) || mcol('#FF00FF'); cache.set(r, c); } return c; };
    for (let t = 0; t < M.I.length; t++) {
      const i = M.I[t], px = M.P[i * 3] * sx, py = M.P[i * 3 + 1] * sy, pz = M.P[i * 3 + 2] * sz;
      P.push(x + px * c0 - py * s0, y + px * s0 + py * c0, z + pz);
      let nx = M.N[i * 3] / sx, ny = M.N[i * 3 + 1] / sy, nz = M.N[i * 3 + 2] / sz; const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
      Nn.push(nx * c0 - ny * s0, nx * s0 + ny * c0, nz);
      const c = col4(M.R[i]); C.push(c[0], c[1], c[2], c[3]);
    }
  },
};

/* ---------- 列車 ---------- */
const CAR_FIXED = { win: '#141C26', frame: '#23272C', under: '#24282E', bogie: '#1A1D21', wheel: '#3B4046', spring: '#55595F', metal: '#7A8288', grille: '#33393F',
  gang: '#2A2E33', ins: '#C46A3A', panto: '#4A5058', rubber: '#202326', chrome: '#C2C7CC' };
// 有 Blender 模型的車型（models/tr-*.bin）；其他（例如阿里山林鐵）直接用程式產生的模型，不去下載不存在的檔案
const BLEND_CARS = new Set(['CHUKUANG', 'E1000', 'EMU3000', 'EMU900', 'KRTC', 'LRT', 'TEMU1000', 'TEMU2000', 'THSR', 'TMRT', 'TRTC', 'TRTC_BR', 'TRTC_Y', 'TYMC', 'TYMC_X']);
function blendCar(L, key, o) {
  if (!BLEND_CARS.has(key)) return null;
  const det = !!o.detail, grp = 'tr-' + key + (det ? '-hi' : '-lo');
  const tail = o.back === 'nose' && o.front !== 'nose', cab = o.front === 'nose' || tail;
  const name = key + (cab ? '-cab' : '-mid') + (!cab && o.panto && det ? '-p' : '') + (det ? '-hi' : '-lo');
  // 單門車型的車尾駕駛車另有模型（門在另一端），沒有就用車頭版翻轉
  const M = (tail && Blend.get(grp, key + '-tail' + (det ? '-hi' : '-lo'))) || Blend.get(grp, name);
  if (!M) return null;
  const lamp = tail ? o.lampB : o.lampF;
  const body = L.body, door = mixHex(L.body, '#2A3038', 0.16);
  const col = role => {
    switch (role) {
      case 'body': return mcol(body);
      case 'roof': return mcol(L.roof);
      case 'cab': return mcol(L.cab || body);
      case 'stripe': return mcol(L.stripe || body);
      case 'stripe2': return mcol(L.stripe2 || body);
      case 'band': return mcol(L.band || body);
      case 'line': return mcol(o.line || body);
      case 'pane': return o.lit ? mcol(o.lit, 1) : mcol('#3A5068');
      case 'door': return mcol(door);
      case 'lamp': return lamp ? mcol(lamp, 1) : mcol('#4A4F55');
      case 'dest': return mcol(o.lit ? '#FFB547' : '#E0902E', o.lit ? 1 : 0.55);
      case 'skirt': return mcol(L.cab && L.cab !== body ? mixHex(L.body, '#8A9098', 0.3) : body);
      case 'ac': return mcol(mixHex(L.roof, '#8A9198', 0.35));
    }
    return CAR_FIXED[role] ? mcol(CAR_FIXED[role]) : null;
  };
  return Blend.paint(M, col, { flip: tail });
}

/* ---------- 飛機 ----------
   機身（fus）每個面記著「在機身的高度比例」（0 機腹 ~ 1 機頂），依航空公司的機腹、機頂、腰線上色；
   尾翼（fin）記著翼高比例，弦向比例由位置換算，交給 models.js 的 finPaint 畫各家標誌 */
function blendPlane(type, airline, gearDown, lo) {
  const T = AC_TYPES[type], det = !lo, grp = 'pl-' + type + (det ? '-hi' : '-lo');
  const B = Blend.get(grp, type + (det ? '-hi' : '-lo')), G = gearDown ? Blend.get(grp, type + '-gear' + (det ? '-hi' : '-lo')) : null;
  if (!B || (gearDown && !G)) return null;
  const Lv = AIR_LIVERY[airline] || {}, tailHex = Lv.tail || TAIL_OLD[airline] || '#8C9AA6', bodyHex = Lv.body || '#EEF1F4';
  const cheat = (Lv.cheat || []).slice(0, det ? 9 : 1);
  const L = T.L, D = T.D, noseLen = D * 1.9, tailLen = L * 0.24, nose = L / 2, tailEnd = -L / 2;
  const cabinF = nose - noseLen * 0.95, cabinA = tailEnd + tailLen * 0.9;
  const finRoot = T.cr * 1.05, finLE = tailEnd + tailLen * 0.62, finTanSw = Math.tan((T.prop ? 30 : 40) / DEG);
  const wing = mixHex(bodyHex, '#9AA3AD', 0.25);
  const fixed = { win: '#1E2630', cockpit: '#1E2630', mask: '#1E2630', seam: mixHex(bodyHex, '#5D6770', 0.45), fan: '#1E2630', blade: '#4C5560', spinner: '#B7C0C8', core: '#3A3F45',
    metal: '#8E979F', pylon: '#B7C0C8', gear: '#3A4148', chrome: '#D5DADF', tire: '#202326', hub: '#9AA1A8', lead: '#C9CED3' };
  const col = (role, x, y, z, aux) => {
    switch (role) {
      case 'fus': {
        const hz = aux / 250;
        if (x < cabinF + noseLen * 0.4 && x > cabinA - tailLen * 0.3) for (const [cz, w, c] of cheat) if (Math.abs(hz - cz) < w * (det ? 1 : 2) + 0.012) return mcol(c);
        if (hz < 0.3) return mcol(Lv.belly || Lv.body || '#E2E6EA');
        if (Lv.crown && hz > 0.5) return mcol(Lv.crown);
        return mcol(bodyHex);
      }
      case 'fin': {
        if (!Lv.fin) return mcol(tailHex);
        const u = aux / 250, le = finLE + 0.6 * (1 - u) - u * T.fin * finTanSw, c = finRoot * (1 - 0.6 * u), v = Math.min(1, Math.max(0, (le - x) / c));
        return mcol(finPaint(Lv, u, v, c / T.fin));
      }
      case 'fus2': case 'nacP': return mcol(bodyHex);
      case 'belly': return mcol(Lv.belly || Lv.body || '#E2E6EA');
      case 'wing': return mcol(wing);
      case 'flap': return mcol(mixHex(wing, '#6F7882', 0.18));
      case 'nac': return mcol(Lv.nac || '#B7C0C8');
      case 'lip': return mcol(Lv.lip || mixHex(Lv.nac || '#B7C0C8', '#E8ECEF', 0.5));
      case 'wl': return mcol(Lv.wl || tailHex);
      case 'beacon': case 'navR': return mcol('#FF3B30', 1);
      case 'navG': return mcol('#38E07A', 1);
      case 'navW': return mcol('#FFFFFF', 1);
    }
    return fixed[role] ? mcol(fixed[role]) : null;
  };
  const pv = new Set(['fus', 'fin']);
  const body = Blend.paint(B, col, { perVertex: pv, dz: gearDown ? T.gear : 0 });
  return G ? Blend.merge(body, Blend.paint(G, col, { perVertex: pv })) : body;
}

/* ---------- 街景、設施（行道樹、路燈、水塔、冷氣機、電車線桿、橋墩、柱子、塔台、廊橋） ----------
   這些是合進大網格的小東西：有 Blender 模型就放模型（回傳 true），還沒載入就回傳 false，由原本的程式畫 */
function blendProp(mb, name, x, y, z, rot, s, col) {
  const M = Blend.get('props', name);
  if (!M) return false;
  Blend.into(mb, M, x, y, z, rot, s, col);
  return true;
}
const shade = (c, k) => [c[0] * k, c[1] * k, c[2] * k, c[3]];
