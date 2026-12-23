const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const store = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
const root = document.documentElement, main = $('main');

/* background follows scroll, one update per frame */
const bg = $('.bg'); let queued = false;
const paint = () => { queued = false; const max = root.scrollHeight - innerHeight; bg.style.setProperty('--p', max > 0 ? Math.min(1, Math.max(0, scrollY / max)).toFixed(3) : 0); };
const queue = () => { if (!queued) { queued = true; requestAnimationFrame(paint); } };
addEventListener('scroll', queue, { passive: true }); addEventListener('resize', queue); paint();

$('#theme').onclick = () => { const t = root.dataset.theme === 'dark' ? 'light' : 'dark'; root.dataset.theme = t; store('t', t); };
$$('[data-lang]').forEach(a => a.onclick = () => store('l', a.dataset.lang));
addEventListener('click', e => { const m = $('.langs'); if (m.open && !m.contains(e.target)) m.open = false; });

function copyText(button, text) {
  const label = $('span', button), old = label.textContent;
  const done = () => { label.textContent = main.dataset.copied; setTimeout(() => label.textContent = old, 1500); };
  const fallback = () => { const a = document.createElement('textarea'); a.value = text; document.body.append(a); a.select(); document.execCommand('copy'); a.remove(); done(); };
  navigator.clipboard ? navigator.clipboard.writeText(text).then(done, fallback) : fallback();
}
$$('.cp').forEach(b => b.onclick = () => copyText(b, $('code', b.closest('.code')).textContent));
const md = $('.copymd'); if (md) md.onclick = () => copyText(md, $('.raw').value);
$$('[data-agent]').forEach(b => b.onclick = () => {
  $$('[data-agent]').forEach(x => x.setAttribute('aria-selected', x === b));
  $$('.pane').forEach((p, i) => p.hidden = i !== +b.dataset.agent);
});
const side = $('.side'); if (side && matchMedia('(max-width:760px)').matches) side.open = false;

/* Before/after player. Both files share the exact same picture stream, so comparing is just
   muting and unmuting one video: it never reloads, seeks or stutters. */
const video = $('video');
if (video) {
  const screen = video.parentElement, seek = $('.seek'), out = $('output'), seg = $('.seg');
  const time = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  let idle, frame;
  const sound = on => { video.muted = !on; seg.classList.toggle('after', on); $$('[data-sound]').forEach(b => b.setAttribute('aria-pressed', (b.dataset.sound === '1') === on)); };
  const update = () => { const d = video.duration || 17.4; seek.value = video.currentTime / d * 1000; out.textContent = `${time(video.currentTime)} / ${time(d)}`; };
  const tick = () => { update(); if (!video.paused) frame = requestAnimationFrame(tick); };
  const toggle = () => video.paused ? video.play() : video.pause();
  const wake = () => { screen.classList.remove('idle'); clearTimeout(idle); idle = setTimeout(() => screen.classList.add('idle'), 2200); };
  $$('[data-sound]').forEach(b => b.onclick = () => sound(b.dataset.sound === '1'));
  $('.big').onclick = $('.toggle').onclick = video.onclick = () => { toggle(); wake(); };
  video.onplay = () => { screen.classList.add('playing', 'started'); cancelAnimationFrame(frame); tick(); wake(); };
  video.onpause = () => screen.classList.remove('playing');
  video.ontimeupdate = update;
  seek.oninput = () => { screen.classList.add('started'); video.currentTime = seek.value / 1000 * (video.duration || 17.4); };
  screen.onpointermove = wake;
  $('.full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : screen.requestFullscreen ? screen.requestFullscreen() : video.webkitEnterFullscreen();
  sound(true);
}

addEventListener('load', () => { if (window.mermaid) { mermaid.initialize({ startOnLoad: false, theme: root.dataset.theme === 'dark' ? 'dark' : 'neutral' }); mermaid.run(); } });
fetch('https://api.github.com/repos/Aymendjmax/Resol-ui-motion-sound-skill').then(r => r.json()).then(j => { if (j.stargazers_count != null) $('#stars').textContent = j.stargazers_count; }).catch(() => {});
