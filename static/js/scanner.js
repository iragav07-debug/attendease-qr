(function(){
  const st = document.getElementById('scanStatus');
  const startBtn = document.getElementById('startBtn');
  const stopBtn = document.getElementById('stopBtn');
  let scanner=null, busy=false;
  function setStatus(m,k){
    st.textContent = m;
    st.style.background = k==='error'?'#FEE2E2':(k==='success'?'#DCFCE7':'#E8F0FF');
    st.style.color = k==='error'?'#991B1B':(k==='success'?'#166534':'#0A1F44');
  }
  async function submit(token){
    if(busy) return; busy=true; setStatus('Submitting…');
    try{
      const r = await fetch('/api/attendance/submit', {
        method:'POST', credentials:'same-origin',
        headers:{'Content-Type':'application/json','X-CSRFToken':window.CSRF_TOKEN},
        body: JSON.stringify({token})
      });
      const d = await r.json();
      if(d.ok){
        setStatus('Attendance recorded ✓','success');
        setTimeout(()=>{ window.location.href='/student/result/'+d.record_id; }, 900);
      } else {
        const map = {
          expired_challenge:'QR expired — ask teacher for new one.',
          invalid_signature:'Invalid QR.',
          revoked_challenge:'QR no longer valid.',
          session_inactive:'Session ended.',
          unenrolled:'Not enrolled in this subject.',
          duplicate:'Already marked for this lecture.',
          malformed_token:'Could not read QR.',
        };
        setStatus(map[d.error]||'Rejected.','error'); busy=false;
      }
    }catch(e){ setStatus('Network error.','error'); busy=false; }
  }
  async function start(){
    if(!window.Html5Qrcode){ setStatus('Scanner library failed to load.','error'); return; }
    try{
      scanner = new Html5Qrcode('reader');
      await scanner.start({facingMode:'environment'}, {fps:10, qrbox:{width:260,height:260}},
        (decoded)=>{ submit(decoded); }, ()=>{});
      setStatus('Camera active — point at QR.','success');
      startBtn.disabled=true; stopBtn.disabled=false;
    }catch(err){
      console.error(err);
      setStatus('Camera permission denied. Use HTTPS in production.','error');
    }
  }
  async function stop(){
    if(scanner){ try{ await scanner.stop(); }catch(e){} scanner=null; }
    setStatus('Scanner stopped.'); startBtn.disabled=false; stopBtn.disabled=true;
  }
  startBtn.addEventListener('click', start);
  stopBtn.addEventListener('click', stop);
})();
