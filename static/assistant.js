const btn = document.getElementById('btn'), hint = document.getElementById('hint'), chat = document.getElementById('chat');
const pills = [...document.querySelectorAll('.pill')];
let lang = new URLSearchParams(location.search).get('lang');
try { lang = lang || localStorage.getItem('lang'); } catch (e) {}
if (!pills.some(p => p.dataset.lang === lang)) lang = 'hi-IN';
function setLang(l) {
  lang = l;
  try { localStorage.setItem('lang', l); } catch (e) {}
  pills.forEach(p => p.classList.toggle('on', p.dataset.lang === l));
}
pills.forEach(p => p.onclick = () => setLang(p.dataset.lang));
setLang(lang);

let ctx, source, proc, stream, samples = [], recording = false, timer;
function step(n) { [1, 2, 3].forEach(i => document.getElementById('s' + i).classList.toggle('on', i === n)); }
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; }

btn.onclick = async () => {
  if (recording) { stopRec(); return; }
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
  catch (e) { hint.textContent = 'Microphone not allowed. Please allow the microphone and use HTTPS.'; return; }
  ctx = new AudioContext();
  source = ctx.createMediaStreamSource(stream);
  proc = ctx.createScriptProcessor(4096, 1, 1);
  samples = [];
  proc.onaudioprocess = e => samples.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  source.connect(proc); proc.connect(ctx.destination);
  recording = true;
  btn.classList.add('rec'); btn.textContent = '⏹';
  hint.textContent = 'Listening... tap again when you finish';
  step(1);
  timer = setTimeout(stopRec, 20000);
};

async function stopRec() {
  recording = false; clearTimeout(timer);
  proc.disconnect(); source.disconnect();
  stream.getTracks().forEach(t => t.stop());
  const rate = ctx.sampleRate; ctx.close();
  btn.classList.remove('rec');
  let total = 0; samples.forEach(s => total += s.length);
  if (total < rate * 0.5) { hint.textContent = 'Too short. Please speak for at least one second.'; btn.textContent = '🎤'; step(0); return; }
  const merged = new Float32Array(total); let off = 0;
  samples.forEach(s => { merged.set(s, off); off += s.length; });
  btn.disabled = true; btn.textContent = '⏳'; hint.textContent = 'Please wait a moment...'; step(2);
  try { await send(toWav(merged, rate)); }
  catch (e) { hint.textContent = 'Error: ' + e.message; step(0); }
  btn.disabled = false; btn.textContent = '🎤';
}

async function send(wav) {
  const sent = lang;
  const form = new FormData();
  form.append('audio', wav, 'speech.wav');
  form.append('lang', sent);
  const res = await fetch('/ask', { method: 'POST', body: form });
  const data = await res.json();
  if (data.error) { hint.textContent = data.error; step(0); return; }

  const label = (pills.find(p => p.dataset.lang === sent) || {}).textContent || sent;
  const u = el('div', 'bubble user');
  u.appendChild(el('span', 'tag', label)); u.appendChild(el('br'));
  u.appendChild(document.createTextNode(data.transcript));
  chat.prepend(u);

  const b = el('div', 'bubble bot');
  b.appendChild(el('div', null, data.answer));
  data.schemes.forEach(s => {
    const a = el('a', 'mini', s.name + ' · view details and official link →');
    a.href = '/scheme/' + s.id;
    b.appendChild(a);
  });
  const player = el('audio'); player.controls = true;
  player.src = 'data:audio/wav;base64,' + data.audio;
  player.onplay = () => step(3); player.onended = () => step(0);
  b.appendChild(player);
  chat.prepend(b);
  hint.textContent = 'Tap the microphone to ask another question';
  player.play().catch(() => {});
}

function toWav(s, rate) {
  const n = s.length, out = new DataView(new ArrayBuffer(44 + n * 2));
  const str = (o, t) => { for (let i = 0; i < t.length; i++) out.setUint8(o + i, t.charCodeAt(i)); };
  str(0, 'RIFF'); out.setUint32(4, 36 + n * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
  out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
  out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true);
  out.setUint16(32, 2, true); out.setUint16(34, 16, true); str(36, 'data'); out.setUint32(40, n * 2, true);
  for (let i = 0, o = 44; i < n; i++, o += 2) { const v = Math.max(-1, Math.min(1, s[i])); out.setInt16(o, v < 0 ? v * 0x8000 : v * 0x7FFF, true); }
  return new Blob([out], { type: 'audio/wav' });
}