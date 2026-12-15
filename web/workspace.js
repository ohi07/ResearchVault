const h=React.createElement, {useState:state,useEffect:effect}=React;
const button=(name,fn,disabled=false,cls='')=>h('button',{onClick:fn,disabled,className:cls,type:'button'},name);
const input=(label,value,set,attrs={})=>h('input',{value,placeholder:label,'aria-label':label,onChange:e=>set(e.target.value),...attrs});
const title=p=>p.info.title||p.name;
async function api(path,data,binary=false){
  const form=data instanceof FormData;
  const response=await fetch('/api/'+path,data===undefined?{cache:'no-store'}:{
    method:'POST',headers:form?{'X-Vault':'local'}:{'X-Vault':'local','Content-Type':'application/json'},
    body:form?data:JSON.stringify(data)});
  if(!response.ok){
    const err=await response.json().catch(()=>({}));
    throw Error(typeof err.detail==='string'?err.detail:'Request failed. Check inputs and server logs.');
  }
  return binary?response:response.json();
}
function Evidence({hits,inspect}){
  return h('div',null,...hits.map(([name,page,text,id],i)=>h('details',{key:i},
    h('summary',null,'['+(i+1)+'] '+name+' · p. '+page),
    h('p',null,text),button('Highlight page',()=>inspect(id,page,text)),
    h('a',{href:'/api/pdf/'+id+'#page='+page,target:'_blank',rel:'noopener'},' Open PDF ↗'))));
}
function Results({result,inspect}){
  if(!result)return null;
  return h('article',null,result.mode&&h('small',null,result.mode),
    result.questions&&h('p',null,result.questions),
    result.table&&h('div',{className:'scroll'},h('table',null,
      h('thead',null,h('tr',null,...Object.keys(result.table[0]).map(k=>h('th',{key:k},k)))),
      h('tbody',null,...result.table.map((row,i)=>h('tr',{key:i},
        ...Object.entries(row).map(([k,v])=>h('td',{key:k},v))))))),
    result.hits.length?h(Evidence,{hits:result.hits,inspect}):' No matching excerpts.');
}
function Graph({papers,current,choose}){
  const [filter,set]=state('');
  const items=papers.filter(p=>title(p).toLowerCase().includes(filter.toLowerCase()));
  const focus=current||items[0];
  if(!papers.length)return null;
  const inbound=papers.filter(p=>p.links.includes(focus?.id));
  const outbound=papers.filter(p=>focus?.links.includes(p.id));
  const n=Math.max(inbound.length,outbound.length,1),height=n*90+40;
  function node(p,x,y,main=false){
    return h('g',{key:p.id+x,role:'button',tabIndex:0,'aria-label':title(p),
      onKeyDown:e=>{if(e.key==='Enter')choose(p.id)},onClick:()=>choose(p.id)},
      h('title',null,title(p)),h('rect',{x,y:y-30,width:190,height:60,rx:12,fill:main?'#12685e':'#23364c'}),
      h('text',{x:x+10,y:y-4},title(p).slice(0,22)),
      h('text',{x:x+10,y:y+15},title(p).slice(22,43)+(title(p).length>43?'…':'')));
  }
  const side=(arr,left)=>arr.map((p,i)=>{
    const y=height*(i+1)/(arr.length+1);
    return h('g',{key:p.id+left},h('line',{x1:left?200:485,y1:left?y:height/2,
      x2:left?292:577,y2:left?height/2:y,stroke:'#71e2c7',strokeWidth:2,markerEnd:'url(#arrow)'}),
      node(p,left?10:580,y));
  });
  return h('article',null,h('h2',null,'Citation map'),
    input('Find a paper',filter,set),h('select',{'aria-label':'Graph focus',value:current?.id||'',
      onChange:e=>choose(e.target.value)},h('option',{value:''},'Focus a paper'),
      ...items.map(p=>h('option',{key:p.id,value:p.id},title(p)))),
    h('small',null,inbound.length+' citing  ·  '+outbound.length+' cited  ·  Select a node to explore'),
    focus&&h('div',{className:'scroll'},h('svg',{viewBox:'0 0 780 '+height,style:{minWidth:680,width:'100%'}},
      h('defs',null,h('marker',{id:'arrow',markerWidth:7,markerHeight:7,refX:6,refY:3,orient:'auto'},
        h('path',{d:'M0,0 L6,3 L0,6Z',fill:'#71e2c7'}))),
      ...side(inbound,true),...side(outbound,false),node(focus,295,height/2,true))),
    h('p',null,'Arrows point to cited papers. Fetch DOI metadata for both ends. Missing links may reflect incomplete reference data.'));
}
function Chat({scope,run,busy,inspect,hybrid}){
  const [turns,update]=state([]),[text,set]=state(''),[more,older]=state(false);
  function load(before=''){
    return api('history?key='+scope+(before?'&before='+before:'')).then(rows=>{
      older(rows.length===20);update(prev=>before?[...rows,...prev]:rows);
    });
  }
  effect(()=>{run(()=>load())},[scope]);
  function send(e){
    e.preventDefault();
    if(!text.trim()||busy)return;
    run(async()=>{
      const turn=await api('chat',{key:scope,text,hybrid});
      update(prev=>[...prev,turn]);set('');
    });
  }
  return h('section',null,h('small',null,'Saved locally · '+(scope?'This paper':'All papers')),
    more&&button('Load earlier turns',()=>run(()=>load(turns[0].id)),busy),
    ...turns.map(t=>h('article',{key:t.id},h('strong',null,t.question),h('p',null,t.response),
      h(Evidence,{hits:t.hits,inspect}))),
    h('form',{onSubmit:send},input('Ask a question or follow up…',text,set,{disabled:busy,maxLength:500}),
      h('button',{className:'primary',disabled:busy||!text.trim()},'Send question')));
}
function Editor({paper,run,reload,busy}){
  const [data,set]=state(null),[doi,change]=state(paper.info.doi||paper.guess||'');
  effect(()=>{run(async()=>{const d=await api('details/'+paper.id);set({...d,tags:d.tags.join(', ')})})},[paper.id]);
  if(!data)return null;
  return h('article',null,h('h2',null,title(paper)),
    h('a',{href:'/api/pdf/'+paper.id,target:'_blank',rel:'noopener'},'Read PDF ↗'),
    h('a',{href:'/api/bib/'+paper.id},'  ·  Download BibTeX draft'),
    h('p',null,paper.info.authors?.join(', ')),h('small',null,[paper.info.year,paper.info.sources?.join(' + '),
      paper.info.citations!=null?paper.info.citations+' citations':''].filter(Boolean).join(' · ')),
    h('label',null,'Collection',input('Collection',data.collection,v=>set({...data,collection:v}))),
    h('label',null,'Tags',input('Comma-separated tags',data.tags,v=>set({...data,tags:v}))),
    h('textarea',{placeholder:'Reading notes','aria-label':'Notes',value:data.notes,rows:5,onChange:e=>set({...data,notes:e.target.value})}),
    button('Save notes and organization',()=>run(async()=>{
      await api('details/'+paper.id,{...data,tags:data.tags.split(',')});await reload();return 'Saved';
    }),busy,'primary'),
    h('p',null,'Verify the DOI. Fetching sends it to Crossref and OpenAlex and replaces cached metadata.'),
    input('10.…',doi,change),button('Fetch metadata',()=>run(async()=>{
      await api('papers/'+paper.id,{doi:doi.trim()});await reload();return 'Metadata refreshed';
    }),busy||!doi.trim()));
}
function Compare({papers,run,busy,inspect}){
  const [keys,select]=state([]),[focus,set]=state(''),[result,show]=state(null);
  function compare(action){
    run(async()=>{
      const download=['csv','zip'].includes(action);
      const res=await api('compare',{keys,focus,action},download);
      if(!download){show(res);return}
      const link=document.createElement('a');link.href=URL.createObjectURL(await res.blob());
      link.download='review.'+action;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    });
  }
  return h('section',null,h('p',null,'Select 2–4 papers. Check keyword-selected excerpts against the source before citing.'),
    h('article',{className:'choices'},...papers.map(p=>h('label',{key:p.id},
      h('input',{type:'checkbox',checked:keys.includes(p.id),disabled:busy||keys.length>=4&&!keys.includes(p.id),
        onChange:e=>{select(e.target.checked?[...keys,p.id]:keys.filter(k=>k!==p.id));show(null)}}),title(p)))),
    input('Optional focus keywords',focus,v=>{set(v);show(null)},{disabled:busy,maxLength:250}),
    h('div',{className:'actions'},...Object.entries({matrix:'Build matrix',gaps:'Explore gaps',csv:'CSV',zip:'LaTeXuno ZIP'})
      .map(([action,label])=>h('button',{key:action,disabled:busy||keys.length<2,onClick:()=>compare(action)},label))),
    h(Results,{result,inspect}));
}
function App(){
  const [papers,store]=state([]),[scope,select]=state(''),[view,tab]=state('Library');
  const [busy,wait]=state(false),[status,notice]=state(''),[error,fail]=state('');
  const [text,set]=state(''),[result,show]=state(null),[hybrid,toggle]=state(true);
  const [filter,refine]=state(''),[preview,display]=state(null);
  const current=papers.find(p=>p.id===scope);
  const visible=papers.filter(p=>[p.name,title(p),p.collection,...p.tags].join(' ').toLowerCase().includes(filter.toLowerCase()));
  const load=async()=>store(await api('papers'));
  async function run(fn){
    wait(true);notice('');fail('');
    try{notice(await fn()||'')}catch(e){fail(e.message)}finally{wait(false)}
  }
  effect(()=>{run(load)},[]);
  function choose(id){select(id);show(null);notice('');fail('')}
  function inspect(key,page,text){
    run(async()=>{
      const res=await api('preview',{key,page,text},true);
      display({url:URL.createObjectURL(await res.blob()),found:res.headers.get('X-Match')==='1',page});
    });
  }
  effect(()=>{if(preview)return ()=>URL.revokeObjectURL(preview.url)},[preview]);
  function upload(files){
    if(!files.length||busy)return;
    run(async()=>{
      const messages=[];
      for(const file of files){
        try{
          if(file.size>40*1024*1024)throw Error('Over 40 MiB');
          const data=new FormData();data.append('file',file);
          const res=await api('upload',data);
          messages.push(file.name+(res.created?' imported':' already in library'));
        }catch(e){messages.push(file.name+' — '+e.message)}
      }
      await load();return messages.join(' · ');
    });
  }
  function search(questions){run(async()=>show(await api('search',{text,key:scope,hybrid,questions})))}
  return h('main',null,h('header',null,h('strong',null,'◫  ResearchVault'),h('small',null,'0.5'),
    h('a',{href:'http://'+location.hostname+':8501'},'Classic library ↗')),
    h('nav',{className:'actions'},...['Library','Search','Chat','Compare','Citations'].map(v=>
      h('button',{key:v,disabled:busy,className:v===view?'primary':'',onClick:()=>{tab(v);notice('');fail('')}},v))),
    h('div',{className:'layout'},
      h('aside',null,h('label',{className:'drop',onDragOver:e=>e.preventDefault(),onDrop:e=>{
        e.preventDefault();upload([...e.dataTransfer.files])
      }},'＋ Drop PDFs or browse',h('input',{type:'file',multiple:true,accept:'application/pdf',disabled:busy,
        onChange:e=>{upload([...e.target.files]);e.target.value=''}})),
      button('Index missing passages',()=>run(async()=>{await api('index',{});return 'Index ready'}),busy),
      h('p',null,h('small',null,'PAPERS  /  '+papers.length)),
      input('Filter by title, collection or tag',filter,refine),
      button('All papers',()=>choose(''),busy,scope?'':'selected'),
      h('div',{className:'list'},...visible.map(p=>h('button',{key:p.id,className:p.id===scope?'selected':'',
        disabled:busy,onClick:()=>choose(p.id)},title(p),h('small',null,' · '+p.id.slice(0,6))))),
      button('Refresh',()=>run(load),busy)),
      h('section',null,h('h1',null,view),
        busy&&h('p',{role:'status'},'Working…'),error&&h('p',{role:'alert'},error),status&&h('p',{role:'status'},status),
        ['Search','Chat'].includes(view)&&h('div',{className:'actions'},h('strong',null,current?title(current):'All papers'),
          h('label',null,h('input',{type:'checkbox',checked:hybrid,disabled:busy,onChange:()=>{toggle(!hybrid);show(null)}}),' Hybrid')),
        view==='Library'&&(current?h('section',null,h(Editor,{key:scope,paper:current,busy,run,reload:load}),
          button('Summarize sampled passages',()=>run(async()=>{show(await api('summary/'+scope,{}));tab('Search')}),busy)):
          h('article',null,h('h2',null,papers.length?'Select a paper to read and annotate':'Start with a text PDF'),
            h('p',null,'Drop files into the sidebar. Search works immediately. Index passages for semantic results and use Chat for cited follow-ups.'),
            h('small',null,'40 MiB per PDF · Local storage · No OCR'))),
        view==='Search'&&h('section',null,h('form',{onSubmit:e=>{e.preventDefault();search(false)}},
          input('Methods, datasets or outcomes…',text,v=>{set(v);show(null)},{maxLength:500,disabled:busy}),
          h('div',{className:'actions'},h('button',{className:'primary',disabled:busy||!text.trim()},'Search'),
            button('Generate questions',()=>search(true),busy||!text.trim()))),h(Results,{result,inspect})),
        view==='Chat'&&h(Chat,{key:scope,scope,busy,run,inspect,hybrid}),
        view==='Compare'&&h(Compare,{papers,busy,run,inspect}),
        view==='Citations'&&h(Graph,{papers,current,choose}))),
    preview&&h('dialog',{ref:node=>{if(node&&!node.open)node.showModal()},onCancel:()=>display(null)},
      button('Close',()=>display(null)),h('small',null,' Page '+preview.page+(preview.found?' · matched text':' · verify manually')),
      h('img',{src:preview.url,alt:'PDF source page'})));
}
ReactDOM.createRoot(document.getElementById('root')).render(h(App));
