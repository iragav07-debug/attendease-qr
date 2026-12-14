(function(){
  const sid = window.LIVE_SESSION_ID, rot = window.LIVE_ROTATION || 30;
  const container = document.getElementById('qrContainer');
  const cdEl = document.getElementById('countdown');
  const ring = document.getElementById('ring');
  const pres = document.getElementById('presentCount');
  const pend = document.getElementById('pendingCount');
  const rost = document.getElementById('roster');
  let rem = rot;
  function drawRing(f){
    const r=54, c=2*Math.PI*r;
    ring.innerHTML = `<svg viewBox="0 0 120 120" width="120" height="120">
      <circle cx="60" cy="60" r="${r}" fill="none" stroke="#E2E8F0" stroke-width="8"/>
      <circle cx="60" cy="60" r="${r}" fill="none" stroke="#1E6BFF" stroke-width="8"
        stroke-dasharray="${c}" stroke-dashoffset="${c*(1-f)}" transform="rotate(-90 60 60)" stroke-linecap="round"/>
    </svg>`;
  }
  async function refresh(){
    try{
      const r = await fetch(`/teacher/session/${sid}/challenge`, {credentials:'same-origin'});
      if(!r.ok) return;
      const d = await r.json(); if(!d.ok) return;
      container.innerHTML = d.svg; rem = rot; cdEl.textContent = rem; drawRing(1);
    }catch(e){}
  }
  async function status(){
    try{
      const r = await fetch(`/teacher/session/${sid}/status`, {credentials:'same-origin'});
      if(!r.ok) return;
      const d = await r.json();
      pres.textContent = d.present; pend.textContent = d.pending;
      if(d.status !== 'active'){ clearInterval(timer); location.href='/teacher/'; }
    }catch(e){}
  }
  async function roster(){
    try{
      const r = await fetch(`/teacher/session/${sid}/roster`, {credentials:'same-origin'});
      if(!r.ok) return;
      const d = await r.json();
      rost.innerHTML = d.rows.map(x => `<div class="roster-row ${x.present?'present':''}">
        <span>${x.roll} · ${x.name}</span><span>${x.present?'✓ Present':'—'}</span></div>`).join('');
    }catch(e){}
  }
  refresh(); status(); roster();
  const timer = setInterval(() => {
    rem -= 1;
    if(rem<=0) refresh(); else { cdEl.textContent = rem; drawRing(rem/rot); }
    status(); roster();
  }, 1000);
})();
