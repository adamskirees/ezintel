"""'How fast could an AI guess it?' test.

Runs entirely in the visitor's browser (inside a small embedded page), so what they
type is never sent to EZIntel's server, stored or logged. Uses zxcvbn, Dropbox's
open-source password strength estimator, loaded from jsDelivr with an integrity
hash so a tampered copy won't run.
"""

ZXCVBN_URL = "https://cdn.jsdelivr.net/npm/zxcvbn@4.4.2/dist/zxcvbn.js"
ZXCVBN_SRI = "sha384-LXuP8lknSGBOLVn4fwVOl+rWR+zOEtZx6CF9ZLaN6gKBgLByU4D79VWWjV4/gefq"

HTML = """
<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  body {font-family: "Source Sans Pro", system-ui, sans-serif; color:#14243B; margin:0; padding:4px;}
  .modes {display:flex; gap:8px; margin-bottom:10px;}
  .modes button {flex:1; padding:8px; border:1px solid #CBD9EC; background:#F5F8FC; border-radius:8px;
                 font-size:15px; cursor:pointer; color:#14243B;}
  .modes button.on {background:#1F4E8C; color:#fff; border-color:#1F4E8C; font-weight:600;}
  .row {display:flex; gap:8px;}
  input {flex:1; font-size:18px; padding:10px 12px; border:1px solid #CBD9EC; border-radius:8px; outline:none;}
  input:focus {border-color:#1F4E8C;}
  input.hide {-webkit-text-security: disc;}
  .eye {padding:0 12px; border:1px solid #CBD9EC; background:#F5F8FC; border-radius:8px; cursor:pointer; font-size:14px;}
  .private {font-size:13px; color:#1E8E3E; margin:6px 0 12px;}
  .card {border:1px solid #DCE3EC; border-radius:10px; padding:14px; background:#F9FBFD; display:none;}
  .big {font-size:22px; font-weight:700; margin:2px 0 6px;}
  .dot {font-size:22px; vertical-align:middle;}
  .bar {height:10px; background:#E5EAF1; border-radius:6px; overflow:hidden; margin:8px 0 12px;}
  .bar div {height:100%; width:0; transition: width .3s;}
  ul {margin:6px 0 0 18px; padding:0;} li {margin:3px 0;}
  .muted {color:#5A6B82; font-size:13px;}
  .loading {color:#5A6B82;}
</style></head>
<body>
  <div class="modes">
    <button id="mPass" class="on" onclick="setMode('password')">Password</button>
    <button id="mUser" onclick="setMode('username')">Username</button>
  </div>
  <div class="row">
    <input id="box" class="hide" type="text" autocomplete="off" autocapitalize="off" spellcheck="false"
           placeholder="Type a password to test">
    <button class="eye" id="eye" onclick="toggleEye()">Show</button>
  </div>
  <div class="private">&#9679; Private: this test runs only on your device. Nothing you type is sent, saved or seen by anyone.</div>
  <div id="loading" class="loading">Loading the guesser...</div>
  <div class="card" id="card">
    <div id="label" class="muted"></div>
    <div class="big"><span class="dot" id="dot">&#9679;</span> <span id="time"></span></div>
    <div class="bar"><div id="fill"></div></div>
    <div id="verdict"></div>
    <ul id="tips"></ul>
  </div>
<script>
  let mode = 'password';
  const GAME_WORDS = ['roblox','robux','fortnite','vbucks','minecraft','discord','nitro','steam','xbox','playstation',
    'nintendo','pokemon','valorant','gamer','gaming','epic','twitch','youtube','tiktok','creeper','noob','pro'];
  const COLORS = ['#D93025', '#D93025', '#D4A000', '#1E8E3E', '#1E8E3E'];
  const box = document.getElementById('box');

  function setMode(m) {
    mode = m;
    document.getElementById('mPass').className = m === 'password' ? 'on' : '';
    document.getElementById('mUser').className = m === 'username' ? 'on' : '';
    box.placeholder = m === 'password' ? 'Type a password to test' : 'Type a username to test';
    if (m === 'username') { box.classList.remove('hide'); document.getElementById('eye').textContent = 'Hide'; }
    run();
  }
  function toggleEye() {
    box.classList.toggle('hide');
    document.getElementById('eye').textContent = box.classList.contains('hide') ? 'Show' : 'Hide';
  }
  function kidTime(seconds) {
    if (seconds < 1) return 'instantly';
    const units = [[60, 'second'], [60, 'minute'], [24, 'hour'], [365, 'day'], [100, 'year'], [10, 'century']];
    let v = seconds, name = 'second';
    for (const [n, u] of units) { name = u; if (v < n) break; v = v / n; }
    if (name === 'century' && v >= 10) return 'more than 1,000 years';
    v = Math.round(v);
    return 'in about ' + v + ' ' + name + (v === 1 ? '' : 's');
  }
  function run() {
    const val = box.value;
    const card = document.getElementById('card');
    if (!val || typeof zxcvbn === 'undefined') { card.style.display = 'none'; return; }
    // Game words count as easy to guess, since guessers try them first for gamers.
    const r = zxcvbn(val, GAME_WORDS);
    // An AI-powered guessing tool making 10,000 guesses a second (attacking a stolen, properly protected password list).
    const secs = r.crack_times_seconds.offline_slow_hashing_1e4_per_second;
    const score = r.score;  // zxcvbn's 0-4 rating, which also sets the time shown
    card.style.display = 'block';
    document.getElementById('dot').style.color = COLORS[score];
    document.getElementById('fill').style.background = COLORS[score];
    document.getElementById('fill').style.width = ((score + 1) * 20) + '%';
    const tips = [];
    if (mode === 'password') {
      document.getElementById('label').textContent = 'An AI guessing machine (10,000 guesses every second) would crack this password:';
      document.getElementById('time').textContent = kidTime(secs);
      document.getElementById('verdict').innerHTML = [
        '<b>Way too easy!</b> This is one of the first things a guesser would try.',
        '<b>Too easy.</b> A guesser would get this very quickly.',
        '<b>Getting there.</b> OK for small things, but not for important accounts.',
        '<b>Strong!</b> This would take a guesser a really long time.',
        '<b>Super strong!</b> This would take a guesser ages. Nice work!'][score];
      if (r.feedback.warning) tips.push(r.feedback.warning);
      r.feedback.suggestions.forEach(s => tips.push(s));
      if (score < 3) tips.push('Try 4 random words stuck together, like "purple-taco-rocket-lamp". Long beats tricky!');
      tips.push('Use a different password for every game and app, so one leak can\\'t unlock the rest.');
      tips.push('Turn on 2-step login (a code on your phone or email) wherever you can.');
    } else {
      document.getElementById('label').textContent = 'An AI guessing machine (10,000 guesses every second) could find this username:';
      document.getElementById('time').textContent = kidTime(secs);
      const year = /(19[5-9]\\d|20[0-2]\\d)/.test(val);
      const age = /(^|[^0-9])(\\d{1,2})($|[^0-9])/.test(val) && !year;
      // For usernames, the colour is about privacy, not strength.
      const c = (year || age) ? COLORS[1] : COLORS[4];
      document.getElementById('dot').style.color = c;
      document.getElementById('fill').style.background = c;
      document.getElementById('verdict').innerHTML = (year || age)
        ? '<b>Careful!</b> Your username might be giving away personal info.'
        : (r.score <= 1 ? '<b>Easy to guess</b>, which is fine for a username, as long as it doesn\\'t reveal who you are.'
                      : '<b>Nice.</b> Hard to guess, and it doesn\\'t seem to give away personal info.');
      if (year) tips.push('It has what looks like a birth year in it. Strangers can use that to work out your age.');
      if (age) tips.push('It has a number that might be your age. Best to leave that out.');
      tips.push('Don\\'t use your real name, school, suburb or birthday in a username.');
      tips.push('Never use your username (or part of it) inside your password. Guessers try that first!');
      tips.push('Use a different username for gaming than for school or family accounts.');
    }
    document.getElementById('tips').innerHTML = tips.map(t => '<li>' + t.replace(/</g, '&lt;') + '</li>').join('');
  }
  box.addEventListener('input', run);
</script>
<script src="__ZXCVBN_URL__" integrity="__ZXCVBN_SRI__" crossorigin="anonymous"
        onload="document.getElementById('loading').style.display='none'; run();"
        onerror="document.getElementById('loading').textContent='The guesser could not load. Check your internet and refresh.';"></script>
</body></html>
""".replace("__ZXCVBN_URL__", ZXCVBN_URL).replace("__ZXCVBN_SRI__", ZXCVBN_SRI)
