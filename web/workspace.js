const h = React.createElement, {useState, useEffect} = React;
async function api(path, data) {
  const options = data ? {method:'POST',headers:{'Content-Type':'application/json','X-Vault':'local'},
    body:JSON.stringify(data)} : {};
  const res = await fetch('/api/'+path, options);
  if (!res.ok) {
    const detail = (await res.json()).detail;
    throw Error(typeof detail==='string' ? detail : 'Check your query or DOI.');
  }
  return res.json();
}
function Network({papers, current, choose}) {
  const before = papers.filter(p=>p.links.includes(current.id));
  const after = papers.filter(p=>current.links.includes(p.id));
  const side = (label, nodes) => h('section',null,h('small',null,label),
    ...nodes.map(p=>h('button',{key:p.id,onClick:()=>choose(p.id)},p.info.title||p.name)),
    !nodes.length && h('p',null,'No matched links'));
  return h('article',null,h('h2',null,'Citation neighborhood'),
    h('div',{className:'network'},side('Cited by',before),h('b',null,'→'),
      h('strong',null,current.info.title||current.name),h('b',null,'→'),side('Cites',after)),
    h('p',null,'Arrows point to cited papers. Only linked library DOIs with available reference data appear.'));
}
function App(){
  const [papers,setPapers]=useState([]), [key,select]=useState(''), [doi,setDoi]=useState('');
  const [text,setText]=useState(''), [hybrid,toggle]=useState(true), [result,show]=useState(null);
  const [busy,wait]=useState(false), [error,report]=useState('');
  const current=papers.find(p=>p.id===key);
  const library='http://'+location.hostname+':8501';
  async function run(fn){
    wait(true);report('');
    try {await fn()} catch(e){report(e.message)} finally {wait(false)}
  }
  async function load(){setPapers(await api('papers'))}
  useEffect(()=>{run(load)},[]);
  function choose(id){
    const p=papers.find(p=>p.id===id);
    select(id);setDoi(p?.info.doi||p?.guess||'');show(null);report('');
  }
  function search(questions){
    if (!text.trim()) return;
    show(null);
    run(async()=>show(await api('search',{text,key,hybrid,questions})));
  }
  const info=current?.info;
  return h('main',null,
    h('header',null,h('strong',null,'◫  ResearchVault'),h('small',null,'DISCOVER   /   0.4'),
      h('a',{href:library},'Open library ↗')),
    h('div',{className:'layout'},
      h('aside',null,h('small',null,'Search scope'),
        h('select',{'aria-label':'Search scope',value:key,disabled:busy,onChange:e=>choose(e.target.value)},
          h('option',{value:''},'All papers ('+papers.length+')'),
          ...papers.map(p=>h('option',{key:p.id,value:p.id},p.name+' · '+p.id.slice(0,6)))),
        h('button',{onClick:()=>run(load),disabled:busy},'Refresh library'),
        current ? h('section',null,h('h3',null,info.title||current.name),
          h('p',null,info.authors?.join(', ')),
          info.sources && h('p',null,[info.year,info.sources.join(' + '),info.citations!=null?info.citations+' citations':''].filter(Boolean).join(' · ')),
          h('label',null,'Verify DOI',h('input',{value:doi,disabled:busy,onChange:e=>setDoi(e.target.value)})),
          h('p',null,'Sends this DOI to Crossref and OpenAlex. Replaces cached metadata for this paper.'),
          h('button',{disabled:busy||!doi.trim(),onClick:()=>run(async()=>{
            await api('papers/'+key,{doi:doi.trim()});await load()
          })},'Fetch metadata')) :
          h('p',null,'Select a paper to verify its DOI and explore citations.')),
      h('section',null,h('h1',null,'Explore your papers'),
        error && h('p',{role:'alert'},error),
        !papers.length&&!busy && h('article',null,h('a',{href:library},'Import PDFs in Library ↗'),
          h('p',null,'Return here and refresh the library to start searching.')),
        h('form',{onSubmit:e=>{e.preventDefault();search(false)}},
          h('input',{placeholder:'Search for a method, outcome or dataset…','aria-label':'Search papers',
            value:text,maxLength:500,disabled:busy,onChange:e=>{setText(e.target.value);show(null)}}),
          h('div',{className:'actions'},h('label',null,h('input',{type:'checkbox',checked:hybrid,
            disabled:busy,onChange:()=>{toggle(!hybrid);show(null)}}),' Hybrid'),
            h('button',{className:'primary',disabled:busy||!text.trim()||!papers.length},'Search'),
            h('button',{type:'button',disabled:busy||!text.trim()||!papers.length,onClick:()=>search(true)},'Generate questions'))),
        busy && h('p',{role:'status'},'Working…'),
        result && h('section',null,h('small',null,result.mode+' · '+result.hits.length+' passages'),
          result.questions && h('article',null,h('h2',null,'Research prompts'),result.questions),
          ...result.hits.map(([title,page,body,id],i)=>h('article',{key:i},
            h('small',null,'['+(i+1)+']  '+title+'  /  p. '+page),h('p',null,body),
            !key && h('button',{disabled:busy,onClick:()=>choose(id)},'Focus on this paper')))),
        current&&!busy && h(Network,{papers,current,choose}))));
}
ReactDOM.createRoot(document.getElementById('root')).render(h(App));
