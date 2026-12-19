'use strict';
const $=id=>document.getElementById(id);
const video=$('video');
let current=null, revision=-1, player, ytReady=false, rows=[], isAudio=false, isYT=false;
let ended=false, failed=false, desired=false, lastCount=0, lastQueue='', code='', volume=80;
let bannerTimer, applauseTimer, watchdog, youtubeLoad;
function banner(text,sticky=false) {
  clearTimeout(bannerTimer);
  $('banner').textContent=text;
  $('banner').hidden=false;
  if(!sticky) bannerTimer=setTimeout(()=>$('banner').hidden=true,3500);
}
function youtubeAPI(){
  if(window.YT?.Player) return Promise.resolve();
  if(!youtubeLoad) youtubeLoad=new Promise((resolve,reject)=>{
    window.onYouTubeIframeAPIReady=resolve;
    const script=document.createElement('script');
    script.src='https://www.youtube.com/iframe_api'; script.onerror=reject;
    document.head.append(script);
  });
  return youtubeLoad;
}
function startYT(key, id, rev) {
  const valid=()=>current?.id===id && revision===rev;
  youtubeAPI().then(()=>{
    if(!valid()) return;
    const target=document.createElement('div');
    $('ytbox').replaceChildren(target);
    player=new YT.Player(target,{videoId:key,host:'https://www.youtube.com',
      playerVars:{origin:location.origin,playsinline:1,autoplay:0},
      events:{
        onReady:()=>{if(valid()){ytReady=true;player.setVolume(volume);if(desired)player.playVideo();}},
        onStateChange:e=>{if(valid() && e.data===0) ended=true;
          if(valid() && e.data===1) clearTimeout(watchdog);},
        onAutoplayBlocked:()=>{if(valid()) $('resume').hidden=false;},
        onError:()=>{if(valid()) failed=true;}
      }});
  }).catch(()=>{if(valid()){failed=true;youtubeLoad=null;}});
}
async function play(){
  if(isYT){if(ytReady) player.playVideo(); return;}
  try { await video.play(); }
  catch(e) {
    if(e.name==='NotAllowedError') $('resume').hidden=false;
    else if(e.name!=='AbortError') failed=true;
  }
}
$('resume').onclick=()=>{$('resume').hidden=true;play();};
function load(s){
  clearTimeout(watchdog);
  if(player) player.destroy();
  player=null; ytReady=false;
  $('ytbox').replaceChildren();
  video.pause(); video.removeAttribute('src'); video.load();
  current=s.current; revision=s.restart; ended=failed=desired=false; rows=[];
  $('resume').hidden=$('words').hidden=$('heart').hidden=true;
  lastCount=s.applause;
  if(!current)return;
  const song=current.song;
  const id=current.id;
  isYT=song.kind==='YouTube';
  isAudio=!isYT && song.kind!=='Video';
  video.hidden=isYT || isAudio;
  if(isYT) {
    if(s.youtube && /^yt-[\w-]{11}$/.test(song.id)) startYT(song.id.slice(3),id,revision);
    else failed=true;
  } else {
    video.src='/media/'+encodeURIComponent(song.id);
    if(isAudio){
      $('words').hidden=false;
      $('line').textContent=song.title;
      $('following').textContent=current.names.join(' + ');
      if(song.kind==='LRC') fetch(video.src+'/lyrics').then(r=>r.json()).then(data=>{
        if(current?.id===id && Array.isArray(data))rows=data;
      }).catch(()=>{});
    }
  }
}
video.ontimeupdate=()=>{
  if(!isAudio || !rows.length)return;
  let index=rows.findIndex(r=>r[0]>video.currentTime);
  if(index<0)index=rows.length;
  $('line').textContent=index ? rows[index-1][1] : current.song.title;
  $('following').textContent=rows[index]?.[1] || '';
};
video.onplaying=()=>clearTimeout(watchdog);
video.onended=()=>{if(!isYT)ended=true;};
video.onerror=()=>{if(!isYT && video.hasAttribute('src'))failed=true;};
function lobby(s) {
  $('people').textContent=s.online+' in sala';
  $('clock').textContent=new Date().toLocaleTimeString('it-IT',{hour:'2-digit',minute:'2-digit'});
  if(code!==s.code){
    code=s.code;
    $('digits').textContent=code.slice(0,3)+' '+code.slice(3);
    $('url').textContent=s.url.replace('http://','');
    $('qr').innerHTML=s.qr;
  }
  const key=JSON.stringify([s.queue,s.current,s.error,s.locked,s.festive]);
  if(key===lastQueue)return;
  lastQueue=key;
  const item=s.current||s.queue[0];
  $('cue').textContent=s.error?'Brano non disponibile':s.current?'Pausa':item?'In arrivo  /  '+item.names.join(' + '):'Karaoke • Live';
  $('ribbon').hidden=!s.festive || !!item;
  $('leadFace').replaceChildren();
  if(s.festive && item) $('leadFace').append(CoroTheme.portrait(item.avatar));
  if(s.festive && !item) $('cue').textContent='✦   Karaoke dal vivo   ✦';
  $('headline').classList.toggle('song',!!item);
  if(item) $('headline').textContent=item.song.title;
  else if(s.festive) $('headline').innerHTML='Cena di<br><em>Natale</em>';
  else $('headline').innerHTML='Il palco<br>è <em>tuo.</em>';
  $('sub').textContent=s.error || (item?item.song.artist:s.locked?'Prenotazioni chiuse':'Scegli una canzone dal telefono.');
  const next=s.queue.slice(s.current?0:1);
  $('next').textContent=next.length?'':item?'Nessun altro in attesa':'Prenota il primo turno';
  next.slice(0,3).forEach((i,n)=>{
    const span=document.createElement('span');
    span.textContent='0'+(n+1)+'   '+i.names.join(' + ')+'  ·  '+i.song.title;
    if(s.festive) span.prepend(CoroTheme.portrait(i.avatar));
    $('next').append(span);
  });
}
function display(s){
  CoroTheme.sync(s.festive);
  volume=s.volume;
  const changed=s.current?.id!==current?.id || revision!==s.restart;
  if(changed)load(s);
  lobby(s);
  $('stage').hidden=!s.playing;
  $('lobby').hidden=s.playing;
  if(!current)return;
  if(ytReady && player.getVolume()!==volume)player.setVolume(volume);
  else video.volume=volume/100;
  if(desired!==s.playing){
    desired=s.playing;
    if(desired){
      banner(current.names.join(' + ')+'  •  '+current.song.title);
      if(s.festive) $('banner').prepend(CoroTheme.portrait(current.avatar));
      watchdog=setTimeout(()=>{if($('resume').hidden && (isYT ? !ytReady || player.getPlayerState()!==1 : video.paused)) failed=true;},26000);
      play();
    }else{
      clearTimeout(watchdog);
      if(ytReady)player.pauseVideo();
      video.pause();
    }
  }
  if(s.applause>lastCount){
    lastCount=s.applause;
    $('heart').textContent='♥  '+lastCount;
    $('heart').hidden=false;
    clearTimeout(applauseTimer);
    applauseTimer=setTimeout(()=>$('heart').hidden=true,3000);
  }
}
function seconds(n){return Number.isFinite(n)?Math.max(0,Math.floor(n)):0;}
async function sync(){
  try {
    const data={id:current?.id,restart:revision,ended,failed,
      elapsed:seconds(ytReady?player.getCurrentTime():video.currentTime),
      duration:seconds(ytReady?player.getDuration():video.duration)};
    const reply=await fetch('/api/tv',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data),signal:AbortSignal.timeout(4500)});
    if(!reply.ok) throw Error();
    display(await reply.json()); $('lost').hidden=true;
  }catch(e){$('lost').hidden=false;}
  setTimeout(sync,750);
}
sync();
