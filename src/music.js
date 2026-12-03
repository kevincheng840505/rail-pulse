/* ===== 背景音樂：以 Web Audio 即時合成的 Lofi／咖啡廳曲目（沒有音檔，也沒有版權問題） =====
   每首曲子都有固定的和弦進行、速度、動機與長度，每一小節的內容由「曲目＋小節編號」決定，
   所以同一首每次聽都一樣，也可以拖進度條跳到任何位置。
   音色：鋼琴用帶不和諧泛音與琴槌聲的加法合成，電鋼琴用 FM 合成，整體再過一層錄音帶走音、
   飽和與 sidechain（大鼓響時其他聲音稍微讓開），聽起來比較像真的 lofi 唱片。 */
const Music = (() => {
  let ctx = null, master = null, verb = null, noise = null, timer = null, crackle = null;
  let playing = false, idx = 0, sess = null, pausedAt = 0, cut = 0; // cut：從小節中間開始播時，比這個時間早的音符不排
  const listeners = new Set();
  const emit = () => listeners.forEach(f => { try { f(); } catch {} });
  const hz = m => 440 * Math.pow(2, (m - 69) / 12);
  const rngOf = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

  /* ---------- 和弦 ---------- */
  const Q = { maj7: [0, 4, 7, 11], maj9: [0, 4, 7, 11, 14], m7: [0, 3, 7, 10], m9: [0, 3, 7, 10, 14], 7: [0, 4, 7, 10], 9: [0, 4, 7, 10, 14], 13: [0, 4, 10, 14, 21], sus: [0, 5, 7, 10, 14], m11: [0, 3, 7, 10, 17], '6/9': [0, 4, 9, 14] };
  const NOTE = { C: 0, Db: 1, D: 2, Eb: 3, E: 4, F: 5, Gb: 6, G: 7, Ab: 8, A: 9, Bb: 10, B: 11 };
  // 每個和弦音都放到離中心音最近的八度，相鄰和弦自然會平順地接起來（不會整串跳上跳下）
  function chord(sym, center) {
    const m = sym.match(/^([A-G]b?)(.*)$/), root = NOTE[m[1]], iv = Q[m[2]];
    const bass = 48 + root - (root >= 5 ? 12 : 0); // 低音落在 F2–E3：手機喇叭也聽得到
    let tones = iv.slice(1).map(i => { const pc = (root + i) % 12; let n = center - 6 + ((pc - (center - 6)) % 12 + 12) % 12; return n; }).sort((a, b) => a - b);
    for (let i = 1; i < tones.length; i++) if (tones[i] - tones[i - 1] < 2) tones[i] += 12; // 半音、全音擠在一起時往上移一個八度
    tones = [...new Set(tones)].sort((a, b) => a - b);
    return { root, bass, tones, iv, pcs: new Set(iv.map(i => (root + i) % 12)) };
  }

  const PHRASES = {
    lofi: [
      [[0, 4, 3], [3, 3, 3], [6, 2, 6], [16, 3, 2], [18, 2, 2], [20, 1, 4], [24, 0, 8]],
      [[2, 2, 2], [4, 4, 4], [8, 5, 6], [16, 4, 3], [19, 2, 3], [22, 1, 10]],
      [[0, 7, 2], [2, 6, 2], [4, 4, 6], [12, 2, 4], [16, 3, 6], [24, 2, 8]],
      [[4, 2, 2], [6, 3, 2], [8, 4, 8], [20, 3, 2], [22, 1, 2], [24, 2, 8]],
    ],
    cafe: [
      [[0, 4, 2], [2, 5, 2], [4, 7, 4], [8, 6, 2], [10, 4, 2], [12, 5, 4], [16, 4, 2], [18, 2, 2], [20, 3, 2], [22, 1, 2], [24, 2, 8]],
      [[2, 0, 2], [4, 2, 2], [6, 4, 2], [8, 5, 4], [12, 4, 4], [18, 7, 2], [20, 6, 2], [22, 4, 2], [24, 5, 8]],
      [[0, 7, 4], [4, 5, 2], [6, 4, 2], [8, 2, 4], [14, 4, 2], [16, 5, 4], [20, 4, 2], [22, 2, 2], [24, 4, 8]],
    ],
    bossa: [
      [[0, 4, 3], [3, 5, 3], [6, 4, 2], [8, 2, 6], [16, 3, 3], [19, 4, 3], [22, 2, 2], [24, 1, 8]],
      [[2, 2, 2], [4, 4, 4], [10, 5, 2], [12, 4, 4], [18, 2, 2], [20, 3, 2], [22, 1, 2], [24, 0, 8]],
    ],
  };
  /* ---------- 曲目 ----------
     爵士（cafe：刷鼓、走路貝斯、鋼琴伴奏）兩首保留原樣，其餘六首 2026-12 全部重寫：
     chill（Lofi：擬真鋼琴或電鋼琴、軟鼓）、night（沒有鼓：鋪底和弦＋鋼琴琶音）、
     guitar（尼龍吉他指彈）、bossa（尼龍吉他巴薩節奏）。新曲的旋律都是手寫的八小節樂句（mel），
     每一小節對應和弦進行的同一格：[16 分音符位置, MIDI 音高, 長度]。 */
  const TRACKS = [
    { title: '月台晚風', mood: 'Lofi 鋼琴', style: 'chill', kit: 'lofi', bpm: 74, keys: 'felt', lead: 'felt',
      prog: ['Bbmaj7', 'Am7', 'Gm7', 'Csus', 'Bbmaj7', 'Am7', 'Dm7', 'Csus'],
      mel: [[[2, 72, 2], [4, 74, 2], [6, 77, 4], [12, 74, 2], [14, 72, 2]], [[0, 72, 8], [12, 69, 4]], [[2, 70, 2], [4, 72, 2], [6, 74, 6], [12, 77, 4]], [[0, 79, 6], [8, 77, 4], [12, 74, 4]],
            [[2, 72, 2], [4, 74, 2], [6, 77, 4], [12, 81, 4]], [[0, 79, 6], [8, 76, 4], [12, 72, 4]], [[0, 74, 4], [4, 77, 4], [8, 76, 2], [10, 74, 2], [12, 72, 4]], [[0, 77, 12]]] },
    { title: '窗邊的拿鐵', mood: '咖啡廳爵士', style: 'cafe', bpm: 100, keys: 'piano', lead: 'piano', prog: ['Cm9', 'F13', 'Bbmaj7', 'Ebmaj7', 'Am7', 'D7', 'Gm7', 'G7'], scale: [10, 0, 2, 5, 7] },
    { title: '雨天區間車', mood: 'Lofi 電鋼琴', style: 'chill', kit: 'rim', bpm: 70, keys: 'ep', lead: 'ep',
      prog: ['Ebmaj7', 'Dm7', 'Cm7', 'Fsus', 'Ebmaj7', 'Dm7', 'Gm7', 'Fsus'],
      mel: [[[4, 70, 2], [6, 74, 6], [14, 72, 2]], [[0, 72, 4], [4, 69, 4], [8, 65, 8]], [[4, 67, 2], [6, 70, 2], [8, 74, 4], [12, 72, 4]], [[0, 70, 12]],
            [[4, 70, 2], [6, 74, 2], [8, 79, 6], [14, 77, 2]], [[0, 77, 6], [8, 74, 4], [12, 72, 4]], [[0, 70, 4], [4, 74, 4], [8, 72, 4], [12, 70, 4]], [[0, 72, 8], [8, 70, 8]]] },
    { title: '午後慢車', mood: '木吉他', style: 'guitar', kit: 'shaker', bpm: 80, keys: 'nylon', lead: 'felt',
      prog: ['Gmaj7', 'Em7', 'Cmaj7', 'Dsus', 'Gmaj7', 'Bm7', 'Cmaj7', 'Dsus'],
      mel: [[[0, 74, 4], [4, 78, 4], [8, 79, 6], [14, 78, 2]], [[0, 76, 8], [8, 74, 4], [12, 71, 4]], [[2, 72, 2], [4, 74, 2], [6, 76, 6], [12, 79, 4]], [[0, 81, 6], [8, 79, 4], [12, 76, 4]],
            [[0, 74, 4], [4, 78, 4], [8, 83, 6], [14, 81, 2]], [[0, 78, 8], [8, 74, 4], [12, 76, 4]], [[0, 76, 4], [4, 79, 4], [8, 76, 4], [12, 74, 4]], [[0, 74, 8], [8, 72, 4], [12, 74, 4]]] },
    { title: '夜班列車', mood: '夜晚氛圍', style: 'night', kit: 'none', bpm: 60, keys: 'felt', lead: 'felt',
      prog: ['Cmaj7', 'Em7', 'Am7', 'Fmaj7', 'Dm7', 'Em7', 'Fmaj7', 'Gsus'],
      mel: [[[0, 79, 8], [8, 76, 8]], [[0, 74, 8], [8, 71, 8]], [[0, 72, 12], [12, 76, 4]], [[0, 77, 8], [8, 76, 8]],
            [[0, 77, 8], [8, 74, 8]], [[0, 79, 8], [8, 76, 8]], [[0, 81, 8], [8, 79, 4], [12, 77, 4]], [[0, 79, 16]]] },
    { title: '海線晴天', mood: '輕快咖啡廳', style: 'cafe', bpm: 112, keys: 'piano', lead: 'piano', prog: ['Cmaj7', 'Am7', 'Dm9', 'G13', 'Em7', 'A7', 'Dm7', 'G7'], scale: [0, 2, 4, 7, 9] },
    { title: '山線隧道', mood: 'Lofi 吉他', style: 'chill', kit: 'lofi', bpm: 76, keys: 'ep', lead: 'nylon',
      prog: ['Am7', 'Fmaj7', 'Cmaj7', 'Em7', 'Am7', 'Fmaj7', 'Dm7', 'E7'],
      mel: [[[0, 76, 6], [8, 72, 4], [12, 74, 4]], [[0, 72, 6], [8, 69, 8]], [[4, 67, 2], [6, 72, 2], [8, 76, 6], [14, 74, 2]], [[0, 71, 8], [8, 74, 8]],
            [[0, 76, 4], [4, 79, 4], [8, 76, 4], [12, 72, 4]], [[0, 77, 6], [8, 76, 4], [12, 72, 4]], [[0, 74, 6], [8, 77, 4], [12, 74, 4]], [[0, 71, 8], [8, 68, 8]]] },
    { title: '鳳梨酥與冰咖啡', mood: '巴薩諾瓦', style: 'bossa', kit: 'bossa', bpm: 108, keys: 'nylon', lead: 'ep',
      prog: ['Fmaj7', 'Gm7', 'Am7', 'Gm7', 'Fmaj7', 'Dm7', 'Gm7', 'C9'],
      mel: [[[0, 81, 6], [6, 79, 2], [8, 77, 8]], [[4, 74, 2], [6, 77, 2], [8, 79, 4], [12, 77, 4]], [[0, 76, 8], [8, 72, 8]], [[4, 74, 2], [6, 77, 2], [8, 74, 8]],
            [[0, 81, 4], [4, 84, 4], [8, 81, 8]], [[0, 77, 6], [8, 74, 4], [12, 72, 4]], [[0, 70, 4], [4, 74, 4], [8, 77, 8]], [[0, 76, 8], [8, 74, 4], [12, 72, 4]]] },
  ].map((t, i) => {
    const bar = 240 / t.bpm;
    // 新曲：前奏 4 小節＋整數個八小節段落＋尾奏 4 小節，約 2.5～3 分鐘；爵士維持原本的算法
    const bars = t.mel ? 8 + Math.max(4, Math.round((165 / bar - 8) / 8)) * 8 : Math.max(32, Math.round(170 / bar / 8) * 8 + 4);
    return { ...t, id: i, bar, bars, dur: bars * bar, chords: t.prog.map(c => chord(c, t.mel ? 62 : 64)), motif: t.mel ? null : makeMotif(i, t) };
  });

  /* 旋律動機：手寫的兩小節樂句（16 分音符格 s、五聲音階級數 d、長度 len），每首挑一個，整首都從它變化出來。
     以前是隨機漫步產生的旋律，聽起來沒有方向；這些樂句有起伏、有呼吸（留白），比較像人寫的 */
  function makeMotif(id, t) {
    const list = PHRASES[t.style] || PHRASES.lofi, P = list[(id * 3 + 1) % list.length];
    return P.map(([s, d, len]) => ({ s, d, len }));
  }

  /* ---------- 音色 ---------- */
  function adsr(g, t, a, peak, d, sus, end, rel) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(peak, t + a);
    g.gain.setTargetAtTime(Math.max(0.0001, sus), t + a, d / 3);
    g.gain.setTargetAtTime(0.0001, Math.max(end, t + a + 0.01), rel / 4);
  }
  function osc(type, f, t, end, out, det = 0) {
    const o = ctx.createOscillator(); o.type = type; o.frequency.value = f; o.detune.value = det;
    o.connect(out); o.start(t); o.stop(end); return o;
  }
  // 鋼琴：每個音兩條微微走音的弦（豐富泛音的波形），濾波器由亮慢慢變暗、高音衰減比較快；加上很輕的琴槌聲。
  // 以前用四個正弦波疊出來，聽起來像電子琴
  let pianoWave = null, pianoCtx = null;
  function pianoWaveOf() {
    if (pianoCtx === ctx) return pianoWave;
    const N = 16, re = new Float32Array(N), im = new Float32Array(N);
    for (let n = 1; n < N; n++) im[n] = Math.pow(n, -1.35) * (n % 2 ? 1 : 0.82) * (n === 7 || n === 14 ? 0.3 : 1);
    pianoCtx = ctx; return (pianoWave = ctx.createPeriodicWave(re, im));
  }
  function piano(bus, m, t, len, vel) {
    if (t < cut) return;
    const f = hz(m), dec = Math.max(0.8, Math.min(5, 3.6 - (m - 60) * 0.07)), end = t + len, stopAt = end + 1.0;
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.3;
    const bright = Math.min(9000, f * (2.2 + vel * 4) + 600);
    lp.frequency.setValueAtTime(bright, t); lp.frequency.setTargetAtTime(Math.max(f * 1.6, bright * 0.35), t + 0.01, 0.35 + dec * 0.1);
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.085 * vel, t + 0.005);
    g.gain.setTargetAtTime(0.03 * vel, t + 0.005, 0.12); g.gain.setTargetAtTime(0.0001, t + 0.25, dec / 2.5);
    g.gain.setTargetAtTime(0.0001, end, 0.12);
    g.connect(lp); lp.connect(bus);
    const w = pianoWaveOf();
    for (const det of [-3.5, 3.5]) { const o = ctx.createOscillator(); o.setPeriodicWave(w); o.frequency.value = f; o.detune.value = det; o.connect(g); o.start(t); o.stop(stopAt); }
    const s = ctx.createBufferSource(); s.buffer = noise;
    const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = Math.min(3500, f * 3); bp.Q.value = 0.9;
    const hg = ctx.createGain(); hg.gain.setValueAtTime(0.008 * vel, t); hg.gain.exponentialRampToValueAtTime(0.0001, t + 0.025);
    s.connect(bp); bp.connect(hg); hg.connect(bus); s.start(t, Math.random()); s.stop(t + 0.05);
  }
  // 電鋼琴（Rhodes）：FM 合成。調變量隨時間變小，起音帶一點金屬「叮」聲，之後變得圓潤
  function rhodes(bus, m, t, len, vel) {
    if (t < cut) return;
    const f = hz(m), end = t + len, stopAt = end + 1.2;
    // 調變量比以前小，起音的金屬聲也收斂，聲音比較圓、比較暖
    const g = ctx.createGain(); adsr(g, t, 0.006, 0.12 * vel, 1.4, 0.05 * vel, end, 0.6);
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = Math.min(8000, 2600 + f * 6); lp.Q.value = 0.4;
    g.connect(lp); lp.connect(bus);
    const car = ctx.createOscillator(); car.frequency.value = f; car.detune.value = (Math.random() - 0.5) * 5;
    const mod = ctx.createOscillator(); mod.frequency.value = f;
    const mi = ctx.createGain(); mi.gain.setValueAtTime(f * (0.7 + vel * 1.3), t); mi.gain.setTargetAtTime(f * 0.4, t, 0.4);
    const tine = ctx.createOscillator(); tine.frequency.value = f * 14;
    const ti = ctx.createGain(); ti.gain.setValueAtTime(f * 0.3 * vel, t); ti.gain.setTargetAtTime(0, t, 0.02);
    mod.connect(mi); mi.connect(car.frequency); tine.connect(ti); ti.connect(car.frequency);
    car.connect(g);
    [car, mod, tine].forEach(o => { o.start(t); o.stop(stopAt); });
  }
  // 尼龍弦吉他：三角波＋鋸齒波，濾波器快速關小，像手指撥弦
  function pluck(bus, m, t, len, vel) {
    if (t < cut) return;
    const f = hz(m), end = t + Math.min(len, 1.6), stopAt = end + 0.5;
    const g = ctx.createGain(); adsr(g, t, 0.003, 0.15 * vel, 0.5, 0.02 * vel, end, 0.25);
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 1.5;
    lp.frequency.setValueAtTime(900 + vel * 3500, t); lp.frequency.setTargetAtTime(500, t, 0.12);
    g.connect(lp); lp.connect(bus);
    osc('triangle', f, t, stopAt, g); const sg = ctx.createGain(); sg.gain.value = 0.35; sg.connect(g); osc('sawtooth', f, t, stopAt, sg, 4);
  }

  /* ---------- 新曲用的「算出來的取樣」樂器 ----------
     以前每個音都是幾個振盪器即時疊出來，聲音偏電子、偏刺。新樂器在第一次用到某個音時，
     用物理模型把整個音一次算成一段音訊（之後直接播放這段，比即時振盪器省電）：
     felt：氈布弱音鋼琴（每個泛音各自衰減、高泛音掉得快、略帶非諧和與雙弦拍頻）
     ep：溫暖的電鋼琴（低調變量的 FM，起音只有一點點鐘聲）
     nylon：尼龍弦吉他（Karplus–Strong 撥弦模型，小數延遲修正音準） */
  const SAMPLES = new Map();
  function sampleOf(kind, m) {
    const sr = ctx.sampleRate, key = kind + m + '@' + sr;
    let b = SAMPLES.get(key); if (b) return b;
    const f = hz(m);
    let len, data;
    if (kind === 'felt') {
      const tau = Math.max(1.1, Math.min(4.2, 4.2 - (m - 48) * 0.075)); len = Math.min(4.2, tau * 1.25 + 0.6);
      const N = Math.floor(sr * len); data = new Float32Array(N);
      const B = 0.00008 * Math.pow(2, (m - 60) / 24), K = Math.max(1, Math.min(18, Math.floor(9000 / f)));
      for (let k = 1; k <= K; k++) {
        const fk = f * k * Math.sqrt(1 + B * k * k), a = Math.pow(k, -1.25) * Math.exp(-(k - 1) * 0.1) * (k === 1 ? 1 : 0.85);
        const t1 = tau / (1 + 0.45 * (k - 1)), t2 = 0.18 / (1 + 0.2 * (k - 1));
        for (const det of [-0.0004, 0.0004]) {
          const w = 2 * Math.PI * fk * (1 + det) / sr, c = 2 * Math.cos(w);
          let y1 = Math.sin(det > 0 ? 0.7 : 0), y0 = Math.sin((det > 0 ? 0.7 : 0) - w);
          const r1 = Math.exp(-1 / (t1 * sr)), r2 = Math.exp(-1 / (t2 * sr));
          let e1 = 0.65 * a, e2 = 0.35 * a;
          for (let n = 0; n < N; n++) { const y = c * y1 - y0; y0 = y1; y1 = y; data[n] += y * (e1 + e2); e1 *= r1; e2 *= r2; }
        }
      }
      // 琴槌碰弦的軟聲：很短、很悶的噪音
      let lp = 0; const hl = Math.floor(sr * 0.02);
      for (let n = 0; n < hl; n++) { lp += ((Math.random() * 2 - 1) - lp) * 0.12; data[n] += lp * 0.25 * (1 - n / hl); }
      const atk = Math.floor(sr * 0.004); for (let n = 0; n < atk; n++) data[n] *= n / atk;
    } else if (kind === 'ep') {
      const tau = Math.max(1.0, Math.min(3.6, 3.6 - (m - 48) * 0.06)); len = Math.min(4, tau * 1.2 + 0.5);
      const N = Math.floor(sr * len); data = new Float32Array(N);
      const w = 2 * Math.PI * f / sr, wt = 2 * Math.PI * f * 7.03 / sr;
      for (let n = 0; n < N; n++) {
        const t = n / sr, I = 0.55 + 1.6 * Math.exp(-t / 0.3), env = Math.exp(-t / tau) * Math.min(1, t / 0.003);
        data[n] = (Math.sin(w * n + I * Math.sin(w * n)) * 0.5 + Math.sin(2 * w * n) * 0.1 * Math.exp(-t / 0.8) + Math.sin(3 * w * n) * 0.04 * Math.exp(-t / 0.4) + Math.sin(wt * n) * 0.08 * Math.exp(-t / 0.04)) * env;
      }
    } else { // nylon
      len = Math.min(3.5, 1.8 + (72 - m) * 0.04); const N = Math.floor(sr * len); data = new Float32Array(N);
      const D = sr / f - 0.5, L = Math.ceil(D) + 2, rho = Math.pow(0.001, 1 / (f * Math.max(1.2, 3.2 - (m - 50) * 0.05)));
      // 起始的撥弦：低通過的噪音（指肉撥弦比指甲軟），撥在靠近琴橋 1/5 處的梳狀濾波
      let lp = 0; const init = new Float32Array(L), P = Math.max(1, Math.round(D / 5));
      for (let i = 0; i < L; i++) { lp += ((Math.random() * 2 - 1) - lp) * 0.6; init[i] = lp; }
      for (let i = L - 1; i >= P; i--) init[i] -= init[i - P] * 0.6;
      const rd = x => { const i = Math.floor(x), fr = x - i; return i < 0 ? 0 : (data[i] || 0) * (1 - fr) + (data[i + 1] || 0) * fr; };
      for (let n = 0; n < N; n++) {
        if (n < L) { data[n] = init[n]; continue; }
        data[n] = rho * 0.5 * (rd(n - D) + rd(n - D - 1));
      }
      // 琴身：簡單的一階低通讓聲音圓一點
      let z = 0; for (let n = 0; n < N; n++) { z += (data[n] - z) * 0.75; data[n] = z; }
      const atk = Math.floor(sr * 0.002); for (let n = 0; n < atk; n++) data[n] *= n / atk;
    }
    // 結尾淡出、音量正規化（每個音的峰值一致，力度交給播放時的音量）
    const N = data.length, fo = Math.floor(sr * 0.3); let pk = 0;
    for (let n = 0; n < N; n++) { if (n > N - fo) data[n] *= (N - n) / fo; pk = Math.max(pk, Math.abs(data[n])); }
    const g = 0.5 / (pk || 1); for (let n = 0; n < N; n++) data[n] *= g;
    b = ctx.createBuffer(1, N, sr); b.copyToChannel ? b.copyToChannel(data, 0) : b.getChannelData(0).set(data);
    SAMPLES.set(key, b); return b;
  }
  function sampled(kind, gainK, bright) {
    return (bus, m, t, len, vel) => {
      if (t < cut) return;
      const buf = sampleOf(kind, m), src = ctx.createBufferSource(); src.buffer = buf;
      const g = ctx.createGain(), end = t + len, rel = kind === 'nylon' ? 0.35 : 0.22;
      g.gain.setValueAtTime(gainK * vel, t); g.gain.setTargetAtTime(0.0001, Math.max(end, t + 0.05), rel / 3);
      // 力度越小越暗（真的樂器輕彈時泛音少）
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.4; lp.frequency.value = Math.min(12000, bright * (0.45 + vel * 0.9));
      src.connect(lp); lp.connect(g); g.connect(bus);
      src.start(t); src.stop(Math.min(t + buf.duration, end + rel * 2.5));
    };
  }
  const felt = sampled('felt', 0.5, 8000), ep = sampled('ep', 0.4, 8000), nylon = sampled('nylon', 0.55, 7000);
  // 柔和的鋪底和弦：兩個微微走音的鋸齒波過很低的低通，慢慢淡入淡出
  function pad(bus, m, t, len, vel) {
    if (t < cut) return;
    const f = hz(m), end = t + len, g = ctx.createGain(), lp = ctx.createBiquadFilter();
    lp.type = 'lowpass'; lp.frequency.value = 700 + f * 0.6; lp.Q.value = 0.3;
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.035 * vel, t + Math.min(1.2, len * 0.4));
    g.gain.setTargetAtTime(0.0001, end - 0.2, 0.5);
    lp.connect(g); g.connect(bus);
    for (const d of [-8, 8]) osc('sawtooth', f, t, end + 2.5, lp, d);
  }
  // 預先把這首曲子會用到的音一點一點算好，避免第一次彈到時卡一下
  let warmTimer = 0;
  function warm(T) {
    clearTimeout(warmTimer);
    if (!T.mel || (window.OfflineAudioContext && ctx instanceof OfflineAudioContext)) return;
    const todo = [];
    const add = (kind, m) => { if (kind in { felt: 1, ep: 1, nylon: 1 } && !SAMPLES.has(kind + m + '@' + ctx.sampleRate)) todo.push([kind, m]); };
    T.chords.forEach(C => C.tones.forEach(m => { add(T.keys, m); add(T.keys, m + 12); add(T.keys, m - 12); }));
    T.mel.flat().forEach(([, m]) => add(T.lead, m));
    const step = () => { for (let i = 0; i < 2 && todo.length; i++) { const [k, m] = todo.shift(); sampleOf(k, m); } if (todo.length) warmTimer = setTimeout(step, 30); };
    warmTimer = setTimeout(step, 30);
  }
  const KEYS = { rhodes, piano, pluck, felt, ep, nylon };
  // 貝斯：lofi 是圓潤的長音，咖啡廳／巴薩是撥起來會衰減的低音提琴
  function bass(bus, m, t, len, vel, upright) {
    if (t < cut) return;
    const f = hz(m), end = t + len, stopAt = end + 0.4;
    const g = ctx.createGain();
    if (upright) adsr(g, t, 0.006, 0.34 * vel, 0.35, 0.1 * vel, end, 0.15);
    else adsr(g, t, 0.02, 0.3 * vel, 0.8, 0.2 * vel, end, 0.2);
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.7;
    lp.frequency.setValueAtTime(upright ? 900 : 480, t); lp.frequency.setTargetAtTime(upright ? 380 : 320, t, 0.15);
    g.connect(lp); lp.connect(bus);
    osc('sine', f, t, stopAt, g); const hg = ctx.createGain(); hg.gain.value = 0.5; hg.connect(g); osc('triangle', f, t, stopAt, hg);
    osc('sine', f * 2, t, stopAt, (() => { const x = ctx.createGain(); x.gain.value = 0.25; x.connect(g); return x; })()); // 二倍頻：手機小喇叭也聽得出低音線
  }
  function noiseHit(bus, t, type, f, q, peak, dec, att = 0.001) {
    if (t < cut) return;
    const s = ctx.createBufferSource(); s.buffer = noise; s.playbackRate.value = 0.9 + Math.random() * 0.2;
    const fl = ctx.createBiquadFilter(); fl.type = type; fl.frequency.value = f; fl.Q.value = q;
    const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(peak, t + att); g.gain.setTargetAtTime(0.0001, t + att, dec / 4);
    s.connect(fl); fl.connect(g); g.connect(bus); s.start(t, Math.random() * 1.5); s.stop(t + att + dec + 0.05);
  }
  // 大鼓：低頻正弦往下滑，加一點軟的鼓皮聲；比以前圓、比較不像電子音效
  function kick(S, t, vel) {
    if (t < cut) return;
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.frequency.setValueAtTime(120, t); o.frequency.exponentialRampToValueAtTime(52, t + 0.06); o.frequency.exponentialRampToValueAtTime(44, t + 0.3);
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.65 * vel, t + 0.004); g.gain.setTargetAtTime(0.0001, t + 0.03, 0.08);
    o.connect(g); g.connect(S.drums); o.start(t); o.stop(t + 0.55);
    noiseHit(S.drums, t, 'lowpass', 1200, 0.5, 0.06 * vel, 0.02); // 鼓槌的悶響
    // sidechain：大鼓響的瞬間，和弦與貝斯稍微讓開，再慢慢回來
    const d = S.duck.gain, depth = S.track.style === 'lofi' ? 0.7 : 0.85;
    d.setValueAtTime(1, t); d.linearRampToValueAtTime(depth, t + 0.02); d.setTargetAtTime(1, t + 0.04, 0.12);
  }
  // 小鼓：鼓身的音高加上中頻的響弦噪音，lofi 曲子再過低通，聽起來像取樣自老唱片
  function snare(S, t, vel) {
    if (t < cut) return;
    noiseHit(S.drums, t, 'bandpass', 2200, 0.8, 0.11 * vel, 0.13);
    noiseHit(S.drums, t, 'highpass', 4500, 0.5, 0.05 * vel, 0.1);
    const o = ctx.createOscillator(), g = ctx.createGain(); o.type = 'triangle'; o.frequency.setValueAtTime(230, t); o.frequency.exponentialRampToValueAtTime(175, t + 0.05);
    g.gain.setValueAtTime(0.16 * vel, t); g.gain.setTargetAtTime(0.0001, t + 0.005, 0.03); o.connect(g); g.connect(S.drums); o.start(t); o.stop(t + 0.2);
  }
  // 腳踏鈸：高通的短噪音，音量比以前小，不會一直嘶嘶響
  const hat = (S, t, vel, open) => noiseHit(S.drums, t, 'highpass', 6000, 0.6, (open ? 0.06 : 0.08) * vel, open ? 0.18 : 0.03);
  const brush = (S, t, vel, long) => noiseHit(S.drums, t, 'bandpass', 3600, 1.1, (long ? 0.016 : 0.022) * vel, long ? 0.16 : 0.08, long ? 0.03 : 0.004);
  function rim(S, t, vel) {
    if (t < cut) return;
    noiseHit(S.drums, t, 'bandpass', 1900, 7, 0.14 * vel, 0.04);
    const o = ctx.createOscillator(), g = ctx.createGain(); o.frequency.value = 820; g.gain.setValueAtTime(0.05 * vel, t); g.gain.setTargetAtTime(0.0001, t, 0.012);
    o.connect(g); g.connect(S.drums); o.start(t); o.stop(t + 0.08);
  }

  // 新曲用的軟鼓：小鼓悶一點、短一點；沙鈴代替刺耳的腳踏鈸
  function softSnare(S, t, vel) {
    if (t < cut) return;
    noiseHit(S.drums, t, 'bandpass', 1700, 0.7, 0.08 * vel, 0.14, 0.002);
    noiseHit(S.drums, t, 'lowpass', 5000, 0.4, 0.03 * vel, 0.08);
    const o = ctx.createOscillator(), g = ctx.createGain(); o.type = 'sine'; o.frequency.setValueAtTime(200, t); o.frequency.exponentialRampToValueAtTime(160, t + 0.06);
    g.gain.setValueAtTime(0.1 * vel, t); g.gain.setTargetAtTime(0.0001, t + 0.004, 0.035); o.connect(g); g.connect(S.drums); o.start(t); o.stop(t + 0.25);
  }
  const shaker = (S, t, vel) => noiseHit(S.drums, t, 'bandpass', 6500, 0.9, 0.05 * vel, 0.06, 0.008);
  const softHat = (S, t, vel) => noiseHit(S.drums, t, 'bandpass', 7000, 1.0, 0.1 * vel, 0.045, 0.002);

  /* ---------- 新曲的一小節 ----------
     段落：前奏 4 小節（只有和弦）→ 八小節一段，依序 A（主旋律）、A'（主旋律＋低八度和聲）、B（不唱旋律，和弦換一種彈法）…
     最後一段之後是 4 小節尾奏，最後一個和弦留長音 */
  function scheduleBarNew(S, k) {
    const T = S.track, t0 = S.startAt + k * T.bar, st = T.bar / 16;
    const R = rngOf(T.id * 7919 + k * 104729 + 17);
    const n = T.chords.length, C = T.chords[k % n], next = T.chords[(k + 1) % n];
    const intro = k < 4, outro = k >= T.bars - 4, last = k === T.bars - 1;
    const sec = intro || outro ? -1 : Math.floor((k - 4) / 8), lastSec = Math.floor((T.bars - 9) / 8);
    const part = sec < 0 ? 'x' : sec === lastSec ? 'A2' : ['A', 'A2', 'B'][sec % 3];
    const fade = outro ? Math.max(0.25, 1 - (k - (T.bars - 4)) / 5) : intro ? 0.75 + k * 0.06 : 1;
    const sw = T.style === 'bossa' ? 0.03 : T.style === 'guitar' ? 0.1 : T.style === 'night' ? 0 : 0.16;
    const at = s => t0 + s * st + (s % 2 ? sw * st : 0) + (R() - 0.5) * 0.01;
    const play = KEYS[T.keys], hum = () => 0.9 + R() * 0.2;
    const tones = C.tones, ring = last ? T.bar * 2.5 : 0;

    // 和弦／伴奏
    if (T.style === 'chill') {
      const roll = 0.018 + R() * 0.012;
      tones.forEach((m, i) => play(S.keys, m, at(0) + i * roll, T.bar * 0.92 + ring, 0.42 * fade * hum()));
      if (!last && part !== 'x' && R() < (part === 'B' ? 0.75 : 0.4)) tones.slice(-2).forEach((m, i) => play(S.keys, m, at(10) + i * 0.02, st * 5, 0.26 * fade));
      if (part === 'B' && R() < 0.6) play(S.keys, tones[tones.length - 1] + 12, at(R() < 0.5 ? 6 : 14), st * 2, 0.2 * fade);
    } else if (T.style === 'night') {
      tones.forEach(m => pad(S.keys, m, t0, T.bar + 0.3 + ring, 0.9 * fade));
      const arp = [...tones, tones[0] + 12, tones[1] + 12], ord = part === 'B' ? [0, 2, 1, 3, 2, 4, 3, 5] : [0, 1, 2, 3, 4, 3, 2, 1];
      if (!last) ord.forEach((j, i) => KEYS.felt(S.keys, arp[Math.min(j, arp.length - 1)], at(i * 2), st * 5, (i % 4 ? 0.2 : 0.28) * fade * hum()));
      else tones.forEach((m, i) => KEYS.felt(S.keys, m, at(0) + i * 0.04, ring, 0.3));
    } else if (T.style === 'guitar') {
      // 指彈：大拇指彈根音與五度，其他手指輪流撥和弦音（吉他音域放低一個八度）
      const gt = tones.map(m => m - 12 >= 52 ? m - 12 : m), root = C.bass + 12 < 52 ? C.bass + 12 : C.bass, fifth = root + 7;
      const pat = part === 'B' ? [[0, root], [3, gt[2]], [6, fifth], [8, gt[1]], [10, gt[3] ?? gt[2]], [12, root], [14, gt[2]]]
        : [[0, root], [2, gt[1]], [4, fifth], [6, gt[2]], [8, root], [10, gt[3] ?? gt[1]], [12, fifth], [14, gt[1]]];
      if (!last) pat.forEach(([s, m], i) => play(S.keys, m, at(s), st * 6, ((i === 0 ? 0.6 : 0.42) - (s % 4 ? 0.06 : 0)) * fade * hum()));
      else [root, ...gt].forEach((m, i) => play(S.keys, m, at(0) + i * 0.05, ring, 0.45));
    } else { // bossa
      const gt = tones.slice(0, 3).map(m => m - 12 >= 52 ? m - 12 : m);
      const hits = part === 'B' ? [0, 3, 6, 8, 11, 14] : [0, 3, 6, 10, 12];
      if (!last) hits.forEach((s, j) => gt.forEach((m, i) => play(S.keys, m, at(s) + i * 0.012, st * 2.2, (j % 2 ? 0.34 : 0.42) * fade)));
      else gt.forEach((m, i) => play(S.keys, m, at(0) + i * 0.05, ring, 0.45));
    }

    // 低音
    if (k >= 2) {
      const lb = (m, s, l, v) => bass(S.low, m, at(s), st * l, v * fade, T.style === 'bossa');
      if (last) lb(C.bass, 0, 24, 0.75);
      else if (T.style === 'bossa') { const f5 = C.bass + 7 - (C.bass + 7 > 55 ? 12 : 0); [[0, C.bass, 5], [6, f5, 2], [8, f5, 5], [14, C.bass, 2]].forEach(([s, m, l]) => lb(m, s, l, 0.7)); }
      else if (T.style === 'guitar') { if (part !== 'x') { lb(C.bass, 0, 7, 0.55); lb(C.bass + 7 - (C.bass + 7 > 55 ? 12 : 0), 8, 6, 0.45); } }
      else if (T.style === 'night') { lb(C.bass, 0, 15, 0.5); }
      else {
        lb(C.bass, 0, 9, 0.55);
        if (R() < 0.5) lb(C.bass + 12, 10, 2, 0.4);
        if (R() < 0.45) lb(next.bass + (next.bass > C.bass ? -2 : 2), 14, 2, 0.45);
      }
    }

    // 鼓
    if (!intro && !outro && T.kit !== 'none') {
      const fill = (k - 4) % 8 === 7, v = part === 'B' ? 0.85 : 1;
      if (T.kit === 'lofi' || T.kit === 'rim') {
        (R() < 0.6 ? [0, 10] : [0, 7, 10]).forEach((s, i) => kick(S, at(s), (i ? 0.5 : 0.75) * v));
        [4, 12].forEach(s => T.kit === 'rim' ? rim(S, at(s), 0.32 * v) : softSnare(S, at(s), 0.7 * v));
        for (let s = 0; s < 16; s += 2) softHat(S, at(s), (s % 4 ? 0.5 : 0.85) * hum() * v);
        if (fill) softSnare(S, at(15), 0.35);
      } else if (T.kit === 'shaker') {
        kick(S, at(0), 0.5 * v); if (R() < 0.5) kick(S, at(10), 0.35 * v);
        for (let s = 0; s < 16; s += 2) shaker(S, at(s), (s % 4 ? 0.6 : 1) * hum() * v);
        if (part === 'B') rim(S, at(12), 0.22);
      } else { // bossa
        for (let s = 0; s < 16; s++) shaker(S, at(s), (s % 2 ? 0.45 : 0.75) * v);
        [0, 6, 8, 14].forEach(s => kick(S, at(s), (s % 8 ? 0.3 : 0.42) * v));
        [3, 6, 10, 12].forEach(s => rim(S, at(s), 0.22 * v));
      }
    }

    // 旋律（A 與 A' 段，A' 再加一條低一點的和聲）
    if (part === 'A' || part === 'A2') {
      const lead = KEYS[T.lead], ln = T.mel[k % T.mel.length], lv = T.lead === 'nylon' ? 0.72 : 0.62;
      ln.forEach(([s, m, l], i) => {
        lead(S.lead, m, at(s), l * st * 0.96, lv * (s % 8 === 0 ? 1 : 0.85) * fade * hum());
        if (part === 'A2' && s % 4 === 0 && l >= 4) {
          // 和聲：找低於主旋律的最近和弦音
          const h = [...C.pcs].map(pc => { let x = m - 3 - ((m - 3 - pc) % 12 + 12) % 12; return x; }).filter(x => m - x >= 3).sort((a, b) => b - a)[0];
          if (h != null) lead(S.lead, h, at(s) + 0.01, l * st * 0.9, lv * 0.45 * fade);
        }
      });
    }
  }

  /* ---------- 一小節 ----------
     段落：前奏 4 小節（只有和弦）→ 每 8 小節一段：A 段旋律、A' 段旋律高八度、間奏（只有和弦與鼓）→ 中段 4 小節拿掉鼓 → 尾奏 4 小節 */
  function scheduleBar(S, k) {
    const T = S.track, t0 = S.startAt + k * T.bar, st = T.bar / 16;
    const R = rngOf(T.id * 7919 + k * 104729 + 17);
    const n = T.chords.length, C = T.chords[k % n], next = T.chords[(k + 1) % n];
    const intro = k < 4, outro = k >= T.bars - 4, mid = Math.floor(T.bars / 2 / 4) * 4, brk = k >= mid && k < mid + 4 && T.bars >= 40;
    const block = intro || outro ? -1 : Math.floor((k - 4) / 8) % 3; // 0：A 段、1：A' 段、2：器樂段
    const fade = outro ? Math.max(0.15, 1 - (k - (T.bars - 4)) / 4.5) : intro ? 0.8 + k * 0.05 : 1;
    const sw = T.style === 'bossa' ? 0.04 : T.style === 'cafe' ? 0.3 : 0.2; // 搖擺：反拍往後拖
    const at = s => t0 + s * st + (s % 2 ? sw * st : 0) + (R() - 0.5) * 0.012;
    const play = KEYS[T.keys], keysBus = S.keys;

    // 和弦
    if (T.style === 'lofi') {
      const roll = R() < 0.5 ? 0.025 : 0.012;
      C.tones.forEach((m, i) => play(keysBus, m, at(0) + i * roll, T.bar * 0.97, (0.62 + R() * 0.15) * fade));
      if (R() < 0.35 && !outro) C.tones.slice(-2).forEach((m, i) => play(keysBus, m, at(11) + i * 0.02, T.bar * 0.3, 0.3 * fade));
    } else if (T.style === 'cafe') {
      const pat = [[0, 6], [0, 7, 10], [3, 10], [0, 10, 14]][Math.floor(R() * 4)];
      pat.forEach((s, j) => C.tones.forEach((m, i) => play(keysBus, m, at(s) + i * 0.008, st * (j === pat.length - 1 ? 6 : 4), (j === 0 ? 0.55 : 0.42) * fade)));
    } else {
      [0, 3, 6, 10, 12].forEach((s, j) => C.tones.slice(0, 3).forEach((m, i) => play(keysBus, m, at(s) + i * 0.014, st * 2.4, (j % 2 ? 0.45 : 0.55) * fade)));
    }

    // 低音
    if (k >= 2) {
      if (T.style === 'cafe' && !brk && !intro) {
        const fifth = C.bass + 7 - (C.bass + 7 > 55 ? 12 : 0);
        const walk = [C.bass, R() < 0.5 ? fifth : C.bass + C.iv[1], R() < 0.5 ? C.bass + C.iv[2] : C.bass + 12 - 2, next.bass + (R() < 0.5 ? 1 : -1)];
        walk.forEach((m, b) => bass(S.low, m, at(b * 4), T.bar / 4 * 0.8, (b === 0 ? 0.9 : 0.75) * fade, true));
      } else if (T.style === 'bossa') {
        const fifth = C.bass + 7 - (C.bass + 7 > 55 ? 12 : 0);
        [[0, C.bass, 5], [6, fifth, 2], [8, fifth, 5], [14, C.bass, 2]].forEach(([s, m, l]) => bass(S.low, m, at(s), st * l, 0.8 * fade, true));
      } else {
        bass(S.low, C.bass, at(0), T.bar * 0.6, 0.85 * fade);
        if (R() < 0.55) bass(S.low, C.bass + (R() < 0.5 ? 7 : 12), at(10), T.bar * 0.22, 0.55 * fade);
        if (R() < 0.3) bass(S.low, next.bass + (next.bass > C.bass ? -1 : 1), at(14), st * 2, 0.45 * fade);
      }
    }

    // 鼓
    if (!intro && !outro && !brk) {
      const fill = (k - 4) % 8 === 7;
      if (T.style === 'lofi') {
        const kicks = R() < 0.5 ? [0, 7, 10] : [0, 3, 10];
        kicks.forEach((s, i) => kick(S, at(s), i ? 0.6 : 0.9));
        [4, 12].forEach(s => snare(S, at(s), 0.75));
        for (let s = 0; s < 16; s += 2) hat(S, at(s), (s % 4 ? 0.45 : 0.8) * (0.85 + R() * 0.3), s === 14 && R() < 0.2);
        if (fill) { snare(S, at(14), 0.35); snare(S, at(15), 0.45); }
        else if (R() < 0.3) hat(S, at(15), 0.3);
      } else if (T.style === 'cafe') {
        for (let b = 0; b < 4; b++) brush(S, at(b * 4), 0.8, true);
        [2, 6, 10, 14].forEach(s => brush(S, at(s), 0.45, false));
        [4, 12].forEach(s => rim(S, at(s), 0.45));
        kick(S, at(0), 0.35); if (R() < 0.5) kick(S, at(10), 0.25);
        if (fill) [13, 14, 15].forEach(s => rim(S, at(s), 0.3));
      } else {
        for (let s = 0; s < 16; s++) hat(S, at(s), s % 2 ? 0.25 : 0.45);
        [0, 6, 8, 14].forEach(s => kick(S, at(s), s % 8 ? 0.35 : 0.5));
        [0, 3, 6, 10, 12].forEach(s => rim(S, at(s), 0.35));
      }
    }

    // 旋律：兩小節的動機，第二次變奏，第四句回答；強拍落在和弦音上
    if (block === 0 || block === 1 || brk) {
      const lead = KEYS[T.lead], phrase = Math.floor((k - 4) / 2) % 4, half = (k - 4) % 2;
      const base = 72 + (T.scale[0] > 6 ? T.scale[0] - 12 : T.scale[0]) + (block === 1 && T.style !== 'lofi' ? 12 : 0);
      const sc = []; for (let o = -1; o <= 2; o++) T.scale.forEach(d => sc.push(base - T.scale[0] + d + 12 * o));
      sc.sort((a, b) => a - b);
      const zero = sc.indexOf(sc.find(x => x >= base - 5));
      const shift = phrase === 1 ? 1 : phrase === 3 ? -1 : 0;
      for (const nt of T.motif) {
        if ((nt.s >= 16) !== (half === 1)) continue;
        if (brk && R() < 0.5) continue;
        let di = zero + nt.d + shift;
        if (phrase === 2 && nt.s >= 20) di += R() < 0.5 ? 1 : -1;      // 第三句尾巴變一下
        if (phrase === 3 && nt.s >= 24) di = zero + 2;                  // 第四句收在主音附近
        di = Math.max(0, Math.min(sc.length - 1, di));
        let m = sc[di];
        if (nt.s % 8 === 0 && !C.pcs.has(m % 12)) { const up = sc[di + 1], dn = sc[di - 1]; m = up != null && C.pcs.has(up % 12) ? up : dn != null && C.pcs.has(dn % 12) ? dn : m; }
        const s = nt.s % 16;
        lead(S.lead, m, at(s), nt.len * st * 0.95, (nt.s % 8 === 0 ? 0.75 : 0.6) * fade * (brk ? 0.8 : 1));
      }
    }
  }

  /* ---------- 播放控制 ---------- */
  function makeImpulse(sec, damp) {
    // 殘響：雙聲道各自的噪音，指數衰減，而且越後面越悶（模擬房間吸掉高頻）
    const len = Math.floor(ctx.sampleRate * sec), ib = ctx.createBuffer(2, len, ctx.sampleRate), pre = Math.floor(ctx.sampleRate * 0.015);
    for (let ch = 0; ch < 2; ch++) {
      const d = ib.getChannelData(ch); let lp = 0;
      for (let i = pre; i < len; i++) { const x = i / len, a = 0.6 - 0.55 * x * damp; lp += (Math.random() * 2 - 1 - lp) * a; d[i] = lp * Math.pow(1 - x, 2.6); }
    }
    return ib;
  }
  function init() {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    buildGraph();
  }
  function buildGraph() {
    master = ctx.createGain(); master.gain.value = 0.6;
    // 輕微飽和：讓聲音比較厚、比較「類比」
    const sat = ctx.createWaveShaper(), curve = new Float32Array(1024);
    // 以前推得太用力（整體失真、聲音發扁），現在只留一點溫暖的飽和，再用壓縮器黏合、限幅器擋住破音
    for (let i = 0; i < 1024; i++) { const x = i / 511.5 - 1; curve[i] = Math.tanh(x * 1.1) / Math.tanh(1.1); }
    sat.curve = curve; sat.oversample = '4x';
    const glue = ctx.createDynamicsCompressor(); glue.threshold.value = -20; glue.ratio.value = 2; glue.knee.value = 10; glue.attack.value = 0.03; glue.release.value = 0.25;
    const comp = ctx.createDynamicsCompressor(); comp.threshold.value = -3; comp.ratio.value = 20; comp.knee.value = 0; comp.attack.value = 0.002; comp.release.value = 0.1;
    verb = ctx.createConvolver(); verb.buffer = makeImpulse(2.2, 1);
    const wet = ctx.createGain(); wet.gain.value = 0.26; verb.connect(wet); wet.connect(master);
    master.connect(glue); glue.connect(sat); sat.connect(comp); comp.connect(ctx.destination);
    noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate);
    { const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
  }
  function endSession() {
    if (!sess) return;
    const s = sess, now = ctx.currentTime; sess = null;
    s.bus.gain.cancelScheduledValues(now); s.bus.gain.setValueAtTime(s.bus.gain.value, now); s.bus.gain.linearRampToValueAtTime(0, now + 0.25);
    s.stops.forEach(n => { try { n.stop(now + 0.3); } catch {} });
    setTimeout(() => { try { s.bus.disconnect(); s.send.disconnect(); } catch {} }, 4000);
  }
  function startSession(at) {
    endSession();
    const T = TRACKS[idx], now = ctx.currentTime, lofi = T.style === 'lofi';
    const k = Math.max(0, Math.min(T.bars - 1, Math.floor(at / T.bar)));
    // 訊號流：樂器 → (keys/lead 經過 sidechain duck) → 錄音帶走音 → 音色濾波 → 淡入淡出 → master；另送一份到殘響
    const bus = ctx.createGain(); bus.gain.setValueAtTime(0, now); bus.gain.linearRampToValueAtTime(1, now + (at > 0 ? 0.3 : 0.05));
    bus.connect(master);
    const fresh = !!T.mel; // 新曲：整體稍微收掉刺耳的高頻、錄音帶走音很輕、殘響多一點
    const tone = ctx.createBiquadFilter(); tone.type = 'lowpass'; tone.frequency.value = lofi ? 9500 : fresh ? 11000 : 14000; tone.Q.value = 0.5;
    const low = ctx.createBiquadFilter(); low.type = 'highshelf'; low.frequency.value = 6000; low.gain.value = lofi ? -2.5 : fresh ? -2 : -1;
    tone.connect(low); low.connect(bus);
    const tape = ctx.createDelay(0.1); tape.delayTime.value = 0.02; tape.connect(tone);
    const stops = [];
    // 錄音帶走音（wow 慢、flutter 快）：用延遲時間的微小擺動讓音高輕輕飄
    [[0.45, lofi ? 0.0014 : fresh ? 0.0004 : 0.0005], [5.5, lofi ? 0.00012 : 0.00005]].forEach(([f, d]) => {
      const l = ctx.createOscillator(), g = ctx.createGain(); l.frequency.value = f; g.gain.value = d; l.connect(g); g.connect(tape.delayTime); l.start(now); stops.push(l);
    });
    const duck = ctx.createGain(); duck.connect(tape);
    // 以前低音太重（八成的能量在 150Hz 以下），手機喇叭放不出來，剩下的中頻又太小聲，聽起來又悶又糊。
    // 貝斯改走自己的音軌、音量降低並切掉超低頻；和弦與旋律拉高
    const keys = ctx.createGain(); keys.gain.value = T.keys === 'rhodes' ? 1.7 : fresh ? 1.4 : 1.5; keys.connect(duck);
    const lead = ctx.createGain(); lead.gain.value = 1.5; lead.connect(duck);
    const lowBus = ctx.createGain(); lowBus.gain.value = 0.42;
    const lowHp = ctx.createBiquadFilter(); lowHp.type = 'highpass'; lowHp.frequency.value = 40; lowHp.Q.value = 0.6;
    lowBus.connect(lowHp); lowHp.connect(duck);
    // 電鋼琴的左右顫音（auto-pan）
    if (T.keys === 'rhodes' || T.keys === 'ep') {
      const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
      if (pan) { keys.disconnect(); keys.connect(pan); pan.connect(duck); const l = ctx.createOscillator(), g = ctx.createGain(); l.frequency.value = 3.2; g.gain.value = T.keys === 'ep' ? 0.18 : 0.3; l.connect(g); g.connect(pan.pan); l.start(now); stops.push(l); }
    }
    const drums = ctx.createGain(); drums.gain.value = lofi ? 0.5 : fresh ? 0.4 : 0.45;
    const dlp = ctx.createBiquadFilter(); dlp.type = 'lowpass'; dlp.frequency.value = lofi ? 10000 : fresh ? 12000 : 14000;
    drums.connect(dlp); dlp.connect(tape);
    const send = ctx.createGain(); send.gain.value = lofi ? 0.5 : fresh ? 0.45 : 0.35; duck.connect(send); send.connect(verb);
    // 黑膠底噪：零星的爆音加上很輕的嘶聲，lofi 曲子才有
    if (lofi) {
      if (!crackle) {
        const n = ctx.sampleRate * 4; crackle = ctx.createBuffer(1, n, ctx.sampleRate); const d = crackle.getChannelData(0); let h = 0;
        for (let i = 0; i < n; i++) { h += ((Math.random() * 2 - 1) - h) * 0.25; d[i] = h * 0.05; }
        for (let c = 0; c < 70; c++) { const at = Math.floor(Math.random() * (n - 200)), a = (Math.random() < 0.15 ? 0.9 : 0.35) * (Math.random() < 0.5 ? 1 : -1); for (let j = 0; j < 40; j++) d[at + j] += a * Math.exp(-j / 6) * (j % 2 ? -0.6 : 1); }
      }
      const src = ctx.createBufferSource(); src.buffer = crackle; src.loop = true;
      const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 900;
      const lpf = ctx.createBiquadFilter(); lpf.type = 'lowpass'; lpf.frequency.value = 7000;
      const cg = ctx.createGain(); cg.gain.value = 0.09;
      src.connect(hp); hp.connect(lpf); lpf.connect(cg); cg.connect(bus); src.start(now); stops.push(src);
    }
    sess = { track: T, bus, send, duck, keys, lead, low: lowBus, drums, stops, startAt: now + 0.12 - Math.min(at, T.dur - 0.5), next: k };
    cut = now + 0.1; warm(T);
    clearInterval(timer); timer = setInterval(tick, 100); tick();
  }
  function tick() {
    if (!sess) return;
    const S = sess, T = S.track, now = ctx.currentTime;
    while (S.next < T.bars && S.startAt + S.next * T.bar < now + 0.7) (T.mel ? scheduleBarNew : scheduleBar)(S, S.next++);
    if (now > S.startAt + T.dur + 1.5) { idx = (idx + 1) % TRACKS.length; store('track', idx); startSession(0); emit(); }
  }
  function store(k, v) { try { localStorage.setItem('rp.music.' + k, JSON.stringify(v)); } catch {} }
  try { const v = JSON.parse(localStorage.getItem('rp.music.track')); if (Number.isInteger(v) && v >= 0 && v < TRACKS.length) idx = v; } catch {}

  /* 雨聲：濾波過的白噪音，跟著天氣調整音量（只在音樂開著時出聲） */
  /* 環境音：雨聲與雷聲。跟著天氣出聲，和音樂播放分開，有自己的開關 */
  let rainGain = null, rainLevel = 0, storm = false, ambOn = true;
  try { const v = JSON.parse(localStorage.getItem('rp.music.amb')); if (typeof v === 'boolean') ambOn = v; } catch {}
  const ambWanted = () => ambOn && rainLevel > 0;
  function applyRain() {
    if (!ctx) return;
    if (!rainGain) {
      const s = ctx.createBufferSource(); s.buffer = noise; s.loop = true;
      const bp = ctx.createBiquadFilter(); bp.type = 'bandpass'; bp.frequency.value = 1400; bp.Q.value = 0.4;
      const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 5000;
      rainGain = ctx.createGain(); rainGain.gain.value = 0;
      s.connect(bp); bp.connect(lp); lp.connect(rainGain); rainGain.connect(ctx.destination); s.start();
    }
    if (ambWanted() && ctx.state === 'suspended') ctx.resume().catch(() => {});
    const now = ctx.currentTime;
    rainGain.gain.cancelScheduledValues(now); rainGain.gain.setValueAtTime(rainGain.gain.value, now);
    rainGain.gain.linearRampToValueAtTime(ambWanted() ? rainLevel * 0.08 : 0, now + 2);
    if (!ambWanted() && !playing) setTimeout(() => { if (!playing && !ambWanted() && ctx.state === 'running') ctx.suspend(); }, 2200);
  }
  // 雷聲：低頻的濾波噪音，先一聲裂響再拖長隆隆聲；閃電之後隔一下才傳到（光比聲音快）
  function thunder() {
    if (!ctx || !ambOn || !storm || ctx.state !== 'running') return;
    const t = ctx.currentTime + 0.4 + Math.random() * 1.6, len = 3 + Math.random() * 3, near = Math.random();
    const s = ctx.createBufferSource(); s.buffer = noise; s.loop = true; s.playbackRate.value = 0.5;
    const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.Q.value = 0.8;
    lp.frequency.setValueAtTime(400 + near * 900, t); lp.frequency.exponentialRampToValueAtTime(90, t + len);
    const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.3 + near * 0.35, t + 0.06 + (1 - near) * 0.4);
    // 隆隆聲中間幾次起伏
    for (let k = 1; k <= 3; k++) { const tk = t + len * k / 4.5; g.gain.linearRampToValueAtTime((0.15 + Math.random() * 0.25) * (1 - k / 5), tk); }
    g.gain.exponentialRampToValueAtTime(0.0001, t + len);
    s.connect(lp); lp.connect(g); g.connect(ctx.destination); s.start(t); s.stop(t + len + 0.1);
  }

  /* ---------- 列車音效：到站提示音、平交道鈴聲 ----------
     和音樂、雨聲分開，有自己的開關（rp.music.sfx）。直接接到喇叭，不經過音樂的殘響與壓縮 */
  let sfxOn = true, sfxOut = null, sfxIdle = 0;
  try { const v = JSON.parse(localStorage.getItem('rp.music.sfx')); if (typeof v === 'boolean') sfxOn = v; } catch {}
  function sfxReady() {
    if (!sfxOn) return false;
    if (!ctx) init();
    if (ctx.state === 'suspended') ctx.resume().catch(() => {});
    if (!sfxOut || sfxOut.context !== ctx) { sfxOut = ctx.createGain(); sfxOut.gain.value = 0.9; sfxOut.connect(ctx.destination); }
    // 沒有音樂、雨聲時，音效播完一陣子就讓音訊環境休息（省電）
    clearTimeout(sfxIdle); sfxIdle = setTimeout(() => { if (!playing && !ambWanted() && ctx.state === 'running') ctx.suspend(); }, 4000);
    return ctx.state !== 'closed';
  }
  // 柔和的鐘聲：正弦波基音加一點非整數倍泛音，慢慢衰減
  function bellTone(t, f, vol, len) {
    for (const [k, a] of [[1, 1], [2.76, 0.18], [5.4, 0.05]]) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine'; o.frequency.value = f * k;
      g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(vol * a, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + len / k ** 0.5);
      o.connect(g); g.connect(sfxOut); o.start(t); o.stop(t + len + 0.05);
    }
  }
  // 到站提示音：三個音往上（Sol–Si–Re），輕輕的，不蓋過音樂
  function chime() {
    if (!sfxReady()) return;
    const t = ctx.currentTime + 0.05;
    [[783.99, 0], [987.77, 0.26], [1174.66, 0.52]].forEach(([f, d], i) => bellTone(t + d, f, i === 2 ? 0.07 : 0.06, 1.6));
  }
  // 平交道警報：電子鈴「噹」一聲（兩個不和諧的方波疊在一起，聽起來像警鈴），vol 0~1 依距離
  function crossingBell(vol) {
    if (!sfxReady() || !(vol > 0.01)) return;
    const t = ctx.currentTime + 0.02, g = ctx.createGain(), lp = ctx.createBiquadFilter();
    lp.type = 'lowpass'; lp.frequency.value = 2400;
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(0.05 * vol, t + 0.006); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.32);
    for (const f of [740, 1110]) { const o = ctx.createOscillator(); o.type = 'square'; o.frequency.value = f; o.connect(lp); o.start(t); o.stop(t + 0.35); }
    lp.connect(g); g.connect(sfxOut);
  }

  /* 離線算出一段音樂（測試與試聽用）：把整段的小節一次排好，用 OfflineAudioContext 算成音訊 */
  async function renderOffline(i, sec, from = 0) {
    const saved = { ctx, master, verb, noise, sess, idx, cut, timer, crackle };
    try {
      const SR = 44100; ctx = new OfflineAudioContext(2, Math.ceil(SR * sec), SR); sess = null; crackle = null;
      buildGraph(); idx = i;
      startSession(from); clearInterval(timer);
      const S = sess; while (S.next < S.track.bars && S.startAt + S.next * S.track.bar < sec + 1) (S.track.mel ? scheduleBarNew : scheduleBar)(S, S.next++);
      return await ctx.startRendering();
    } finally { clearInterval(timer); ({ ctx, master, verb, noise, sess, idx, cut, timer, crackle } = saved); }
  }

  const api = {
    renderOffline,
    tracks: TRACKS.map(({ id, title, mood, dur }) => ({ id, title, mood, dur })),
    get playing() { return playing; },
    get index() { return idx; },
    position() { return sess && ctx ? Math.max(0, Math.min(sess.track.dur, ctx.currentTime - sess.startAt)) : pausedAt; },
    onChange(f) { listeners.add(f); },
    setRain(level, isStorm) { rainLevel = level; storm = !!isStorm; applyRain(); },
    get ambient() { return ambOn; },
    setAmbient(on) { ambOn = !!on; try { localStorage.setItem('rp.music.amb', JSON.stringify(ambOn)); } catch {} if (ambOn && !ctx) init(); applyRain(); emit(); },
    // 瀏覽器要在使用者點過畫面之後才能出聲：第一次點擊時建立音訊環境，雨聲才能單獨播放
    unlock() { if (!ambOn) return; if (!ctx) init(); if (ctx.state === 'suspended' && (playing || ambWanted())) ctx.resume().catch(() => {}); applyRain(); },
    thunder,
    chime, crossingBell,
    get sfx() { return sfxOn; },
    setSfx(on) { sfxOn = !!on; try { localStorage.setItem('rp.music.sfx', JSON.stringify(sfxOn)); } catch {} emit(); },
    async play(i, at = 0) {
      if (!ctx) init();
      if (ctx.state === 'suspended') await ctx.resume();
      if (i != null && i !== idx) { idx = ((i % TRACKS.length) + TRACKS.length) % TRACKS.length; store('track', idx); at = 0; }
      playing = true; pausedAt = at; startSession(at); applyRain(); emit();
    },
    start() { return api.play(null, pausedAt); },
    stop() {
      if (!ctx || !playing) return;
      pausedAt = api.position(); playing = false; endSession(); clearInterval(timer); applyRain(); emit();
      setTimeout(() => { if (!playing && !ambWanted()) ctx.suspend(); }, 600);
    },
    toggle() { return playing ? api.stop() : api.start(); },
    next() { return api.play(idx + 1); },
    prev() { return api.position() > 4 ? api.play(null, 0) : api.play(idx - 1); },
    seek(sec) { pausedAt = Math.max(0, Math.min(TRACKS[idx].dur - 1, sec)); if (playing) startSession(pausedAt); emit(); },
  };
  return api;
})();
