/* ===== 城市巡航：鏡頭慢慢繞著各地的城市與地標飛，左下角打上地名字卡 =====
   每一站約 40 秒：畫面淡出 → 換到下一個地方（等圖磚與建築網格準備好）→ 淡入，鏡頭慢慢繞一圈，
   字卡是一行金色小字的地區（例如「台北・信義區」）、一條金線，加上一行白色大字的標題，
   標題依時間換成白天、黃昏或夜晚的版本（例如「信義計畫區」、「入夜的城市」）。
   漫遊時大約每四次也會插一段巡航。網址加 ?cruise=1 直接開始巡航（直播用），?cruise=0 關閉這個功能。 */
const Cruise = (() => {
  const q = new URLSearchParams(location.search);
  const disabled = q.get('cruise') === '0', auto = q.get('cruise') === '1';
  const SHOT_SEC = 40;
  // 景點：ll 鏡頭繞的中心；st 用車站座標（[系統, 站名]）；z 縮放、p 俯角、b 起始方位、spin 每秒轉幾度
  const SPOTS = [
    { region: '台北・信義區', title: { day: '信義計畫區', dusk: '信義的黃昏', night: '入夜的城市' }, ll: [121.5652, 25.0345], z: 15.5, p: 64, b: 20, spin: 1.1 },
    { region: '新北・淡水', title: { day: '淡江大橋', dusk: '淡江大橋暮色', night: '淡江大橋夜色' }, ll: [121.4170, 25.1735], z: 14.9, p: 66, b: -30, spin: -0.9 },
    { region: '台北・中正區', title: { day: '台北車站', dusk: '城市的交會點', night: '台北車站夜色' }, st: ['TRA', '台北'], z: 15.8, p: 62, b: 40, spin: 1.0 },
    { region: '高雄港', title: { day: '大港橋・海音館', dusk: '港邊的夕陽', night: '大港橋・海音館' }, ll: [120.2885, 22.6178], z: 16.3, p: 62, b: 30, spin: -1.0 },
    { region: '高雄・苓雅', title: { day: '港都天際線', dusk: '港都的黃昏', night: '港都夜景' }, ll: [120.3010, 22.6125], z: 15.2, p: 66, b: -60, spin: 1.0 },
    { region: '台中・烏日', title: { day: '高鐵台中站', dusk: '高鐵台中站', night: '高鐵台中站夜色' }, st: ['THSR', '台中'], z: 15.4, p: 60, b: -20, spin: 0.9 },
    { region: '台中・中區', title: { day: '台中車站', dusk: '舊城的黃昏', night: '台中車站夜色' }, st: ['TRA', '台中'], z: 15.9, p: 62, b: 120, spin: -1.0 },
    { region: '新竹・東區', title: { day: '新竹車站', dusk: '風城的黃昏', night: '風城夜色' }, st: ['TRA', '新竹'], z: 15.9, p: 62, b: 60, spin: 1.0 },
    { region: '台南・東區', title: { day: '台南車站', dusk: '府城的黃昏', night: '府城夜色' }, st: ['TRA', '台南'], z: 15.9, p: 62, b: -40, spin: -1.0 },
    { region: '基隆・仁愛區', title: { day: '基隆港', dusk: '港口的黃昏', night: '雨港夜色' }, st: ['TRA', '基隆'], z: 15.4, p: 64, b: 160, spin: 0.9 },
  ];
  const C = { on: false, roamShot: false, spot: null, i: -1, t0: 0, phase: 'off', timer: 0, card: null, fade: null, raf: 0 };

  function where(sp) {
    if (sp.ll) return sp.ll;
    const n = NODES.find(n => n.sys === sp.st[0] && n.name === sp.st[1]);
    return n ? [n.lon, n.lat] : null;
  }
  function tod() {
    const h = ((lookHour() % 24) + 24) % 24;
    return h >= 18.6 || h < 5 ? 'night' : h >= 16.4 || h < 6.6 ? 'dusk' : 'day';
  }

  /* ---------- 字卡 ---------- */
  function ensureDom() {
    if (C.card) return;
    C.card = document.createElement('div'); C.card.id = 'loccard'; C.card.setAttribute('aria-live', 'polite');
    C.card.innerHTML = '<div class="r"></div><i></i><div class="t"></div>';
    C.fade = document.createElement('div'); C.fade.id = 'cruisefade';
    document.body.append(C.fade, C.card);
  }
  function showCard(sp) {
    ensureDom();
    C.card.querySelector('.r').textContent = sp.region;
    C.card.querySelector('.t').textContent = sp.title[tod()] || sp.title.day;
    C.card.classList.remove('on'); void C.card.offsetWidth; C.card.classList.add('on');
    clearTimeout(C.cardT); C.cardT = setTimeout(() => C.card.classList.remove('on'), 9000);
  }
  function hideCard() { if (C.card) C.card.classList.remove('on'); clearTimeout(C.cardT); }
  const fadeTo = v => { ensureDom(); C.fade.style.opacity = v; };

  /* ---------- 鏡頭 ---------- */
  function pick() {
    // 依序輪流，跳過找不到位置的
    for (let k = 0; k < SPOTS.length; k++) {
      C.i = (C.i + 1) % SPOTS.length;
      const sp = SPOTS[C.i], ll = where(sp);
      if (ll) return { ...sp, at: ll };
    }
    return null;
  }
  function camAt(sp, t) {
    // 慢慢繞、慢慢推近、鏡頭慢慢抬高
    const k = Math.min(1, t / SHOT_SEC);
    return { center: sp.at, zoom: sp.z + 0.35 * k, pitch: Math.min(75, sp.p + 4 * Math.sin(k * Math.PI)), bearing: sp.b + sp.spin * t };
  }
  function loop(now) {
    C.raf = 0;
    if (C.phase === 'off') return;
    C.raf = requestAnimationFrame(loop);
    if (!paceOk(now) || C.phase === 'wait') return;
    const t = (now - C.t0) / 1000;
    try { map.jumpTo(camAt(C.spot, t)); } catch {}
    if (C.on && t > SHOT_SEC) next();
  }
  // 換到下一個（或指定的）景點：淡出、換位置、等圖磚與建築準備好、淡入、打字卡
  function next(sp) {
    if (!map || !S.mapReady) return;
    sp = sp || pick(); if (!sp) return;
    C.phase = 'wait'; hideCard(); fadeTo(1);
    const go = () => {
      if (C.phase === 'off') return;
      C.spot = sp;
      try { map.jumpTo(camAt(sp, 0)); } catch {}
      const t0 = performance.now();
      const ready = () => {
        if (C.phase === 'off') return;
        let ok = false;
        City.rush = true;
        try { ok = map.areTilesLoaded() && !City.busy && performance.now() - t0 > 1200; } catch {}
        if (!ok && performance.now() - t0 < 6000) { C.timer = setTimeout(ready, 250); return; }
        City.rush = false;
        C.phase = 'run'; C.t0 = performance.now(); fadeTo(0);
        C.timer = setTimeout(() => { if (C.phase === 'run' && C.spot === sp) showCard(sp); }, 1100);
        if (!C.raf) C.raf = requestAnimationFrame(loop);
      };
      C.timer = setTimeout(ready, 300);
    };
    clearTimeout(C.timer);
    C.timer = setTimeout(go, 900);
    if (!C.raf) C.raf = requestAnimationFrame(loop);
  }
  function begin(roamShot) {
    if (disabled || !map) return;
    C.roamShot = !!roamShot;
    S.followPaused = false; if (S.follow) unfollow();
    if (AIR && AIR.watch) try { exitWatch(); } catch {}
    C.phase = 'wait';
    next();
  }
  function stop() {
    if (C.phase === 'off') return;
    C.phase = 'off'; C.roamShot = false; City.rush = false; clearTimeout(C.timer); hideCard(); fadeTo(0);
    if (C.raf) cancelAnimationFrame(C.raf); C.raf = 0;
  }
  function set(on) {
    if (disabled) return;
    if (on) { if (S.roam) setRoam(false); C.on = true; begin(false); }
    else { C.on = false; stop(); }
    render();
  }
  function render() {
    const b = $('#cruisebtn'); if (!b) return;
    b.setAttribute('aria-pressed', String(C.on));
    b.textContent = C.on ? '巡航中 ›' : '巡航';
    b.title = C.on ? '巡航中：按一下換下一個地方（C）' : '鏡頭自動飛過各地的城市與地標，打上地名字卡（C）';
  }

  /* ---------- 跟其他模式銜接 ---------- */
  // 選車、跟拍、看飛機：結束巡航
  const _follow = follow;
  follow = function (...a) { if (C.phase !== 'off') { C.on = false; stop(); render(); } return _follow.apply(this, a); };
  // 漫遊：大約每四次插一段巡航（不在看飛機時）
  const _roamNext = roamNext;
  roamNext = function () {
    if (C.phase !== 'off' && C.roamShot) stop();
    if (!disabled && S.roam && !C.on && S.mapReady && Math.random() < 0.25 && !(AIR && AIR.watch)) { begin(true); return; }
    return _roamNext();
  };
  const _setRoam = setRoam;
  setRoam = function (on) { if (on && C.on) { C.on = false; stop(); render(); } else if (!on && C.roamShot) stop(); return _setRoam(on); };
  // 使用者自己拖動地圖：停下巡航
  function userMove() { if (C.phase !== 'off') { if (C.on) { C.on = false; render(); } stop(); } }

  function init() {
    if (disabled) { const b = $('#cruisebtn'); if (b) b.hidden = true; const s = $('#startcruise'); if (s) s.hidden = true; return; }
    $('#cruisebtn').addEventListener('click', () => { if (C.on) next(); else set(true); });
    const box = map && map.getCanvasContainer();
    if (box) { box.addEventListener('pointerdown', userMove, true); box.addEventListener('wheel', userMove, { capture: true, passive: true }); }
    document.addEventListener('keydown', e => {
      if (e.target.matches('input, textarea') || !$('#intro').hidden && !$('#intro').classList.contains('out')) return;
      if (e.key === 'c' || e.key === 'C') set(!C.on);
      else if (e.key === 'Escape' && C.phase !== 'off') set(false);
    });
    const st = $('#startcruise');
    if (st) st.addEventListener('click', () => closeIntro(() => set(true)));
    // ?cruise=1：資料準備好就自動關掉開場、開始巡航
    if (auto) {
      const tryStart = () => { if (S.mapReady && st && !st.disabled) closeIntro(() => set(true)); else setTimeout(tryStart, 500); };
      tryStart();
    }
    render();
  }
  return { init, set, next, stop, SPOTS, get on() { return C.on; }, get phase() { return C.phase; } };
})();
Cruise.init();
