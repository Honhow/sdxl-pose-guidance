'use strict';
(() => {
  const T = (zh, en, de) => ({zh, en, de});
  const title = T('换老师做固定目标', 'Alternative teachers for fixed targets', 'Andere Teacher für feste Ziele');
  const question = T(
    '基准测试里更准的老师，换进 T4a 后能让生成更好吗？',
    'Do teachers that score better in the benchmark produce better images in T4a?',
    'Erzeugen Teacher mit besseren Benchmark-Ergebnissen in T4a bessere Bilder?');
  const conclusion = T(
    'T4r 的终图和姿态指标最好。T4m 在基准中最准，但会继承 B0 的姿态错误。HuMR 和 DPoser-X 的众数目标偏离原图，生成也没有跟上。',
    'T4r gives the best final images and pose metrics. T4m leads the benchmark but inherits pose errors from B0. HuMR and DPoser-X give offset targets that the generated poses follow poorly.',
    'T4r liefert die besten Endbilder und Pose-Kennzahlen. T4m führt im Benchmark, übernimmt aber Posefehler von B0. Die Ziele von HuMR und DPoser-X weichen vom Original ab, und die erzeugten Posen folgen ihnen nur schlecht.');
  const groups = {
    B0: T('原始 SDXL，无姿态引导。', 'Original SDXL without pose guidance.', 'Ursprüngliches SDXL ohne Pose-Guidance.'),
    T4a: T('黑框输入图由 HybrIK 读取，再经 NRDF 得到固定目标。', 'HybrIK reads the black-masked input, then NRDF produces the fixed target.', 'HybrIK liest das schwarz maskierte Eingabebild, anschließend liefert NRDF das feste Ziel.'),
    T4r: T('直接用黑框输入图上的 HybrIK 原始读数，不经 NRDF。', 'Use the raw HybrIK estimate from the black-masked input, bypassing NRDF.', 'Die HybrIK-Rohschätzung aus dem schwarz maskierten Eingabebild geht direkt in das Ziel ein.'),
    T4m: T('以两 seed 的 B0 终图的原始 HybrIK 读数取遮挡骨段方向的圆中位，沿用 input 骨长，生成两 seed 共用的目标。', 'Build a shared target for both seeds using the circular median of each occluded bone direction from the two raw B0 final-image HybrIK estimates and the input bone lengths.', 'Beide Seeds nutzen dasselbe Ziel aus der zirkulären Medianrichtung jedes verdeckten Knochens in den zwei B0-Rohschätzungen von HybrIK und den Knochenlängen der Eingabe.'),
    T4h: T('在黑框输入图上以整张画布为人框，取 HuMR 的零潜变量众数假设，不经 NRDF。', 'Run HuMR on the black-masked input with the full canvas as the person box and use its zero-latent mode directly.', 'HuMR liest das schwarz maskierte Eingabebild mit der gesamten Bildfläche als Personenbox. Die Hypothese mit Null-Latent dient direkt als Modus.'),
    T4d: T('从黑框输入图出发，用 DPoser-X 采样 10 个补全，取遮挡关节旋转距离最居中的样本（medoid），不经 NRDF。', 'Use the medoid of ten DPoser-X completions from the black-masked input, selecting the sample with the smallest total occluded-joint rotation distance.', 'Von zehn DPoser-X-Ergänzungen des schwarz maskierten Eingabebilds dient die Stichprobe mit dem kleinsten Gesamtabstand der Rotationen an verdeckten Gelenken direkt als Medoid.')
  };
  const fields = [
    {id: 'final_mask_error_diag', digits: 4, unit: '', better: 'lower', definition: T(
      '遮挡框内匹配的 OpenPose 关节相对原图的平均像素误差，除以框对角线',
      'Mean pixel error of matched OpenPose joints inside the mask against the source image, divided by the mask diagonal',
      'Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske gegenüber dem Original, geteilt durch die Maskendiagonale')},
    {id: 'hybrik_final_to_fixed_target_deg', digits: 1, unit: '°', better: 'none', definition: T(
      '实际终图 HybrIK 与本组固定目标的遮挡骨段方向角差（二维）',
      '2D angular error of occluded bone directions between HybrIK on the actual final image and the group’s fixed target',
      '2D-Winkelfehler der verdeckten Knochenrichtungen zwischen HybrIK im tatsächlichen Endbild und dem festen Ziel der Gruppe')},
    {id: 'closer_fraction', digits: 3, unit: '', better: 'higher', definition: T(
      '下一检查点比上一检查点更接近上一检查点老师的比例',
      'Fraction of checkpoint transitions that move closer to the previous checkpoint’s teacher',
      'Anteil der Übergänge zwischen Prüfpunkten, die sich dem Teacher des vorherigen Prüfpunkts annähern')},
    {id: 'gap_to_previous_teacher_deg', digits: 1, unit: '°', better: 'lower', definition: T(
      '检查点的 HybrIK 姿态到上一检查点老师的平均关节角距',
      'Mean joint rotation distance from the HybrIK pose at a checkpoint to the previous checkpoint’s teacher',
      'Mittlerer Gelenkrotationsabstand von der HybrIK-Pose an einem Prüfpunkt zum Teacher des vorherigen Prüfpunkts')},
    {id: 'wall_minutes', digits: 1, unit: ' min', better: 'none', definition: T(
      '单条轨迹耗时', 'Elapsed time per trajectory', 'Laufzeit pro Trajektorie')}
  ];
  window.TARGETS_SPEC = {title, question, conclusion, groups, fields};
  window.TARGETS_TEXT = {
    why: T('为什么做', 'Why run this experiment?', 'Warum dieser Versuch?'),
    benchmark: T(
      '在 40 个带人工标注的全挡实例中，input 的 HybrIK 原始读数的遮挡骨段方向误差中位数为 7.1°，经 NRDF 后升至 10.8°。两 seed 的 b0_final 原始读数取圆中位后，误差为 6.7°。HuMR 众数为 9.7°，DPoser-X 众数为 21.0°。这里逐一换入 T4a，比较生成结果。',
      'On 40 fully occluded cases with human annotations, median bone direction errors were 7.1° for raw input HybrIK, 10.8° after NRDF, 6.7° for the circular median of two raw b0_final estimates, 9.7° for the HuMR mode and 21.0° for the DPoser-X mode. This experiment tests each alternative in T4a.',
      'Für 40 manuell annotierte Fälle mit vollständig verdeckter Gliedmaße lagen die medianen Knochenrichtungsfehler bei 7,1° für HybrIK-Rohschätzungen aus der Eingabe, 10,8° nach NRDF, 6,7° für den zirkulären Median zweier b0_final-Rohschätzungen, 9,7° für den HuMR-Modus und 21,0° für den DPoser-X-Modus. Dieser Versuch prüft jede Alternative in T4a.'),
    benchmarkLink: T('老师基准测试', 'Pose teacher benchmark', 'Benchmark für Pose-Teacher'),
    models: T('模型介绍', 'Models', 'Modelle'),
    group: T('组别', 'Group', 'Gruppe'),
    source: T('第 0 步目标来源', 'Step-0 target source', 'Zielquelle in Schritt 0'),
    station: T('工作站', 'Workstation', 'Workstation'),
    setup: T(
      '四个新目标都在第 0 步接到 T4a 的可见骨架上。沿用 T4a 的设置，第 5、10、…、50 步用 RMS 1/s 做 Spatial，只更新遮挡框内的 latent，无 Direct。',
      'All four new targets are stitched to T4a’s visible skeleton at step 0. The T4a setup applies Spatial with RMS 1/s at steps 5, 10, …, 50, with latent updates inside the mask and no Direct guidance.',
      'Alle vier neuen Ziele werden in Schritt 0 an das sichtbare T4a-Skelett angesetzt. Wie bei T4a greift Spatial mit RMS 1/s in den Schritten 5, 10, …, 50 ein und ändert das Latent innerhalb der Maske. Direct-Guidance entfällt.'),
    check: T('第 0 步老师核对图', 'Step-0 teacher check', 'Teacher-Kontrollbild aus Schritt 0'),
    finalOverview: T('最终图总览', 'Final-image overview', 'Übersicht der Endbilder'),
    finalNote: T('每格显示遮挡框，点击看完整终图。', 'Each cell shows the masked crop. Click to open the full final image.', 'Jede Zelle zeigt den Maskenausschnitt. Ein Klick öffnet das vollständige Endbild.'),
    conclusion: T('结论', 'Conclusion', 'Fazit'),
    best: T(
      'T4r 的画面和姿态指标最好。最终误差为 0.0215（T4a 为 0.0265），终图到自身目标的角差为 7.1°（T4a 为 28.2°），closer 最高。俯拍网球中，T4r 跟随了自己的目标、手臂偏平；T4a 的目标被 NRDF 拉成水平，但生成没跟随，画出的撑地手臂反而更像原图。棒球 s100 多一只手套，女子网球 s101 手里多一把球拍。女子网球框内手臂在各组都偏红。',
      'T4r gives the best images and pose metrics. Its final error is 0.0215 (T4a: 0.0265), its final-image angle to its own target is 7.1° (T4a: 28.2°), and it has the highest closer fraction. In overhead tennis, T4r followed its own target and drew a flatter arm. NRDF made T4a’s target horizontal, but the generated arm braced against the ground and looked closer to the original. Baseball s100 has an extra glove, women’s tennis s101 has an extra racket in the hand, and all groups show a reddish arm inside the mask in women’s tennis.',
      'T4r liefert die besten Bilder und Pose-Kennzahlen. Der Endfehler liegt bei 0,0215 (T4a: 0,0265), der Winkel des Endbilds zum eigenen Ziel bei 7,1° (T4a: 28,2°). Auch der closer-Anteil ist am höchsten. Beim Tennis aus der Draufsicht folgte T4r seinem Ziel und zeichnete den Arm flacher. NRDF richtete das Ziel von T4a waagerecht aus, doch der erzeugte Arm stützte sich am Boden ab und ähnelte dem Original stärker. Baseball s100 zeigt einen zusätzlichen Handschuh, Damentennis s101 einen zusätzlichen Schläger in der Hand. Beim Damentennis ist der Arm in der Maske bei allen Gruppen rötlich.'),
    median: T(
      'T4m 在基准里最准，在这里不及 T4r。棒球的 B0 没有伸臂，圆中位目标也折回胸前。俯拍网球 s101 多了白色物体和签名字样。',
      'T4m leads the benchmark and trails T4r here. B0 fails to extend the baseball arm, so the median target folds back toward the chest. Overhead tennis s101 adds a white object and signature-like lettering.',
      'T4m führt im Benchmark und liegt hier hinter T4r. B0 streckt den Baseballarm nicht aus, sodass auch das Medianzielskelett den Arm zur Brust zurückführt. Tennis aus der Draufsicht zeigt bei s101 ein weißes Objekt und einen schriftzugartigen Abdruck.'),
    hypotheses: T(
      'HuMR 和 DPoser-X 众数作目标更差，最终误差分别为 0.0322 和 0.0299。目标本身偏，生成也跟不上。日志给出的到目标角差为 52.6° 和 79.6°，取自第 100 步预览读数。实际终图的角差分别为 52.5° 和 79.6°。',
      'Using the HuMR and DPoser-X modes worsens final error to 0.0322 and 0.0299, respectively. The targets are off and the generations follow them poorly. The logged angles of 52.6° and 79.6° come from the step-100 preview estimates. The actual final-image angles are 52.5° and 79.6°.',
      'Die Modi von HuMR und DPoser-X verschlechtern den Endfehler auf 0,0322 bzw. 0,0299. Die Ziele liegen daneben und die generierten Posen folgen ihnen nur schlecht. Die protokollierten Zielwinkel von 52,6° und 79,6° stammen aus der Vorschau bei Schritt 100. Die tatsächlichen Endbilder liegen bei 52,5° bzw. 79,6°.'),
    implication: T(
      '固定目标流程去掉 NRDF。b0_final 只在 B0 本身把姿态画对时可用。',
      'Drop NRDF from the fixed-target pipeline. Use b0_final only when B0 itself generates the correct pose.',
      'NRDF bei der Erstellung fester Ziele weglassen. b0_final nur verwenden, wenn B0 selbst die richtige Pose erzeugt.'),
    metrics: T('关键指标', 'Key metrics', 'Wichtige Kennzahlen'),
    all: T('全部三图', 'All three images', 'Alle drei Bilder'),
    withoutTennis: T('去网球 430225', 'Excluding overhead tennis 430225', 'Ohne Tennis 430225 aus der Draufsicht'),
    metricNote: T(
      '按轨迹等权平均。全部每组 6 条，去俯拍网球每组 4 条。俯拍网球缺原图骨架，因此两张表的最终误差均为 4 条有效轨迹。',
      'Means weight trajectories equally. There are six per group overall and four after excluding overhead tennis. The original tennis skeleton is unavailable, so the final error uses four valid trajectories in both tables.',
      'Alle Trajektorien gehen gleich gewichtet ein. Insgesamt gibt es sechs je Gruppe, ohne Tennis aus der Draufsicht vier. Für dieses Tennisbild fehlt das Originalskelett, daher beruht der Endfehler in beiden Tabellen auf vier gültigen Trajektorien.'),
    differences: T('目标最大关节差（px）', 'Maximum target joint distances (px)', 'Maximale Gelenkabstände der Ziele (px)'),
    differencesNote: T(
      'CSV 以 T4a 固定目标为参照。表中同时给出以未遮挡原图骨架为参照的复算值。四种目标在两 seed 一致，故每张图各列一次。— 表示原图骨架缺失。',
      'The CSV uses the T4a fixed target as its reference. The table also gives distances recalculated against the unmasked source skeleton. The four targets are identical across seeds, so each image is listed once. A dash marks an unavailable source skeleton.',
      'Die CSV verwendet das feste T4a-Ziel als Referenz. Die Tabelle zeigt auch die neu berechneten Abstände zum unmaskierten Originalskelett. Die vier Ziele sind für beide Seeds identisch, daher steht jedes Bild einmal in der Tabelle. Ein Strich kennzeichnet ein fehlendes Originalskelett.'),
    toT4a: T('对 T4a 目标', 'Against T4a target', 'Gegenüber dem T4a-Ziel'),
    toSource: T('对原图骨架', 'Against source skeleton', 'Gegenüber dem Originalskelett'),
    raw: T('原始数据表', 'Source tables', 'Quelldaten'),
    figures: T('GIF 与逐步查看', 'GIFs and step viewer', 'GIFs und Schrittansicht'),
    gifs: T('新组完整过程对比', 'Full comparison of new runs', 'Vollständiger Vergleich der neuen Läufe'),
    viewer: T('逐步查看', 'Step viewer', 'Schrittansicht'),
    viewerNote: T(
      '六组可同步查看第 1–100 步。绿色固定目标是引导用的二维骨架。三维面板的红色为当前预览的 NRDF 读数。',
      'Compare all six groups at steps 1–100. The green layer is the fixed 2D target used for guidance. Red in the 3D panel shows the NRDF estimate from the current preview.',
      'Alle sechs Gruppen lassen sich in den Schritten 1–100 synchron vergleichen. Grün zeigt das feste 2D-Ziel der Guidance. Rot in der 3D-Ansicht zeigt die NRDF-Schätzung aus der aktuellen Vorschau.'),
    teacherLayer: T('预览的 NRDF 老师', 'NRDF teacher from the preview', 'NRDF-Teacher aus der Vorschau'),
    fixed: T('固定目标', 'Fixed target', 'Festes Ziel'),
    notes: T('批次与异常', 'Batches and exceptions', 'Durchläufe und Besonderheiten'),
    stations: T(
      'T4r、T4m、T4h、T4d 在 ws2 新跑。B0、T4a 为 ws1 数据，终图复用 1124 批次的 reference_b0 和 reference_t4a，逐步媒体来自原始批次。',
      'T4r, T4m, T4h and T4d ran on ws2. The ws1 controls B0 and T4a use final images from the 1124 batch’s reference_b0 and reference_t4a folders and step media from their original batches.',
      'T4r, T4m, T4h und T4d liefen auf ws2. Für die ws1-Referenzen B0 und T4a stammen die Endbilder aus reference_b0 und reference_t4a des 1124-Durchlaufs und die Schrittmedien aus den ursprünglichen Durchläufen.'),
    comparability: T(
      '到自身目标的角差衡量各组对其目标的跟随程度。B0 仅作相对 T4a 目标的评估。与原图的接近程度看最终误差。',
      'The angle to each group’s own target measures how closely it follows that target. B0 is scored against the T4a target for reference. Final error measures resemblance to the source pose.',
      'Der Winkel zum eigenen Ziel misst, wie gut die jeweilige Gruppe ihrem Ziel folgt. B0 wird zur Einordnung gegen das T4a-Ziel bewertet. Der Endfehler misst die Nähe zur Pose im Original.')
  };
})();
