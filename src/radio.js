/* ===== 台灣電台：收聽各電台在網路上公開的直播串流 =====
   電台清單來自 Radio Browser（radio-browser.info，社群維護、開放給各種收音機 App 使用的公開目錄），
   只取台灣（TW）、目錄最近一次檢查還連得上、而且是 https 的串流。清單在瀏覽器裡存一天。
   播放用一般的 <audio>（不經過 Web Audio，所以電台沒開放跨網域也能播）；HLS（.m3u8）在不支援的瀏覽器上
   才去載 hls.js。連不上、一直緩衝的電台會標成「暫時連不上」，不會卡住畫面。
   注意：電台節目有版權，直播到 YouTube 時請用自己的歌單，不要開電台。 */
const Radio = (() => {
  const SERVERS = ['https://de1.api.radio-browser.info', 'https://fi1.api.radio-browser.info', 'https://de2.api.radio-browser.info', 'https://nl1.api.radio-browser.info'];
  const CACHE = 'rp.radio.list', DAY = 864e5;
  // 大家比較熟的電台排前面（比對電台名稱）
  const FAMOUS = [/ICRT/i, /警察廣播|警廣|Police Broadcasting/i, /教育電台|教育廣播|National Education Radio/i, /中央廣播|央廣|Rti\b|Radio Taiwan International/i, /中廣|BCC/i, /飛碟|UFO/i, /Hit ?FM/i, /台北電台|臺北電台|Taipei Broadcasting/i, /高雄廣播|Kaohsiung/i, /KISS ?RADIO/i, /好事|Best Radio/i, /客家/i, /原住民|Alian/i, /亞洲電台|Asia FM/i, /POP ?Radio|917/i, /佳音|Good News/i];
  let gen = 0, list = null, loading = null, audio = null, hls = null, cur = null, state = 'idle', err = '', stallT = 0, server = null;
  const bad = new Set(); // 這次開網頁後連不上的電台
  const listeners = new Set();
  const emit = () => listeners.forEach(f => { try { f(); } catch {} });

  const famousRank = s => { const i = FAMOUS.findIndex(r => r.test(s.name)); return i < 0 ? 99 : i; };
  function clean(raw) {
    const seen = new Set(), out = [];
    for (const s of raw) {
      const url = s.url_resolved || s.url;
      if (!url || !/^https:/i.test(url) || s.lastcheckok !== 1) continue; // 網站是 https，http 串流會被瀏覽器擋
      const key = s.name.trim().toLowerCase(); if (seen.has(key)) continue; seen.add(key);
      out.push({ id: s.stationuuid, name: s.name.trim(), url, hls: !!s.hls || /\.m3u8(\?|$)/i.test(url), tags: (s.tags || '').split(',').filter(Boolean).slice(0, 3).join('・'), codec: s.codec || '', kbps: s.bitrate || 0, home: s.homepage || '', votes: s.clickcount || 0 });
    }
    return out.sort((a, b) => famousRank(a) - famousRank(b) || b.votes - a.votes);
  }
  async function fetchJson(path) {
    const order = server ? [server, ...SERVERS.filter(s => s !== server)] : SERVERS.slice().sort(() => Math.random() - 0.5);
    for (const base of order) {
      try {
        const ac = new AbortController(), to = setTimeout(() => ac.abort(), 8000);
        const r = await fetch(base + path, { signal: ac.signal }); clearTimeout(to);
        if (r.ok) { server = base; return await r.json(); }
      } catch {}
    }
    throw new Error('電台目錄暫時連不上');
  }
  function load(force) {
    if (list && !force) return Promise.resolve(list);
    if (loading) return loading;
    if (!force) try { const c = JSON.parse(localStorage.getItem(CACHE)); if (c && Date.now() - c.at < DAY && c.list.length) { list = c.list; setTimeout(emit); return Promise.resolve(list); } } catch {}
    loading = fetchJson('/json/stations/search?countrycode=TW&hidebroken=true&order=clickcount&reverse=true&limit=300')
      .then(raw => { list = clean(raw); try { localStorage.setItem(CACHE, JSON.stringify({ at: Date.now(), list })); } catch {} return list; })
      .finally(() => { loading = null; emit(); });
    return loading;
  }

  function teardown() {
    clearTimeout(stallT);
    if (hls) { try { hls.destroy(); } catch {} hls = null; }
    if (audio) { audio.pause(); audio.removeAttribute('src'); try { audio.load(); } catch {} }
  }
  function fail(msg) {
    if (cur) bad.add(cur.id);
    teardown(); state = 'error'; err = msg; emit();
  }
  function loadHlsJs() {
    if (window.Hls) return Promise.resolve(window.Hls);
    return new Promise((ok, no) => { const s = document.createElement('script'); s.src = 'https://cdn.jsdelivr.net/npm/hls.js@1/dist/hls.min.js'; s.onload = () => ok(window.Hls); s.onerror = () => no(new Error('hls')); document.head.appendChild(s); });
  }
  async function play(st) {
    teardown(); const my = ++gen;
    cur = st; state = 'loading'; err = ''; bad.delete(st.id); emit();
    try { localStorage.setItem('rp.radio.last', JSON.stringify(st)); } catch {}
    if (!audio) {
      audio = new Audio(); audio.preload = 'none'; audio.volume = vol;
      audio.addEventListener('playing', () => { if (state !== 'idle') { clearTimeout(stallT); state = 'playing'; emit(); } });
      audio.addEventListener('waiting', () => { if (state === 'playing') { state = 'loading'; emit(); armStall(); } });
      audio.addEventListener('error', () => { if (state !== 'idle') fail('這個電台暫時連不上'); });
    }
    armStall();
    // 告訴目錄有人點了這台（Radio Browser 建議的做法，用來排熱門度）
    if (server) fetch(server + '/json/url/' + st.id).catch(() => {});
    try {
      if (st.hls && !audio.canPlayType('application/vnd.apple.mpegurl')) {
        const H = await loadHlsJs(); if (my !== gen) return;
        if (!H.isSupported()) return fail('這個瀏覽器不能播放這個電台');
        hls = new H({ maxBufferLength: 20 }); hls.loadSource(st.url); hls.attachMedia(audio);
        hls.on(H.Events.ERROR, (e, d) => { if (d && d.fatal && my === gen) fail('這個電台暫時連不上'); });
      } else audio.src = st.url;
      await audio.play();
    } catch (e) {
      if (my !== gen || state === 'idle') return;
      fail(e && e.name === 'NotAllowedError' ? '瀏覽器擋住自動播放，請再按一次播放' : '這個電台暫時連不上');
    }
  }
  // 15 秒還沒出聲就當作連不上
  function armStall() { clearTimeout(stallT); const st = cur; stallT = setTimeout(() => { if (cur === st && state === 'loading') fail('等太久沒有聲音，可能電台暫停播出'); }, 15000); }
  function stop() { gen++; teardown(); if (state !== 'idle') { state = 'idle'; emit(); } }
  let vol = 0.8;
  try { const v = JSON.parse(localStorage.getItem('rp.radio.vol')); if (typeof v === 'number') vol = Math.max(0, Math.min(1, v)); } catch {}

  return {
    load, play, stop,
    get list() { return list; },
    get current() { return cur; },
    get state() { return state; },   // idle、loading、playing、error
    get error() { return err; },
    get on() { return state === 'loading' || state === 'playing'; },
    isBad: id => bad.has(id),
    last() { try { return JSON.parse(localStorage.getItem('rp.radio.last')); } catch { return null; } },
    get volume() { return vol; },
    setVolume(v) { vol = Math.max(0, Math.min(1, v)); if (audio) audio.volume = vol; try { localStorage.setItem('rp.radio.vol', JSON.stringify(vol)); } catch {} },
    onChange(f) { listeners.add(f); },
  };
})();
