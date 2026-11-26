(function(){
  'use strict';
  var DATA=null, POSTS=[], CURRENT=null, VOTER='', LIKES={}, LIKED={};
  var state={topic:'',type:'all',model:'',q:'',contacts:false,page:'',lang:'en'}, modelsExpanded=false;
  var I18N={
    en:{docTitle:"API MEDIA — AI video catalog",headerTitle:"",navModels:"Models",navPricing:"Pricing",navContacts:"Contacts",navTry:"Try for free",navLogin:"Log in",allWorks:"All works",empty:"Nothing found",allTopics:"All topics",modelsUsed:"Models used",showLess:"Show less",more:"More ",noData:"no data",unknownModel:"Unknown model",getInTouch:"Get in touch",contacts:"Contacts",contactsLead:"API MEDIA catalog. For work, orders and partnerships, message us on Telegram.",telegram:"Telegram",backWorks:"← All works",pricing:"Pricing",simplePricing:"Simple pricing",pricingLead:"Browse the catalog and try presets for free. Paid plans and custom rates are available on request — contact us for a quote.",videoPricing:"Video pricing",pricingTableLead:"Per-second rates by model. Cost = video length in seconds × rate.",colModel:"Model",colProvider:"Provider / model ID",colRate:"1 sec",col5:"5 sec",col10:"10 sec",colNote:"Note",rateNote:"Approximate rates for generated video. Final quote is confirmed on request.",free:"Free",freeDesc:"Explore presets and download samples",custom:"Custom",customDesc:"Individual rates for teams and commercial use",model:"Model",videoTitle:"Video title",sourceFiles:"Source files",video:"Video",audio:"Audio",noSource:"No source files",script:"Video script",downloadScript:"Download script ↓",downloadVideo:"Download video ↓",json:"JSON ↗",like:"Like",repeat:"Repeat",loadError:"Failed to load catalog: ",close:"Close"},
    ru:{docTitle:"API MEDIA — каталог AI-видео",headerTitle:"",navModels:"Модели",navPricing:"Цены",navContacts:"Контакты",navTry:"Попробовать бесплатно",navLogin:"Войти",allWorks:"Все работы",empty:"Ничего не найдено",allTopics:"Все темы",modelsUsed:"Используемые модели",showLess:"Свернуть",more:"Ещё ",noData:"нет данных",unknownModel:"Неизвестная модель",getInTouch:"Связаться с нами",contacts:"Контакты",contactsLead:"Каталог API MEDIA. По вопросам работ, заказов и сотрудничества пишите в Телеграм.",telegram:"Телеграм",backWorks:"← Все работы",pricing:"Цены",simplePricing:"Простые цены",pricingLead:"Смотрите каталог и пробуйте пресеты бесплатно. Платные планы и индивидуальные тарифы — по запросу.",videoPricing:"Цены на видео",pricingTableLead:"Ставки за 1 секунду по моделям. Стоимость = длительность ролика в секундах × ставка.",colModel:"Модель",colProvider:"Провайдер / ID модели",colRate:"1 сек",col5:"5 сек",col10:"10 сек",colNote:"Примечание",rateNote:"Ориентировочные ставки за сгенерированное видео. Точная цена подтверждается по запросу.",free:"Бесплатно",freeDesc:"Изучайте пресеты и скачивайте примеры",custom:"Индивидуально",customDesc:"Тарифы для команд и коммерческого использования",model:"Модель",videoTitle:"Название ролика",sourceFiles:"Исходные файлы",video:"Видео",audio:"Аудио",noSource:"Нет исходных файлов",script:"Скрипт ролика",downloadScript:"Скачать скрипт ↓",downloadVideo:"Скачать ролик ↓",json:"JSON ↗",like:"Нравится",repeat:"Повторить",loadError:"Не удалось загрузить каталог: ",close:"Закрыть"}
  };
  
var TOPIC={en:{face:'With my face',animals:'Animals',art:'Art & illustration',cinema:'Movies & action',fashion:'Fashion & style',portrait:'Portrait',ads:'Ads',nature:'Nature',holiday:'Holiday',fantasy:'Fantasy',humor:'Humor',infograph:'Infographic',food:'Food'},ru:{face:'С лицом',animals:'Животные',art:'Искусство и иллюстрации',cinema:'Кино и экшен',fashion:'Мода',portrait:'Портреты',ads:'Реклама',nature:'Природа',holiday:'Праздники',fantasy:'Фэнтези',humor:'Юмор',infograph:'Инфографика',food:'Еда'}};
  var TYPE={en:{logo:'Logos',presentation:'Presentations',image:'Images',video:'Video',music:'Music',voice:'Text to speech'},ru:{logo:'Логотипы',presentation:'Презентации',image:'Изображения',video:'Видео',music:'Музыка',voice:'Текст в речь'}};
  var CAT_KEYS=['video','image','music','voice','logo','presentation'];
  function t(k){return (I18N[state.lang]||I18N.en)[k]||(I18N.en[k]||k)}
  function typeName(k){return (TYPE[state.lang]||TYPE.en)[k]||(DATA&&DATA.topics&&DATA.topics[k])||k}
  function postTitle(p){return state.lang==='ru'?(p.title_ru||p.title||p.title_en||''):(p.title_en||p.title||p.title_ru||'')}
  function voter(){
    if(!VOTER){
      try{VOTER=localStorage.getItem('apimedia_voter')||''}catch(e){}
      if(!VOTER){VOTER=(window.crypto&&crypto.randomUUID)?crypto.randomUUID():('v'+Date.now()+Math.random().toString(36).slice(2));try{localStorage.setItem('apimedia_voter',VOTER)}catch(e){}}
    }
    return VOTER;
  }
  function loadLikes(){
    return fetch('/admin/api/likes?voter='+encodeURIComponent(voter())).then(function(r){return r.json()}).then(function(j){LIKES=j.deltas||{};LIKED=j.liked||{}}).catch(function(){LIKES={};LIKED={}});
  }
  function likeTotal(p){return (p.like_count||0)+(LIKES[p.id]||0)}
  function likeButton(p,cls){
    var on=!!LIKED[p.id];
    return '<button type="button" class="'+(cls||'like-btn')+(on?' liked':'')+'" data-like-btn="'+p.id+'" aria-label="'+esc(t('like'))+'"><span class="heart">♥</span><span class="like-count" data-like-count="'+p.id+'">'+likeTotal(p)+'</span></button>';
  }
  function refreshLikeButtons(id){
    var p=POSTS.find(function(x){return x.id===+id});if(!p)return;
    $$('[data-like-btn="'+id+'"]').forEach(function(b){
      b.classList.toggle('liked',!!LIKED[id]);
      var c=$('[data-like-count="'+id+'"]',b);if(c)c.textContent=likeTotal(p);
    });
  }
  function toggleLike(id){
    var want=!LIKED[id];
    fetch('/admin/api/likes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:id,liked:want,voter:voter()})})
      .then(function(r){return r.json()}).then(function(j){
        if(!j.ok)return;
        LIKES[id]=j.delta||0;
        if(j.liked)LIKED[id]=true;else delete LIKED[id];
        refreshLikeButtons(id);
      }).catch(function(){});
  }
  var ICONS={
    logo:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 4v16M4 12h16M6.5 6.5l11 11M17.5 6.5l-11 11"/></svg>',
    presentation:'<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="12" rx="2"/><path d="M12 16v5M8 21h8M7 8h10M7 11h7"/></svg>',
    image:'<svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="M21 16l-5-5-5 5-3-3-5 5"/></svg>',
    video:'<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M10 9l5 3-5 3z"/></svg>',
    music:'<svg viewBox="0 0 24 24"><path d="M9 18V5l10-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="16" cy="16" r="3"/></svg>',
    voice:'<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3M9 21h6"/></svg>',
    contacts:'<svg viewBox="0 0 24 24"><path d="M21 15a4 4 0 01-4 4H8l-5 3V7a4 4 0 014-4h10a4 4 0 014 4z"/><path d="M8 10h8M8 13h5"/></svg>'
  };
  function topicName(k){return (TOPIC[state.lang]||TOPIC.en)[k]||(DATA&&DATA.topics&&DATA.topics[k])||k}
  var $=function(s,r){return (r||document).querySelector(s)};
  var $$=function(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s))};
  function path(u){return u&&u.indexOf('https://cdn.neuralbox.io/')===0?'/portfolio/media/'+u.slice('https://cdn.neuralbox.io/'.length):u}
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
  function tileH(){return innerWidth<=760?220:innerWidth<=1100?280:325}
  function plural(n){n=+n||0;if(state.lang==='ru'){var m10=n%10,m100=n%100;if(m10===1&&m100!==11)return 'работа';if(m10>=2&&m10<=4&&(m100<12||m100>14))return 'работы';return 'работ'}return n===1?'work':'works'}
  function appPrefix(){return location.pathname.indexOf('/portfolio/')===0?'/portfolio/':'/'}
  function baseUrl(){return appPrefix()+(state.type!=='all'?state.type+'/':'')+(state.topic?state.topic+'/':'')}
  function topicUrl(key){return appPrefix()+(state.type!=='all'?state.type+'/':'')+(key?key+'/':'')+(state.model?'?model='+encodeURIComponent(state.model):'')}
  function urlWith(post){
    var q=[];
    if(state.model)q.push('model='+encodeURIComponent(state.model));
    if(post)q.push('post='+post);
    return baseUrl()+(q.length?'?'+q.join('&'):'');
  }
  function parsePath(){
    var raw=location.pathname;
    var parts=(raw.indexOf('/portfolio/')===0?raw.slice(11):raw).replace(/^\//,'').replace(/\/$/,'').split('/').filter(Boolean);
    if(parts.length&&parts[0]==='contacts')return {type:'all',topic:'',contacts:true,page:''};
    if(parts.length&&parts[0]==='pricing')return {type:'all',topic:'',contacts:false,page:'pricing'};
    var type='all',topic='';
    if(parts.length&&TYPE.en[parts[0]])type=parts.shift();
    if(parts.length){var t=parts.shift();if(TOPIC.en[t]||(DATA&&DATA.topics&&DATA.topics[t]))topic=t}
    return {type:type,topic:topic,contacts:false,page:''};
  }
  function chip(label,key,group,active){
    var cls='chip'+(active?' active':'');
    if(group==='topic')return '<a class="'+cls+'" href="'+esc(topicUrl(key))+'" data-group="topic" data-key="'+esc(key)+'">'+esc(label)+'</a>';
    return '<button class="'+cls+'" data-group="'+group+'" data-key="'+key+'">'+esc(label)+'</button>';
  }
  function renderCatalog(){
    var counts={};POSTS.forEach(function(p){counts[p.media_type]=(counts[p.media_type]||0)+1});
    $('#catalog').innerHTML=CAT_KEYS.map(function(k){
      return '<a class="cat-card'+(state.type===k&&!state.contacts?' active':'')+'" href="'+baseUrlFor(k)+'" data-type="'+k+'">'+
        '<span class="cat-icon">'+ICONS[k]+'</span>'+
        '<span class="cat-text"><span class="cat-label">'+esc(typeName(k))+'</span><span class="cat-count">'+(counts[k]||0)+' '+plural(counts[k]||0)+'</span></span></a>';
    }).join('');
    $$('.cat-card[data-type]').forEach(function(a){a.addEventListener('click',function(e){
      e.preventDefault();state.type=this.dataset.type;state.topic='';state.model='';state.contacts=false;modelsExpanded=false;
      history.pushState(null,'',baseUrl());renderFilters();render();window.scrollTo({top:0,behavior:'smooth'});
    })});
  }
  function baseUrlFor(t){return appPrefix()+(t!=='all'?t+'/':'')}
  function renderFilters(){
    var topicHtml=chip(t('allTopics'),'','topic',!state.topic);
    var names=DATA.topics||{};
    Object.keys(names).forEach(function(k){topicHtml+=chip(topicName(k),k,'topic',state.topic===k)});
    $('#topics').innerHTML=topicHtml;
    $$('.chip').forEach(function(b){b.addEventListener('click',function(e){
      e.preventDefault();
      var href=this.getAttribute('href');
      if(href){history.pushState(null,'',href);var parsed=parsePath();state.type=parsed.type;state.topic=parsed.topic;readQuery()}
      else state[this.dataset.group]=this.dataset.key;
      modelsExpanded=false;renderFilters();render();window.scrollTo({top:0,behavior:'smooth'});
    })});
    renderCatalog();
  }
  function renderModels(){
    var counts={};
    POSTS.forEach(function(p){
      if(state.topic&&(p.topics||[]).indexOf(state.topic)<0)return;
      if(state.type!=='all'&&p.media_type!==state.type)return;
      counts[p.model||t('unknownModel')]=(counts[p.model||t('unknownModel')]||0)+1;
    });
    var all=Object.keys(counts).sort(function(a,b){return counts[b]-counts[a]||a.localeCompare(b)});
    var shown=modelsExpanded?all:all.slice(0,12);
    var html='<div class="models-title">'+esc(t('modelsUsed'))+'</div><div class="model-chips">';
    shown.forEach(function(m){
      html+='<button class="model-chip'+(state.model===m?' active':'')+'" data-model="'+esc(m)+'">'+esc(m)+
        '<span class="model-count">'+counts[m]+'</span></button>';
    });
    if(all.length>12)html+='<button class="model-more">'+(modelsExpanded?t('showLess'):t('more')+(all.length-12))+'</button>';
    if(!all.length)html+='<span class="model-count">'+esc(t('noData'))+'</span>';
    html+='</div>';
    $('#models').innerHTML=html;
    $$('.model-chip').forEach(function(b){b.addEventListener('click',function(){
      state.model=state.model===this.dataset.model?'':this.dataset.model;
      history.replaceState(null,'',urlWith());render();
    })});
    $('.model-more')&&$('.model-more').addEventListener('click',function(){modelsExpanded=!modelsExpanded;renderModels()});
  }
  function filtered(ignoreModel){
    var q=state.q.trim().toLowerCase();
    var list=POSTS.filter(function(p){
      if(state.topic&&(p.topics||[]).indexOf(state.topic)<0)return false;
      if(state.type!=='all'&&p.media_type!==state.type)return false;
      if(!ignoreModel&&state.model&&(p.model||t('unknownModel'))!==state.model)return false;
      if(q&&p.prompt.toLowerCase().indexOf(q)<0&&(p.model||'').toLowerCase().indexOf(q)<0)return false;
      return true;
    });
    var ORDER={video:0,image:1,logo:2,presentation:3,music:4,voice:5};
    list.sort(function(a,b){return (ORDER[a.media_type]===undefined?9:ORDER[a.media_type])-(ORDER[b.media_type]===undefined?9:ORDER[b.media_type])||b.like_count-a.like_count||b.id-a.id});
    return list;
  }
  function tileHtml(p,i){
    var kind=p.media_type;
    var corner=kind==='video'?'<div class="play"><svg viewBox="0 0 24 24"><path d="M7 4l14 8-14 8z"/></svg></div>'
      :(kind==='music'||kind==='voice')?'<div class="play">♫</div>':'<div class="menu">⋮</div>';
    var tt=postTitle(p);
    var titleLabel=(state.topic==='ads'&&kind==='video'&&tt)?'<div class="tile-title">'+esc(tt)+'</div>':'';
    var like=kind==='video'?likeButton(p,'tile-like'):'';
    var repeat='<a class="tile-repeat" href="/register/?post='+p.id+'" data-repeat-btn title="'+esc(t('repeat'))+'">↻ '+esc(t('repeat'))+'</a>';
    return '<div class="tile" data-id="'+p.id+'" data-ar="'+(p.aspect||0.75)+'">'+
      '<img class="thumb" loading="'+(i<12?'eager':'lazy')+'" decoding="async" src="'+esc(path(p.thumb))+'" alt="" onerror="this.onerror=null;this.src=\''+esc(p.thumb||'')+'\'">'+
      corner+titleLabel+repeat+like+(kind==='video'&&p.preview?'<video class="preview" muted loop playsinline preload="none"></video>':'')+'</div>';
  }
  function layout(){
    var grid=$('#grid'),W=grid.clientWidth;if(!W)return;
    var gap=10,min=innerWidth<=760?150:innerWidth<=1100?190:220;
    var n=Math.max(1,Math.floor((W+gap)/(min+gap)));
    var cw=(W-gap*(n-1))/n,hs=new Array(n).fill(0),tiles=$$('.tile',grid);
    var lastEl=new Array(n),lastH=new Array(n);
    tiles.forEach(function(el){
      var ar=parseFloat(el.dataset.ar)||0.75;ar=Math.min(1.6,Math.max(0.7,ar));var h=Math.round(cw/ar);
      var col=hs.indexOf(Math.min.apply(null,hs));
      el.style.left=(col*(cw+gap))+'px';el.style.top=hs[col]+'px';
      el.style.width=cw+'px';el.style.height=h+'px';
      lastEl[col]=el;lastH[col]=h;
      hs[col]+=h+gap;
    });
    var maxB=Math.max.apply(null,hs);
    for(var c=0;c<n;c++){
      if(lastEl[c]&&maxB-hs[c]>1){
        var add=Math.min(maxB-hs[c],Math.max(0,cw*2.4-lastH[c]));
        if(add>0){lastEl[c].style.height=(lastH[c]+add)+'px';hs[c]+=add}
      }
    }
    grid.style.height=Math.max(0,Math.max.apply(null,hs)-gap)+'px';
  }
  function bindTiles(){
    $$('.tile').forEach(function(el){
      var p=POSTS.find(function(x){return x.id===+el.dataset.id});
      if(!p)return;
      el.addEventListener('click',function(){openModal(p)});
      var vid=$('video.preview',el);
      if(vid){
        el.addEventListener('mouseenter',function(){
          if(!vid.dataset.loaded){vid.src=path(p.preview);vid.dataset.loaded='1'}
          var pr=vid.play();if(pr&&pr.catch)pr.catch(function(){});
          vid.addEventListener('canplay',function(){vid.classList.add('ready')},{once:true});
        });
        el.addEventListener('mouseleave',function(){vid.pause();vid.classList.remove('ready')});
      }
    });
  }
  function renderContacts(){
    var host=$('#contacts');
    if(!host)return;
    host.innerHTML='<div class="contacts-card-inner">'+
      '<div class="contacts-kicker">'+esc(t('getInTouch'))+'</div>'+
      '<h2>'+esc(t('contacts'))+'</h2>'+
      '<p class="contacts-lead">'+esc(t('contactsLead'))+'</p>'+
      '<div class="contacts-telegram">'+
        '<svg viewBox="0 0 24 24"><path d="M21 4L3 11l6 2 2 6 4-5 6 4z"/></svg>'+
        '<span><small>'+esc(t('telegram'))+'</small><strong>@martinroot</strong></span></div>'+
      '<a class="contacts-back" href="'+appPrefix()+'" data-contacts-back>'+esc(t('backWorks'))+'</a>'+
      '</div>';
    var back=$('[data-contacts-back]',host);
    back&&back.addEventListener('click',function(e){e.preventDefault();history.pushState(null,'',appPrefix());state.contacts=false;state.type='all';state.topic='';state.model='';modelsExpanded=false;renderFilters();render();window.scrollTo({top:0,behavior:'smooth'})});
  }
  function openContacts(){
    state.contacts=true;state.topic='';state.model='';modelsExpanded=false;
    state.page='';history.pushState(null,'',appPrefix()+'contacts/');render();window.scrollTo({top:0,behavior:'smooth'});
  }
  function openPricing(){
    state.page='pricing';state.contacts=false;state.type='all';state.topic='';state.model='';modelsExpanded=false;
    history.pushState(null,'',appPrefix()+'pricing/');render();window.scrollTo({top:0,behavior:'smooth'});
  }
  function renderPricing(){
    var host=$('#pricing');if(!host)return;
    var rows=[
      {m:'Seedance 2.5 Flash',p:'bytedance/seedance-2-5-flash',r:0.032,n:'Fast draft',ru:'Быстрый черновик'},
      {m:'Wan 3.0',p:'wan/3-0-video',r:0.045,n:'Image / text',ru:'Картинка / текст'},
      {m:'Kling 2.6',p:'kling-2.6/text-to-video',r:0.07,n:'Text to video',ru:'Текст в видео'},
      {m:'Hailuo 02 Pro',p:'hailuo/02-image-to-video-pro',r:0.08,n:'Image to video',ru:'Картинка в видео'},
      {m:'Wan 3.0 Prime',p:'wan/3-0-video-prime',r:0.09,n:'High detail',ru:'Высокая детализация'},
      {m:'Kling 3.0',p:'kling-3.0/video',r:0.10,n:'Motion control',ru:'Контроль движения'},
      {m:'Grok Imagine Video 1.5',p:'grok-imagine-video-1-5-preview',r:0.11,n:'Preview',ru:'Превью'},
      {m:'Seedance 2.5',p:'bytedance/seedance-2-5',r:0.12,n:'Flagship',ru:'Флагман'},
      {m:'Kling 4.0',p:'kling-4.0/video',r:0.14,n:'Latest',ru:'Новейшая'},
      {m:'Veo 3 Lite',p:'veo3_lite',r:0.15,n:'Cinematic',ru:'Кинематографичный'}
    ];
    function money(n){return (Math.round(n*1000)/1000).toString().replace(/0+$/,'').replace(/\.$/,'')+'$'}
    var body=rows.map(function(x){
      return '<tr><td class="pt-model">'+esc(x.m)+'</td><td class="pt-provider">'+esc(x.p)+'</td>'+
        '<td class="pt-rate">'+money(x.r)+'</td><td>'+money(x.r*5)+'</td><td>'+money(x.r*10)+'</td>'+
        '<td class="pt-note">'+esc(state.lang==='ru'?x.ru:x.n)+'</td></tr>';
    }).join('');
    host.innerHTML='<div class="contacts-card-inner">'+
      '<div class="contacts-kicker">'+esc(t('pricing'))+'</div>'+
      '<h2>'+esc(t('videoPricing'))+'</h2>'+
      '<p class="contacts-lead">'+esc(t('pricingTableLead'))+'</p>'+
      '<div class="price-table-wrap"><table class="price-table"><thead><tr>'+
        '<th>'+esc(t('colModel'))+'</th><th>'+esc(t('colProvider'))+'</th><th>'+esc(t('colRate'))+'</th>'+
        '<th>'+esc(t('col5'))+'</th><th>'+esc(t('col10'))+'</th><th>'+esc(t('colNote'))+'</th>'+
      '</tr></thead><tbody>'+body+'</tbody></table></div>'+
      '<p class="price-note">'+esc(t('rateNote'))+'</p>'+
      '<div class="pricing-grid">'+
        '<div class="pricing-card"><strong>'+esc(t('free'))+'</strong><span>'+esc(t('freeDesc'))+'</span></div>'+
        '<div class="pricing-card"><strong>'+esc(t('custom'))+'</strong><span>'+esc(t('customDesc'))+'</span></div>'+
      '</div>'+
      '<a class="contacts-back" href="'+appPrefix()+'" data-pricing-back>'+esc(t('backWorks'))+'</a>'+
      '</div>';
    var back=$('[data-pricing-back]',host);
    back&&back.addEventListener('click',function(e){e.preventDefault();state.page='';state.contacts=false;state.type='all';state.topic='';state.model='';modelsExpanded=false;history.pushState(null,'',appPrefix());renderFilters();render();window.scrollTo({top:0,behavior:'smooth'})});
  }
  function render(){
    var pricingHost=$('#pricing');if(pricingHost)pricingHost.hidden=true;
    if(state.page==='pricing'){
      ['#catalog','#models','.filterbar','#caption','#grid','#empty'].forEach(function(s){
        var el=$(s);if(el)el.hidden=true;
      });
      if(pricingHost)pricingHost.hidden=false;
      var ch=$('#contacts');if(ch)ch.hidden=true;
      renderPricing();return;
    }
    if(state.contacts){
      ['#catalog','#models','.filterbar','#caption','#grid','#empty'].forEach(function(s){
        var el=$(s);if(el)el.hidden=true;
      });
      var host=$('#contacts');if(host)host.hidden=false;
      renderContacts();return;
    }
    var host=$('#contacts');if(host)host.hidden=true;
    ['#catalog','#models','.filterbar','#caption','#grid','#empty'].forEach(function(s){
      var el=$(s);if(el)el.hidden=false;
    });
    var list=filtered();
    $('#grid').innerHTML=list.map(tileHtml).join('');
    $('#empty').hidden=list.length>0;
    var cap=state.type!=='all'?(typeName(state.type)||t('allWorks')):t('allWorks');
    if(state.topic)cap+=' · '+topicName(state.topic);
    if(state.model)cap+=' · '+state.model;
    if(!list.length)cap=t('empty');
    $('#caption').innerHTML=cap;
    renderModels();bindTiles();layout();
  }
  function mediaHtml(p){
    var r=(p.result&&p.result[0])||p.thumb;
    if(p.media_type==='music'||p.media_type==='voice'){
      return '<div style="text-align:center;width:100%;padding:24px"><img src="'+esc(path(p.thumb))+'" style="max-height:60%;max-width:340px;border-radius:12px;object-fit:cover" alt=""><audio controls style="display:block;margin:24px auto 0;width:80%" src="'+esc(path(r))+'"></audio></div>';
    }
    if(p.media_type==='video'||/\.mp4($|\?)/.test(r||'')){
      return '<video id="player" src="'+esc(path(r))+'" poster="'+esc(path(p.thumb))+'" controls autoplay loop playsinline style="max-width:100%;max-height:100%"></video>';
    }
    return '<img src="'+esc(path(r))+'" alt="">';
  }
  function sourceFiles(p){
    if(p.source_files&&p.source_files.length)return p.source_files;
    var out=[];
    ['refs','input_urls','inputs'].forEach(function(k){
      var v=p[k];(Array.isArray(v)?v:[v]).forEach(function(u){if(u&&u.indexOf('https://cdn.neuralbox.io/')===0&&out.indexOf(u)<0)out.push(u)});
    });
    var inp=(p.params||{}).input||{};
    ['video_url','audio_url','reference_video_urls','video_urls'].forEach(function(k){
      var v=inp[k];(Array.isArray(v)?v:[v]).forEach(function(u){if(u&&u.indexOf('https://cdn.neuralbox.io/')===0&&out.indexOf(u)<0)out.push(u)});
    });
    return out;
  }
  function detailHtml(p){
    var urls=sourceFiles(p);
    var h='<div class="detail-block"><div class="detail-label">'+esc(t('model'))+'</div><div class="model-name">'+esc(p.model||t('unknownModel'))+'</div></div>';
    var tt=postTitle(p);
    if(tt)h+='<div class="detail-block detail-title-block"><div class="detail-label">'+esc(t('videoTitle'))+'</div><div class="detail-title">'+esc(tt)+'</div></div>';
    h+='<div class="detail-actions">'+likeButton(p,'like-btn detail-like')+'<a class="repeat-btn" href="/register/?post='+p.id+'">'+esc(t('repeat'))+'</a></div>';
    h+='<div class="detail-block"><div class="detail-label">'+esc(t('sourceFiles'))+' · '+urls.length+'</div>';
    if(urls.length){
      h+='<div class="source-grid">';
      urls.forEach(function(u){
        var src=path(u),kind=/\.(mp4|mov|webm|m4v)(\?|$)/i.test(u)?'video':/\.(mp3|wav|m4a|aac|ogg|flac)(\?|$)/i.test(u)?'audio':'image';
        if(kind==='video')h+='<a class="source-item src-video" href="'+esc(src)+'" target="_blank" rel="noopener"><video src="'+esc(src)+'" muted playsinline preload="metadata"></video><span>'+esc(t('video'))+'</span></a>';
        else if(kind==='audio')h+='<a class="source-item src-audio" href="'+esc(src)+'" target="_blank" rel="noopener"><span>♫ '+esc(t('audio'))+'</span></a>';
        else h+='<a class="source-item" href="'+esc(src)+'" target="_blank" rel="noopener"><img src="'+esc(src)+'" loading="lazy" alt=""></a>';
      });
      h+='</div>';
    } else h+='<div class="detail-muted">'+esc(t('noSource'))+'</div>';
    if(p.media_type==='video'){
      h+='<div class="detail-block script-block"><div class="detail-label">'+esc(t('script'))+'</div>';
      h+='<pre class="script-box">'+esc(p.prompt||'')+'</pre>';
      h+='<div class="script-actions">';
      h+='<a class="btn btn-sm btn-outline-light" href="'+appPrefix()+'api/scripts/'+p.id+'.txt" download>'+esc(t('downloadScript'))+'</a>';
      h+='<a class="btn btn-sm btn-outline-light" href="'+appPrefix()+'api/posts/'+p.id+'.json" target="_blank" rel="noopener">JSON ↗</a>';
      h+='<a class="btn btn-sm btn-outline-light" href="'+esc(path(p.result&&p.result[0]))+'" download>'+esc(t('downloadVideo'))+'</a>';
      h+='</div></div>';
    }
    return h+'</div>';
  }
  function vmGoal(name,props){
    var tries=0;
    function go(){
      if(typeof window.vibeGoal==='function'){window.vibeGoal(name,props||{});return}
      if(typeof window.vibeTrack==='function'){window.vibeTrack(name,props||{},true);return}
      if(tries++<30)setTimeout(go,200)
    }
    go();
  }
  function openModal(p){
    CURRENT=p;
    $('#mediaPane').innerHTML=mediaHtml(p);
    $('#detailPane').innerHTML=detailHtml(p);
    var player=$('#player');
    if(player&&player.tagName==='VIDEO'){
      var goalFired=false;
      function fireGoal1(){
        if(goalFired)return;goalFired=true;
        vmGoal('Goal1',{place:'catalog',post:p.id,model:p.model||''});
      }
      fireGoal1();
      player.addEventListener('play',fireGoal1);
    }
    $('#modal').hidden=false;
    document.body.style.overflow='hidden';
    history.replaceState(null,'',urlWith(p.id));
  }
  function closeModal(){
    $('#modal').hidden=true;$('#mediaPane').innerHTML='';document.body.style.overflow='';
    history.replaceState(null,'',urlWith());
  }
  $$('[data-close]').forEach(function(e){e.addEventListener('click',closeModal)});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!$('#modal').hidden)closeModal()});
  function readQuery(){
    var q=new URLSearchParams(location.search);
    var m=q.get('model');state.model=m||'';
    return q.get('post');
  }
  $('#allLink').addEventListener('click',function(e){
    e.preventDefault();state.type='all';state.topic='';state.model='';state.contacts=false;state.page='';modelsExpanded=false;
    history.pushState(null,'',appPrefix());renderFilters();render();
  });
  $$('[data-contacts]').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();openContacts()})});
  $$('[data-nav="models"]').forEach(function(a){a.addEventListener('click',function(e){
    e.preventDefault();state.page='';state.contacts=false;
    history.replaceState(null,'',appPrefix()+(state.type!=='all'?state.type+'/':'')+(state.topic?state.topic+'/':'')+'#models');
    render();var el=$('#models');if(el)el.scrollIntoView({behavior:'smooth',block:'start'});
  })});
  $$('[data-nav="pricing"]').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();openPricing()})});
  $$('[data-nav="try"]').forEach(function(a){a.addEventListener('click',function(){state.page='';state.contacts=false;state.type='all';state.topic='';state.model='';modelsExpanded=false})});
  window.addEventListener('popstate',function(){
    if(!$('#modal').hidden){$('#modal').hidden=true;$('#mediaPane').innerHTML='';document.body.style.overflow=''}
    var parsed=parsePath();state.type=parsed.type;state.topic=parsed.topic;state.contacts=!!parsed.contacts;state.page=parsed.page||'';readQuery();renderFilters();render();
  });
  window.addEventListener('resize',function(){clearTimeout(window._rz);window._rz=setTimeout(layout,120)});

  function applyLang(){
    var saved='en';try{saved=localStorage.getItem('apimedia_lang')||'en'}catch(e){}
    state.lang=(saved==='ru')?'ru':'en';
    document.documentElement.lang=state.lang;
    document.title=t('docTitle');
    $$('[data-i18n]').forEach(function(el){var k=el.getAttribute('data-i18n');if(k)el.textContent=t(k)});
    $$('[data-lang]').forEach(function(b){b.classList.toggle('active',b.getAttribute('data-lang')===state.lang)});
    var tg=$('[data-lang-toggle]');if(tg)tg.innerHTML=(state.lang==='en'?'EN':'RU')+' <span class="caret">▾</span>';
    var close=$('[data-close]');if(close)close.setAttribute('aria-label',t('close'));
    var menu=$('.lang-menu');if(menu)menu.hidden=true;
  }
  function setLang(lang){
    state.lang=lang;
    try{localStorage.setItem('apimedia_lang',lang)}catch(e){}
    applyLang();renderFilters();render();
    if(CURRENT&&!$('#modal').hidden)openModal(CURRENT);
  }
  document.addEventListener('click',function(e){
    var rep=e.target.closest('[data-repeat-btn]');
    if(rep){e.stopPropagation();return}
    var like=e.target.closest('[data-like-btn]');
    if(like){e.preventDefault();e.stopPropagation();toggleLike(+like.getAttribute('data-like-btn'));return}
    var opt=e.target.closest('[data-lang]');
    if(opt){e.preventDefault();e.stopPropagation();setLang(opt.getAttribute('data-lang'));return}
    var tg=e.target.closest('[data-lang-toggle]');
    if(tg){e.preventDefault();e.stopPropagation();var menu=$('.lang-menu');if(menu)menu.hidden=!menu.hidden;return}
    if(!e.target.closest('.lang-select')){var m=$('.lang-menu');if(m)m.hidden=true}
  },true);

  applyLang();
  Promise.all([
    fetch('/portfolio/data.json').then(function(r){return r.json()}),
    loadLikes()
  ]).then(function(res){
    var d=res[0];DATA=d;POSTS=d.posts||[];var parsed=parsePath();state.type=parsed.type;state.topic=parsed.topic;state.contacts=!!parsed.contacts;state.page=parsed.page||'';var pid=readQuery();$$('[data-nav="models"]').forEach(function(a){a.href=appPrefix()+'#models'});$$('[data-nav="pricing"]').forEach(function(a){a.href=appPrefix()+'pricing/'});$$('[data-nav="try"]').forEach(function(a){a.href=appPrefix()});renderFilters();render();
    if(pid){var p=POSTS.find(function(x){return x.id===+pid});if(p)openModal(p)}
  }).catch(function(e){$('#grid').innerHTML='<div class="empty">'+esc(t('loadError'))+esc(e.message)+'</div>'});
})();