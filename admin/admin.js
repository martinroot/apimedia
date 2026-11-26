(function(){
  'use strict';
  var $=function(s){return document.querySelector(s)};
  var token=sessionStorage.getItem('apimedia_admin_token')||'';
  var POSTS=[], filtered=[], shown=0, PAGE=36;
  var SOURCES=[], replaceIndex=-1, pollTimer=null, CURRENT_ROUTE=null;
  var API=(location.pathname.indexOf('/admin/')===0?'/admin':'')+'/api';

  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
  function toast(msg){var t=$('#toast');t.textContent=msg;t.hidden=false;clearTimeout(toast._t);toast._t=setTimeout(function(){t.hidden=true},4000)}
  function authHeaders(){return token?{'Authorization':'Basic '+token}:{}}

  async function api(path,opts){
    opts=opts||{};
    opts.headers=Object.assign({},authHeaders(),opts.headers||{});
    if(opts.body&&typeof opts.body!=='string'){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(opts.body)}
    var r=await fetch(path,opts);
    var data={};
    try{data=await r.json()}catch(e){}
    if(r.status===401){logout();throw new Error('Сессия истекла, войдите снова')}
    if(!r.ok)throw new Error(data.error||('Ошибка '+r.status));
    return data;
  }

  async function login(e){
    e.preventDefault();
    var user=$('#loginUser').value.trim(), pass=$('#loginPass').value;
    token=btoa(unescape(encodeURIComponent(user+':'+pass)));
    sessionStorage.setItem('apimedia_admin_token',token);
    try{
      await Promise.all([loadPosts(),loadProviders()]);
      $('#login').hidden=true;$('#panel').hidden=false;$('#logout').hidden=false;
      toast('Вы вошли в админку');
    }catch(err){$('#loginError').textContent=err.message;$('#loginError').hidden=false}
  }
  function logout(){token='';sessionStorage.removeItem('apimedia_admin_token');$('#panel').hidden=true;$('#login').hidden=false;$('#logout').hidden=true;$('#loginError').hidden=true}

  async function loadPosts(){
    var data=await api(API+'/posts');
    POSTS=data.posts||[];
    applyFilters();
  }

  async function loadProviders(){
    var data=await api(API+'/providers');
    var dl=$('#providerList');dl.innerHTML='';
    (data.providers||[]).forEach(function(p){dl.insertAdjacentHTML('beforeend','<option value="'+esc(p)+'"></option>')});
    var sel=$('#genModel');
    (data.supported_ids||[]).forEach(function(m){
      if(!Array.prototype.some.call(sel.options,function(o){return o.value===m})){
        sel.insertAdjacentHTML('beforeend','<option value="'+esc(m)+'">'+esc(m)+'</option>');
      }
    });
    (data.openrouter_options||[]).forEach(function(o){
      if(!Array.prototype.some.call(sel.options,function(x){return x.value===o.id})){
        sel.insertAdjacentHTML('beforeend','<option value="'+esc(o.id)+'">'+esc(o.id)+' → '+esc(o.target)+(o.note==='exact'?'':' ('+esc(o.note)+')')+'</option>');
      }
    });
  }

  function applyFilters(){
    var q=$('#search').value.trim().toLowerCase(), type=$('#typeFilter').value;
    filtered=POSTS.filter(function(p){
      if(type&&p.type!==type)return false;
      if(q&&String(p.title).toLowerCase().indexOf(q)<0&&String(p.id).indexOf(q)<0)return false;
      return true;
    });
    shown=0;$('#list').innerHTML='';renderMore();
    $('#counter').textContent=filtered.length+' из '+POSTS.length+' шаблонов';
    updateButtons();
  }
  function renderMore(){
    var slice=filtered.slice(shown,shown+PAGE);
    var html=slice.map(function(p){
      return '<div class="admin-item" data-id="'+p.id+'">'+
        '<input class="pick" type="checkbox" data-id="'+p.id+'" aria-label="Выбрать">'+
        '<button class="repeat" data-id="'+p.id+'" title="Перенести параметры в генерацию">Повторить</button>'+
        '<button class="del" data-id="'+p.id+'">Удалить</button>'+
        '<img class="admin-thumb" loading="lazy" src="'+esc(p.thumb)+'" alt="">'+
        '<div class="admin-meta"><div class="admin-title">'+esc(p.title)+'</div>'+
        '<div class="admin-badges"><span class="badge">#'+p.id+'</span><span class="badge">'+esc(p.type)+'</span><span class="badge">'+esc(p.model)+'</span></div></div></div>';
    }).join('');
    $('#list').insertAdjacentHTML('beforeend',html);
    shown+=slice.length;
    $('#more').hidden=shown>=filtered.length;
    updateButtons();
  }
  function selectedIds(){return Array.prototype.slice.call($('#list').querySelectorAll('.pick:checked')).map(function(i){return +i.dataset.id})}
  function updateButtons(){var n=selectedIds().length;$('#deleteSelected').disabled=!n;$('#deleteSelected').textContent='Удалить выбранные'+(n?' ('+n+')':'')}

  async function remove(ids){
    if(!ids.length)return;
    if(!confirm('Удалить '+ids.length+' шаблон(ов)? Перед удалением будет создан бэкап.'))return;
    try{
      var res=await api(API+'/delete',{method:'POST',body:{ids:ids}});
      toast('Удалено: '+res.deleted+'. Осталось: '+res.remaining);
      await loadPosts();
    }catch(err){toast(err.message)}
  }

  function setSelectValue(selector,value){
    var sel=$(selector);
    if(value&&!Array.prototype.some.call(sel.options,function(o){return o.value===value})){
      sel.insertAdjacentHTML('beforeend','<option value="'+esc(value)+'">'+esc(value)+'</option>');
    }
    sel.value=value||sel.options[0].value;
  }

  function readFile(file){
    return new Promise(function(resolve,reject){
      var reader=new FileReader();
      reader.onload=function(){resolve({url:String(reader.result),name:file.name})};
      reader.onerror=function(){reject(reader.error)};
      reader.readAsDataURL(file);
    });
  }
  function sourceKind(name,url){
    var n=String(name||url||'').toLowerCase();
    if(/\.(mp4|mov|webm|avi|m4v)(\?|$)/.test(n))return 'video';
    if(/\.(mp3|wav|ogg|m4a|flac)(\?|$)/.test(n))return 'audio';
    return 'image';
  }
  function renderSources(){
    var box=$('#sourceList');
    $('#sourceHint').textContent=SOURCES.length?SOURCES.length+' файл(ов) · можно удалить или заменить':'Нет — генерация только по тексту';
    box.innerHTML=SOURCES.map(function(s,i){
      var thumb=s.kind==='image'&&s.url
        ? '<img class="source-thumb" src="'+esc(s.url)+'" alt="">'
        : '<div class="source-file">'+(s.kind==='video'?'▶':s.kind==='audio'?'♪':'▣')+'</div>';
      return '<div class="source-item" data-index="'+i+'">'+thumb+
        '<div class="source-info"><div class="source-name" title="'+esc(s.name)+'">'+esc(s.name)+'</div>'+
        '<div class="source-kind">'+esc(s.kind||'image')+(s.error?' · ошибка загрузки':'')+'</div></div>'+
        '<div class="source-actions"><button type="button" class="src-replace">Заменить</button>'+
        '<button type="button" class="src-remove">Убрать</button></div></div>';
    }).join('');
  }
  async function addFiles(files){
    for(var i=0;i<files.length;i++){
      try{
        var f=await readFile(files[i]);
        SOURCES.push({url:f.url,name:f.name,kind:sourceKind(f.name)});
      }catch(err){toast('Не удалось прочитать файл: '+err.message)}
    }
    renderSources();
  }
  function addSourceUrl(){
    var input=$('#sourceUrl'), url=input.value.trim();
    if(!url)return;
    SOURCES.push({url:url,name:url.split('/').pop().split('?')[0]||'source',kind:sourceKind(url)});
    input.value='';renderSources();
  }
  function showResult(data){
    var box=$('#genResult');
    if(data.result_url){
      var url=esc(data.result_url);
      var tag=/\.(mp4|mov|webm|m4v)(\?|$)/i.test(data.result_url)
        ? '<video class="gen-preview" controls src="'+url+'"></video>'
        : /\.(mp3|wav|ogg|m4a|flac)(\?|$)/i.test(data.result_url)
          ? '<audio class="gen-preview" controls src="'+url+'"></audio>'
          : '<img class="gen-preview" src="'+url+'" alt="Результат генерации">';
      box.innerHTML='<div>Готово: <a href="'+url+'" target="_blank" rel="noopener">'+url+'</a></div>'+tag;
    }else{
      box.textContent=data.message||'Готово';
    }
  }

  async function repeat(id){
    try{
      var p=await api(API+'/repeat',{method:'POST',body:{id:id}});
      $('#genPrompt').value=p.prompt||'';
      setSelectValue('#genModel',p.model);
      setSelectValue('#genType',p.type||p.task_type);
      $('#genProvider').value=p.provider||'';
      var aspects=['16:9','9:16','1:1','4:3','3:4','3:2','2:3'];
      var wanted=p.aspect_ratio||p.aspect;
      $('#genAspect').value=aspects.indexOf(wanted)>=0?wanted:'16:9';
      SOURCES=(p.sources||[]).map(function(s){return {url:s.url,name:s.name||'source',kind:s.kind||'image',error:s.error||''}});
      CURRENT_ROUTE=p;
      renderSources();
      $('#genStatus').textContent='';
      if(p.supported===false){
        $('#genResult').innerHTML='<div class="error-text">Шаблон #'+p.id+': модель <b>'+esc(p.model)+'</b> не имеет 1-в-1 аналога в OpenRouter. '+esc(p.reason||'')+' Генерация заблокирована — выберите поддерживаемую модель вручную.</div>';
        toast('Нет 1-в-1 аналога для '+p.model);
      }else{
        $('#genResult').innerHTML='Шаблон #'+p.id+': промт, модель <b>'+esc(p.model)+'</b> → <b>'+esc(p.target||'')+'</b> (1-в-1). Исходников: '+SOURCES.length+'.';
        toast('Шаблон #'+p.id+' скопирован: исходники '+SOURCES.length+' шт.');
      }
      switchTab('generate');
    }catch(err){toast(err.message)}
  }


  // ---- Selective import from the old catalog -----------------------------
  var OLD_ITEMS = [];
  var OLD_SELECTED = new Set();

  function oldFilters(){
    return {
      state: $('#oldState').value,
      media_type: $('#oldType').value,
      search: $('#oldSearch').value,
      limit: 100,
      offset: 0
    };
  }

  async function loadOldCatalog(){
    var q = oldFilters();
    var url = API+'/old-catalog?state='+encodeURIComponent(q.state)
      +'&media_type='+encodeURIComponent(q.media_type)
      +'&search='+encodeURIComponent(q.search)+'&limit='+q.limit;
    try{
      var data = await api(url);
      OLD_ITEMS = data.posts || [];
      $('#oldStats').textContent = 'Найдено: '+data.total+' · в базе: '+data.imported_total+' · не в базе: '+data.missing_total;
      renderOldCatalog();
    }catch(err){ $('#oldStatus').textContent = 'Ошибка загрузки: '+err.message; }
  }

  function renderOldCatalog(){
    var box = $('#oldList');
    if(!OLD_ITEMS.length){ box.innerHTML='<div class="muted">Под фильтр ничего не подошло.</div>'; return; }
    box.innerHTML = OLD_ITEMS.map(function(p){
      var checked = OLD_SELECTED.has(p.id)?' checked':'';
      var badge = p.in_db?'<span class="old-badge in">в базе</span>':'<span class="old-badge out">не в базе</span>';
      var media = p.media || [];
      var video = media.filter(function(m){return m.kind==='video' && m.role==='result' && m.available!==false && m.url})[0];
      var poster = esc(p.thumb||'');
      var thumb = video
        ? '<video class="old-thumb-video" muted loop playsinline preload="metadata" poster="'+poster+'"><source src="'+esc(video.url)+'" type="video/mp4"></video><span class="play-badge">▶</span>'
        : (poster ? '<img src="'+poster+'" alt="" />' : '<div class="old-no-thumb" title="Превью-файл отсутствует">нет превью</div>');
      var c = p.media_counts || {};
      return '<div class="admin-item old-item">'
        +'<input type="checkbox" class="old-check" value="'+p.id+'"'+checked+' />'
        +'<button type="button" class="old-preview-btn" data-preview-id="'+p.id+'" title="Открыть превью">Превью</button>'
        +thumb
        +'<div class="grow" data-preview-id="'+p.id+'" style="cursor:pointer">'
        +'<div class="old-title">#'+p.id+' '+esc(p.title||p.model)+'</div>'
        +'<div class="old-meta">'+esc(p.type)+' · '+esc(p.model)+' · '+esc((p.topics||[]).slice(0,3).join(', '))+'</div>'
        +'<div class="old-meta">материалов в шаблоне: '+(c.total||0)+' (доступно '+(c.available||0)+') · результат: '+(c.result||0)+' · референсы: '+(c.refs||0)+'</div>'
        +'<div class="old-meta">'+esc((p.prompt||'').slice(0,120))+'</div></div>'
        +badge+'</div>';
    }).join('');
    document.querySelectorAll('.old-check').forEach(function(cb){
      cb.addEventListener('change',function(){
        var id = parseInt(cb.value,10);
        if(cb.checked)OLD_SELECTED.add(id); else OLD_SELECTED.delete(id);
        $('#oldSelectedCount').textContent = 'Выбрано: '+OLD_SELECTED.size;
      });
    });
    document.querySelectorAll('[data-preview-id]').forEach(function(el){
      el.addEventListener('click',function(){openOldPreview(parseInt(el.dataset.previewId,10))});
    });
    document.querySelectorAll('.old-thumb-video').forEach(function(v){
      v.addEventListener('mouseenter',function(){var p=v.play();if(p&&p.catch)p.catch(function(){})});
      v.addEventListener('mouseleave',function(){v.pause();v.currentTime=0});
      v.addEventListener('click',function(){
        var item=v.closest('.old-item');
        var id=item&&item.querySelector('[data-preview-id]');
        if(id)openOldPreview(parseInt(id.dataset.previewId,10));
      });
    });
    $('#oldSelectAll').checked = OLD_ITEMS.length>0 && OLD_ITEMS.every(function(p){return OLD_SELECTED.has(p.id)});
    $('#oldSelectedCount').textContent = 'Выбрано: '+OLD_SELECTED.size;
  }

  function openOldPreview(id){
    var p = OLD_ITEMS.filter(function(x){return x.id===id})[0];
    if(!p)return;
    var c = p.media_counts || {};
    var modal = $('#oldPreviewModal');
    $('#oldPreviewTitle').textContent = '#'+p.id+' '+(p.title||p.model||'');
    $('#oldPreviewMeta').textContent = [p.type,p.model].concat((p.topics||[]).slice(0,5)).filter(Boolean).join(' · ');
    $('#oldPreviewCounts').textContent = 'Материалов в шаблоне: '+(c.total||0)+' (доступно '+(c.available||0)+')'
      +' · результат: '+(c.result||0)+' · референсы/исходники: '+(c.refs||0)+' (input: '+(c.inputs||0)+')';
    $('#oldPreviewPrompt').textContent = p.prompt||'(промт не сохранён)';
    var media = p.media || [];
    $('#oldPreviewMedia').innerHTML = media.length ? media.map(function(m,i){
      var role = m.role==='result'?'результат':'референс';
      var n = i+1;
      var kind = m.kind==='video'?'видео':(m.kind==='audio'?'аудио':'изображение');
      var head = role+' · '+kind+' '+n;
      if(m.available===false || !m.url){
        return '<div class="pm-item"><div class="pm-head">'+head+' · нет файла</div><div class="pm-missing">'+esc(m.name||'')+'</div></div>';
      }
      var link = '<a class="pm-link" href="'+esc(m.url)+'" target="_blank" rel="noopener">файл ↗</a>';
      head += link;
      if(m.kind==='video')return '<div class="pm-item"><div class="pm-head">'+head+'</div><video controls preload="metadata" playsinline src="'+esc(m.url)+'"></video></div>';
      if(m.kind==='audio')return '<div class="pm-item"><div class="pm-head">'+head+'</div><audio controls preload="metadata" src="'+esc(m.url)+'"></audio></div>';
      return '<div class="pm-item"><div class="pm-head">'+head+'</div><img src="'+esc(m.url)+'" alt="" loading="lazy" /></div>';
    }).join('') : '<div class="muted">Медиа в записи нет</div>';
    modal.hidden = false;
  }

  function closeOldPreview(){
    var modal = $('#oldPreviewModal');
    if(modal.hidden)return;
    modal.querySelectorAll('video,audio').forEach(function(el){try{el.pause();el.currentTime=0}catch(e){}});
    modal.hidden = true;
  }

  async function importOldSelected(){
    var ids = Array.from(OLD_SELECTED);
    if(!ids.length){ toast('Отметьте галочками хотя бы одну генерацию'); return; }
    if(!confirm('Импортировать '+ids.length+' генераций в новую структуру?')) return;
    var btn = $('#oldImportBtn');
    btn.disabled = true;
    $('#oldStatus').textContent = 'Импорт…';
    try{
      var r = await api(API+'/old-catalog/import',{ids:ids});
      $('#oldStatus').textContent = 'Импортировано: '+r.count;
      toast('Импортировано '+r.count+' генераций');
      OLD_SELECTED.clear();
      await loadOldCatalog();
    }catch(err){ $('#oldStatus').textContent = 'Ошибка: '+err.message; toast(err.message); }
    btn.disabled = false;
  }

  function switchTab(name){
    document.querySelectorAll('.tab').forEach(function(b){b.classList.toggle('active',b.dataset.tab===name)});
    ['templates','import','generate','diagnostics','logs'].forEach(function(n){$('#tab-'+n).hidden=n!==name});
    if(name==='import')loadOldCatalog();
    if(name==='diagnostics')loadDiagnostics();
    if(name==='logs')loadLogs();
  }

  function pollJob(jobId){
    if(pollTimer)clearInterval(pollTimer);
    var ticks=0;
    $('#genStatus').textContent='Видео в очереди: '+jobId;
    pollTimer=setInterval(async function(){
      ticks++;
      try{
        var j=await api(API+'/job?id='+encodeURIComponent(jobId));
        $('#genStatus').textContent='Видео: '+(j.progress||j.status)+' · '+jobId;
        if(j.status==='completed'||j.status==='failed'||j.status==='timeout'){
          clearInterval(pollTimer);pollTimer=null;
          if(j.status==='completed')showResult({result_url:j.result_url,message:'Видео готово'});
          else{$('#genResult').textContent='Ошибка: '+(j.error||j.progress||j.status);toast('Генерация видео не удалась')}
        }else if(ticks>80){
          clearInterval(pollTimer);pollTimer=null;
          $('#genStatus').textContent='Опрос-stop: '+jobId;
        }
      }catch(err){
        clearInterval(pollTimer);pollTimer=null;
        $('#genStatus').textContent=err.message;
      }
    },5000);
  }

  async function generate(e){
    e.preventDefault();
    var payload={
      type:$('#genType').value,model:$('#genModel').value,
      provider:$('#genProvider').value.trim(),aspect:$('#genAspect').value,
      duration:$('#genDuration').value,prompt:$('#genPrompt').value,
      sources:SOURCES.map(function(s){return {url:s.url,name:s.name,kind:s.kind}})
    };
    $('#genStatus').textContent='Отправляем запрос в OpenRouter…';
    $('#genResult').textContent='';
    try{
      var res=await api(API+'/generate',{method:'POST',body:payload});
      if(res.status==='submitted'){
        $('#genStatus').textContent='Задача создана: '+res.job_id;
        $('#genResult').textContent='OpenRouter: '+(res.route&&res.route.target||'')+' · '+(res.message||'');
        pollJob(res.job_id);
      }else{
        $('#genStatus').textContent='Готово · '+(res.route&&res.route.target||'');
        showResult({result_url:(res.items&&res.items[0]&&res.items[0].url)||'',
                    message:'OpenRouter: '+(res.route&&res.route.target||'')});
        if(res.usage&&res.usage.cost)$('#genResult').insertAdjacentHTML('beforeend','<div class="muted">Стоимость: $'+Number(res.usage.cost).toFixed(6)+'</div>');
      }
    }catch(err){
      $('#genStatus').textContent=err.message;
      $('#genResult').textContent='Ошибка генерации: '+err.message;
    }
  }

  function stat(value,label){return '<div class="stat"><b>'+esc(value)+'</b><span>'+esc(label)+'</span></div>'}

  async function loadDiagnostics(){
    try{
      var d=await api(API+'/diagnostics');
      $('#diagSummary').innerHTML=
        stat(d.catalog_posts,'шаблонов в каталоге')+
        stat(d.catalog_models,'моделей в каталоге')+
        stat(d.openrouter_models,'моделей 1-в-1 в OpenRouter')+
        stat(d.openrouter_supported_posts,'шаблонов можно повторить')+
        stat(d.openrouter_unsupported_posts,'шаблонов без аналога')+
        stat(d.missing_scripts.length,'недостающих скриптов')+
        stat(d.backend,'бэкенд');
      $('#diagScriptsDir').textContent=d.scripts_dir;
      $('#diagScripts').innerHTML=d.missing_scripts.length
        ? d.missing_scripts.map(function(s){
            return '<div class="row"><div class="grow"><div class="name">'+esc(s.provider)+'.py</div>'+
              '<div class="sub">Моделей в каталоге: '+s.models+' · '+esc(s.path)+'</div></div>'+
              '<span class="pill bad">Нет файла</span></div>';
          }).join('')
        : '<div class="row"><span class="pill ok">Все нужные скрипты подключены</span></div>';
      var unsupported={};
      (d.openrouter_unsupported_models||[]).forEach(function(x){unsupported[x.model]=x.reason});
      $('#diagModels').innerHTML=d.missing_models.length
        ? d.missing_models.slice(0,80).map(function(m){
            var reason=unsupported[m.model];
            return '<div class="row"><div class="grow"><div class="name">'+esc(m.model)+'</div>'+
              '<div class="sub">Провайдер: '+esc(m.provider)+(reason?' · '+esc(reason):'')+'</div></div>'+
              '<span class="pill '+(reason?'err':'ok')+'">'+(reason?'Без 1-в-1':'1-в-1')+'</span>'+
              '<span class="pill info">'+m.count+' шаблон(ов)</span></div>';
          }).join('')
        : '<div class="row"><span class="pill ok">Все модели каталога поддерживаются</span></div>';
      var available=[];
      Object.keys(d.supported_models||{}).forEach(function(flow){
        (d.supported_models[flow]||[]).forEach(function(m){available.push(flow+': '+m.id+' — '+m.name)});
      });
      $('#diagAvailable').innerHTML=available.map(function(line){
        return '<div class="row"><div class="grow"><div class="name">'+esc(line)+'</div></div><span class="pill ok">Доступно</span></div>';
      }).join('');
    }catch(err){$('#diagSummary').textContent=err.message}
  }

  function mediaStrip(files,label){
    files=(files||[]).filter(function(f){return f&&f.url});
    if(!files.length)return '';
    return '<div class="log-media"><span class="log-media-label">'+esc(label)+'</span>'+
      files.slice(0,8).map(function(f){
        var url=esc(f.url), kind=f.kind||'image';
        var thumb=kind==='image'
          ? '<img src="'+url+'" alt="" loading="lazy">'
          : '<span class="log-media-icon">'+(kind==='video'?'▶':'♪')+'</span>';
        return '<a class="log-media-item" href="'+url+'" target="_blank" rel="noopener" title="'+esc(f.name||f.file||url)+'">'+thumb+'<span>'+esc(f.name||f.file||'файл')+'</span></a>';
      }).join('')+'</div>';
  }

  async function loadLogs(){
    try{
      var d=await api(API+'/logs');
      $('#logSummary').innerHTML=
        stat(d.summary.total,'записей')+
        stat(d.summary.errors,'ошибок')+
        stat('$'+d.summary.cost_usd.toFixed(4),'стоимость в логах');
      $('#logList').innerHTML=d.entries.length
        ? d.entries.map(function(e){
            var det=e.detail||{};
            var text=Object.keys(det).filter(function(k){return ['media_files','result_files','items'].indexOf(k)<0})
              .map(function(k){return k+': '+(typeof det[k]==='object'?JSON.stringify(det[k]):det[k])}).join(' · ');
            var bad=e.status==='error'||e.error;
            return '<div class="row"><span class="log-time">'+esc(String(e.ts||'').replace('T',' ').replace('Z',''))+'</span>'+
              '<div class="grow"><div class="name">'+esc(e.event)+' <span style="color:#9ca3af;font-weight:400">('+esc(e.source)+')</span></div>'+
              '<div class="sub">'+esc(text||'—')+'</div>'+
              mediaStrip(e.media_files,'Исходники')+
              mediaStrip(e.result_files,'Результат')+
              (e.error?'<div class="error-text">'+esc(e.error)+'</div>':'')+'</div>'+
              '<span class="pill '+(bad?'err':'ok')+'">'+esc(e.status)+'</span>'+
              '<span class="pill info">$'+Number(e.cost_usd||0).toFixed(4)+'</span></div>';
          }).join('')
        : '<div class="row"><span class="pill ok">Лог пока пуст</span></div>';
    }catch(err){$('#logSummary').textContent=err.message}
  }

  $('#loginForm').addEventListener('submit',login);
  $('#logout').addEventListener('click',logout);
  $('#search').addEventListener('input',applyFilters);
  $('#typeFilter').addEventListener('change',applyFilters);
  $('#more').addEventListener('click',renderMore);
  $('#selectAll').addEventListener('change',function(){
    $('#list').querySelectorAll('.pick').forEach(function(i){i.checked=$('#selectAll').checked});
    updateButtons();
  });
  $('#list').addEventListener('change',function(e){if(e.target.classList.contains('pick'))updateButtons()});
  $('#list').addEventListener('click',function(e){
    var rep=e.target.closest('.repeat');
    if(rep){e.stopPropagation();repeat(+rep.dataset.id);return}
    var del=e.target.closest('.del');
    if(del){e.stopPropagation();remove([+del.dataset.id])}
  });
  $('#deleteSelected').addEventListener('click',function(){remove(selectedIds())});
  document.querySelectorAll('.tab').forEach(function(b){b.addEventListener('click',function(){switchTab(b.dataset.tab)})});
  $('#oldReload').addEventListener('click',loadOldCatalog);
  $('#oldSearch').addEventListener('input',function(){clearTimeout(window._oldSearchTimer);window._oldSearchTimer=setTimeout(loadOldCatalog,250)});
  $('#oldState').addEventListener('change',loadOldCatalog);
  $('#oldType').addEventListener('change',loadOldCatalog);
  $('#oldSelectAll').addEventListener('change',function(){
    OLD_ITEMS.forEach(function(p){ if(this.checked)OLD_SELECTED.add(p.id); else OLD_SELECTED.delete(p.id) },this);
    renderOldCatalog();
  });
  $('#oldImportBtn').addEventListener('click',importOldSelected);
  document.querySelectorAll('[data-close-old-preview]').forEach(function(el){el.addEventListener('click',closeOldPreview)});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')closeOldPreview()});
  $('#genForm').addEventListener('submit',generate);
  $('#sourceList').addEventListener('click',function(e){
    var item=e.target.closest('.source-item');
    if(!item)return;
    var i=+item.dataset.index;
    if(e.target.closest('.src-remove')){SOURCES.splice(i,1);renderSources();return}
    if(e.target.closest('.src-replace')){
      replaceIndex=i;var input=$('#replaceFile');input.value='';input.click();
    }
  });
  $('#sourceFile').addEventListener('change',function(e){addFiles(e.target.files);e.target.value=''});
  $('#replaceFile').addEventListener('change',async function(e){
    if(!e.target.files.length||replaceIndex<0)return;
    var f=await readFile(e.target.files[0]);
    SOURCES[replaceIndex]={url:f.url,name:f.name,kind:sourceKind(f.name)};
    replaceIndex=-1;renderSources();e.target.value='';
  });
  $('#addSourceUrl').addEventListener('click',addSourceUrl);
  $('#sourceUrl').addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();addSourceUrl()}});

  if(token){
    Promise.all([loadPosts(),loadProviders()]).then(function(){
      $('#login').hidden=true;$('#panel').hidden=false;$('#logout').hidden=false;
    }).catch(function(){logout()});
  }
})();
