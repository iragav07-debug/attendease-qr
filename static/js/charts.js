(function(){
  const c = document.getElementById('trendChart');
  if(!c || !window.Chart) return;
  const t = window.TREND || [];
  const th = window.THRESHOLD || 80;
  new Chart(c, {
    type:'bar',
    data:{
      labels: t.map(r=>r.month),
      datasets:[
        {label:'Attended', data:t.map(r=>r.attended), backgroundColor:'#16A34A', stack:'a'},
        {label:'Missed', data:t.map(r=>r.missed), backgroundColor:'#DC2626', stack:'a'},
        {label:'Attendance %', data:t.map(r=>r.percentage), type:'line', yAxisID:'y1',
         borderColor:'#1E6BFF', backgroundColor:'rgba(30,107,255,.1)', tension:.3}
      ]
    },
    options:{
      responsive:true,
      plugins:{legend:{position:'bottom'}},
      scales:{
        y:{stacked:true, beginAtZero:true},
        y1:{position:'right', min:0, max:100, grid:{drawOnChartArea:false},
            ticks:{callback:v=>v+'%'}}
      }
    }
  });
})();
