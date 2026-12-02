'use strict';
(() => {
  const T = (zh, en, de) => ({zh, en, de});
  const title = T('拼接目标与整身 NRDF 投影', 'Stitched targets and whole-body NRDF projection', 'Zusammengesetzte Ziele und NRDF-Ganzkörperprojektion');
  const question = T(
    'Spatial 补图的表现主要取决于怎样构建目标，还是何时重算目标？',
    'Does Spatial outpainting depend more on how the target is built or on when it is recomputed?',
    'Hängt Spatial-Outpainting stärker von der Zielkonstruktion oder vom Zeitpunkt der Neuberechnung ab?');
  const conclusion = T(
    '在这六张终图中，拼接与整身投影几乎无差别；固定还是重算目标是决定性因素。',
    'Across these six matched samples, stitching and whole-body projection made little difference. Fixing or recomputing the target was decisive.',
    'In diesen sechs gepaarten Beispielen machte die Zielkonstruktion kaum einen Unterschied. Entscheidend war, ob das Ziel fest blieb oder neu berechnet wurde.');

  window.PROJECTION_SPEC = {
    title, question, conclusion,
    groups: {
      B0: T('原始 SDXL，无引导', 'Original SDXL, unguided', 'Ursprüngliches SDXL ohne Guidance'),
      T4a: T('第 0 步固定，拼接骨架', 'Step-0 fixed, stitched skeleton', 'Seit Schritt 0 fest, zusammengesetztes Skelett'),
      T4p: T('第 0 步固定，整身 NRDF 投影', 'Step-0 fixed, whole-body NRDF projection', 'Seit Schritt 0 fest, NRDF-Ganzkörperprojektion'),
      H3: T('每 5 步重算，拼接骨架', 'Recomputed every 5 steps, stitched skeleton', 'Alle 5 Schritte neu berechnet, zusammengesetztes Skelett'),
      H3p: T('每 5 步重算，整身 NRDF 投影', 'Recomputed every 5 steps, whole-body NRDF projection', 'Alle 5 Schritte neu berechnet, NRDF-Ganzkörperprojektion'),
      C4: T('第 5–50 步逐步重算，整身投影（旧批次）', 'Whole-body projection recomputed at every step from 5 to 50 (earlier batch)', 'Ganzkörperprojektion in jedem Schritt von 5 bis 50 neu berechnet (früherer Durchlauf)')
    },
    fields: [
      {id: 'final_mask_error_diag', digits: 4, unit: '', definition: T(
        '遮挡框内匹配的 OpenPose 关节平均像素误差，除以遮挡框对角线',
        'Mean pixel error of matched OpenPose joints inside the mask, divided by the mask diagonal',
        'Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske, geteilt durch die Maskendiagonale')},
      {id: 'hybrik_final_to_fixed_target_deg', digits: 1, unit: '°', definition: T(
        '终图 HybrIK 遮挡骨段与同一固定老师目标之间的平均三维方向角差',
        'Mean 3D angular difference between occluded bone directions estimated by HybrIK on the final image and the common fixed teacher target',
        'Mittlere 3D-Winkelabweichung zwischen den mit HybrIK im Endbild geschätzten verdeckten Knochenrichtungen und dem gemeinsamen festen Teacher-Ziel')}
    ]
  };

  window.PROJECTION_TEXT = {
    models: T('模型与分组', 'Models and groups', 'Modelle und Gruppen'),
    input: T('黑框输入图或当前预览', 'Black-masked input or current preview', 'Schwarz maskiertes Eingabebild oder aktuelle Vorschau'),
    output: T('投影成 OpenPose 18', 'Project to OpenPose 18', 'Projektion auf OpenPose 18'),
    target: T('目标构建', 'Target construction', 'Zielkonstruktion'),
    stitched: T('拼接骨架', 'Stitched skeleton', 'Zusammengesetztes Skelett'),
    projected: T('整身投影', 'Whole-body projection', 'Ganzkörperprojektion'),
    fixed: T('第 0 步固定', 'Fixed at step 0', 'In Schritt 0 fixiert'),
    moving: T('每 5 步重算', 'Recomputed every 5 steps', 'Alle 5 Schritte neu berechnet'),
    stitchModel: T(
      '可见关节沿用 HybrIK 的二维读数。遮挡肢体沿老师投影给出的骨段方向，按骨长比例接到可见骨架上。',
      'Keep HybrIK’s 2D estimates for visible joints. Attach the occluded limb to the visible skeleton using the projected teacher’s bone directions and proportional bone lengths.',
      'Die sichtbaren Gelenke übernehmen die 2D-Schätzungen von HybrIK. Die verdeckte Gliedmaße wird entlang der projizierten Knochenrichtungen des Teachers mit proportionalen Knochenlängen angesetzt.'),
    projectModel: T(
      '直接把 NRDF 老师的整身三维姿态投影为 OpenPose 18 关节，整张骨架作为 Spatial 目标。',
      'Project the NRDF teacher’s whole-body 3D pose to 18 OpenPose joints and use the entire skeleton as the Spatial target.',
      'Die vollständige 3D-Pose des NRDF-Teachers wird auf 18 OpenPose-Gelenke projiziert. Das ganze Skelett dient als Spatial-Ziel.'),
    setup: T(
      '固定组在第 0 步读黑框输入图一次。重算组在第 5、10、…、50 步读当前预览。四组都在这些步做 Spatial 更新，只改遮挡框内的 latent。B0 是无引导 SDXL，C4 是旧剂量批次的逐步重算对照。',
      'The fixed groups read the black-masked input once at step 0. The recomputed groups read the current preview at steps 5, 10, …, 50. All four groups apply Spatial updates at those steps, modifying the latent inside the mask. B0 is unguided SDXL. C4 is the earlier dose-study control with recomputation at every guidance step.',
      'Die festen Gruppen lesen in Schritt 0 einmal das schwarz maskierte Eingabebild. Die anderen Gruppen lesen in den Schritten 5, 10, …, 50 die aktuelle Vorschau. Alle vier Gruppen wenden in diesen Schritten Spatial an und ändern den Latent in der Maske. B0 ist SDXL ohne Guidance. C4 stammt aus der früheren Dosisstudie und berechnet das Ziel bei jedem Guidance-Schritt neu.'),
    finalOverview: T('最终图总览', 'Final-image overview', 'Übersicht der Endbilder'),
    finalNote: T('每格显示遮挡框，点击看完整终图。', 'Each cell shows the masked crop. Click to open the full final image.', 'Jede Zelle zeigt den Maskenausschnitt. Ein Klick öffnet das vollständige Endbild.'),
    conclusion: T('结论', 'Conclusion', 'Fazit'),
    visualFixed: T('T4p 和 T4a 的六张终图几乎一样。', 'T4p and T4a look nearly identical across all six final images.', 'Die sechs Endbilder von T4p und T4a sehen fast gleich aus.'),
    visualMoving: T(
      'H3p 和 H3 也很接近。棒球 seed 100 都有碎屑，H3p 多一个白球；seed 101 都伸臂拿球。',
      'H3p and H3 also look similar. Both have debris in baseball seed 100, with an extra white ball in H3p. In seed 101, both reach out to take the ball.',
      'H3p und H3 sehen ebenfalls ähnlich aus. Beim Baseball mit Seed 100 zeigen beide Bildfragmente, H3p zusätzlich einen weißen Ball. Mit Seed 101 greifen beide nach dem Ball.'),
    visualC4: T(
      'C4 伪影最多。棒球出现画框或招牌，网球出现彩条和手套，女子网球出现紫色涂抹。',
      'C4 shows the most artifacts, including a frame or sign in baseball, colored stripes and a glove in tennis, and a purple smear in women’s tennis.',
      'C4 zeigt die meisten Artefakte. Beim Baseball erscheint ein Rahmen oder Schild, beim Tennis farbige Streifen und ein Handschuh, beim Damentennis eine violette Schmierfläche.'),
    metrics: T('关键指标', 'Key metrics', 'Wichtige Kennzahlen'),
    metricNote: T(
      '去掉俯拍网球 430225，保留棒球和女子网球的两个 seed（每组 n=4）。C4 的角差未按共同固定目标评估，以 — 表示。',
      'The means use both seeds for baseball and women’s tennis (n=4 per group), excluding overhead tennis 430225. The dash marks the unmeasured C4 angle to the common fixed target.',
      'Die Mittelwerte verwenden beide Seeds für Baseball und Damentennis (n=4 je Gruppe). Tennis 430225 aus der Draufsicht bleibt außen vor. Der Strich kennzeichnet den nicht gemessenen C4-Winkel zum gemeinsamen festen Ziel.'),
    raw: T('数据表', 'Data tables', 'Datentabellen'),
    figures: T('GIF、逐步查看与目标叠图', 'GIFs, step viewer and target overlays', 'GIFs, Schrittansicht und Zielüberlagerungen'),
    gifs: T('GIF 对比', 'GIF comparison', 'GIF-Vergleich'),
    full: T('完整过程', 'Full trajectory', 'Vollständiger Verlauf'),
    teacherGif: T('NRDF 老师', 'NRDF teacher', 'NRDF-Teacher'),
    middle: T('第 40–60 步', 'Steps 40–60', 'Schritte 40–60'),
    viewer: T('逐步查看', 'Step viewer', 'Schrittansicht'),
    viewerNote: T(
      'C4 的部分骨骼只在采样步有记录，查看器会标明所显示骨骼的来源步。',
      'Some C4 skeletons were saved only at sampled steps. The viewer shows the source step for the displayed skeleton.',
      'Einige C4-Skelette wurden nur in ausgewählten Schritten gespeichert. Die Schrittansicht zeigt den jeweiligen Ursprungsschritt an.'),
    teacherLayer: T('预览的 NRDF 老师', 'NRDF teacher from the preview', 'NRDF-Teacher aus der Vorschau'),
    overlay: T('第 0 步目标叠图', 'Step-0 target overlays', 'Zielüberlagerungen aus Schritt 0'),
    overlayNote: T(
      '两 seed 的第 0 步目标相同，每张输入图显示一幅叠图。青色为拼接，橙色为整身投影，白色为重合像素。CSV 中对应关节的距离中位数约为 6–11 px（按原图像素计）。',
      'Both seeds share the same step-0 targets, so each input has one overlay. Cyan marks stitching, orange marks whole-body projection, and white marks overlap. In the CSV, median matched-joint distances are about 6–11 px in the original image.',
      'Beide Seeds haben dieselben Ziele in Schritt 0, daher gibt es je Eingabebild eine Überlagerung. Cyan zeigt die zusammengesetzte Variante, Orange die Ganzkörperprojektion und Weiß die Überlappung. Die medianen Abstände zugeordneter Gelenke in der CSV betragen im Originalbild etwa 6–11 px.'),
    median: T('关节差中位数', 'Median joint distance', 'Medianer Gelenkabstand'),
    notes: T('批次与异常', 'Batches and exceptions', 'Durchläufe und Besonderheiten'),
    stations: T(
      'T4p、H3p 在 ws2 新跑。B0、T4a、H3 是 ws1 数据，复用 1124 批次的 reference_*；逐步图与 GIF 来自原始批次。',
      'T4p and H3p were run on ws2. B0, T4a and H3 reuse ws1 data from the 1124 batch’s reference_* folders. Step images and GIFs come from the original batches.',
      'T4p und H3p wurden auf ws2 ausgeführt. B0, T4a und H3 verwenden ws1-Daten aus den reference_*-Ordnern des 1124-Durchlaufs. Schrittbilder und GIFs stammen aus den ursprünglichen Durchläufen.'),
    older: T(
      'C4 来自较早的 ws2 剂量批次（stage2，第 5–50 步逐步重算和引导），只作跨批次对照。',
      'C4 comes from the earlier ws2 dose study (stage 2, recomputation and guidance at every step from 5 to 50) and serves as a cross-batch control.',
      'C4 stammt aus der früheren ws2-Dosisstudie (Stage 2, Neuberechnung und Guidance in jedem Schritt von 5 bis 50) und dient als Vergleich über Durchläufe hinweg.')
  };
})();
