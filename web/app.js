'use strict';
const $ = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
let token = localStorage.coroToken || '', state, library = [], hits = [], source = 'all';
let chosen, timer, pageSize = 40, latest = 0, lastQueue = '', lastHistory = '';
let favorites = new Set(JSON.parse(localStorage.coroFavorites || '[]'));
const clock = t => Math.floor(t/60)+':'+String(t%60).padStart(2,'0');
const el = (tag, cls, text) => {
  const node=document.createElement(tag); node.className=cls; node.textContent=text; return node;
};
function toast(message) {
  clearTimeout(timer);
  const target=$('toast');
  (document.querySelector('dialog[open]') || document.body).append(target);
  target.textContent=message;
  target.hidden=false;
  timer=setTimeout(()=>target.hidden=true,3200);
}
function exit() {
  localStorage.removeItem('coroToken');
  location.replace(location.pathname);
}
async function request(action, data={}) {
  const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json',
    Authorization:'Bearer '+token},body:JSON.stringify(data),signal:AbortSignal.timeout(24000)});
  if(r.status===401) {
    localStorage.removeItem('coroToken'); token='';
    if(state) exit();
    throw Error('Rientra nella sala');
  }
  const body=await r.json();
  if(!r.ok) throw Error(body.error || 'Operazione non riuscita');
  return body;
}
async function command(action, data={}) {
  const id=++latest;
  try {
    const s=await request(action,{id:state?.current?.id,...data});
    if(id===latest) render(s);
    return true;
  } catch(e) {
    if(action==='state') {
      $('status').classList.add('off'); $('status').textContent='Riconnessione';
    } else toast(e.message);
    return false;
  }
}
function button(label, content, cls, fn) {
  const b=el('button',cls,content);
  b.title=label; b.setAttribute('aria-label',label); b.onclick=fn;
  return b;
}
function book(song) {
  chosen=song;
  $('chosen').textContent=song.title;
  $('by').textContent=song.artist;
  $('partner').value='';
  $('book').showModal();
}
function performerLine(item) {
  const {artist,kind}=item.song;
  const showArtist=artist && artist!=='Base locale' && kind!=='YouTube';
  const singers=item.names.join(' + ');
  return showArtist ? artist+' · '+(item.names.length>1?'Cantano ':'Canta ')+singers : singers;
}
function row(song, item, number, history=false) {
  const div=el('div','row',''), meta=el('div','meta','');
  const cover=el('div','cover c'+(song.id.charCodeAt(song.id.length-1)%4),number || '♫');
  const subtitle=item ? performerLine(item)+(history ? (item.complete?'  ·  ♥ '+item.applause:'  ·  Saltato'):'') :
    song.artist+'  ·  '+song.kind;
  meta.append(el('div','title',song.title), el('div','detail',subtitle));
  if(item && state.festive){
    cover.className='cover withFace';
    cover.replaceChildren(CoroTheme.portrait(item.avatar));
    if(number && !history) cover.append(el('b','place',number));
  }
  div.append(cover,meta);
  if(!item && source!=='yt') {
    const liked=favorites.has(song.id);
    div.append(button(liked?'Rimuovi dai preferiti':'Aggiungi ai preferiti', liked?'♥':'♡', liked?'save on':'save',()=>{
      if(liked) favorites.delete(song.id); else favorites.add(song.id);
      localStorage.coroFavorites=JSON.stringify([...favorites]);
      tracks();
    }));
  }
  if(!item || history) div.append(button('Prenota '+song.title,'+','add',()=>book(song)));
  else if(item.mine || state.host) div.append(button('Rimuovi '+song.title,'×','add',()=>command('remove',{id:item.id})));
  return div;
}
function results(){
  if(source==='yt') return hits;
  const clean=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
  const q=clean($('filter').value.trim());
  return library.filter(x=>(source!=='fav'||favorites.has(x.id)) && clean(x.title+' '+x.artist).includes(q));
}
function tracks(){
  const rows=results();
  $('tracks').replaceChildren(...rows.slice(0,pageSize).map(song=>row(song)));
  $('more').hidden=pageSize>=rows.length;
  $('random').hidden=source==='yt' || !rows.length;
  if(!rows.length) $('tracks').append(el('p','empty',source==='yt'?'Cerca un brano o incolla un link YouTube.':
    source==='fav'?'Tocca il cuore accanto a una canzone per ritrovarla qui.':
    library.length?'Nessun brano trovato.':'Aggiungi le basi nella cartella pikaraoke-songs sul Pi e aggiorna la libreria.'));
}
function render(s) {
  state=s;
  CoroTheme.sync(s.festive,token);
  $('characters').hidden=!s.festive;
  $('importTheme').hidden=s.installed;
  $('switchTheme').hidden=$('forgetTheme').hidden=!s.installed;
  $('switchTheme').textContent=s.festive?'Torna al tema classico':'Attiva Cena di Natale';
  $('themeStatus').textContent=s.festive?'Cena di Natale 2026':s.installed?'Tema classico':'Scegli lo ZIP originale. Le immagini saranno visibili agli ospiti in sala.';
  all('#faces button').forEach((b,i)=>b.setAttribute('aria-pressed',String(i===s.avatar)));
  $('entry').hidden=true; $('room').hidden=false;
  const current=s.current, first=s.queue[0];
  $('profile').textContent=(s.host?'Regia · ':'')+s.name;
  if(s.festive) $('profile').prepend(CoroTheme.portrait(s.avatar));
  $('soloFace').replaceChildren();
  if(s.festive && (current||first)) $('soloFace').append(CoroTheme.portrait((current||first).avatar));
  $('status').classList.remove('off');
  $('status').textContent=s.online+' in sala';
  $('live').textContent=current?(s.playing?'Sul palco':'In pausa'):first?'Prossimo turno':s.festive?'✦  Karaoke  •  2026':'Karaoke live';
  $('now').textContent=current?.song.title || first?.song.title || (s.festive?'Cena di Natale':'Il palco è tuo.');
  $('artist').textContent=(current||first)?performerLine(current||first):'Scegli il tuo primo brano.';
  $('clap').textContent=current?('♥  '+(s.clapped?'Applauso inviato':'Applaudi')+'  ·  '+s.applause):first?'Vedi scaletta →':'Scegli un brano ↓';
  $('clap').disabled=!!current && s.clapped;
  $('notice').hidden=false;
  $('notice').textContent=!s.tv?'TV scollegata. Apri la schermata palco sul Raspberry.':
    s.error || (s.locked?'Prenotazioni chiuse':!current && first && !s.host?'In attesa del via dalla regia.':'');
  $('notice').hidden=!$('notice').textContent;
  $('timeline').hidden=!current;
  const [a,b]=s.progress;
  $('timeline').firstElementChild.value=b?a/b:0;
  $('timeline').lastElementChild.textContent=clock(a)+' / '+clock(b);
  $('deck').hidden=!s.host;
  $('toggle').textContent=s.playing?'Ⅱ':'▶';
  $('toggle').setAttribute('aria-label',s.playing?'Pausa':'Riproduci');
  $('lock').textContent=s.locked?'Apri coda':'Chiudi coda';
  if(document.activeElement!==$('volume')) $('volume').value=s.volume;
  $('count').textContent=s.queue.length;
  document.querySelector('[data-source=yt]').hidden=!s.youtube;
  const key=JSON.stringify([s.queue,s.host,s.festive]);
  if(key!==lastQueue) {
    lastQueue=key;
    $('list').replaceChildren(...s.queue.map((item,i)=>row(item.song,item,i+1)));
    if(!s.queue.length) $('list').append(el('p','empty','Nessuno in attesa. Prenota un brano!'));
  }
  const hist=JSON.stringify([s.history,s.festive]);
  if(hist!==lastHistory) {
    lastHistory=hist;
    $('history').replaceChildren(...s.history.map(item=>row(item.song,item,'♫',true)));
    if(!s.history.length) $('history').append(el('p','empty','Qui ritroverai gli ultimi brani della serata.'));
  }
}
async function refresh(){
  try { library=await request('catalog'); tracks(); } catch(e){ toast(e.message); }
}
async function start(){
  if(await command('state')) await refresh();
  else if(!state) { if(token) setTimeout(start,2500); return; }
  async function poll(){
    if(!document.hidden) await command('state');
    setTimeout(poll,1600);
  }
  setTimeout(poll,1600);
}
$('login').onsubmit=async e=>{
  e.preventDefault();
  try {
    token=(await request('join',{code:$('code').value,name:$('name').value})).token;
    localStorage.coroName=$('name').value;
    localStorage.coroToken=token;
    await start();
  } catch(e){ toast(e.message); }
};
$('booking').onsubmit=async e=>{
  e.preventDefault();
  if(await command('add',{song:chosen.id,partner:$('partner').value,title:chosen.title,artist:chosen.artist})){
    $('book').close(); tab('list'); toast('Prenotazione confermata');
  }
};
function tab(name) {
  all('[data-tab]').forEach(b=>{
    const yes=b.dataset.tab===name;
    b.classList.toggle('selected',yes); $(b.dataset.tab).hidden=!yes;
  });
}
all('[data-tab]').forEach(b=>b.onclick=()=>tab(b.dataset.tab));
all('[data-source]').forEach(b=>b.onclick=()=>{
  source=b.dataset.source; pageSize=40;
  all('[data-source]').forEach(x=>x.classList.toggle('selected',x===b));
  $('filter').value='';
  $('filter').placeholder=source==='yt'?(state.search?'Cerca o incolla un link':'Incolla il link YouTube'):'Cerca titolo o artista';
  $('searchBtn').hidden=source!=='yt'; hits=[]; tracks();
});
$('find').onsubmit=async e=>{
  e.preventDefault();
  if(source!=='yt')return;
  $('searchBtn').disabled=true; $('searchBtn').textContent='Attendi…';
  try {
    hits=await request('search',{query:$('filter').value}); tracks();
    if(!hits.length) toast('Nessun risultato');
  }catch(e){toast(e.message);}
  finally{$('searchBtn').disabled=false; $('searchBtn').textContent='Cerca';}
};
$('filter').oninput=()=>{pageSize=40;if(source!=='yt') tracks();};
$('more').onclick=()=>{pageSize+=40; tracks();};
$('random').onclick=()=>{
  const options=results().filter(x=>x.id!==state.current?.song.id && !state.queue.some(i=>i.song.id===x.id));
  if(options.length) book(options[Math.floor(Math.random()*options.length)]);
  else toast('Nessun altro brano disponibile');
};
$('clap').onclick=()=>{
  if(state.current) return command('clap');
  tab(state.queue.length?'list':'songs');
  document.querySelector('nav').scrollIntoView({behavior:'smooth'});
};
$('profile').onclick=()=>{
  $('who').textContent=state.name;
  $('guest').hidden=state.host; $('manager').hidden=!state.host;
  $('pin').value=''; $('account').showModal();
};
$('unlock').onsubmit=async e=>{
  e.preventDefault();
  if(await command('host',{code:$('pin').value})) $('account').close();
  $('pin').value='';
};
$('leave').onclick=async()=>{try{await request('leave');}finally{exit();}};
$('scan').onclick=async()=>{
  if(await command('scan')) {await refresh(); $('account').close(); toast('Libreria aggiornata');}
};
$('reset').onclick=async()=>{
  if(confirm('Azzerare scaletta e cronologia, cambiare codice e disconnettere gli ospiti?') && await command('reset')) $('account').close();
};
$('toggle').onclick=()=>command(state.playing?'pause':'play');
$('lock').onclick=()=>command('lock',{value:!state.locked});
$('volume').onchange=e=>command('volume',{value:Number(e.target.value)});
all('[data-command]').forEach(b=>b.onclick=()=>command(b.dataset.command));
all('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
$('name').value=localStorage.coroName || '';
if(/^#\d{6}$/.test(location.hash)){
  $('code').value=location.hash.slice(1); history.replaceState(null,'','/');
}
CoroTheme.labels.forEach((label,i)=>{
  const b=button(label,'','faceButton',()=>command('avatar',{value:i}));
  b.type='button';
  b.append(CoroTheme.portrait(i));
  $('faces').append(b);
});
$('importTheme').onclick=()=>$('pack').click();
$('pack').onchange=async e=>{
  const file=e.target.files[0];
  e.target.value='';
  if(!file) return;
  if(file.size>1048576) return toast('Seleziona lo ZIP di Natale originale.');
  $('importTheme').disabled=true;
  $('importTheme').textContent='Caricamento…';
  try {
    const r=await fetch('/api/theme-pack',{method:'POST',
      headers:{'Content-Type':'application/octet-stream',Authorization:'Bearer '+token},
      body:file,signal:AbortSignal.timeout(30000)});
    if(!r.ok) throw Error((await r.json()).error || 'Caricamento non riuscito');
    await command('state');
    $('account').close();
    toast('Cena di Natale attiva! Tocca il tuo nome per scegliere un personaggio.');
  }catch(err){toast(err.message);}
  finally{
    $('importTheme').disabled=false;
    $('importTheme').textContent='Importa tema di Natale';
  }
};
$('switchTheme').onclick=async()=>{
  if(await command('theme',{value:!state.festive})) $('account').close();
};
$('forgetTheme').onclick=async()=>{
  if(confirm('Rimuovere le immagini di Natale dal Raspberry e tornare al tema classico?')){
    if(await command('forget-theme')) $('account').close();
  }
};
if(token) start();
fetch('/api/appearance').then(r=>r.json()).then(data=>{
  if(!state) CoroTheme.skin(data.festive);
}).catch(()=>{});
