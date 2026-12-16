"""The 'Why EZIntel stands out' spoken pitch, shown in the top banner next to the logo.

The banner is a small embedded page so the play button can use the browser's own
text-to-speech (speechSynthesis). Nothing is sent anywhere: the voice comes from the
visitor's own computer or phone.
"""

import html

SCRIPT = [
    "Here's how EZIntel stands out.",
    "Right now, if a small business wants to know whether it's safe online, it has to stitch together a handful "
    "of different tools. One free site checks your website for malware. Another tells you if your email was in a "
    "data breach. Big supplier-rating services grade other companies, but they're built and priced for large "
    "corporations. And outage trackers sit somewhere else again.",
    "EZIntel puts those kinds of checks in one place, and talks in plain English. Every result is a simple "
    "coloured dot, with a picture preview, and a \"What do I do now?\" guide written so simply a kid could follow it.",
    "It starts by asking one question: is this for you, or for your business? Personal users get free tools: a "
    "Sketchy Checker for dodgy links, scam texts, QR codes and fake online shops, an email leak check, game server "
    "status with a spike detector and an outage calendar, a Guess Test that shows how easy your password or "
    "username would be to guess, and a Spot the Scam game to practise.",
    "Businesses get a paid subscription with five watchdogs. The Back-Door Finder looks for doors left open on "
    "your website. Supplier Watchdog gives the companies you rely on a simple A to F grade. The Lost Key Alarm "
    "warns you if secret keys have leaked. Scam-Smasher hunts for lookalike websites pretending to be you, and "
    "helps you write the takedown report. And Outage Radar tells you when something you depend on goes down.",
    "While you sleep, EZIntel keeps checking, around the clock, every hour.",
    "Every check is passive. EZIntel looks the way any visitor could, and never tries to break in. That keeps it "
    "safe and polite.",
    "And it's built with Australian businesses in mind, starting small and growing from there.",
    "And here's something no big security company can say: EZIntel's founder is ten years old. With the help of "
    "his dad, he built something that people of any age can use. If a ten-year-old can build it, anyone can "
    "understand it.",
    "Lots of tools do one of these jobs. EZIntel's difference is doing them together, simply, for people who "
    "aren't security experts.",
]

_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  * {box-sizing:border-box;}
  body {margin:0; font-family:"Source Sans Pro", system-ui, sans-serif; color:#14243B; background:transparent;}
  .hd {display:flex; align-items:center; justify-content:space-between; gap:14px; flex-wrap:wrap;
       padding:12px 18px; border:1px solid #DCE3EC; border-radius:10px;
       background:linear-gradient(90deg,#F5F8FC 0%,#FFFFFF 100%);}
  .brand {display:flex; align-items:center; gap:12px;}
  .logo {width:52px; height:52px; border-radius:10px; display:block;}
  .name {font-size:25px; font-weight:700; line-height:1.1; letter-spacing:-0.01em;}
  .tag {font-size:14px; color:#5A6B82; margin-top:2px;}
  .pills {display:flex; gap:6px; flex-wrap:wrap; margin-top:6px;}
  .pill {font-size:12px; font-weight:600; padding:3px 9px; border-radius:999px; white-space:nowrap;
         background:#EFE8FB; color:#4509AE; border:1px solid #D9C9F5;}
  .pitch {display:flex; align-items:center; gap:6px;}
  .say {font-size:17px; font-weight:700; color:#4509AE; max-width:190px; line-height:1.2; text-align:right;
        cursor:pointer; background:none; border:0; padding:0; font-family:inherit;}
  .arrow {width:70px; height:44px; flex:none;}
  .play {width:58px; height:58px; border-radius:50%; border:0; background:#4509AE; color:#fff; cursor:pointer;
         flex:none; display:flex; align-items:center; justify-content:center;
         box-shadow:0 0 0 0 rgba(69,9,174,.45); animation:pulse 2.2s infinite;}
  .play.on {animation:none; background:#2E0675;}
  .play svg {width:26px; height:26px; fill:#fff;}
  .play:focus-visible, .say:focus-visible, .mini button:focus-visible {outline:3px solid #1F6FD1; outline-offset:3px;}
  @keyframes pulse {0%{box-shadow:0 0 0 0 rgba(69,9,174,.45)} 70%{box-shadow:0 0 0 12px rgba(69,9,174,0)}
                    100%{box-shadow:0 0 0 0 rgba(69,9,174,0)}}
  @media (prefers-reduced-motion: reduce) {.play {animation:none;}}
  .words {display:none; margin-top:8px; padding:10px 14px; border:1px solid #DCE3EC; border-radius:10px;
          background:#F9FBFD;}
  .words.show {display:block;}
  .now {font-size:16px; line-height:1.45; margin:0 0 8px; min-height:1.45em;}
  .mini {display:flex; gap:8px; flex-wrap:wrap; align-items:center; font-size:13px; color:#5A6B82;}
  .mini button {font-size:13px; padding:4px 10px; border:1px solid #CBD9EC; background:#fff; border-radius:6px;
                cursor:pointer; color:#14243B; font-family:inherit;}
  .mini select {font-size:13px; padding:3px 6px; border:1px solid #CBD9EC; border-radius:6px; max-width:240px;
                font-family:inherit; color:#14243B; background:#fff;}
  .all p {font-size:15px; line-height:1.45; margin:0 0 6px; padding:4px 8px; border-left:3px solid transparent;}
  .all p.on {background:#EFE8FB; border-left-color:#4509AE;}
  .all {display:none; max-height:240px; overflow:auto; margin-top:8px;}
  .all.show {display:block;}
  @media (max-width: 640px) {.tag {display:none;} .say {text-align:left;}}
</style></head><body>
<div class="hd">
  <div class="brand">
    <img class="logo" src="__LOGO__" alt="EZIntel logo">
    <div>
      <div class="name">EZIntel</div>
      <div class="tag">Passive threat intelligence for Australian organisations</div>
      <div class="pills">__PILLS__</div>
    </div>
  </div>
  <div class="pitch">
    <button class="say" id="say">Click here to see why EZIntel stands out!</button>
    <svg class="arrow" viewBox="0 0 70 44" aria-hidden="true">
      <path d="M4 10 C 24 2, 42 4, 56 22" fill="none" stroke="#4509AE" stroke-width="3" stroke-linecap="round"/>
      <path d="M47 22 L 58 26 L 59 14" fill="none" stroke="#4509AE" stroke-width="3" stroke-linecap="round"
            stroke-linejoin="round"/>
    </svg>
    <button class="play" id="play" aria-label="Play: why EZIntel stands out">
      <svg id="ico" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>
    </button>
  </div>
</div>
<div class="words" id="words">
  <p class="now" id="now"></p>
  <div class="mini">
    <button id="again">Start again</button>
    <button id="stop">Stop</button>
    <button id="text">Show all the words</button>
    <label>Voice <select id="voice"></select></label>
    <span id="msg"></span>
  </div>
  <div class="all" id="all">__PARAS__</div>
</div>
<script>{
const S = window.speechSynthesis, ps = [...document.querySelectorAll('#all p')];
const play = document.getElementById('play'), ico = document.getElementById('ico'),
      words = document.getElementById('words'), now = document.getElementById('now'),
      msg = document.getElementById('msg'), all = document.getElementById('all');
const PLAY = '<path d="M8 5v14l11-7z"/>', PAUSE = '<path d="M7 5h4v14H7zM13 5h4v14h-4z"/>';
let i = 0, state = 'idle', token = 0;
const pick = document.getElementById('voice');
let voices = [];
function score(v) {
  // Prefer the natural-sounding voices; robotic built-in ones go to the bottom.
  let s = 0;
  if (/natural|neural|online/i.test(v.name)) s += 50;
  if (/premium|enhanced|siri/i.test(v.name)) s += 40;
  if (/google/i.test(v.name)) s += 30;
  if (/en-AU/i.test(v.lang)) s += 8; else if (/en-GB/i.test(v.lang)) s += 4; else if (/en-US/i.test(v.lang)) s += 3;
  if (/espeak|compact|novelty|whisper|zarvox|bells|boing|bubbles|cellos|trinoids|bad news|good news|jester|organ|superstar|wobble|albert|fred|junior|ralph|bahh/i.test(v.name)) s -= 100;
  if (!v.localService) s += 2;
  return s;
}
function loadVoices() {
  if (!S) return;
  voices = S.getVoices().filter(v => /^en/i.test(v.lang)).sort((a, b) => score(b) - score(a));
  let saved = null;
  try { saved = localStorage.getItem('ez-voice'); } catch (e) {}
  pick.innerHTML = voices.map((v, k) =>
    `<option value="${k}">${v.name.replace(/[<>&"]/g, '')}${k === 0 ? ' (best)' : ''}</option>`).join('');
  const k = voices.findIndex(v => v.name === saved);
  if (k >= 0) pick.value = k;
}
function voice() { return voices[+pick.value] || null; }
pick.onchange = () => {
  try { localStorage.setItem('ez-voice', voice() ? voice().name : ''); } catch (e) {}
  if (state === 'playing') { S.cancel(); say(); }
};
function show(k) {
  ps.forEach((p, n) => p.classList.toggle('on', n === k));
  now.textContent = k < ps.length ? ps[k].textContent : 'Finished! Press play to hear it again.';
}
function setIcon() {
  ico.innerHTML = state === 'playing' ? PAUSE : PLAY;
  play.classList.toggle('on', state === 'playing');
  play.setAttribute('aria-label', state === 'playing' ? 'Pause' : 'Play: why EZIntel stands out');
}
function say() {
  if (i >= ps.length) { state = 'idle'; i = 0; show(ps.length); setIcon(); return; }
  show(i);
  // Say it like "Easy Intel", not E-Z-intel. The words on screen still read EZIntel.
  const spoken = ps[i].textContent.replace(/EZIntel/g, 'Easy Intel');
  const u = new SpeechSynthesisUtterance(spoken), v = voice(), t = ++token;
  if (v) u.voice = v;
  u.lang = v ? v.lang : 'en-AU';
  u.rate = 0.95;
  u.onend = () => { if (state === 'playing' && t === token) { i++; say(); } };
  S.speak(u);
}
function start() {
  words.classList.add('show');
  if (!S) { msg.textContent = 'This browser can\\'t talk, so here are the words instead.';
            all.classList.add('show'); show(0); return; }
  if (state === 'playing') { S.pause(); state = 'paused'; msg.textContent = 'Paused.'; }
  else if (state === 'paused') { S.resume(); state = 'playing'; msg.textContent = ''; }
  else { S.cancel(); state = 'playing'; msg.textContent = ''; say(); }
  setIcon();
}
play.onclick = start;
document.getElementById('say').onclick = start;
document.getElementById('again').onclick = () => { if (S) S.cancel(); i = 0; state = 'idle'; start(); };
document.getElementById('stop').onclick = () => {
  if (S) S.cancel(); state = 'idle'; i = 0; setIcon(); words.classList.remove('show'); };
document.getElementById('text').onclick = (e) => {
  const on = all.classList.toggle('show');
  e.target.textContent = on ? 'Hide the words' : 'Show all the words';
};
if (S) { loadVoices(); S.onvoiceschanged = loadVoices; }
}</script>
</body></html>
"""


def banner_html(logo_uri: str, pills: list[str]) -> str:
    """Top banner: logo, name, pills, and the 'why EZIntel stands out' talking button."""
    return (_TEMPLATE
            .replace("__LOGO__", logo_uri)
            .replace("__PILLS__", "".join(f'<span class="pill">{html.escape(p)}</span>' for p in pills))
            .replace("__PARAS__", "".join(f"<p>{html.escape(p)}</p>" for p in SCRIPT)))
