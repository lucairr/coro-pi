'use strict';
// Source rectangles are centred on the nine faces in the private 1169 × 1280 poster.
// CSS clips the original image, so no additional character artwork is needed.
const CoroTheme = (() => {
  const cast = [
    [485,153,220,'La voce di Santa'],
    [322,161,136,'Il capocoro'],
    [235,162,117,'Il corista'],
    [806,111,135,'La seconda voce'],
    [1021,114,155,'Il tenore con gli occhiali'],
    [226,537,206,'Il sorriso di Natale'],
    [1005,418,207,'Il re delle renne'],
    [211,852,176,'Il guastafeste'],
    [1062,835,165,'Il brindisi']
  ];
  const root=document.documentElement;
  let urls=[], sequence=0, pending=false, retryAfter=0;
  function skin(enabled) {
    root.classList.toggle('xmas',enabled);
    document.title=enabled?'Cena di Natale 2026 • Coro':'Coro • Karaoke';
    document.querySelector('meta[name=theme-color]').content=enabled?'#071b16':'#100e16';
  }
  function portrait(id) {
    const [x,y,size,label]=cast[id] || cast[0];
    const node=document.createElement('span');
    node.className='portrait';
    node.title=label;
    node.style.backgroundSize=(1169/size*100)+'% auto';
    node.style.backgroundPosition=((x-size/2)/(1169-size)*100)+'% '+((y-size/2)/(1280-size)*100)+'%';
    return node;
  }
  async function sync(enabled, auth) {
    skin(enabled);
    if(!enabled){
      if(pending || urls.length){
        ++sequence;
        pending=false;
        root.classList.remove('hasArt');
        root.style.removeProperty('--scene');
        root.style.removeProperty('--cast');
        urls.forEach(url=>URL.revokeObjectURL(url));
        urls=[];
      }
      return;
    }
    if(pending || urls.length || Date.now()<retryAfter) return;
    pending=true;
    const job=++sequence;
    const tv=document.body.classList.contains('tv');
    try {
      const assets=await Promise.all(['scene','cast'].map(async name=>{
        const headers={'Content-Type':'application/json'};
        if(!tv) headers.Authorization='Bearer '+auth;
        const r=await fetch('/api/'+(tv?'tv-':'')+name,{method:'POST',headers,body:'{}',
          signal:AbortSignal.timeout(14000)});
        if(!r.ok) throw Error('Tema non disponibile');
        return r.blob();
      }));
      if(sequence!==job) return;
      urls=assets.map(asset=>URL.createObjectURL(asset));
      root.style.setProperty('--scene','url("'+urls[0]+'")');
      root.style.setProperty('--cast','url("'+urls[1]+'")');
      root.classList.add('hasArt');
    }catch{ retryAfter=Date.now()+5000; }
    finally{if(sequence===job)pending=false;}
  }
  return {skin, sync, portrait, labels:cast.map(row=>row[3])};
})();
