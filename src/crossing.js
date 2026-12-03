/* ===== 平交道：道路和台鐵、林鐵平面交叉的地方 =====
   位置來自 OpenStreetMap 的 railway=level_crossing（tools/fetch_rail.py 只留落在軌道 20 公尺內的，存在 rail.json 的 crossings）。
   近看（縮放 15 以上）時畫出附近的平交道：兩側各一支警報柱（黃黑 X 字標誌、兩顆紅燈）和一支紅白柵欄。
   列車接近（約 30 秒前）紅燈左右交替閃、柵欄慢慢放下，車尾通過後柵欄升起；鏡頭附近的平交道會「噹噹」響。
   只在鏡頭附近 1.2 公里內找、最多畫 10 座，柵欄動或燈閃的時候才送新的位置給 WebGL。 */
const Crossings = (() => {
  const LIST = [], GRID = new Map(), CELL = 1; // 公里
  const ST = new Map(); // 平交道 → { act, t0, arm }
  let lastAt = 0, lastKey = '', bellAt = 0, shown = false;

  // rail.json 載入後：把每座平交道投影到（平滑過的）區間線形上，記下在區間裡的位置與方向
  function load(data) {
    LIST.length = 0; GRID.clear(); ST.clear();
    for (const [key, pts] of Object.entries(data.crossings || {})) {
      const g = SEG.get(key); if (!g) continue;
      const sys = key.slice(0, key.indexOf(':')), [a, b] = key.slice(sys.length + 1).split('|');
      for (const [lon, lat] of pts) {
        const [x, y] = proj(lat, lon);
        let best = null;
        for (let i = 0; i < g.pts.length - 1; i++) {
          const [x1, y1] = g.pts[i], [x2, y2] = g.pts[i + 1], dx = x2 - x1, dy = y2 - y1, L2 = dx * dx + dy * dy || 1e-12;
          const u = Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / L2)), px = x1 + dx * u, py = y1 + dy * u, d = Math.hypot(x - px, y - py);
          if (!best || d < best.d) best = { d, x: px, y: py, hd: Math.atan2(dy, dx), at: g.cum[i] + (g.cum[i + 1] - g.cum[i]) * u };
        }
        if (!best || best.d > 0.03) continue;
        const c = { sys, a, b, key, x: best.x, y: best.y, hd: best.hd, at: best.at, len: g.len, ll: unproj(best.x, best.y) };
        LIST.push(c);
        const k = Math.floor(c.x / CELL) + ',' + Math.floor(c.y / CELL); let arr = GRID.get(k); if (!arr) GRID.set(k, arr = []); arr.push(c);
      }
    }
  }

  // 這列車在這座平交道的哪裡：回傳平交道在這班車路線上的公里數，不經過就回傳 null
  function kmOn(trip, pos, c) {
    for (let i = Math.max(0, pos.seg - 2); i <= Math.min(trip.nodes.length - 2, pos.seg + 2); i++) {
      const p = trip.nodes[i].name, q = trip.nodes[i + 1].name;
      if (p === c.a && q === c.b) return trip.cum[i] + c.at;
      if (p === c.b && q === c.a) return trip.cum[i] + (c.len - c.at);
    }
    return null;
  }
  // 平交道附近有沒有列車快到或正在通過
  function busy(c, trains) {
    for (const { trip, pos } of trains) {
      if (trip.sys !== c.sys || Math.abs(pos.x - c.x) > 1.2 || Math.abs(pos.y - c.y) > 1.2) continue;
      const ck = kmOn(trip, pos, c); if (ck == null) continue;
      const ahead = ck - pos.km, len = trainLength(trip);
      // 台鐵約 30 秒前（0.45 公里）開始警報；林鐵車慢，0.15 公里
      if (ahead <= (c.sys === 'AFR' ? 0.15 : 0.45) && ahead >= -(len + 0.02)) return true;
    }
    return false;
  }

  /* ---------- 模型（本地座標：x 沿軌道、y 往右、z 往上，公尺） ---------- */
  function postMesh(lamp) {
    const mb = MB(), white = mcol('#E9ECEE'), black = mcol('#24272B'), yellow = mcol('#F2C230'), red = mcol('#FF3B2F', 1), dim = mcol('#4A1612');
    tube(mb, [0, 0, 0], [0, 0, 3.3], 0.085, 0.07, 8, white, false);
    for (let z = 0.3; z < 1.4; z += 0.5) tube(mb, [0, 0, z], [0, 0, z + 0.25], 0.09, 0.09, 8, black, false);
    // 柵欄機箱
    slab(mb, 0, 0.32, 0.0, 1, 0, 0.22, 0.2, 1.15, yellow);
    slab(mb, 0, 0.32, 1.15, 1, 0, 0.23, 0.21, 0.06, black);
    // X 字標誌（黃底黑邊）
    for (const s of [-1, 1]) { tube(mb, [-0.62 * s, -0.02, 3.62], [0.62 * s, -0.02, 2.98], 0.075, 0.075, 4, black, true); tube(mb, [-0.6 * s, -0.08, 3.61], [0.6 * s, -0.08, 2.99], 0.06, 0.06, 4, yellow, true); }
    // 兩顆紅燈：黑色背板＋燈罩，亮的那顆自發光
    slab(mb, 0, 0, 2.25, 1, 0, 0.55, 0.05, 0.52, black);
    for (const [s, on] of [[-1, lamp === 1], [1, lamp === 2]]) ellipsoid(mb, [0.34 * s, 0, 2.51], 0.16, 0.13, 0.16, on ? red : dim, 10, 6);
    return mbDone(mb);
  }
  function armMesh() {
    const mb = MB(), red = mcol('#D8312A'), white = mcol('#F3F4F2');
    for (let i = 0; i < 12; i++) tube(mb, [0.6 * i, 0, 0], [0.6 * (i + 1), 0, 0], 0.055, 0.05, 6, i % 2 ? white : red, i === 11);
    return mbDone(mb);
  }

  let loaded = null;
  function frame(now) {
    if (S.railData && loaded !== S.railData) { loaded = S.railData; try { load(loaded); } catch (e) { console.warn('平交道資料', e); } }
    if (!S.mapReady || !LIST.length || now - lastAt < 100) return;
    lastAt = now;
    const z = map.getZoom();
    if (z < 15 || S.flying) { if (shown) { TrainGL.set('xing', []); shown = false; lastKey = ''; } return; }
    const c0 = map.getCenter(), [cx, cy] = proj(c0.lat, c0.lng);
    const near = [];
    const gx = Math.floor(cx / CELL), gy = Math.floor(cy / CELL);
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (const c of GRID.get((gx + i) + ',' + (gy + j)) || []) {
      const d = Math.hypot(c.x - cx, c.y - cy); if (d < 1.2) near.push([d, c]);
    }
    near.sort((p, q) => p[0] - q[0]);
    const pick = near.slice(0, 10), trains = (S.positions || []).filter(p => (p.trip.sys === 'TRA' || p.trip.sys === 'AFR') && Math.abs(p.pos.x - cx) < 2.5 && Math.abs(p.pos.y - cy) < 2.5);
    const items = [], keyParts = [], blink = Math.floor(now / 500) % 2;
    let ring = 0;
    for (const [d, c] of pick) {
      let st = ST.get(c); if (!st) ST.set(c, st = { act: false, t0: 0, arm: 0, at: now });
      const act = busy(c, trains), dt = Math.min(0.5, (now - st.at) / 1000); st.at = now;
      if (act && !st.act) st.t0 = now;
      st.act = act;
      // 警報響 3 秒後柵欄開始放下（約 6 秒放到底）；車過了柵欄升起（約 4 秒），燈到升起後才熄
      const lowering = act && now - st.t0 > 3000;
      st.arm = Math.max(0, Math.min(1, st.arm + (lowering ? dt / 6 : act ? 0 : -dt / 4)));
      const warn = act || st.arm > 0.02;
      if (warn) ring = Math.max(ring, 1 - d / 0.5);
      const lamp = warn ? 1 + blink : 0, armDeg = 85 * (1 - st.arm * st.arm * (3 - 2 * st.arm));
      keyParts.push(c.x.toFixed(4) + lamp + Math.round(armDeg));
      // 兩側各一組：柱子在軌道外 5.5 m、路邊（沿軌道 ±4 m），柵欄橫過自己這一側的車道
      const fx = Math.cos(c.hd), fy = Math.sin(c.hd), nx = -fy, ny = fx;
      for (const s of [1, -1]) {
        const px = c.x + (nx * 5.5 * s - fx * 4 * s) / 1000, py = c.y + (ny * 5.5 * s - fy * 4 * s) / 1000, ll = unproj(px, py);
        const brgPost = c.hd + Math.PI / 2 + (s > 0 ? 0 : Math.PI), brgArm = brgPost;
        items.push({ key: 'xpost' + lamp, make: () => postMesh(lamp), m: GL3D.model(ll, 0, brgPost) });
        // 柵欄從機箱伸出（機箱在柱子右側 0.32 m），抬起時接近垂直
        const ax = px + Math.cos(brgPost) * 0.32 / 1000, ay = py + Math.sin(brgPost) * 0.32 / 1000;
        items.push({ key: 'xarm', make: armMesh, m: GL3D.model(unproj(ax, ay), 1.05, brgArm, armDeg / DEG) });
      }
    }
    const key = keyParts.join('|');
    if (key !== lastKey) { lastKey = key; TrainGL.set('xing', items); shown = items.length > 0; }
    // 噹噹聲：鏡頭 500 公尺內有平交道在響，大約每 0.45 秒一聲，越近越大聲；畫面在背景時不響
    if (ring > 0 && !document.hidden && now - bellAt > 450) { bellAt = now; Music.crossingBell(ring); }
  }
  return { load, frame, get count() { return LIST.length; }, list: LIST };
})();
