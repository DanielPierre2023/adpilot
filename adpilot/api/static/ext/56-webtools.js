// Fixed recipes, sandboxed site proof and transient place cards.
(function(AP) {
  if(!AP || !AP.registerView || !AP.on || typeof document==='undefined')return;
  const keys='title browser site places rights path start cancel load save reset approve export query search clear again verify disabled preview review findings'.split(' ');
  const strings={
    en:'Web tools|Browser checks|Website rebuild|Places research|I have permission to use this content|Page path|Start|Cancel|Open by ID|Save changes|Reset|Approve version|Download HTML|Business or location|Search|Clear|Refresh|Select a brand with a verified origin|No tools enabled|Isolated preview|I reviewed the text, rights and privacy of this version|Findings',
    de:'Webtools|Browserprüfung|Website neu erstellen|Ortssuche|Ich darf diese Inhalte verwenden|Seitenpfad|Starten|Abbrechen|ID öffnen|Speichern|Zurücksetzen|Version freigeben|HTML herunterladen|Firma oder Ort|Suchen|Löschen|Aktualisieren|Marke mit verifizierter Domain auswählen|Keine Werkzeuge aktiviert|Isolierte Vorschau|Ich habe Text, Rechte und Datenschutz geprüft|Ergebnisse',
    ro:'Instrumente web|Verificări în browser|Reconstrucție site|Căutare locuri|Am permisiunea de a utiliza conținutul|Calea paginii|Pornește|Anulează|Deschide după ID|Salvează|Resetează|Aprobă versiunea|Descarcă HTML|Companie sau loc|Caută|Șterge|Actualizează|Selectează un brand cu domeniu verificat|Niciun instrument activ|Previzualizare izolată|Am verificat textul, drepturile și confidențialitatea|Rezultate',
    fr:'Outils web|Tests du navigateur|Reconstruction du site|Recherche de lieux|Je peux utiliser ce contenu|Chemin de la page|Démarrer|Annuler|Ouvrir par ID|Enregistrer|Réinitialiser|Approuver|Télécharger le HTML|Entreprise ou lieu|Rechercher|Effacer|Actualiser|Sélectionnez une marque avec un domaine vérifié|Aucun outil actif|Aperçu isolé|J’ai vérifié le texte, les droits et la confidentialité|Résultats',
    el:'Εργαλεία ιστού|Έλεγχος σελίδας|Ανακατασκευή ιστοτόπου|Αναζήτηση τοποθεσιών|Έχω άδεια χρήσης περιεχομένου|Διαδρομή|Έναρξη|Ακύρωση|Άνοιγμα με ID|Αποθήκευση|Επαναφορά|Έγκριση|Λήψη HTML|Επιχείρηση ή περιοχή|Αναζήτηση|Εκκαθάριση|Ανανέωση|Επιλέξτε επαληθευμένο τομέα|Δεν υπάρχουν ενεργά εργαλεία|Προεπισκόπηση|Έλεγξα κείμενο, δικαιώματα και απόρρητο|Ευρήματα'
  };
  Object.entries(strings).forEach(([lang,line])=>AP.i18n.add(lang,Object.fromEntries(line.split('|').map((v,i)=>['wt.'+keys[i],v]))));
  const t=k=>AP.t('wt.'+k);
  const css=document.createElement('link'); css.rel='stylesheet';
  css.href=AP.cssHref?AP.cssHref('/static/ext/56-webtools.css'):'/static/ext/56-webtools.css';
  document.head.appendChild(css);
  function node(parent,tag,text,cls){
    const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;parent.appendChild(n);return n;
  }
  function field(parent,label,value='',type='text'){
    const wrap=node(parent,'label',label);
    const input=node(wrap,type==='textarea'?'textarea':'input');
    if(type==='checkbox'){input.type=type;wrap.className='wt-check';wrap.prepend(input);}
    else input.value=value;
    return input;
  }
  function link(parent,title,url){
    if(!url)return;
    const a=node(parent,'a',title);a.href=AP.safeUrl(url);a.target='_blank';a.rel='noopener noreferrer';
  }
  const api=(path,body,method='POST')=>AP.api(path,{method,body,quiet:true});
  let host,brand;
  AP.on('brand:changed',b=>{brand=b;if(host)render(host);});
  function panel(box,key){
    const root=node(box,'details');node(root,'summary',t(key));
    const area=node(root,'div'),msg=node(root,'div','','wt-status');
    msg.setAttribute('role','status');
    function button(container,key,fn){
      const btn=node(container,'button',t(key));btn.type='button';
      btn.onclick=async()=>{
        if(root.hasAttribute('aria-busy'))return;
        root.setAttribute('aria-busy','true');msg.textContent='…';
        try{await fn();msg.textContent='';}catch(e){msg.textContent=e.message;}
        finally{root.removeAttribute('aria-busy');}
      };return btn;
    }
    return {root,area,button};
  }
  function sites(box,config,slug,browser){
    const {area,button}=panel(box,browser?'browser':'site');
    if(!config.origin){node(area,'p',t('verify'));return;}
    const endpoint=browser?'/browser-runs':'/site-rebuilds';
    node(area,'strong',config.origin);
    const path=field(area,t('path'),'/'),rights=field(area,t('rights'),'','checkbox');
    const actions=node(area,'div'),id=field(area,'ID'),output=node(area,'div');
    let timer,lastKey,generation=0;
    async function show(data){
      clearTimeout(timer);const current=++generation;
      if(!box.isConnected)return;
      if(data.brand!==slug)throw Error(t('verify'));
      output.replaceChildren();id.value=data.id;
      const base=endpoint+'/'+encodeURIComponent(data.id);
      if(browser){
        node(output,'strong',data.status).setAttribute('role','status');
        if(['running','queued'].includes(data.status)){
          button(output,'cancel',async()=>show(await api(base+'/cancel',{})));
          timer=setTimeout(async()=>{
            if(!output.isConnected||box.closest('.hide')||id.value!==data.id)return;
            try{
              const next=await AP.api(base,{quiet:true});
              if(current===generation&&output.isConnected&&id.value===data.id&&output.querySelector('button'))await show(next);
            }catch(e){if(current===generation)output.textContent=e.message;}
          },3500);
        }
        for(const m of data.checks){
          const card=node(output,'article');
          node(card,'strong',m.width+' px');
          const issues=[m.overflow&&'Overflow',!m.main&&'Missing main',!m.title&&'Missing title',m.headings!==1&&('H1 × '+m.headings),m.missing_alt>0&&('Missing alt × '+m.missing_alt)].filter(Boolean);
          node(card,'p',t('findings')+' · '+(issues.join(' · ')||'✓'));
        }
        return;
      }
      node(output,'strong','v'+data.version+' · '+new Date(data.expires*1000).toLocaleString());
      const grid=node(output,'div','','wt-grid'),edit=node(grid,'div'),proof=node(grid,'div');
      const model=data.model,title=field(edit,'H1',model.title),intro=field(edit,'Intro',model.intro,'textarea');
      const layout=node(node(edit,'label','Layout'),'select');
      for(const value of ['cards','stack'])node(layout,'option',value).value=value;
      layout.value=model.layout;
      const blocks=model.sections.map((s,i)=>[field(edit,'H2 · '+(i+1),s.heading),field(edit,'Text · '+(i+1),s.text,'textarea')]);
      const frame=node(proof,'iframe');frame.title=t('preview');frame.setAttribute('sandbox','');frame.referrerPolicy='no-referrer';frame.srcdoc=data.html;
      const revision={version:data.version};
      button(edit,'save',async()=>show(await api(base,{...revision,model:{...model,layout:layout.value,title:title.value,intro:intro.value,sections:blocks.map(([h,p])=>({heading:h.value,text:p.value}))}},'PUT')));
      button(edit,'reset',async()=>show(await api(base+'/reset',revision)));
      const review=node(proof,'div');
      edit.oninput=()=>{review.textContent=t('save');};
      if(data.approved){
        const a=node(review,'a',t('export'),'wt-download');a.href=AP.safeUrl(base+'/export');a.download='index.html';
      }else if(config.owner){
        const confirm=field(review,t('review'),'','checkbox');
        const ok=button(review,'approve',async()=>show(await api(base+'/approve',{...revision,fingerprint:data.fingerprint,rights_confirmed:confirm.checked})));
        ok.disabled=true;confirm.onchange=()=>{ok.disabled=!confirm.checked;};
      }
    }
    const start=button(actions,'start',async()=>{
      const body={brand:slug,origin:config.origin,path:path.value,rights_confirmed:rights.checked};
      if(browser){lastKey=lastKey||crypto.randomUUID();body.request_id=lastKey;}
      const data=await api(endpoint,body);lastKey=null;await show(data);
    });
    start.disabled=true;rights.onchange=()=>{start.disabled=!rights.checked;};path.oninput=()=>{lastKey=null;};
    button(actions,'load',async()=>{
      if(!(browser?/^br[a-f0-9]{32}$/:/^site[a-f0-9]{32}$/).test(id.value))throw Error('Invalid ID');
      await show(await AP.api(endpoint+'/'+id.value));
    });
  }
  const messages={
    en:['Workspace Google Places key','I authorize Google to bill my Google Cloud project for searches and details by workspace editors.','Connect key','Replace key','Disconnect key','Offline sample · no Google requests','Live · billed to the connected Google project','Use a separate API key restricted to Places API (New). Set quotas in Google Cloud before connecting.'],
    de:['Google Places-Schlüssel des Arbeitsbereichs','Ich erlaube Google, Suchanfragen und Detailabrufe der Bearbeiter meinem Google Cloud-Projekt zu berechnen.','Schlüssel verbinden','Schlüssel ersetzen','Schlüssel trennen','Offline-Beispiel · keine Google-Anfragen','Live · Abrechnung über das verbundene Google-Projekt','Separaten Schlüssel auf Places API (New) beschränken und Kontingente in Google Cloud festlegen.'],
    ro:['Cheia Google Places a spațiului de lucru','Autorizez Google să factureze proiectului meu Google Cloud căutările și detaliile solicitate de editori.','Conectează cheia','Înlocuiește cheia','Deconectează cheia','Exemplu offline · fără cereri Google','Live · facturare prin proiectul Google conectat','Folosește o cheie separată, restricționată la Places API (New), și setează limite de utilizare în Google Cloud.'],
    fr:['Clé Google Places de cet espace','J’autorise Google à facturer à mon projet Google Cloud les recherches et les détails demandés par les éditeurs.','Connecter la clé','Remplacer la clé','Déconnecter la clé','Exemple hors ligne · aucune requête Google','En direct · facturé au projet Google connecté','Limitez une clé distincte à Places API (New) et définissez des quotas dans Google Cloud.'],
    el:['Κλειδί Google Places του χώρου εργασίας','Επιτρέπω στη Google να χρεώνει το έργο μου Google Cloud για αναζητήσεις και στοιχεία που ζητούν οι συντάκτες.','Σύνδεση κλειδιού','Αλλαγή κλειδιού','Αποσύνδεση κλειδιού','Δείγμα εκτός σύνδεσης · χωρίς αιτήματα Google','Ζωντανά · χρέωση στο συνδεδεμένο έργο Google','Περιορίστε ξεχωριστό κλειδί στο Places API (New) και ορίστε όρια στο Google Cloud.']
  };
  Object.entries(messages).forEach(([lang,values])=>AP.i18n.add(lang,Object.fromEntries(values.map((v,i)=>['wt.byok'+i,v]))));
  function keySettings(box,c){
    const {root,area,button}=panel(box,'byok0');
    const revision=c.revision;
    if(c.eligible){
      node(area,'p',t('byok7'));
      const input=field(area,t('byok0'));input.type='password';input.autocomplete='new-password';input.maxLength=39;
      const ok=field(area,t('byok1'),'','checkbox');
      const save=button(area,c.configured?'byok3':'byok2',async()=>{
        const key=input.value.trim();reset();
        await api('/places/key',{key,revision,accept_billing:true});await render(host);
      });
      function update(){save.disabled=!ok.checked||!/^AIza[A-Za-z0-9_-]{35}$/.test(input.value.trim());}
      function reset(){input.value='';ok.checked=false;update();}
      input.oninput=ok.onchange=update;update();
      root.ontoggle=()=>{if(!root.open)reset();};
    }
    if(c.configured)button(area,'byok4',async()=>{
      await api('/places/key',{remove:true,revision});await render(host);
    });
  }
  function research(box,sample=false){
    const {root,area,button}=panel(box,'places');
    node(area,'p',t(sample?'byok5':'byok6'));
    const q=field(area,t('query')),actions=node(area,'div'),results=node(area,'div');
    if(sample)q.value='Museums in Nicosia';
    let sequence=0;
    function clear(){sequence++;q.value='';results.replaceChildren();}
    root.ontoggle=()=>{if(!root.open)clear();};
    async function request(id){
      const current=++sequence;
      results.replaceChildren();
      const data=sample?await api('/places/sample',id?{place_id:id}:{query:q.value}):await (id?api('/places/lookup',{place_id:id}):api('/places/search',{query:q.value}));
      if(current!==sequence||!root.open)return;
      node(results,'div',data.attribution,'wt-maps').translate=false;
      node(results,'small',t('findings')+' · '+data.results.length);
      for(const x of data.results){
        const card=node(results,'article');node(card,'strong',x.name);node(card,'p',x.address);
        link(card,'Google Maps ↗',x.url);
        for(const a of x.attributions){const p=node(card,'p');if(a.url)link(p,a.provider,a.url);else p.textContent=a.provider;}
        node(card,'p','ID · '+x.place_id);button(card,'again',()=>request(x.place_id));
      }
    }
    button(actions,'search',()=>request());button(actions,'clear',clear);
  }
  async function render(root){
    host=root;root.replaceChildren();const box=node(root,'div','','webtools');
    const slug=brand&&brand.slug;node(box,'h2',t('title')+(slug?' · '+slug:''));
    try{
      const cap=await AP.api('/web-tools'+(slug?'?brand='+encodeURIComponent(slug):''),{quiet:true});
      if(!slug)node(box,'p',t('verify'));
      if(cap.browser)sites(box,cap,slug,true);
      if(cap.rebuild)sites(box,cap,slug,false);
      if(cap.places_key)keySettings(box,cap.places_key);
      if(cap.places)research(box);
      else if(cap.places_sample)research(box,true);
      if(slug&&!cap.browser&&!cap.rebuild&&!cap.places&&!cap.places_key)node(box,'p',t('disabled'));
    }catch(e){node(box,'p',e.message);}
  }
  AP.registerView({id:'web-tools',label:'wt.title',icon:'globe',order:56,render});
})(window.AdPilot);
