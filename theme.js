/* Another site must not show the app inside it and trick people into tapping its buttons (clickjacking).
   GitHub Pages does not let us send the header that browsers use for this, so the page hides itself. */
if (window.self !== window.top) document.documentElement.style.setProperty('display', 'none', 'important');
/* Before the first paint, so the screen does not flash */
try{const r=document.documentElement,g=k=>JSON.parse(localStorage.getItem('ss_'+k));
  if(g('theme'))r.dataset.theme=g('theme'); if(g('size'))r.dataset.size=g('size')}catch(e){}
