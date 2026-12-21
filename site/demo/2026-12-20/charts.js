'use strict';

// Parse the compact versioned report CSVs, including quoted fields.
function parseReportCsv(text) {
  const result=[]; let row=[], field='', quoted=false;
  for (let i=0;i<text.length;i++) {
    const char=text[i];
    if (char==='"') {
      if (quoted&&text[i+1]==='"') {field+='"';i++;}
      else quoted=!quoted;
    } else if (char===','&&!quoted) {row.push(field);field='';}
    else if ((char==='\n'||char==='\r')&&!quoted) {
      if (char==='\r'&&text[i+1]==='\n') i++;
      row.push(field);result.push(row);row=[];field='';
    } else field+=char;
  }
  if (row.length||field.length) {row.push(field);result.push(row);}
  const header=result.shift()||[];
  return result.filter(r=>r.length===header.length).map(r=>Object.fromEntries(header.map((k,i)=>[k,r[i]])));
}
const chartNumber = value => value !== '' && value !== null && value !== undefined && Number.isFinite(Number(value)) ? Number(value) : null;

class ReportChart {
  constructor(config, data) {
    this.config=config;this.data=data;this.range='all';this.active=new Set(config.series.map(s=>s.key));this.hover=null;
    this.canvas=document.getElementById(config.id+'-chart');this.fallback=document.getElementById(config.id+'-fallback');
    this.legend=document.getElementById(config.id+'-legend');this.detail=document.getElementById(config.id+'-detail');
    this.ranges=document.getElementById(config.id+'-ranges');
    this.canvas.hidden=false;this.fallback.hidden=true;
    this.drawLegend();
    this.ranges.querySelectorAll('button').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.range===this.range)));
    this.ranges.addEventListener('click',event=>{
      const button=event.target.closest('button[data-range]');if(!button)return;
      this.range=button.dataset.range;this.hover=null;
      this.ranges.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
      this.draw();
    });
    this.legend.addEventListener('click',event=>{
      const button=event.target.closest('button[data-series]');if(!button)return;
      const key=button.dataset.series;
      if(this.active.has(key)&&this.active.size>1)this.active.delete(key);
      else this.active.add(key);
      this.legend.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(this.active.has(b.dataset.series))));
      this.draw();
    });
    this.canvas.addEventListener('pointermove',event=>this.inspect(event));
    this.canvas.addEventListener('pointerdown',event=>this.inspect(event));
    this.canvas.addEventListener('pointerleave',()=>{this.hover=null;this.draw();});
    this.canvas.addEventListener('keydown',event=>{
      if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;
      event.preventDefault();const rows=this.visible();
      const direction=event.key==='ArrowLeft'?-1:1;
      this.hover=event.key==='Home'?0:event.key==='End'?rows.length-1:Math.max(0,Math.min(rows.length-1,(this.hover??rows.length-1)+direction));
      this.draw();
    });
    if(window.ResizeObserver)new ResizeObserver(()=>this.draw()).observe(this.canvas.parentElement);
    else window.addEventListener('resize',()=>this.draw());
    this.draw();
  }
  drawLegend() {
    this.legend.replaceChildren(...this.config.series.map(s=>{
      const button=document.createElement('button');button.type='button';button.dataset.series=s.key;button.setAttribute('aria-pressed','true');
      const marker=document.createElement('i');marker.style.background=s.color;
      button.append(marker,document.createTextNode(s.label));return button;
    }));
  }
  visible(){return this.range==='all'?this.data:this.data.slice(-Number(this.range));}
  inspect(event) {
    const rows=this.visible(),rect=this.canvas.getBoundingClientRect();
    const left=46,right=Math.max(left+1,rect.width-16);
    this.hover=Math.max(0,Math.min(rows.length-1,Math.round((event.clientX-rect.left-left)/(right-left)*Math.max(1,rows.length-1))));
    this.draw();
  }
  draw() {
    const rows=this.visible(),rect=this.canvas.getBoundingClientRect();
    if(!rect.width||!rect.height)return;
    const dpr=window.devicePixelRatio||1;
    this.canvas.width=Math.round(rect.width*dpr);this.canvas.height=Math.round(rect.height*dpr);
    const ctx=this.canvas.getContext('2d');if(!ctx)return;
    ctx.setTransform(dpr,0,0,dpr,0,0);
    const width=rect.width,height=rect.height,left=46,right=width-16,top=15,bottom=height-32;
    const series=this.config.series.filter(s=>this.active.has(s.key));
    const values=rows.flatMap(row=>series.map(s=>chartNumber(row[s.key]))).filter(v=>v!==null);
    if(!values.length) {this.detail.textContent='Selected period has no supported observations.';return;}
    const rawMin=Math.min(...values),rawMax=Math.max(...values);
    const padding=Math.max(.08,(rawMax-rawMin)*.12);
    const low=rawMin-padding,high=rawMax+padding;
    const x=i=>left+(right-left)*i/Math.max(1,rows.length-1);
    const y=v=>bottom-(bottom-top)*(v-low)/(high-low);
    ctx.font='11px "Segoe UI", Arial, sans-serif';ctx.lineWidth=1;ctx.textBaseline='middle';
    // Horizontal grid and explicit index levels.
    for(let i=0;i<=4;i++) {
      const value=low+(high-low)*i/4,pos=y(value);
      ctx.strokeStyle='#e2e8e1';ctx.beginPath();ctx.moveTo(left,pos);ctx.lineTo(right,pos);ctx.stroke();
      ctx.fillStyle='#5e756b';ctx.textAlign='right';ctx.fillText(value.toFixed(high-low<3?2:1),left-7,pos);
    }
    const ticks=width<450?3:5;
    for(let i=0;i<ticks;i++){
      const index=Math.round((rows.length-1)*i/Math.max(1,ticks-1)),label=rows[index]?.date||'';
      ctx.fillStyle='#5e756b';ctx.textAlign=i===0?'left':i===ticks-1?'right':'center';
      ctx.fillText(this.config.dateLabel(label,rows.length),x(index),bottom+18);
    }
    for(const s of series){
      ctx.beginPath();ctx.strokeStyle=s.color;ctx.lineWidth=s.primary?2.8:1.75;ctx.lineJoin='round';ctx.lineCap='round';
      let previous=null;
      rows.forEach((row,i)=>{
        const value=chartNumber(row[s.key]);
        if(value===null){previous=null;return;}
        const sameSegment=!s.segmented||previous===null||row.segment===previous.segment;
        if(previous===null||!sameSegment)ctx.moveTo(x(i),y(value));
        else ctx.lineTo(x(i),y(value));
        previous=row;
      });
      ctx.stroke();
    }
    const active=this.hover===null?rows.length-1:Math.min(this.hover,rows.length-1);
    const point=rows[active];
    if(this.hover!==null){
      ctx.strokeStyle='#759587';ctx.setLineDash([3,3]);ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x(active),top);ctx.lineTo(x(active),bottom);ctx.stroke();ctx.setLineDash([]);
    }
    for(const s of series) {
      const value=chartNumber(point[s.key]);if(value===null)continue;
      ctx.fillStyle=s.color;ctx.beginPath();ctx.arc(x(active),y(value),3.7,0,Math.PI*2);ctx.fill();
    }
    this.detail.textContent=(point.date||'')+' · '+series.map(s=>s.label+' '+(chartNumber(point[s.key])===null?'unavailable':Number(point[s.key]).toFixed(2))).join(' · ');
  }
}
async function initializeReportCharts() {
  const configurations=[
    {id:'asking',file:'weekly_offer_index.csv',series:[
      {key:'published_index',label:'Matched index',color:'#11675b',primary:true,segmented:true},
      {key:'hedonic_index',label:'Hedonic check',color:'#b57b35'},
      {key:'raw_index',label:'Raw asking median',color:'#839b95'}],
      transform:rows=>rows.map(r=>({...r,date:r.week_end})),dateLabel:(date,length)=>length<=26?new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',timeZone:'UTC'}).format(new Date(date+'T00:00:00Z')):date.slice(0,7)},
    {id:'deed',file:'monthly_transaction_index.csv',series:[
      {key:'primary',label:'Primary market',color:'#11675b',primary:true},
      {key:'secondary',label:'Secondary market',color:'#b57b35'}],
      transform:rows=>{const grouped=new Map();for(const r of rows){const row=grouped.get(r.month)||{date:r.month};row[r.market]=r.published_index;grouped.set(r.month,row);}return [...grouped.values()].sort((a,b)=>a.date.localeCompare(b.date));},
      dateLabel:date=>date.slice(0,7)}
  ];
  for (const config of configurations) {
    try {
      const response=await fetch(config.file);if(!response.ok)throw new Error('Chart source unavailable');
      const data=config.transform(parseReportCsv(await response.text()));if(!data.length)throw new Error('No chart observations');
      new ReportChart(config,data);
    } catch {
      document.getElementById(config.id+'-detail').textContent='Interactive chart unavailable. The published chart remains visible.';
      document.getElementById(config.id+'-ranges').hidden=true;
    }
  }
}
initializeReportCharts();
