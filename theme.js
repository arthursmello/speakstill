/* Before the first paint, so the screen does not flash */
try{const r=document.documentElement,g=k=>JSON.parse(localStorage.getItem('ss_'+k));
  if(g('theme'))r.dataset.theme=g('theme'); if(g('size'))r.dataset.size=g('size')}catch(e){}
