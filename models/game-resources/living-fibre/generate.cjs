function generate(){
  const add=(a,b)=>a.map((v,i)=>v+b[i]),mul=(a,k)=>a.map(v=>v*k),sub=(a,b)=>a.map((v,i)=>v-b[i]);
  const norm=a=>mul(a,1/Math.hypot(...a)),pt=a=>a.map(v=>(Math.round(v*1000)/1000).toString()).join(' ');
  const bez=(c,t)=>c[0].map((_,i)=>(1-t)**3*c[0][i]+3*(1-t)**2*t*c[1][i]+3*(1-t)*t*t*c[2][i]+t**3*c[3][i]);
  const tangent=(c,t)=>norm(c[0].map((_,i)=>3*((1-t)**2*(c[1][i]-c[0][i])+2*(1-t)*t*(c[2][i]-c[1][i])+t*t*(c[3][i]-c[2][i]))));
  // Fit smooth cubic segments through shared surface samples; preserve the pointed tips.
  const spline=p=>{let s='';for(let i=0;i<p.length-1;i++){let a=p[i],b=p[i+1],before=p[Math.max(0,i-1)],after=p[Math.min(p.length-1,i+2)];s+='C'+pt(add(a,mul(sub(b,before),1/6)))+' '+pt(sub(b,mul(sub(after,a),1/6)))+' '+pt(b)}return s};
  const closed=(a,b)=>'M'+pt(a[0])+spline(a)+'L'+pt(b[0])+spline(b)+'Z';
  const shape=(d,fill,attr='')=>`<path d="${d}" fill="${fill}"${attr?' '+attr:''}/>`;
  const ribbon=(c,w0,w1,n=10)=>{let a=[],b=[];for(let i=0;i<=n;i++){let t=i/n,v=bez(c,t),[x,y]=tangent(c,t),w=w0*(1-t)+w1*t;a.push(add(v,mul([-y,x],w)));b.push(add(v,mul([-y,x],-w)))}return closed(a,b.reverse())};
  const rib=(c,w0,w1,fill,attr='')=>shape(ribbon(c,w0,w1),fill,attr);
  const leaf=(id,c,W,skew,ts,colors)=>{
    const width=t=>1.15*(1-t)**5+W*Math.sin(Math.PI*t)**1.02*(1.12-.40*t);
    const surf=(t,s)=>{let [x,y]=tangent(c,t);return add(bez(c,t),mul([-y,x],width(t)*(1+skew*s)*s))};
    const side=s=>Array.from({length:25},(_,i)=>surf(i/24,s));
    let a=side(1),b=side(-1),center=side(0),d=closed(a,[...b].reverse());
    const defs=`<clipPath id="${id}clip"><path d="${d}"/></clipPath>\n<linearGradient id="${id}base" gradientUnits="userSpaceOnUse" x1="${c[3][0]}" y1="${c[3][1]}" x2="${c[0][0]}" y2="${c[0][1]}">${[0,.25,.68,.9,1].map((t,i)=>`<stop offset="${t}" stop-color="${colors[Math.min(i,3)]}" stop-opacity="${i===4?0:i===3?.68:1}"/>`).join('')}</linearGradient>\n<linearGradient id="${id}fold" gradientUnits="userSpaceOnUse" x1="${c[1][0]-10}" y1="${c[1][1]-9}" x2="${c[1][0]+10}" y2="${c[1][1]+10}"><stop stop-color="#d7ffb2" stop-opacity=".40"/><stop offset=".50" stop-color="#b9ffb4" stop-opacity=".12"/><stop offset="1" stop-color="#40b67b" stop-opacity="0"/></linearGradient>\n<linearGradient id="${id}shade" gradientUnits="userSpaceOnUse" x1="${c[3][0]}" y1="${c[3][1]}" x2="${c[0][0]}" y2="${c[0][1]}"><stop stop-color="#073d37" stop-opacity=".16"/><stop offset=".8" stop-color="#073d37" stop-opacity=".16"/><stop offset="1" stop-color="#073d37" stop-opacity="0"/></linearGradient>`;
    const glossCenter=surf(.48,-.44),shadowCenter=surf(.32,.68);
    const lightDefs=`<radialGradient id="${id}softLight" gradientUnits="userSpaceOnUse" cx="${glossCenter[0]}" cy="${glossCenter[1]}" r="${W*1.35}"><stop stop-color="#e4ffb4" stop-opacity=".29"/><stop offset=".45" stop-color="#b5fca9" stop-opacity=".15"/><stop offset="1" stop-color="#aaf7a6" stop-opacity="0"/></radialGradient><radialGradient id="${id}softShade" gradientUnits="userSpaceOnUse" cx="${shadowCenter[0]}" cy="${shadowCenter[1]}" r="${W*1.65}"><stop stop-color="#0a4f3e" stop-opacity=".32"/><stop offset="1" stop-color="#0a4f3e" stop-opacity="0"/></radialGradient>`;
    let body=[shape(d,`url(#${id}base)`),`<g clip-path="url(#${id}clip)">`,shape(closed(a,[...center].reverse()),`url(#${id}shade)`),shape(closed(b,[...center].reverse()),`url(#${id}fold)`),shape(d,`url(#${id}softShade)`),shape(d,`url(#${id}softLight)`)];
    for(let s of [-1,1])for(let [k,t] of ts.entries()){
      let t0=t+(s===1?.027:0),t1=Math.min(.965,t0+.16+.036*Math.sin(k*1.6)),end=s*(.87+.03*Math.sin(k*2.7));
      let cr=[surf(t0,0),surf(t0+(t1-t0)*.32,end*.29),surf(t1-.025,end*.68),surf(t1,end)],w=.29*(1-.65*t0);
      body.push(rib(cr,w*1.27,.022,'#14523c','opacity=".25"'),rib(cr,w,.014,'#b8f4a8','opacity=".79"'));
      if(k<4)for(let u of [.52,.75]){
        let st=bez(cr,u),dest=surf(Math.min(.975,t1+.08+(u-.52)*.1),end*(.72+(u-.52)*.75)),mid=add(mul(st,.52),mul(dest,.48));
        body.push(rib([st,add(mul(st,.7),mul(mid,.3)),mid,dest],.063,.008,'#d7f0a3','opacity=".27"'));
      }
    }
    // Central ribs are painted as continuous stalk-to-tip ribbons below.
    let edge=Array.from({length:20},(_,i)=>surf(.055+i*.91/19,-.974));
    let ea=[],eb=[];for(let i=0;i<edge.length;i++){let [x,y]=norm(sub(edge[Math.min(i+1,19)],edge[Math.max(i-1,0)])),w=.15*Math.sin(Math.PI*i/19)**.65;ea.push(add(edge[i],mul([-y,x],w)));eb.push(add(edge[i],mul([-y,x],-w)))}
    body.push(shape(closed(ea,eb.reverse()),'#b9f1a3','opacity=".62"'),'</g>');
    return {defs:defs+lightDefs,body:body.join('\n'),a,b};
  };
  const L=[[26.7,37.7],[24.8,27.3],[13.2,19.5],[5.5,12]],R=[[34.9,34.9],[39.1,22],[48.1,13.7],[58.5,5.8]];
  const left=leaf('l',L,11.4,-.12,[.13,.30,.46,.61,.75],['#a3ed89','#67ce80','#309f65','#367d50']);
  const right=leaf('r',R,11.1,.10,[.11,.27,.43,.59,.74],['#bcf89c','#6cdb92','#329f70','#317f51']);
  // Construct one external silhouette, with the exact same blade boundary curves used for shading.
  const la=left.a,lb=left.b,ra=right.a,rb=right.b;
  const leftRoot=lb[0],leftInner=la[0],rightInner=rb[0],rightRoot=ra[0];
  const lt=tangent(L,0),rt=tangent(R,0);
  const C=(a,b,c)=>'C'+pt(a)+' '+pt(b)+' '+pt(c);
  const stalk='M26.9 59 C27 52.3 27.7 47.9 28.1 44.8'+C([28.7,40.5],sub(leftRoot,mul(lt,2.7)),leftRoot)+spline(lb)+spline([...la].reverse())+C(sub(leftInner,mul(lt,2.6)),[30.4,40.8],[31.5,40.8])+C([32.7,40.8],sub(rightInner,mul(rt,2.6)),rightInner)+spline(rb)+spline([...ra].reverse())+C(sub(rightRoot,mul(rt,2.8)),[34.1,43],[33.4,45])+C([31.7,49],[31.1,54],[31.5,58.8])+'Q29.3 60.2 26.9 59Z';
  const stemDef='<linearGradient id="stalk" gradientUnits="userSpaceOnUse" x1="27" y1="45" x2="34" y2="46"><stop stop-color="#286e49"/><stop offset=".43" stop-color="#8edc89"/><stop offset=".63" stop-color="#56b76f"/><stop offset="1" stop-color="#26664b"/></linearGradient>';
  // Single tapered ribbons from the node to the tips, tangent continuity at petiole/blade boundaries.
  const chain=(segments,widths,fill,attr='')=>{let a=[],b=[];for(let j=0;j<segments.length;j++){let c=segments[j],n=12;for(let i=j?1:0;i<=n;i++){let t=i/n,v=bez(c,t),[x,y]=tangent(c,t),w=widths[j]*(1-t)+widths[j+1]*t;a.push(add(v,mul([-y,x],w)));b.push(add(v,mul([-y,x],-w)))}}return shape(closed(a,b.reverse()),fill,attr)};
  const root=[31.4,42.4],stemLine=[[29,58.3],[28.9,52.4],[29.9,46.6],root],rpet=[root,[33,39.6],sub(R[0],mul(rt,2.4)),R[0]],lpet=[root,[30,40.8],sub(L[0],mul(lt,2.3)),L[0]];
  const veins=[chain([stemLine,rpet,R],[.1,.24,.47,.012],'#a9e49b','opacity=".90"'),chain([lpet,L],[.24,.47,.012],'#a9e49b','opacity=".90"')].join('\n');
  const stem=shape(stalk,'url(#stalk)');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">\n<title>Living fibre - connected botanical sprig</title>\n<defs>\n${stemDef}\n${left.defs}\n${right.defs}\n</defs>\n${stem}\n${left.body}\n${right.body}\n${veins}\n</svg>\n`;
}
if(typeof module!=='undefined') {module.exports=generate;if(require.main===module)process.stdout.write(generate());}
