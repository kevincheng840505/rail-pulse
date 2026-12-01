/* ===== 城市巡航：鏡頭慢慢繞著各地的城市與地標飛，左下角打上地名字卡 =====
   每一站約 40 秒：畫面淡出 → 換到下一個地方（等圖磚與建築網格準備好）→ 淡入，鏡頭慢慢繞一圈，
   字卡沿用網站的毛玻璃面板：最上面一行等寬小字的經緯度與時間，接著地名、所在的區，
   再一句依白天、黃昏、夜晚不同的短句；左邊的色條依北、中、南、東部換色，底下一條細線倒數這一站還剩多久。
   漫遊時大約每四次也會插一段巡航。網址加 ?cruise=1 直接開始巡航（直播用），?cruise=0 關閉這個功能。 */
const Cruise = (() => {
  const q = new URLSearchParams(location.search);
  const disabled = q.get('cruise') === '0', auto = q.get('cruise') === '1';
  const SHOT_SEC = 40;
  // 景點：ll 鏡頭繞的中心；st 用車站座標（[系統, 站名]）；z 縮放、p 俯角、b 起始方位、spin 每秒轉幾度
  const SPOTS = [
    { name: '台北 101', area: '台北市・信義區', tone: 'n', mood: { day: '玻璃帷幕映著午後的雲', dusk: '下班的人潮往捷運站走', night: '樓下的窗一格一格亮起來' }, ll: [121.5652, 25.0345], z: 15.5, p: 64, b: 20, spin: 1.1 },
    { name: '淡江大橋', area: '新北市・淡水河口', tone: 'n', mood: { day: '河口的風把船吹得很慢', dusk: '太陽往台灣海峽沉下去', night: '橋燈沿著河口排成一條線' }, ll: [121.4170, 25.1735], z: 14.9, p: 66, b: -30, spin: -0.9 },
    { name: '台北車站', area: '台北市・中正區', tone: 'n', mood: { day: '南來北往的列車在地底交會', dusk: '趕車的人加快了腳步', night: '末班車之前的大廳' }, st: ['TRA', '台北'], z: 15.8, p: 62, b: 40, spin: 1.0 },
    { name: '大港橋與海音館', area: '高雄市・蓬萊港區', tone: 's', mood: { day: '白色的殼停在港邊', dusk: '渡輪在港內來來回回', night: '港邊的步道還有人在散步' }, ll: [120.2885, 22.6178], z: 16.3, p: 62, b: 30, spin: -1.0 },
    { name: '85 大樓', area: '高雄市・苓雅區', tone: 's', mood: { day: '港都最高的那一棟', dusk: '旗津那邊的天空變成橘色', night: '整片海灣都點上了燈' }, ll: [120.3010, 22.6125], z: 15.2, p: 66, b: -60, spin: 1.0 },
    { name: '高鐵台中站', area: '台中市・烏日區', tone: 'c', mood: { day: '每幾分鐘就有一班南下北上', dusk: '田邊的站燈亮了', night: '最後幾班高鐵正在進站' }, st: ['THSR', '台中'], z: 15.4, p: 60, b: -20, spin: 0.9 },
    { name: '台中車站', area: '台中市・中區', tone: 'c', mood: { day: '新站和紅磚老站並排', dusk: '綠川邊慢慢暗下來', night: '高架上的區間車還在跑' }, st: ['TRA', '台中'], z: 15.9, p: 62, b: 120, spin: -1.0 },
    { name: '新竹車站', area: '新竹市・東區', tone: 'n', mood: { day: '一百多歲的車站還在用', dusk: '風從頭前溪那邊吹過來', night: '東門城的方向還很熱鬧' }, st: ['TRA', '新竹'], z: 15.9, p: 62, b: 60, spin: 1.0 },
    { name: '台南車站', area: '台南市・東區', tone: 's', mood: { day: '老城的屋頂一片一片', dusk: '巷子裡飄出晚餐的味道', night: '府城的夜才正要開始' }, st: ['TRA', '台南'], z: 15.9, p: 62, b: -40, spin: -1.0 },
    { name: '中正紀念堂', area: '台北市・中正區', tone: 'n', mood: { day: '藍色屋頂底下是很大的廣場', dusk: '廣場上有人在練舞', night: '白牆打上了燈' }, ll: [121.5218, 25.0346], z: 16.2, p: 60, b: 110, spin: 1.0 },
    { name: '總統府', area: '台北市・中正區', tone: 'n', mood: { day: '紅磚塔樓對著凱達格蘭大道', dusk: '博愛特區的車慢慢少了', night: '塔樓的燈一直亮著' }, ll: [121.5120, 25.0400], z: 16.4, p: 60, b: 250, spin: -1.0 },
    { name: '圓山大飯店', area: '台北市・中山區', tone: 'n', mood: { day: '紅柱黃瓦站在劍潭山邊', dusk: '基隆河上反著晚霞', night: '山腰上一整排暖色的窗' }, ll: [121.5263, 25.0786], z: 16.0, p: 62, b: 200, spin: 1.0 },
    { name: '台中國家歌劇院', area: '台中市・西屯區', tone: 'c', mood: { day: '白色的牆上開了一個個洞', dusk: '七期的大樓一棟棟亮燈', night: '散場的人往公園走' }, ll: [120.6405, 24.1629], z: 16.6, p: 60, b: 40, spin: 1.0 },
    { name: '彰化扇形車庫', area: '彰化縣・彰化市', tone: 'c', mood: { day: '火車頭一格一格停好', dusk: '轉車台轉了半圈', night: '車庫裡還有人在保養' }, ll: [120.5401, 24.0859], z: 17.0, p: 60, b: 10, spin: -1.0 },
    { name: '赤崁樓', area: '台南市・中西區', tone: 's', mood: { day: '兩座樓閣疊著屋簷', dusk: '民族路的攤子陸續開了', night: '紅牆在燈下更紅' }, ll: [120.2026, 22.9976], z: 17.8, p: 60, b: 20, spin: 1.0 },
    { name: '奇美博物館', area: '台南市・仁德區', tone: 's', mood: { day: '白色圓頂在都會公園裡', dusk: '湖面倒映著柱廊', night: '圓頂底下很安靜' }, ll: [120.2263, 22.9344], z: 16.4, p: 58, b: 30, spin: -1.0 },
    { name: '蓮池潭龍虎塔', area: '高雄市・左營區', tone: 's', mood: { day: '兩座塔立在潭面上', dusk: '潭邊有人在散步', night: '塔身的燈映在水裡' }, ll: [120.2925, 22.6805], z: 17.6, p: 62, b: 60, spin: 1.0 },
    { name: '衛武營', area: '高雄市・鳳山區', tone: 's', mood: { day: '白色屋頂像一片樹冠', dusk: '榕樹廣場坐滿了人', night: '屋頂底下還有排練的聲音' }, ll: [120.3424, 22.6229], z: 15.9, p: 58, b: 30, spin: -1.0 },
    { name: '鵝鑾鼻燈塔', area: '屏東縣・恆春鎮', tone: 'e', mood: { day: '台灣最南端的白色燈塔', dusk: '巴士海峽的風很大', night: '燈一圈一圈掃過海面' }, ll: [120.8527, 21.9022], z: 18.0, p: 62, b: 30, spin: 1.0 },
    { name: '基隆港', area: '基隆市・仁愛區', tone: 'e', mood: { day: '郵輪靠在港邊', dusk: '雨好像又要來了', night: '廟口的燈映在港面上' }, st: ['TRA', '基隆'], z: 15.4, p: 64, b: 160, spin: 0.9 },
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
    C.card.innerHTML = '<div class="meta"><span class="ll"></span><span class="tm"></span></div><div class="nm"></div><div class="ar"></div><div class="md"></div><div class="bar"><i></i></div>';
    C.fade = document.createElement('div'); C.fade.id = 'cruisefade';
    document.body.append(C.fade, C.card);
  }
  function showCard(sp) {
    ensureDom();
    const [lon, lat] = sp.at, q = C.card.querySelector.bind(C.card);
    q('.ll').textContent = `${lat.toFixed(2)}°N ${lon.toFixed(2)}°E`;
    q('.tm').textContent = fmtHM(curMin());
    q('.nm').textContent = sp.name;
    q('.ar').textContent = sp.area;
    q('.md').textContent = sp.mood[tod()] || sp.mood.day;
    C.card.dataset.tone = sp.tone || 'n';
    // 底下的細線：這一站還剩多久
    const bar = q('.bar i'), dur = C.on ? SHOT_SEC : ROAM_SEC;
    bar.style.transition = 'none'; bar.style.transform = 'scaleX(1)';
    C.card.classList.remove('on'); void C.card.offsetWidth; C.card.classList.add('on');
    bar.style.transition = `transform ${dur}s linear`; bar.style.transform = 'scaleX(0)';
    clearTimeout(C.cardT); C.cardT = setTimeout(() => C.card.classList.remove('on'), 14000);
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
  // 漫遊只換列車與飛機，不插巡航（巡航要自己按）
  const _roamNext = roamNext;
  roamNext = function () {
    if (C.phase !== 'off' && C.roamShot) stop();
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
