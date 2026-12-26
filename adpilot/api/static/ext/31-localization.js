(function(AP) {
  'use strict';
  if (!AP || !AP.registerView || !AP.i18n || typeof document === 'undefined') return;
  const words = {
    en: '|Brand|Source video|Upload MP4 · 32 MB|I have the rights to this media|Title|Original|Translation|Import SRT or VTT|Add line|Translate blank lines|Check offer|Save draft|Approve version|Saved versions|Voice|Pronunciation (optional)|Export|Bilingual|Full video|Replace all audio with AI narration|Create MP4|Review|Approved|Select a video and confirm rights.|Play|Delete|Record|credits per new line|Shorten this line|Confirm all wording, prices, terms and timing.|Send blank lines for translation? Your configured provider may charge.|Select a version|Review the selected range and audio before export.|Start|End|Waveform|Open MP4|Draft|Select a brand first.|Change language and clear translated lines?|Upload|Check the highlighted lines.|Question|Complete sentences|Choose a file|Discard unsaved changes?|No matching lines|Retry to reuse saved takes.|Line',
    ro: '|Brand|Videoclip sursă|Încarcă MP4 · 32 MB|Am drepturile asupra materialului|Titlu|Original|Traducere|Importă SRT sau VTT|Adaugă rând|Tradu rândurile goale|Verifică oferta|Salvează schița|Aprobă versiunea|Versiuni salvate|Voce|Pronunție (opțional)|Exportă|Bilingv|Tot videoclipul|Înlocuiește tot sunetul cu narațiune IA|Creează MP4|Verifică|Aprobat|Alege un videoclip și confirmă drepturile.|Redă|Șterge|Înregistrează|credite pentru fiecare rând nou|Scurtează acest rând|Confirmă textul, prețurile, condițiile și sincronizarea.|Trimiți rândurile goale la traducere? Furnizorul poate percepe costuri.|Alege o versiune|Verifică fragmentul și sunetul înainte de export.|Început|Sfârșit|Undă audio|Deschide MP4|Schiță|Alege mai întâi un brand.|Schimbi limba și ștergi traducerile?|Încarcă|Verifică rândurile marcate.|Întrebare|Propoziții complete|Alege fișierul|Renunți la modificările nesalvate?|Nu există rânduri disponibile|Reîncearcă pentru a reutiliza înregistrările.|Rând',
    de: '|Marke|Quellvideo|MP4 laden · 32 MB|Ich besitze die Nutzungsrechte|Titel|Original|Übersetzung|SRT oder VTT importieren|Zeile hinzufügen|Leere Zeilen übersetzen|Angebot prüfen|Entwurf speichern|Version freigeben|Gespeicherte Versionen|Stimme|Aussprache (optional)|Export|Zweisprachig|Ganzes Video|Gesamten Ton durch KI-Stimme ersetzen|MP4 erstellen|Prüfen|Freigegeben|Video wählen und Rechte bestätigen.|Abspielen|Löschen|Aufnehmen|Credits pro neuer Zeile|Zeile kürzen|Text, Preise, Bedingungen und Zeiten bestätigen.|Leere Zeilen übersetzen? Der Anbieter kann Gebühren berechnen.|Version wählen|Ausschnitt und Ton vor dem Export prüfen.|Start|Ende|Wellenform|MP4 öffnen|Entwurf|Bitte zuerst Marke auswählen.|Sprache ändern und Übersetzung löschen?|Hochladen|Markierte Zeilen prüfen.|Frage|Ganze Sätze|Datei wählen|Änderungen verwerfen?|Keine passenden Zeilen|Gespeicherte Aufnahmen wiederverwenden.|Zeile',
    el: '|Επωνυμία|Αρχικό βίντεο|Μεταφόρτωση MP4 · 32 MB|Έχω τα δικαιώματα χρήσης|Τίτλος|Πρωτότυπο|Μετάφραση|Εισαγωγή SRT ή VTT|Προσθήκη γραμμής|Μετάφραση κενών γραμμών|Έλεγχος προσφοράς|Αποθήκευση πρόχειρου|Έγκριση έκδοσης|Αποθηκευμένες εκδόσεις|Φωνή|Προφορά (προαιρετικά)|Εξαγωγή|Δίγλωσσο|Όλο το βίντεο|Αντικατάσταση ήχου με αφήγηση ΤΝ|Δημιουργία MP4|Έλεγχος|Εγκρίθηκε|Επιλέξτε βίντεο και επιβεβαιώστε τα δικαιώματα.|Αναπαραγωγή|Διαγραφή|Εγγραφή|μονάδες ανά νέα γραμμή|Συντομεύστε τη γραμμή|Επιβεβαιώστε κείμενο, τιμές, όρους και χρόνους.|Μετάφραση κενών γραμμών με πιθανή χρέωση παρόχου;|Επιλογή έκδοσης|Ελέγξτε το απόσπασμα και τον ήχο πριν την εξαγωγή.|Αρχή|Τέλος|Κυματομορφή|Άνοιγμα MP4|Πρόχειρο|Επιλέξτε επωνυμία.|Αλλαγή γλώσσας και διαγραφή μετάφρασης;|Μεταφόρτωση|Ελέγξτε τις σημειωμένες γραμμές.|Ερώτηση|Ολοκληρωμένες προτάσεις|Επιλογή αρχείου|Απόρριψη αλλαγών;|Δεν βρέθηκαν γραμμές|Δοκιμάστε ξανά για χρήση των εγγραφών.|Γραμμή',
    fr: '|Marque|Vidéo source|Importer MP4 · 32 Mo|Je possède les droits sur ce contenu|Titre|Original|Traduction|Importer SRT ou VTT|Ajouter une ligne|Traduire les lignes vides|Vérifier l’offre|Enregistrer le brouillon|Approuver la version|Versions enregistrées|Voix|Prononciation (facultatif)|Exporter|Bilingue|Vidéo entière|Remplacer le son par une narration IA|Créer MP4|Vérifier|Approuvée|Choisissez la vidéo et confirmez les droits.|Lire|Supprimer|Enregistrer|crédits par nouvelle ligne|Raccourcir la ligne|Confirmez texte, prix, conditions et minutage.|Traduire les lignes vides avec frais éventuels du fournisseur ?|Choisir une version|Vérifiez l’extrait et le son avant l’export.|Début|Fin|Forme d’onde|Ouvrir MP4|Brouillon|Choisissez une marque.|Changer de langue et effacer la traduction ?|Importer|Vérifiez les lignes indiquées.|Question|Phrases complètes|Choisir le fichier|Abandonner les modifications ?|Aucune ligne disponible|Réessayez pour réutiliser les prises.|Ligne'
  };
  const nav = {
    en: {'localization.nav': 'Video localization'},
    ro: {'localization.nav': 'Localizare video'},
    de: {'localization.nav': 'Videolokalisierung'},
    el: {'localization.nav': 'Προσαρμογή βίντεο'},
    fr: {'localization.nav': 'Localisation vidéo'},
  };
  Object.entries(nav).forEach(([lang, entry]) => AP.i18n.add(lang, entry));
  const css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = AP.cssHref ? AP.cssHref('/static/ext/31-localization.css') : '/static/ext/31-localization.css';
  document.head.appendChild(css);
  const api = (path, body) => AP.api(path, body === undefined ? {quiet:true} : {method:'POST', body, quiet:true});
  const langs = {en:'English', ro:'Română', de:'Deutsch', el:'Ελληνικά', fr:'Français'};
  let selected = '', session;
  AP.on('brand:changed', b => {
    selected = b && b.slug || '';
    if (session && !session.dirty && session.brand !== selected && selected) render(session.host, true);
  });
  function node(parent, tag, label, cls) {
    const n = document.createElement(tag);
    if (label !== undefined) n.textContent = label;
    if (cls) n.className = cls;
    parent.append(n);
    return n;
  }
  function field(parent, label, type, value) {
    const group = node(parent, 'label', label);
    const n = node(group, typeof type === 'object' ? 'select' : type === 'textarea' ? 'textarea' : 'input');
    if (n.tagName === 'SELECT') Object.entries(type).forEach(([v,txt]) => { node(n,'option',txt).value=v; });
    else if (type !== 'textarea') n.type=type;
    if (value !== undefined) n.value=value;
    return n;
  }
  async function render(host, reset=false, preferred='') {
    if (!reset && session && session.host === host && session.box.isConnected && session.ready) return;
    if (session) session.stop();
    host.replaceChildren();
    const L = (words[AP.i18n.locale()] || words.en).split('|');
    const box = node(host,'div',undefined,'l10n');
    const s = session = {host, box, brand:'', dirty:false, stop:()=>{}};
    const head = node(box,'header');
    node(head,'h2',(nav[AP.i18n.locale()] || nav.en)['localization.nav']);
    const note = node(box,'div','','lc-status');
    note.setAttribute('role','status');
    const wrap = node(box,'div');
    let busy = false;
    function run(action) {
      return async () => {
        if (busy || session !== s) return;
        busy = true;
        wrap.inert = true;
        head.inert = true;
        note.textContent = '…';
        try { await action(); if (note.textContent === '…') note.textContent=''; }
        catch(e) { note.textContent = e.message || String(e); }
        finally { busy = false; wrap.inert = false; head.inert = false; }
      };
    }
    function button(p, label, fn, cls) {
      const n=node(p,'button',label,cls);
      n.type='button';
      n.onclick=run(fn);
      return n;
    }
    const bar = p => node(p,'div',undefined,'lc-bar');
    const confirm = (msg,label) => AP.confirm(msg,label,false);
    await run(async () => {
      const brands = await api('/brands');
      if (!brands.length) throw Error(L[39]);
      const slug = s.brand = (brands.find(b => b.slug === (preferred || selected)) || brands[0]).slug;
      const brand = field(head,L[1],Object.fromEntries(brands.map(b => [b.slug,b.name || b.slug])),slug);
      brand.onchange=run(async () => {
        if (s.dirty && !await confirm(L[46],L[1])) {brand.value=slug;return;}
        return render(host,true,brand.value);
      });
      const base = '/localization/'+encodeURIComponent(slug);
      const [videos, list] = await Promise.all([api('/videos?limit=200'),api(base+'/versions')]);
      if (s !== session) return;
      const choices = videos.videos.filter(v => v.brand === slug && v.videoId);
      s.ready=true;
      const layout = node(wrap,'div',undefined,'lc-layout');
      const left = node(layout,'div',undefined,'lc-side');
      const right = node(layout,'div',undefined,'lc-main');
      const frame = node(left,'div',undefined,'lc-frame');
      const video = node(frame,'video');
      video.controls=true;
      video.playsInline=true;
      video.preload='metadata';
      const caption = node(frame,'span');
      const wave = node(left,'canvas');
      wave.width=820; wave.height=100; wave.hidden=true;
      const source = field(left,L[2],{'':'—',...Object.fromEntries(choices.map(v=>[v.docId,v.title||v.docId]))});
      const rights=field(left,L[4],'checkbox');
      const file = field(left,L[3],'file'); file.accept='video/mp4,video/quicktime';
      const uploadBar = bar(left);
      const title = field(left,L[5],'text'); title.maxLength=100;
      const history=field(left,L[14],{'':L[32]});
      let cues=[], key='', media='', doc='', clips=[], stopAt=null, players=[];
      const timers=new Set();
      function cancelPolls(){timers.forEach(id=>clearTimeout(id));timers.clear();}
      const lines = bar(right);
      const origin=field(lines,L[6],langs,'ro'), target=field(lines,L[7],langs,'en');
      const voice=field(lines,L[15],{warm:'Warm',bright:'Bright',deep:'Deep',calm:'Calm'});
      const subs=field(right,L[8],'file'); subs.accept='.srt,.vtt';
      const edit=bar(right);
      const rows=node(right,'div',undefined,'lc-rows');
      const saveBar=bar(right);
      const panel=node(right,'section'); panel.hidden=true;
      const outputs=bar(panel);
      const range=field(outputs,L[17],{'':L[19]});
      const aspect=field(outputs,'Format',{'9:16':'9:16','16:9':'16:9','4:5':'4:5','1:1':'1:1'});
      const bilingual=field(outputs,L[18],'checkbox');
      const context=node(panel,'p');
      const downloads=bar(panel);
      const dub=field(panel,L[20],'checkbox');
      const make=bar(panel);
      const result=node(panel,'div');
      s.stop=()=>{cancelPolls();video.pause();players.forEach(a=>a.pause());};
      function catalog(data) {
        history.replaceChildren(); node(history,'option',L[32]).value='';
        for(const v of data.versions) {
          const label=[v.title,v.target.toUpperCase(),v.approved?L[23]:L[38],new Date(v.updatedAt*1000).toLocaleString()].join(' · ');
          node(history,'option',label).value=v.id;
        }
      }
      catalog(list);
      function invalidate() {
        s.dirty=true; key=''; panel.hidden=true; result.replaceChildren(); cancelPolls();
        history.value='';
        rows.querySelectorAll('.lc-take').forEach(n=>n.hidden=true);
        players.forEach(a=>a.pause());
        note.textContent=L[38];
      }
      [voice,rights,title].forEach(n=>n.oninput=invalidate);
      function setVideo(id,documentId) {
        s.stop();media=id;doc=documentId;wave.hidden=true;source.value=doc;
        video.removeAttribute('src'); if(id)video.src='/video/file/'+encodeURIComponent(id);
        video.load();stopAt=null;
      }
      source.onchange=()=>{
        const v=choices.find(x=>x.docId===source.value);
        setVideo(v?v.videoId:'',v?v.docId:'');rights.checked=false;invalidate();
        if(v)title.value=v.title || v.docId;
      };
      button(uploadBar,L[41],async()=>{
        const f=file.files[0]; if(!f)throw Error(L[45]);
        if(!rights.checked)throw Error(L[24]);
        if(f.size>32*1024*1024)throw Error(L[3]);
        const r=await fetch(base+'/upload',{method:'POST',body:f,credentials:'same-origin',
          headers:{'x-media-rights':'confirmed','content-type':f.type||'application/octet-stream'}});
        if(!r.ok)throw Error((await r.json()).detail||L[24]);
        setVideo((await r.json()).id,'');title.value=f.name.slice(0,100);invalidate();
      });
      button(uploadBar,L[36],async()=>{
        if(!media || !Number.isFinite(video.duration) || video.duration>180)throw Error(L[36]+' · ≤ 180 s');
        const r=await fetch(video.src); if(!r.ok)throw Error(L[24]);
        const audio=new AudioContext({sampleRate:24000});
        try {
          const a=(await audio.decodeAudioData(await r.arrayBuffer())).getChannelData(0);
          const ctx=wave.getContext('2d'); wave.hidden=false;ctx.clearRect(0,0,820,100);
          ctx.fillStyle=getComputedStyle(box).getPropertyValue('--accent').trim()||getComputedStyle(box).color;
          for(let x=0;x<820;x+=2){
            let h=0;
            for(let i=Math.floor(x*a.length/820);i<(x+2)*a.length/820;i+=6)h=Math.max(h,Math.abs(a[i]));
            ctx.fillRect(x,50-48*h,1,1+96*h);
          }
        }finally{await audio.close();}
      });
      wave.onclick=e=>{stopAt=null;video.currentTime=video.duration*e.offsetX/wave.clientWidth;};
      video.ontimeupdate=()=>{
        const at=video.currentTime*1000;
        if(stopAt!==null && at>=stopAt){video.pause();stopAt=null;}
        const i=cues.findIndex(c=>c.start<=at && at<c.end);
        caption.textContent=i<0?'':(cues[i].text||cues[i].source);
        rows.querySelectorAll('.lc-active').forEach(el=>el.classList.remove('lc-active'));
        if(i>=0 && rows.children[i])rows.children[i].classList.add('lc-active');
      };
      async function play(start, end) {
        if(!media)throw Error(L[24]);
        stopAt=end;video.currentTime=start/1000; await video.play();
      }
      function paint(issues=[]) {
        players.forEach(a=>a.pause());players=[];rows.replaceChildren();
        cues.forEach((c,i)=>{
          const row=node(rows,'article');
          const line=bar(row); node(line,'strong',String(i+1).padStart(2,'0'));
          for(const [prop,label] of [['start',L[34]],['end',L[35]]]){
            const n=field(line,label+' · s','number',(c[prop]/1000).toFixed(3));
            n.step='0.001';n.min='0';
            n.oninput=()=>{c[prop]=Math.round(n.valueAsNumber*1000);invalidate();};
          }
          button(line,'▶ '+L[25],()=>play(c.start,c.end));
          button(line,L[26],()=>{cues.splice(i,1);invalidate();paint();});
          const pair=node(row,'div',undefined,'lc-pair');
          for(const [prop,label] of [['source',L[6]],['text',L[7]],['spoken',L[16]]]){
            const n=field(pair,label,prop==='spoken'?'text':'textarea',c[prop]||'');
            n.maxLength=400;
            n.oninput=()=>{c[prop]=n.value;invalidate();};
          }
          if(issues[i] && issues[i].length)node(row,'p',L[22]+' · '+issues[i].join(', '),'lc-error');
          if(key){
            const take=node(row,'div',undefined,'lc-take');
            const preview=node(take,'audio');preview.controls=true;preview.hidden=true;players.push(preview);
            const hint=node(take,'span');
            button(take,L[27]+' · '+list.credits+' '+L[28],async()=>{
              if(!await confirm(L[27]+' · '+list.credits+' '+L[28]+' · '+(c.spoken||c.text),L[27]))return;
              const path=base+'/versions/'+key+'/voice/'+i;
              let out=await api(path,{credits:list.credits,confirmed:true});
              if(out.job_id){
                const id=out.job_id;
                for(let attempt=0;attempt<125;attempt++){
                  if(session!==s)return;
                  const job=await api('/jobs/'+encodeURIComponent(id));
                  if(job.status==='failed')throw Error(job.error||L[22]);
                  if(job.status==='succeeded'){out=job.result;break;}
                  note.textContent=job.status+' · '+(job.progress?.pct||0)+'%';
                  await new Promise(resolve=>setTimeout(resolve,2400));
                }
                if(out.job_id)throw Error(L[48]);
                note.textContent=L[23];
              }
              preview.src=path;preview.hidden=false;
              hint.textContent=(out.ms/1000).toFixed(2)+' s · '+(out.speed?out.speed.toFixed(2)+'×':L[29]);
            });
          }
        });
      }
      function track(){return {language:origin.value,target:target.value,cues};}
      function nonempty(){if(!cues.length)throw Error(L[8]);}
      for(const field of [origin,target]){
        field.dataset.prev=field.value;
        field.onchange=run(async()=>{
          if(cues.some(c=>c.text||c.spoken) && !await confirm(L[40],L[26])){
            field.value=field.dataset.prev;return;
          }
          field.dataset.prev=field.value;
          cues.forEach(c=>{c.text='';c.spoken='';});invalidate();paint();
        });
      }
      subs.onchange=run(async()=>{
        const f=subs.files[0]; if(!f)return;
        subs.value='';
        if(f.size>500000)throw Error('≤ 500 KB');
        if(s.dirty && cues.length && !await confirm(L[46],L[8]))return;
        cues=(await api(base+'/import',{data:await f.text()})).cues;
        invalidate();paint();
      });
      button(edit,L[9],()=>{
        const start=cues.length?cues[cues.length-1].end:0;
        cues.push({start,end:start+3000,source:'',text:'',spoken:''});invalidate();paint();
        rows.scrollTop=rows.scrollHeight;
      });
      button(edit,L[10],async()=>{
        nonempty();
        const missing=cues.filter(c=>!c.text.trim());
        if(!missing.length)throw Error(L[47]);
        if(!await confirm(L[31]+' ('+missing.length+')',L[10]))return;
        let done=0;
        while(missing.length){
          const batch=[];
          let chars=0;
          while(missing.length && batch.length<12 && chars+missing[0].source.length<=2400){
            const item=missing.shift();batch.push(item);chars+=item.source.length;
          }
          if(!batch.length)throw Error('≤ 400');
          const out=await api(base+'/translate',{language:origin.value,target:target.value,
            lines:batch.map(c=>c.source),confirmed:true});
          batch.forEach((c,i)=>c.text=out.lines[i]);
          invalidate();paint();done+=batch.length;note.textContent=done+' / '+(done+missing.length);
        }
      });
      async function analyze(){
        nonempty();
        const analysis=await api(base+'/analyze',track());
        paint(analysis.issues);clips=analysis.clips;
        const problem=analysis.issues.findIndex(a=>a.length);
        if(problem!==-1){
          rows.children[problem].scrollIntoView({block:'nearest'});
          throw Error(L[42]+' · '+L[49]+' '+(problem+1));
        }
        note.textContent='✓ '+L[11]+' · '+cues.length;
      }
      button(edit,L[11],analyze);
      function showApproved(){
        range.replaceChildren();node(range,'option',L[19]).value='';
        clips.forEach((c,i)=>{
          node(range,'option',(c.start/1000)+'–'+(c.end/1000)+' s · '+(c.hook?L[43]:L[44])).value=i;
        });
        context.textContent=L[33];panel.hidden=false;note.textContent=L[23];paint();
      }
      async function save(approved){
        if(!rights.checked||!media)throw Error(L[24]);
        nonempty();
        if(approved){
          await analyze();
          if(!await confirm(L[30],L[13]))return;
        }
        const data=await api(base+'/versions',{...track(),title:title.value,document:doc,video:media,
          voice:voice.value,rights:true,approved});
        cancelPolls();result.replaceChildren();dub.checked=false;
        key=approved?data.id:'';s.dirty=false;panel.hidden=true;
        if(approved)showApproved();else{paint();note.textContent=L[38]+' ✓';}
        catalog(await api(base+'/versions'));history.value=data.id;
      }
      button(saveBar,L[12],()=>save(false));
      button(saveBar,L[13],()=>save(true),'lc-main-btn');
      history.onchange=run(async()=>{
        if(!history.value)return;
        if(s.dirty && !await confirm(L[46],L[14])){history.value='';return;}
        const item=await api(base+'/versions/'+history.value);
        setVideo(item.video,item.document);title.value=item.title;rights.checked=true;
        origin.dataset.prev=origin.value=item.language;
        target.dataset.prev=target.value=item.target;
        voice.value=item.voice;cues=item.cues;key=item.approved?history.value:'';
        result.replaceChildren();dub.checked=false;s.dirty=false;panel.hidden=true;paint();
        if(key){await analyze();showApproved();}
      });
      range.onchange=()=>{
        const cut=clips[range.value];
        context.textContent=cut?[cut.before,'[ '+cues[cut.first].text+' … '+cues[cut.last].text+' ]',cut.after].join(' '):L[33];
      };
      button(outputs,'▶ '+L[25],()=>{
        const cut=clips[range.value];return play(cut?cut.start:0,cut?cut.end:null);
      });
      const clipId=()=>range.value===''?null:Number(range.value);
      for(const fmt of ['srt','vtt']){
        button(downloads,L[17]+' '+fmt.toUpperCase(),async()=>{
          const query=new URLSearchParams({format:fmt,bilingual:String(bilingual.checked)});
          if(clipId()!==null)query.set('clip',range.value);
          const data=await api(base+'/versions/'+key+'/subtitles?'+query);
          const link=document.createElement('a');
          link.href=URL.createObjectURL(new Blob([data.data],{type:'text/plain;charset=utf-8'}));
          link.download='adpilot-'+target.value+'.'+fmt;
          link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
        });
      }
      button(make,L[21],async()=>{
        if(!await confirm(L[33]+(dub.checked?' '+L[20]:''),L[21]))return;
        const current=key, label=range.options[range.selectedIndex].textContent;
        const out=await api(base+'/versions/'+key+'/render',{clip:clipId(),aspect:aspect.value,dub:dub.checked,reviewed:true});
        const status=node(result,'p',L[21]+' …');
        async function poll(){
          try{
            const job=await api('/jobs/'+encodeURIComponent(out.job_id));
            if(session!==s||key!==current)return;
            if(job.status==='succeeded'){
              status.replaceChildren();
              const a=node(status,'a',L[37]+' · '+job.result.aspect+' · '+label);
              a.href='/video/file/'+encodeURIComponent(job.result.video_id);a.target='_blank';a.rel='noopener';
              a.download='adpilot-'+job.result.language+'.mp4';
              const rendered=node(status,'video');rendered.src=a.href;rendered.controls=true;rendered.preload='metadata';
              return;
            }
            if(job.status==='failed')throw Error(job.error||L[22]);
            status.textContent=job.status+' · '+(job.progress?.pct||0)+'%';
            const timer=setTimeout(()=>{timers.delete(timer);poll();},2300);
            timers.add(timer);
          }catch(e){status.textContent=e.message;}
        }
        await poll();
      },'lc-main-btn');
    })();
  }
  AP.registerView({ id: 'localization', label: 'localization.nav', icon: 'globe', order: 31, render });
})(window.AdPilot);
