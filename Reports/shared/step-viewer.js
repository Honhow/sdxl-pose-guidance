'use strict';
Object.assign(window.REPORT_TEXT,{
 "stepViewer": [
  "逐步查看",
  "Step viewer",
  "Schrittweise Ansicht"
 ],
 "svHelp": [
  "拖动滑块，在同一步比较各组。聚焦本节后可用 ← → 单步、Home/End 跳到首尾；手动操作会暂停播放。",
  "Drag the slider to compare groups at the same step. Focus this section for ← → and Home/End shortcuts. Manual stepping pauses playback.",
  "Mit dem Regler Gruppen im selben Schritt vergleichen. In diesem Abschnitt gelten ← → und Home/End. Manuelle Schrittwahl pausiert die Wiedergabe."
 ],
 "svPlay": [
  "播放",
  "Play",
  "Abspielen"
 ],
 "svPause": [
  "暂停",
  "Pause",
  "Pause"
 ],
 "svPrevious": [
  "上一步",
  "Previous step",
  "Vorheriger Schritt"
 ],
 "svNext": [
  "下一步",
  "Next step",
  "Nächster Schritt"
 ],
 "svSpeed": [
  "速度",
  "Speed",
  "Tempo"
 ],
 "svFps": [
  "每秒 {n} 帧",
  "{n} frames/s",
  "{n} Bilder/s"
 ],
 "svStep": [
  "第 {n} 步",
  "Step {n}",
  "Schritt {n}"
 ],
 "svOverlay": [
  "骨骼叠加（OpenPose）",
  "Skeleton overlay (OpenPose)",
  "Skelettüberlagerung (OpenPose)"
 ],
 "svComposite": [
  "生成图（composite）",
  "Generated image (composite)",
  "Generiertes Bild (composite)"
 ],
 "svBoneFrom": [
  "骨骼来自第 {n} 步",
  "Skeleton from step {n}",
  "Skelett aus Schritt {n}"
 ],
 "svNoBones": [
  "此前没有骨骼采样",
  "No earlier skeleton sample",
  "Keine frühere Skelettprobe"
 ],
 "svBonesOff": [
  "骨骼叠加已关闭",
  "Skeleton overlay off",
  "Skelettüberlagerung aus"
 ],
 "svNoGuidance": [
  "本步无引导",
  "No guidance at this step",
  "Keine Guidance in diesem Schritt"
 ],
 "svGuidance": [
  "引导步",
  "Guidance steps",
  "Guidance-Schritte"
 ],
 "svInner": [
  "内迭代：接受 {n} / 请求 {max}",
  "Inner iterations: {n} accepted / {max} requested",
  "Innere Iterationen: {n} akzeptiert / {max} angefordert"
 ],
 "svReadoutNote": [
  "内部 readout；此模式不叠加图像检测骨骼",
  "Internal readout; image-detected skeleton hidden in this mode",
  "Internes readout; bildbasiertes Skelett in diesem Modus ausgeblendet"
 ],
 "svLimit": [
  "请选择 2–6 组。",
  "Select 2–6 groups.",
  "2–6 Gruppen wählen."
 ],
 "svBoneTicks": [
  "骨骼采样",
  "Skeleton samples",
  "Skelettproben"
 ],
 "svFocus": [
  "40–60 精细段",
  "40–60 detailed interval",
  "Detailbereich 40–60"
 ],
 "svLoading": [
  "加载图像…",
  "Loading image…",
  "Bild wird geladen…"
 ],
 "svImageError": [
  "图像加载失败；可尝试原图链接",
  "Image failed to load; try the original link",
  "Bild konnte nicht geladen werden; Originallink versuchen"
 ]
});
Object.assign(window.REPORT_TEXT,{
 svHybrikFrom:['HybrIK 来自第 {n} 步','HybrIK from step {n}','HybrIK aus Schritt {n}'],
 svLayerFrom:['{layer} 来自第 {n} 步','{layer} from step {n}','{layer} aus Schritt {n}'],
 svNoLayer:['{layer}：此前没有记录','{layer}: no earlier record','{layer}: kein früherer Eintrag'],
 svHybrikTicks:['HybrIK 记录','HybrIK records','HybrIK-Einträge'],
 svLayers:['图层','Layers','Ebenen'],
 svExpand:['放大查看','Enlarge','Vergrößern'],
 svClose:['关闭放大（Esc）','Close enlargement (Esc)','Vergrößerung schließen (Esc)'],
 svAngles:['遮挡肢体旋转角差：HybrIK → 同步老师','Masked-limb rotation difference: HybrIK → same-step teacher','Rotationsabstand maskierter Gliedmaßen: HybrIK → Lehrer desselben Schritts'],
 svAngleJoint:['旋转关节','Rotation joint','Rotationsgelenk'],
 svAngleValue:['角差（°）','Difference (°)','Abstand (°)'],
 svAngleMissing:['本步没有 HybrIK 记录；角差不沿用旧值。','No HybrIK record at this step; old angles are not reused.','Kein HybrIK-Eintrag in diesem Schritt; alte Winkel werden nicht übernommen.'],
 svAngleExplain:['固定关节集与分析脚本一致；此处为同步 q0 与 qtarget，跨步 gap 使用同一角距公式。','Fixed joint set as in the analysis script; shown here: same-step q0 versus qtarget, with the same angle formula as the cross-step gap.','Feste Gelenkauswahl wie im Analyseskript; hier q0 gegen qtarget desselben Schritts, mit derselben Winkelformel wie der schrittübergreifende gap.'],
 svRawConfidence:['热图置信度：29 个原始通道值','Heatmap confidence: 29 raw channel values','Heatmap-Konfidenz: 29 rohe Kanalwerte'],
 svConfidenceNote:['通道→SMPL 映射未验证；仅显示原始数值，不附到关节点，不用 OpenPose 阈值。','Channel→SMPL mapping unverified; raw values only, without assigning them to joints or applying the OpenPose threshold.','Kanal→SMPL-Zuordnung ungeprüft; nur Rohwerte, ohne Zuordnung zu Gelenken oder OpenPose-Schwellenwert.'],
 svProjectionNote:['HybrIK／老师为原图像素投影。记录可能在本步最后一次引导更新前，图像在更新后；稀疏记录沿用时请看来源步。','HybrIK/teacher use image-pixel projections. Records may precede the step’s final guidance update; the image follows it. Check source steps for reused sparse records.','HybrIK/Lehrer verwenden Bildpixel-Projektionen. Einträge können vor dem letzten Guidance-Update liegen, das Bild danach. Bei übernommenen Proben den Quellschritt beachten.'],
 svAlignmentWarning:['此记录可见肩髋与 OpenPose 平均差 {n} px；姿态／关节定位存在分歧，保留原始坐标。','Visible shoulders/hips differ from OpenPose by {n} px on average in this record; pose/landmark disagreement, native coordinates retained.','Sichtbare Schultern/Hüften weichen in diesem Eintrag im Mittel {n} px von OpenPose ab; Pose/Gelenkpositionen uneinig, Originalkoordinaten beibehalten.'],
 svLegend:['紫点：OpenPose；青点：HybrIK 记录；绿线：引导步；浅黄：40–60；黑线：当前步。OpenPose 黄橙、HybrIK 青、老师红；遮挡区域及其旋转关节加粗。只有已知且低于本图层阈值的置信度才虚线／半透明；未知值正常不透明，缺失点不画。','Purple: OpenPose; cyan: HybrIK records; green: guidance; pale yellow: 40–60; black: current step. OpenPose yellow/orange, HybrIK cyan, teacher red; masked areas and their rotation joints are emphasized. Only known confidence below a layer’s threshold is dashed/translucent; unknown confidence is opaque, missing points omitted.','Violett: OpenPose; Cyan: HybrIK-Einträge; Grün: Guidance; Hellgelb: 40–60; Schwarz: aktueller Schritt. OpenPose gelb/orange, HybrIK cyan, Lehrer rot; Maskenbereich und zugehörige Rotationsgelenke sind betont. Nur bekannte Konfidenz unter dem Ebenenschwellenwert ist gestrichelt/transparent; unbekannte Werte sind deckend, fehlende Punkte entfallen.']
});
Object.assign(window.REPORT_TEXT,{
 sv3d:['3D 骨骼','3D skeletons','3D-Skelette'],
 sv3dSync:['同步旋转','Synchronize rotation','Drehung synchronisieren'],
 sv3dCamera:['相机视角 / 复位','Camera / reset','Kamera / Zurücksetzen'],
 sv3dSide:['侧视','Side','Seitenansicht'],
 sv3dTop:['俯视','Top','Draufsicht'],
 sv3dHelp:['拖动旋转，滚轮缩放，双击复位；触屏可拖动。键盘：方向键旋转，+/− 缩放，0 复位。','Drag to rotate, scroll to zoom, double-click to reset; touch dragging supported. Keyboard: arrows rotate, +/− zoom, 0 resets.','Ziehen zum Drehen, Mausrad zum Zoomen, Doppelklick zum Zurücksetzen; auch per Touch. Tastatur: Pfeile drehen, +/− zoomen, 0 setzt zurück.'],
 sv3dOrigin:['单位：米；以 HybrIK 骨盆为共同中心。相机视角：+x 右、+y 下、+z 向前。青：HybrIK；红：NRDF 老师；加粗：与二维图层相同的遮挡关节。','Metres; both skeletons share the HybrIK pelvis centre. Camera view: +x right, +y down, +z forward. Cyan: HybrIK; red: NRDF teacher; bold: same masked joints as the 2D layers.','Meter; gemeinsames Zentrum ist das HybrIK-Becken. Kameraansicht: +x rechts, +y unten, +z vorwärts. Cyan: HybrIK; Rot: NRDF-Lehrer; dick: dieselben maskierten Gelenke wie in 2D.'],
 sv3dFrom:['3D 来自第 {n} 步','3D from step {n}','3D aus Schritt {n}'],
 sv3dMissing:['3D：此前没有记录','3D: no earlier record','3D: kein früherer Eintrag'],
 sv3dAngle:['遮挡角差均值 {n}° · 来源步 {step}','Mean masked angle {n}° · source step {step}','Mittlerer Maskenwinkel {n}° · Quellschritt {step}'],
 sv3dShift:['最大关节位移 {n} cm','Maximum joint shift {n} cm','Maximale Gelenkverschiebung {n} cm']
});
Object.assign(window.REPORT_TEXT,{
 svLayerCurrent:['{layer} · 当前步','{layer} · current step','{layer} · aktueller Schritt'],
 sv3dCurrent:['3D · 当前步','3D · current step','3D · aktueller Schritt'],
 svWashout:['洗掉窗口','Washout windows','Washout-Fenster'],
 svWashoutDelta:['事件 s={s}，k={k}：Δangle = {n}°（引导 vs 对照）','Event s={s}, k={k}: Δangle = {n}° (guided vs counterfactual)','Ereignis s={s}, k={k}: Δangle = {n}° (geführt vs kontrafaktisch)'],
 svDataLoading:['正在加载本图的逐步数据…','Loading step data for this image…','Schrittdaten dieses Bildes werden geladen…'],
 svDataError:['逐步数据加载失败；重新选择图片可重试。','Step data failed to load; select the image again to retry.','Schrittdaten konnten nicht geladen werden; Bild erneut wählen.'],
 svCurrentLayers:['OpenPose、HybrIK、老师和 3D 均来自当前步；HybrIK/老师是更新前预览，composite 是该步保存图。','OpenPose, HybrIK, teacher and 3D all belong to the current step; HybrIK/teacher use the pre-update preview, composite is the saved frame.','OpenPose, HybrIK, Lehrer und 3D stammen aus dem aktuellen Schritt; HybrIK/Lehrer nutzen die Vorschau vor dem Update, composite ist das gespeicherte Bild.']
});
Object.assign(window.REPORT_TEXT,{
 svHeldLayers:['OpenPose 和青色 HybrIK 来自当前步；红色老师保持最近引导／探测步的记录。','OpenPose and cyan HybrIK are current; the red teacher holds the latest guidance/probe record.','OpenPose und cyan HybrIK stammen aus dem aktuellen Schritt; der rote Lehrer bleibt beim letzten Guidance-/Probeeintrag.'],
 svTeacherMode:['老师模式','Teacher mode','Lehrermodus'],
 svTeacherSchedule:['老师每一步都只记录，Direct 只在第 5、10、…、50 步用老师；可以切换查看。引导用的老师在 Spatial 更新后计算，当前步老师在更新前记录。','A teacher is recorded at every step; Direct uses it only at steps 5, 10, …, 50. Switch modes to compare. The guidance teacher is computed after Spatial; the current-step teacher is recorded before updates.','Ein Lehrer wird in jedem Schritt nur aufgezeichnet; Direct verwendet ihn nur bei 5, 10, …, 50. Die Ansicht ist umschaltbar. Der Guidance-Lehrer wird nach Spatial berechnet, der aktuelle Lehrer vor den Updates aufgezeichnet.'],
 svTeacherHeldFrom:['老师来自第 {n} 步（引导步）','Teacher from step {n} (guidance step)','Lehrer aus Schritt {n} (Guidance-Schritt)'],
 svTeacherNotYet:['尚无引导','No guidance yet','Noch keine Guidance'],
 svTeacherLast:['最后一次引导（第 {n} 步）','Last guidance (step {n})','Letzte Guidance (Schritt {n})'],
 svTeacherProbe:['探测（未用于引导）','Probe (not used for guidance)','Probe (nicht für Guidance verwendet)'],
 svTeacherGap:['当前步 HybrIK → 此引导老师：遮挡肢体平均角距 {n}°','Current HybrIK → this guidance teacher: mean masked-limb angle {n}°','Aktuelles HybrIK → dieser Guidance-Lehrer: mittlerer Winkel maskierter Gliedmaßen {n}°'],
 svTeacherGapMissing:['当前步到引导老师的角距：—','Current-step distance to guidance teacher: —','Abstand des aktuellen Schritts zum Guidance-Lehrer: —'],
 svTeacherCurve:['遮挡肢体平均角距（°）','Mean masked-limb angle (°)','Mittlerer Winkel maskierter Gliedmaßen (°)'],
 svTeacherCurveHelp:['横轴：第 1–{n} 步；纵轴：角距（°）。竖线：引导／探测步；圆点：当前步。每段固定最近的老师，在下一引导步切换。使用 joints_compared 的 q0[j−1] 与 qtarget[j−1]，和 gap 同口径。','X: steps 1–{n}; Y: angle (°). Vertical lines: guidance/probe steps; dot: current step. Each interval holds the latest teacher until the next guidance step. Uses joints_compared, q0[j−1] versus qtarget[j−1], as for gap.','X: Schritte 1–{n}; Y: Winkel (°). Vertikale Linien: Guidance-/Probeschritte; Punkt: aktueller Schritt. Pro Intervall bleibt der letzte Lehrer bis zum nächsten Guidance-Schritt fest. Verwendet joints_compared, q0[j−1] gegen qtarget[j−1], wie gap.'],
 svTeacher3dFrom:['青色 HybrIK：第 {current} 步；红色老师：第 {teacher} 步。老师先减去其来源步 HybrIK 骨盆，再平移到当前 HybrIK 骨盆；两者以当前 HybrIK 骨盆为共同中心。','Cyan HybrIK: step {current}; red teacher: step {teacher}. The teacher is translated from its source-step HybrIK pelvis to the current HybrIK pelvis; both share the current HybrIK pelvis centre.','Cyan HybrIK: Schritt {current}; roter Lehrer: Schritt {teacher}. Der Lehrer wird vom HybrIK-Becken seines Quellschritts zum aktuellen HybrIK-Becken verschoben; beide nutzen das aktuelle HybrIK-Becken als Zentrum.']
});
// Reusable static-script viewer with independently sampled layers. No fetch.
(() => {
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const previous=(steps,n)=>steps.filter(s=>s<=n).at(-1);
 const legacyLayer=config=>({id:'openpose',label:{zh:'OpenPose',en:'OpenPose',de:'OpenPose'},color:'#ffbf36',edges:config.edges,coordinates:'normalized',stepsKey:'boneSteps',samplesKey:'poses',defaultOn:true});
 const definitions=config=>config.layerDefs??[legacyLayer(config)];
 function layerData(tr,def,teacherMode='current'){return def.id==='teacher'&&teacherMode!=='current'?(tr.teacherModes?.[teacherMode]??{steps:[],samples:{}}):def.stepsKey?{steps:tr[def.stepsKey]??[],samples:tr[def.samplesKey]??{}}:tr.layers?.[def.id]??{steps:[],samples:{}};}
 function framePath(config,kind,c,g,seed,step){return config.templates[kind].replace(/\{(\w+)\}/g,(_,k)=>({stage:g.stage,dir:c.dir,group:g.id,seed,index:String(step-1).padStart(3,'0'),step})[k]);}
 function skeleton(config,tr,step,label,def=definitions(config)[0],teacherMode='current'){
  const layer=layerData(tr,def,teacherMode),source=previous(layer.steps,step),sample=layer.samples[source],points=Array.isArray(sample)?sample:sample?.points;if(!points)return '';
  const [w,h]=tr.size,[x0,y0,x1,y1]=tr.mask??[0,0,0,0],threshold=def.confidenceThreshold??(def.id==='openpose'?config.confidenceThreshold:undefined);
  const valid=p=>p&&Number.isFinite(p[0])&&Number.isFinite(p[1]);
  const low=p=>Number.isFinite(p[2])&&Number.isFinite(threshold)&&p[2]<threshold;
  const xy=p=>def.coordinates==='pixels'?[p[0],p[1]]:[p[0]*w,p[1]*h],hidden=(p,i)=>{const [x,y]=xy(p);return sample.highlight?.includes(i)||(x>=x0&&x<x1&&y>=y0&&y<y1);};
  let body=def.id==='openpose'?'<rect vector-effect="non-scaling-stroke" class="sv-mask" x="'+x0+'" y="'+y0+'" width="'+(x1-x0)+'" height="'+(y1-y0)+'"/>':'';
  for(const [a,b]of def.edges){const p=points[a],q=points[b];if(!valid(p)||!valid(q))continue;const [x,y]=xy(p),[u,v]=xy(q),classes=(low(p)||low(q)?' sv-low':'')+(hidden(p,a)&&hidden(q,b)?' sv-emphasis':''),coords=' x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'" vector-effect="non-scaling-stroke"';body+='<g class="'+classes.trim()+'"><line'+coords+' class="sv-bone-halo"/><line'+coords+' class="sv-bone"/></g>';}
  points.forEach((p,i)=>{if(!valid(p))return;const [x,y]=xy(p),radius=hidden(p,i)?5.5:4;body+='<circle vector-effect="non-scaling-stroke" data-sv-radius="'+radius+'" data-joint="'+i+'" cx="'+x+'" cy="'+y+'" r="'+radius*w/280+'" class="sv-joint '+(hidden(p,i)?'sv-occluded ':'')+(low(p)?'sv-low':'')+'"/>';});
  return '<svg viewBox="0 0 '+w+' '+h+'" style="--sv-layer-color:'+esc(def.color)+'" class="sv-overlay" role="img" aria-label="'+esc(label)+'" data-sv-layer="'+esc(def.id)+'" '+(def.id==='openpose'?'data-bone-step':'data-layer-step')+'="'+source+'">'+body+'</svg>';
 }
 // SVG non-scaling-stroke fixes line widths, but not circle radii. Compensate
 // radii using the actual SVG viewport; ResizeObserver handles grid/fullscreen.
 function sizePoints(box,size){const width=box.clientWidth||280,height=box.clientHeight||width,scale=Math.min(width/size[0],height/size[1]);box.querySelectorAll('[data-sv-radius]').forEach(p=>p.setAttribute('r',Number(p.dataset.svRadius)/scale));}
 // Subtract the SAME HybrIK pelvis from both skeletons.
 function geometry3d(sample){
  if(!sample)return null;const origin=sample.hybrik[0];
  const centred=Object.fromEntries(['hybrik','teacher'].map(id=>[id,(sample[id]??[]).map(p=>p.map((v,i)=>v-origin[i]))]));
  return {...centred,radius:Math.max(.1,...Object.values(centred).flat().map(p=>Math.hypot(...p))),maxShift:sample.teacher?Math.max(...sample.hybrik.map((p,j)=>Math.hypot(...p.map((v,i)=>sample.teacher[j][i]-v)))):null};
 }
 function teacherRecord(tr,step,mode){const data=tr.teacherModes?.[mode],source=previous(data?.steps??[],step);return {data,source,sample:data?.samples[source]};}
 function record3d(tr,step,mode='current'){
  const source=previous(tr.joints3d?.steps??[],step),sample=tr.joints3d?.samples[source];
  if(mode==='current'||!sample)return {source,sample};
  const held=teacherRecord(tr,step,mode),teacher=held.sample?.teacher3d?.map(p=>p.map((v,a)=>v-held.sample.hybrikPelvis[a]+sample.hybrik[0][a]));
  return {source,teacherSource:held.source,sample:{...sample,teacher}};
 }
 function project3d(p,view,radius,width,height){
  const cy=Math.cos(view.yaw),sy=Math.sin(view.yaw),cx=Math.cos(view.pitch),sx=Math.sin(view.pitch);
  const x=cy*p[0]+sy*p[2],z=-sy*p[0]+cy*p[2],y=cx*p[1]-sx*z,depth=sx*p[1]+cx*z;
  const distance=4*radius,focal=.4*Math.min(width,height)*distance/radius*view.zoom;
  return [width/2+x*focal/(distance+depth),height/2+y*focal/(distance+depth),depth];
 }
 function bounds3d(geometry,view,radius,width,height){
  const points=['hybrik','teacher'].flatMap(id=>geometry[id]).map(p=>project3d(p,{...view,zoom:1},radius,width,height));
  const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);return {x0:Math.min(...xs),x1:Math.max(...xs),y0:Math.min(...ys),y1:Math.max(...ys)};
 }
 // Fit both current skeletons; synchronized groups share the limiting scale.
 function fit3d(geometries,view,radius,width,height){
  const bounds=geometries.filter(Boolean).map(g=>bounds3d(g,view,radius,width,height));
  return bounds.length ? .8*Math.min(width/Math.max(1e-6,...bounds.map(b=>b.x1-b.x0)),height/Math.max(1e-6,...bounds.map(b=>b.y1-b.y0))) : 1;
 }
 function draw3d(canvas,geometry,parents,highlight,view,radius,fitGeometries=[geometry]){
  const ctx=canvas.getContext?.('2d');if(!ctx)return;
  const width=canvas.clientWidth||280,height=canvas.clientHeight||300,dpr=Math.min(window.devicePixelRatio||1,2);
  canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,width,height);
  ctx.fillStyle='#14212c';ctx.fillRect(0,0,width,height);if(!geometry)return;
  const hidden=new Set(highlight),bones=[],dots=[],plotHeight=Math.max(100,height-42),bounds=bounds3d(geometry,view,radius,width,plotHeight),fit=fit3d(fitGeometries,view,radius,width,plotHeight)*view.zoom;
  const project=p=>{const q=project3d(p,{...view,zoom:1},radius,width,plotHeight);return [width/2+(q[0]-(bounds.x0+bounds.x1)/2)*fit,plotHeight/2+(q[1]-(bounds.y0+bounds.y1)/2)*fit,q[2]];};
  for(const id of ['hybrik','teacher']){
   const points=geometry[id].map(project);if(!points.length)continue;
   parents.forEach((parent,j)=>{if(parent<0)return;bones.push({a:points[parent],b:points[j],id,thick:hidden.has(parent)&&hidden.has(j),depth:(points[parent][2]+points[j][2])/2});});
   points.forEach((p,j)=>dots.push({p,id,thick:hidden.has(j),depth:p[2]}));
  }
  bones.sort((a,b)=>b.depth-a.depth);dots.sort((a,b)=>b.depth-a.depth);ctx.lineCap='round';
  const line=(a,b,color,width)=>{ctx.strokeStyle=color;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.stroke();};
  // Halos first: coincident teacher lines leave a cyan border visible.
  for(const b of bones)line(b.a,b.b,'#07121c',b.thick?8:6);
  for(const b of bones)line(b.a,b.b,b.id==='hybrik'?'#22e8ef':'#ff4949',b.id==='hybrik'?(b.thick?5.5:3.5):(b.thick?3.5:2));
  for(const d of dots){ctx.fillStyle=d.id==='hybrik'?'#22e8ef':'#ff4949';ctx.beginPath();ctx.arc(d.p[0],d.p[1],d.id==='hybrik'?(d.thick?4.5:3.5):(d.thick?3:2),0,2*Math.PI);ctx.fill();}
  const axisView={...view,zoom:1},origin=project3d([0,0,0],axisView,radius,100,100);
  for(const [axis,color,p]of [['x','#ffaf80',[radius*.55,0,0]],['y','#a7ef9e',[0,radius*.55,0]],['z','#a9bbff',[0,0,radius*.55]]]){const q=project3d(p,axisView,radius,100,100),a=[34,39],b=[34+q[0]-origin[0],39+q[1]-origin[1]];line(a,b,color,2);ctx.fillStyle=color;ctx.font='11px sans-serif';ctx.fillText('+'+axis,b[0]+3,b[1]+3);}
 }
 function mount(root,config,options={}){
  const I=options.i18n||window.I18N,t=I.t,term=I.term,s=options.state||{},prefix=options.idPrefix||'sv',defs=definitions(config);
  const defaults=config.groups.filter(g=>/^B0(?:_|$)/.test(g.id)).map(g=>g.id);
  if(defaults.length)defaults.push(...config.groups.filter(g=>['C0','C1','C3','C4'].includes(g.short)).slice(0,5).map(g=>g.id));
  else defaults.push(...config.groups.filter(g=>['C0','C1','C3','C4'].includes(g.short)).map(g=>g.id));
  if(defaults.length<2)defaults.push(...config.groups.filter(g=>!defaults.includes(g.id)).slice(0,2-defaults.length).map(g=>g.id));
  Object.assign(s,{case:s.case??config.cases[0].id,seed:s.seed??config.seeds[0],groups:s.groups??defaults.slice(0,6),step:s.step??1,overlay:s.overlay??true,mode:s.mode??'composite',fps:s.fps??5,layerDefaults:s.layerDefaults??{},layers:s.layers??{},expanded:s.expanded??null});
  Object.assign(s,{sync3d:s.sync3d??true,views3d:s.views3d??{},view3d:s.view3d??{yaw:0,pitch:0,zoom:1}});
  const modes=config.teacherModes??[],heldMode=()=>modes.find(m=>m.id===s.teacherMode)?.held===true;
  s.teacherMode=modes.some(m=>m.id===s.teacherMode)?s.teacherMode:(modes[0]?.id??'current');
  const dataMode=()=>heldMode()?s.teacherMode:'current';
  let timer=null,preloadTimer=null,disposed=false,resizeObserver=null;const loadingCases=new Map(),cache=new Map(),get=id=>Array.from(root.querySelectorAll('[data-sv-id]')).find(e=>e.dataset.svId===id);
  const selected=()=>config.groups.filter(g=>s.groups.includes(g.id)),currentCase=()=>config.cases.find(c=>c.id===s.case);
  const trajectory=g=>config.trajectories[`${s.case}|${s.seed}|${g.id}`]??{guidance:{},boneSteps:[],poses:{}};
  const name=c=>I.value(c.label)||t(c.labelKey),layerName=d=>I.value(d.label)||d.id;
  const defaultOn=d=>d.id==='openpose'?s.overlay:(s.layerDefaults[d.id]??d.defaultOn??false);
  const enabled=(g,d)=>s.layers[g.id]?.[d.id]??defaultOn(d);
  const heldNote=tr=>{const {data,source}=teacherRecord(tr,s.step,dataMode());return source===undefined?t('svTeacherNotYet'):t('svTeacherHeldFrom',{n:source})+(s.step>data.steps.at(-1)?' · '+t('svTeacherLast',{n:source}):'')+(data.probeOnly?' · '+t('svTeacherProbe'):'');};
  const sourceNote=(tr,d)=>{if(d.id==='teacher'&&heldMode())return heldNote(tr);const n=previous(layerData(tr,d).steps,s.step);return config.allSteps&&n===s.step?t('svLayerCurrent',{layer:layerName(d)}):n===undefined?t('svNoLayer',{layer:layerName(d)}):t(d.id==='openpose'?'svBoneFrom':d.id==='hybrik'?'svHybrikFrom':'svLayerFrom',{n,layer:layerName(d)});};
  const select=(id,label,items,value)=>'<label>'+esc(label)+'<select data-sv-id="'+id+'">'+items.map(([v,k])=>'<option value="'+esc(v)+'" '+(String(value)===String(v)?'selected':'')+'>'+esc(k)+'</option>').join('')+'</select></label>';
  const toggle=(d,checked,attrs)=>'<label class="sv-toggle" style="--sv-layer-color:'+esc(d.color)+'"><input type="checkbox" '+attrs+' '+(checked?'checked':'')+'> <span class="sv-layer-swatch"></span>'+esc(layerName(d))+'</label>';
  const current3d=tr=>record3d(tr,s.step,dataMode());
  const view3d=g=>s.sync3d?s.view3d:(s.views3d[g.id]??={...s.view3d});
  function panel3d(tr){
   if(!config.joints3d||!tr.joints3d)return '';const {source,sample,teacherSource}=current3d(tr),geo=geometry3d(sample),meta=tr.layers?.[config.joints3d.angleLayer??'hybrik']?.samples[source],angles=sample?.angles??meta?.angles??[];
   const mean=heldMode()?(teacherRecord(tr,s.step,dataMode()).data?.angles[s.step]??null):angles.length?angles.reduce((sum,a)=>sum+a.degrees,0)/angles.length:null;
   return '<div class="sv-3d" role="group"><h4>'+t('sv3d')+'</h4><div class="sv-3d-tools">'+[['camera','sv3dCamera'],['side','sv3dSide'],['top','sv3dTop']].map(([id,key])=>'<button type="button" data-sv-preset3d="'+id+'">'+t(key)+'</button>').join('')+'</div><div class="sv-3d-stage"><canvas data-sv-3d tabindex="0" role="img" aria-label="'+esc(t('sv3dHelp'))+'" '+(source===undefined?'':'data-source-step="'+source+'"')+(heldMode()&&teacherSource!==undefined?' data-teacher-step="'+teacherSource+'"':'')+'></canvas><span class="sv-3d-angle">'+(mean===null?'':esc(heldMode()?t('svTeacherGap',{n:mean.toFixed(3)}):t('sv3dAngle',{n:mean.toFixed(1),step:source})))+'</span></div><p class="sv-3d-source">'+esc(source===undefined?t('sv3dMissing'):t(config.allSteps&&source===s.step?'sv3dCurrent':'sv3dFrom',{n:source}))+(geo?.maxShift!=null?' · '+esc(t('sv3dShift',{n:(geo.maxShift*100).toFixed(1)})):'')+(heldMode()?' · '+esc(teacherSource===undefined?t('svTeacherNotYet'):t('svTeacher3dFrom',{current:source,teacher:teacherSource})): '')+'</p><p class="fine">'+t('sv3dHelp')+'</p></div>';
  }
  function redraw3d(){
   if(disposed||!config.joints3d)return;
   const geometries=selected().map(g=>geometry3d(current3d(trajectory(g)).sample)),radius=Math.max(.1,...geometries.map(g=>g?.radius??0));
   get('cards').querySelectorAll('[data-sv-group]').forEach(card=>{const canvas=card.querySelectorAll('[data-sv-3d]')[0];if(!canvas)return;const g=config.groups.find(g=>g.id===card.dataset.svGroup),tr=trajectory(g),{source,sample}=current3d(tr),highlight=sample?.highlight??tr.layers?.[config.joints3d.highlightLayer??'hybrik']?.samples[source]?.highlight??[];draw3d(canvas,geometry3d(sample),config.joints3d.parents,highlight,view3d(g),radius,s.sync3d?geometries:[geometry3d(sample)]);});
  }
  function changeView3d(g,patch){Object.assign(view3d(g),patch);redraw3d();}
  function bind3d(card,g){
   const canvas=card.querySelectorAll('[data-sv-3d]')[0];if(!canvas)return;let drag=null;
   canvas.addEventListener('pointerdown',e=>{if(e.isPrimary===false||e.button>0)return;stop();drag={id:e.pointerId,x:e.clientX,y:e.clientY};canvas.setPointerCapture?.(e.pointerId);});
   canvas.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const view=view3d(g);changeView3d(g,{yaw:view.yaw+(e.clientX-drag.x)*.01,pitch:Math.max(-Math.PI/2,Math.min(Math.PI/2,view.pitch+(e.clientY-drag.y)*.01))});drag.x=e.clientX;drag.y=e.clientY;});
   const end=e=>{if(drag?.id===e.pointerId)drag=null;};for(const event of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(event,end);
   canvas.addEventListener('wheel',e=>{e.preventDefault();stop();const delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?300:1);changeView3d(g,{zoom:Math.max(.4,Math.min(4,view3d(g).zoom*Math.exp(-delta*.001)))});},{passive:false});
   canvas.addEventListener('dblclick',e=>{e.preventDefault();stop();changeView3d(g,{yaw:0,pitch:0,zoom:1});});
   canvas.addEventListener('keydown',e=>{const v=view3d(g),patch={ArrowLeft:{yaw:v.yaw-.1},ArrowRight:{yaw:v.yaw+.1},ArrowUp:{pitch:Math.max(-Math.PI/2,v.pitch-.1)},ArrowDown:{pitch:Math.min(Math.PI/2,v.pitch+.1)},'+':{zoom:Math.min(4,v.zoom*1.1)},'=':{zoom:Math.min(4,v.zoom*1.1)},'-':{zoom:Math.max(.4,v.zoom/1.1)},'0':{yaw:0,pitch:0,zoom:1}}[e.key];if(patch){e.preventDefault();e.stopPropagation?.();stop();changeView3d(g,patch);}});
   card.querySelectorAll('[data-sv-preset3d]').forEach(button=>button.addEventListener('click',()=>{stop();const preset=button.dataset.svPreset3d;changeView3d(g,{yaw:preset==='side'?Math.PI/2:0,pitch:preset==='top'?Math.PI/2:0,zoom:1});}));
  }
  function stop(){if(timer!==null)window.clearInterval(timer);timer=null;get('play').textContent=t('svPlay');get('play').setAttribute('aria-pressed','false');}
  function preload(){
   if(!window.Image)return;if(preloadTimer!==null)window.clearTimeout(preloadTimer);
   preloadTimer=window.setTimeout(()=>{if(disposed)return;const wanted=new Set(),c=currentCase(),r=config.preloadRadius??2;
    for(const g of selected())for(let n=Math.max(1,s.step-r);n<=Math.min(config.totalSteps,s.step+r);n++)wanted.add(framePath(config,s.mode,c,g,s.seed,n));
    for(const [url,img]of cache)if(!wanted.has(url)){img.removeAttribute('src');cache.delete(url);}
    for(const url of wanted)if(!cache.has(url)){const img=new window.Image();img.decoding='async';img.src=url;cache.set(url,img);}
   },80);
  }
  function timeline(){
   const gs=selected(),union=def=>[...new Set(gs.flatMap(g=>layerData(trajectory(g),def).steps))].sort((a,b)=>a-b),pct=n=>(n-1)/(config.totalSteps-1)*100;
   const track=(label,steps,kind)=>'<div class="sv-time-row"><small>'+esc(label)+'</small><div class="sv-track"><span class="sv-focus" style="left:'+pct(config.focus[0])+'%;width:'+(pct(config.focus[1])-pct(config.focus[0]))+'%"></span>'+steps.map(n=>'<span class="sv-tick '+kind+'" style="left:'+pct(n)+'%" title="'+esc(label+' · '+t('svStep',{n}))+'"></span>').join('')+'<span data-sv-cursor class="sv-cursor"></span></div></div>';
   const windows=gs.map(g=>{const es=trajectory(g).washout??[];return es.length?'<div class="sv-time-row"><small>'+esc(g.short+' · '+t('svWashout'))+'</small><div class="sv-track">'+es.map(e=>'<span class="sv-window" data-washout-start="'+e.s+'" style="position:absolute;top:2px;height:12px;background:#da8b2555;left:'+pct(e.s)+'%;width:'+(pct(e.s+5)-pct(e.s))+'%" title="s='+e.s+'…'+(e.s+5)+'"></span>').join('')+'<span data-sv-cursor class="sv-cursor"></span></div></div>':'';}).join('');
   get('timeline').innerHTML=defs.filter(d=>d.id!=='teacher').map(d=>track(d.id==='hybrik'?t('svHybrikTicks'):layerName(d),union(d),d.id==='hybrik'?'sv-hybrik-tick':'sv-bone-tick')).join('')+gs.map(g=>track(g.short+' · '+t('svGuidance'),Object.keys(trajectory(g).guidance).map(Number),'sv-guide-tick')).join('')+windows+'<div class="sv-time-axis"><span>1</span><span>'+t('svFocus')+'</span><span>'+config.totalSteps+'</span></div>';
  }
  function washNotes(tr){return (tr.washout??[]).filter(e=>s.step>=e.s&&s.step<=e.s+5).map(e=>'<p class="sv-washout-delta" data-event-s="'+e.s+'" data-k="'+(s.step-e.s)+'">'+esc(t('svWashoutDelta',{s:e.s,k:s.step-e.s,n:e.deltas[s.step-e.s].toFixed(3)}))+'</p>').join('');}
  function heldMetrics(tr){
   const {data,source}=teacherRecord(tr,s.step,dataMode()),values=data?.angles??{},value=values[s.step];
   const x=n=>42+(n-1)/(config.totalSteps-1)*286,max=Math.max(1,Math.ceil(Math.max(0,...Object.values(values).filter(Number.isFinite))/5)*5),y=v=>100-v/max*80;
   const segments=(data?.steps??[]).map((start,i)=>{const end=(data.steps[i+1]??(config.totalSteps+1))-1,points=[];for(let n=start;n<=end;n++)if(Number.isFinite(values[n]))points.push(x(n)+','+y(values[n]));return '<polyline data-teacher-segment="'+start+'" points="'+points.join(' ')+'" fill="none" stroke="#c93636" stroke-width="2"/>';}).join('');
   return '<div class="sv-held-metrics"><p class="sv-teacher-source">'+esc(heldNote(tr))+'</p><p data-teacher-angle="'+(Number.isFinite(value)?value:'')+'">'+esc(Number.isFinite(value)?t('svTeacherGap',{n:value.toFixed(3)}):t('svTeacherGapMissing'))+'</p><svg class="sv-teacher-curve" viewBox="0 0 340 128" role="img" aria-label="'+esc(t('svTeacherCurve'))+'"><title>'+esc(t('svTeacherCurve'))+'</title><path d="M42 20 V100 H328" fill="none" stroke="#737d86"/><text x="4" y="25">'+max+'°</text><text x="15" y="103">0°</text><text x="42" y="119">1</text><text x="304" y="119">'+config.totalSteps+'</text>'+[0,1,2,3,4].map(i=>'<line x1="42" x2="328" y1="'+(20+i*20)+'" y2="'+(20+i*20)+'" stroke="#dfe4e8"/>').join('')+(data?.steps??[]).map(n=>'<line data-teacher-guide="'+n+'" x1="'+x(n)+'" x2="'+x(n)+'" y1="20" y2="100" stroke="#24805f" stroke-dasharray="2 3"/>').join('')+segments+'<line x1="'+x(s.step)+'" x2="'+x(s.step)+'" y1="20" y2="100" stroke="#17212b"/>'+(Number.isFinite(value)?'<circle data-teacher-dot="'+s.step+'" data-teacher-source="'+source+'" cx="'+x(s.step)+'" cy="'+y(value)+'" r="3.5" fill="#17212b"/>':'')+'</svg><p class="fine">'+esc(t('svTeacherCurveHelp',{n:config.totalSteps}))+'</p></div>';
  }
  function metrics(tr){
   if(heldMode())return heldMetrics(tr);
   const layer=tr.layers?.hybrik;if(!layer)return '';const sample=layer.samples[s.step];if(!sample)return '<p class="sv-angle-missing">'+t('svAngleMissing')+'</p>';
   const angles=sample.angles??[];
   return '<div class="sv-angle-data"><p><strong>'+t('svAngles')+'</strong></p><table><thead><tr><th>'+t('svAngleJoint')+'</th><th>'+t('svAngleValue')+'</th></tr></thead><tbody>'+angles.map(a=>'<tr><th>'+esc(jointName(a.joint))+' <small>SMPL '+a.joint+'</small></th><td>'+Number(a.degrees).toFixed(1)+'°</td></tr>').join('')+'</tbody></table><p class="fine">'+t('svAngleExplain')+'</p>'+(sample.confidenceRaw?'<details><summary>'+t('svRawConfidence')+'</summary><p>'+t('svConfidenceNote')+'</p><div class="sv-raw-confidence">'+sample.confidenceRaw.map((v,i)=>'<span>#'+i+': '+Number(v).toPrecision(5)+'</span>').join('')+'</div></details>':'')+'</div>';
  }
  function jointName(j){const names=config.jointLabels?.[j];return names?I.value(names):config.jointNames?.[j]??String(j);}
  const teacherSelect=card=>modes.length>1?'<label class="sv-teacher-mode">'+t('svTeacherMode')+'<select '+(card?'data-sv-teacher-mode':'data-sv-id="teacherMode"')+'>'+modes.map(m=>'<option value="'+esc(m.id)+'" '+(m.id===s.teacherMode?'selected':'')+'>'+esc(I.value(m.label))+'</option>').join('')+'</select></label>':'';
  function changeTeacherMode(e){stop();s.teacherMode=e.target.value;update();}
  function update(){
   if(disposed)return;resizeObserver?.disconnect();resizeObserver=null;
   if(config.loadCase&&!trajectory(selected()[0]).size){
    stop();get('cards').innerHTML='<p role="status">'+t('svDataLoading')+'</p>';const id=s.case;
    if(!loadingCases.has(id)){const pending=Promise.resolve().then(()=>config.loadCase(id)).then(()=>{loadingCases.delete(id);if(!disposed&&s.case===id){timeline();update();}}).catch(()=>{loadingCases.delete(id);if(!disposed&&s.case===id)get('cards').innerHTML='<p role="alert">'+t('svDataError')+'</p>';});loadingCases.set(id,pending);}return;
   }
   if(s.expanded&&!s.groups.includes(s.expanded))s.expanded=null;
   root.setAttribute('class','step-viewer'+(s.expanded?' sv-expanded':''));root.setAttribute('role',s.expanded?'dialog':'region');if(s.expanded)root.setAttribute('aria-modal','true');else root.removeAttribute('aria-modal');
   get('close').hidden=!s.expanded;get('close').setAttribute('style',s.expanded?'':'display:none');
   if(get('teacherMode'))get('teacherMode').value=s.teacherMode;get('layerNote').textContent=t(heldMode()?'svHeldLayers':config.allSteps?'svCurrentLayers':'svProjectionNote');
   const c=currentCase();get('range').value=s.step;get('range').setAttribute('aria-valuetext',t('svStep',{n:s.step}));get('number').textContent=t('svStep',{n:s.step})+' / '+config.totalSteps;
   get('prev').disabled=s.step===1;get('next').disabled=s.step===config.totalSteps;
   root.querySelectorAll('[data-sv-cursor]').forEach(e=>e.setAttribute('style','left:'+((s.step-1)/(config.totalSteps-1)*100)+'%'));
   get('cards').innerHTML=selected().filter(g=>!s.expanded||s.expanded===g.id).map(g=>{
    const tr=trajectory(g),bone=previous(tr.boneSteps??[],s.step),o=tr.guidance[s.step],label=g.short+' · '+name(c)+' · '+term('seed')+' '+s.seed+' · '+t('svStep',{n:s.step}),src=framePath(config,s.mode,c,g,s.seed,s.step);
    const badge=options.stepBadge?.(tr,s.step);
    const guidance=o?term('Spatial')+': '+t(o.spatial?'yes':'no')+' · '+term('Direct NRDF')+': '+t(o.direct?'yes':'no')+(o.direct?' · '+t('svInner',{n:o.inner,max:o.requested}):''):t('svNoGuidance');
    const pose=bone===undefined||!config.templates.pose?'':framePath(config,'pose',c,g,s.seed,bone),notes=defs.filter(d=>enabled(g,d)).map(d=>sourceNote(tr,d));
    const sample=tr.layers?.hybrik?.samples[previous(tr.layers.hybrik.steps,s.step)],warning=sample?.visibleShoulderHipMeanPx>30?t('svAlignmentWarning',{n:sample.visibleShoulderHipMeanPx.toFixed(1)}):'';
    return '<article class="sv-card" data-sv-group="'+esc(g.id)+'"><h3 style="border-color:'+esc(g.color)+'">'+esc(g.short)+' <small>'+esc(term('seed')+' '+s.seed)+'</small></h3><fieldset class="sv-card-layers"><legend>'+t('svLayers')+'</legend>'+defs.map(d=>toggle(d,enabled(g,d),'data-sv-layer-toggle="'+esc(d.id)+'"')).join('')+'</fieldset>'+teacherSelect(true)+'<button type="button" class="sv-image sv-expand" data-sv-expand aria-label="'+esc(t('svExpand')+' · '+label)+'"><img data-sv-frame src="'+esc(src)+'" width="'+tr.size[0]+'" height="'+tr.size[1]+'" alt="'+esc(label+' · '+(s.mode==='readout'?term('readout'):t('svComposite'))) +'" decoding="async">'+(s.mode==='composite'?defs.filter(d=>enabled(g,d)).map(d=>skeleton(config,tr,s.step,sourceNote(tr,d),d,dataMode())).join(''):'')+'<span class="sv-expand-hint">'+t('svExpand')+'</span></button><p class="sv-load" data-sv-load>'+t('svLoading')+'</p><p class="sv-bone-note">'+esc(s.mode==='readout'?t('svReadoutNote'):notes.length?notes.join(' · '):t('svBonesOff'))+'</p>'+(warning?'<p class="sv-alignment-warning">'+esc(warning)+'</p>':'')+'<p class="sv-guidance">'+esc(guidance)+'</p>'+(badge?'<p class="sv-step-badge" data-tone="'+esc(badge.tone??'neutral')+'">'+esc(badge.text)+'</p>':'')+washNotes(tr)+panel3d(tr)+metrics(tr)+'<p class="sv-links"><a href="'+esc(src)+'" target="_blank" rel="noopener">'+t('original')+'</a>'+(pose?' · <a href="'+esc(pose)+'">pose JSON</a>':'')+' · <a href="'+esc(tr.protocol)+'">protocol</a>'+'</p></article>';
   }).join('');
   for(const card of get('cards').querySelectorAll('[data-sv-group]')){
    const g=config.groups.find(g=>g.id===card.dataset.svGroup),tr=trajectory(g),img=card.querySelectorAll('[data-sv-frame]')[0],message=card.querySelectorAll('[data-sv-load]')[0],box=card.querySelectorAll('.sv-image')[0];
    img.addEventListener('load',()=>{message.textContent='';box.setAttribute('class','sv-image sv-expand sv-loaded');sizePoints(box,tr.size);});img.addEventListener('error',()=>{message.textContent=t('svImageError');box.setAttribute('class','sv-image sv-expand');});if(img.complete&&img.naturalWidth){message.textContent='';box.setAttribute('class','sv-image sv-expand sv-loaded');}
    card.querySelectorAll('[data-sv-layer-toggle]').forEach(e=>e.addEventListener('change',()=>{(s.layers[g.id]??={})[e.dataset.svLayerToggle]=e.checked;update();}));
    card.querySelectorAll('[data-sv-teacher-mode]').forEach(e=>e.addEventListener('change',changeTeacherMode));
    bind3d(card,g);
    box.addEventListener('click',()=>{if(!s.expanded){stop();s.expanded=g.id;update();get('close').focus?.();}});sizePoints(box,tr.size);
   }
   if(window.ResizeObserver){resizeObserver=new window.ResizeObserver(entries=>{for(const entry of entries){const card=Array.from(get('cards').querySelectorAll('[data-sv-group]')).find(c=>c.querySelectorAll('.sv-image')[0]===entry.target);if(card)sizePoints(entry.target,trajectory(config.groups.find(g=>g.id===card.dataset.svGroup)).size);else if(entry.target.tagName?.toLowerCase()==='canvas')redraw3d();}});get('cards').querySelectorAll('.sv-image').forEach(box=>resizeObserver.observe(box));get('cards').querySelectorAll('[data-sv-3d]').forEach(canvas=>resizeObserver.observe(canvas));}
   redraw3d();preload();
  }
  function closeExpanded(){const group=s.expanded;stop();s.expanded=null;update();const card=Array.from(get('cards').querySelectorAll('[data-sv-group]')).find(c=>c.dataset.svGroup===group);card?.querySelectorAll('[data-sv-expand]')[0]?.focus?.();}
  function setStep(n,manual=true){if(manual)stop();s.step=Math.max(1,Math.min(config.totalSteps,Math.round(Number(n)||1)));update();}
  function play(){if(timer!==null){stop();return;}if(s.step===config.totalSteps)setStep(1);get('play').textContent=t('svPause');get('play').setAttribute('aria-pressed','true');timer=window.setInterval(()=>{setStep(s.step+1,false);if(s.step===config.totalSteps)stop();},1000/s.fps);}
  root.setAttribute('class','step-viewer');root.setAttribute('tabindex','0');root.setAttribute('aria-label',t('stepViewer'));
  root.innerHTML='<div class="sv-top"><button type="button" data-sv-id="close" style="display:none">'+t('svClose')+'</button></div><p class="fine">'+t('svHelp')+'</p>'+(modes.length>1?'<p class="fine">'+t('svTeacherSchedule')+'</p>':'')+'<div class="sv-controls">'+select('case',t('image'),config.cases.map(c=>[c.id,name(c)+' · '+c.ann]),s.case)+select('seed',term('seed'),config.seeds.map(n=>[n,n]),s.seed)+select('mode',t('mode'),[['composite',t('svComposite')],['readout',term('readout')]],s.mode)+teacherSelect(false)+defs.map(d=>toggle(d,defaultOn(d),'data-sv-id="'+(d.id==='openpose'?'overlay':'layer-'+d.id)+'"')).join('')+(config.joints3d?'<label><input type="checkbox" data-sv-id="sync3d" '+(s.sync3d?'checked':'')+'> '+t('sv3dSync')+'</label>':'')+'</div>'+(config.joints3d?'<p class="fine">'+t('sv3dOrigin')+'</p>':'')+'<fieldset class="sv-picks"><legend>'+t('chooseGroups')+'</legend>'+config.groups.map(g=>'<label><input type="checkbox" data-sv-pick="'+esc(g.id)+'" '+(s.groups.includes(g.id)?'checked':'')+'> '+esc(g.short)+'</label>').join('')+'</fieldset><p data-sv-id="status" role="status">'+t('svLimit')+'</p><div class="sv-transport"><output data-sv-id="number"></output><button type="button" data-sv-id="prev" aria-label="'+t('svPrevious')+'">◀</button><button type="button" data-sv-id="play" aria-pressed="false">'+t('svPlay')+'</button><button type="button" data-sv-id="next" aria-label="'+t('svNext')+'">▶</button>'+select('speed',t('svSpeed'),[2,5,10].map(n=>[n,t('svFps',{n})]),s.fps)+'</div><label class="sv-slider" for="'+prefix+'-range">'+t('denoiseStep')+'</label><input class="sv-range" id="'+prefix+'-range" data-sv-id="range" type="range" min="1" max="'+config.totalSteps+'" step="1" value="'+s.step+'"><div data-sv-id="timeline" class="sv-timeline"></div><p class="sv-legend">'+t('svLegend')+'</p><p class="fine" data-sv-id="layerNote">'+t(config.allSteps?'svCurrentLayers':'svProjectionNote')+'</p><div data-sv-id="cards" class="sv-cards"></div>';
  get('teacherMode')?.addEventListener('change',changeTeacherMode);
  get('sync3d')?.addEventListener('change',e=>{stop();
   if(e.target.checked){const g=selected().find(g=>g.id===s.expanded)??selected()[0];s.view3d={...view3d(g)};}
   else for(const g of config.groups)s.views3d[g.id]={...s.view3d};
   s.sync3d=e.target.checked;redraw3d();
  });
  get('range').addEventListener('input',e=>setStep(e.target.value));get('prev').addEventListener('click',()=>setStep(s.step-1));get('next').addEventListener('click',()=>setStep(s.step+1));get('play').addEventListener('click',play);get('close').addEventListener('click',closeExpanded);
  get('speed').addEventListener('change',e=>{const running=timer!==null;stop();s.fps=Number(e.target.value);if(running)play();});
  for(const key of ['case','seed','mode'])get(key).addEventListener('change',e=>{stop();s[key]=key==='seed'?Number(e.target.value):e.target.value;timeline();update();});
  for(const d of defs)get(d.id==='openpose'?'overlay':'layer-'+d.id).addEventListener('change',e=>{if(d.id==='openpose')s.overlay=e.target.checked;else s.layerDefaults[d.id]=e.target.checked;for(const v of Object.values(s.layers))delete v[d.id];update();});
  root.querySelectorAll('[data-sv-pick]').forEach(e=>e.addEventListener('change',()=>{const ids=Array.from(root.querySelectorAll('[data-sv-pick]')).filter(b=>b.checked).map(b=>b.dataset.svPick);if(ids.length<2||ids.length>6){e.checked=!e.checked;get('status').textContent=t('svLimit');return;}stop();s.groups=ids;get('status').textContent=ids.length+' / 6';timeline();update();}));
  const keyboard=e=>{
   if(e.key==='Escape'&&s.expanded){e.preventDefault();closeExpanded();return;}
   if(s.expanded&&e.key==='Tab'){const all=['button','input','select','a','summary','canvas'].flatMap(tag=>Array.from(root.querySelectorAll(tag))).filter(x=>!x.disabled&&!x.hidden&&x.getAttribute('style')!=='display:none');const order=all.sort((a,b)=>a.compareDocumentPosition?(a.compareDocumentPosition(b)&2?1:-1):0),first=order[0],last=order.at(-1);if(e.shiftKey&&e.target===first){e.preventDefault();last?.focus?.();}else if(!e.shiftKey&&e.target===last){e.preventDefault();first?.focus?.();}return;}
   if(String(e.target.tagName).toLowerCase()==='canvas')return;
   if(String(e.target.tagName).toLowerCase()==='select')return;const n={ArrowLeft:s.step-1,ArrowRight:s.step+1,Home:1,End:config.totalSteps}[e.key];if(n!==undefined){e.preventDefault();setStep(n);}
  };
  root.addEventListener('keydown',keyboard);
  timeline();update();return {state:s,setStep,get playing(){return timer!==null;},get cachedImages(){return cache.size;},destroy(){stop();disposed=true;resizeObserver?.disconnect();root.removeEventListener?.('keydown',keyboard);if(preloadTimer!==null)window.clearTimeout(preloadTimer);for(const img of cache.values())img.removeAttribute('src');cache.clear();root.setAttribute('class','step-viewer');root.removeAttribute('aria-modal');}};
 }
 window.StepViewer={mount,previous,framePath,skeleton,layerData,sizePoints,geometry3d,project3d,draw3d,fit3d,teacherRecord,record3d};
})();
