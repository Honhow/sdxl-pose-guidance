'use strict';
(() => {
  const T = (zh, en, de) => ({zh, en, de});
  const findings = [
    T('T4r 的目标最稳定，三张图对 COCO 真值的角差都在约 9–11°，是唯一在三张图上一直准的组。',
      'T4r has the most consistent targets. Its errors against COCO ground truth are about 9–11° across all three images, the only group with consistently low errors.',
      'T4r liefert die beständigsten Ziele. Die Winkelabweichung von der COCO-Referenz liegt bei allen drei Bildern bei rund 9–11°. Nur diese Gruppe bleibt bei allen drei Bildern so nah an der Referenz.'),
    T('NRDF 把手臂推向水平伸展。俯拍网球的固定 NRDF 目标误差为 27–39°（T4r 为 11°）。棒球真值本来就接近水平，NRDF 的这一倾向有帮助。网球生成跟随被拉平的目标时，T4mn1 和 T4mn2 在 s100 多画黄色球筒，T4mn1、T4mn2 和 T4min1 在 s101 把手臂画成黄色布料。',
      'NRDF pushes the arm toward horizontal extension. Fixed NRDF targets on overhead tennis are 27–39° off (T4r: 11°). This tendency helps in baseball, where the annotated arm is nearly horizontal. In overhead tennis, T4mn1 and T4mn2 add a yellow ball tube in s100. T4mn1, T4mn2 and T4min1 render the arm as yellow fabric along the flattened target in s101.',
      'NRDF verschiebt den Arm in Richtung einer waagerechten Streckung. Beim Tennis aus der Draufsicht weichen die festen NRDF-Ziele um 27–39° ab (T4r: 11°). Beim Baseball hilft diese Tendenz, da der annotierte Arm nahezu waagerecht ist. Beim Tennis aus der Draufsicht fügen T4mn1 und T4mn2 in s100 eine gelbe Balldose hinzu. T4mn1, T4mn2 und T4min1 zeichnen den Arm in s101 als gelben Stoff entlang des abgeflachten Ziels.'),
    T('B0 终图能否当老师取决于 B0 有没有画对。棒球的 B0 没有伸臂，T4m 的目标误差为 81°，T4mn1 为 89°。T4mi 的网球目标最准（2–6°），在棒球上则被 B0 带偏。',
      'A B0 final image is useful as a teacher when B0 gets the pose right. B0 fails to extend the baseball arm, leaving target errors of 81° for T4m and 89° for T4mn1. T4mi has the most accurate overhead-tennis targets (2–6°) and inherits a bias from B0 in baseball.',
      'Das B0-Endbild eignet sich als Teacher, wenn B0 die Pose korrekt erzeugt. Beim Baseball streckt B0 den Arm nicht aus. Der Zielfehler beträgt 81° für T4m und 89° für T4mn1. T4mi erzielt beim Tennis aus der Draufsicht die genauesten Ziele (2–6°), übernimmt beim Baseball aber einen Posefehler von B0.'),
    T('T4min2 的最终误差最低（0.0176，n=4，仅棒球和女子网球），但俯拍网球 s101 也画平了。H3m5 与 H3 的最终误差同样高（0.0506 / 0.0498），两组在棒球 s100 都没伸臂，H3m5 的两个网球 seed 画面干净。俯拍网球的终图 OpenPose 角度不可靠，只作参考。',
      'T4min2 has the lowest final error (0.0176, n=4, baseball and women’s tennis only). It also flattens the arm in overhead tennis s101. H3m5 and H3 have similarly high final errors (0.0506 / 0.0498). Both miss the arm extension in baseball s100, while H3m5 produces clean overhead-tennis images for both seeds. Final-image OpenPose angles for overhead tennis are unreliable and shown for reference.',
      'T4min2 hat den kleinsten Endfehler (0,0176, n=4, nur Baseball und Damentennis). Beim Tennis aus der Draufsicht zeichnet auch T4min2 den Arm in s101 flach. H3m5 und H3 haben ähnlich hohe Endfehler (0,0506 / 0,0498). Beide verfehlen in Baseball s100 den ausgestreckten Arm. H3m5 erzeugt bei beiden Seeds saubere Tennisbilder aus der Draufsicht. Die OpenPose-Winkel der Tennis-Endbilder aus der Draufsicht sind unzuverlässig und dienen zur Orientierung.')
  ];
  const source = {
    none: T('—', '—', '—'),
    input: T('黑框输入图', 'Black-masked input', 'Schwarz maskierte Eingabe'),
    twoB0: T('两 seed 的 B0 终图', 'B0 final images from both seeds', 'B0-Endbilder beider Seeds'),
    seedB0: T('本 seed 的 B0 终图 + 黑框输入图', 'Same-seed B0 final image + black-masked input', 'B0-Endbild desselben Seeds + schwarz maskierte Eingabe'),
    preview: T('引导步的当前预览', 'Current preview at each guidance step', 'Aktuelle Vorschau im jeweiligen Guidance-Schritt'),
    five: T('每步读取当前预览，组合最近 5 次', 'Read each preview and combine the latest five estimates', 'Vorschau in jedem Schritt lesen und die letzten fünf Schätzungen kombinieren')
  };
  const scope = {
    none: source.none,
    shared: T('两 seed 共用', 'Shared across seeds', 'Für beide Seeds gemeinsam'),
    separate: T('各 seed 独立', 'Separate for each seed', 'Für jeden Seed separat')
  };
  const order = {
    none: source.none,
    nrdf: T('HybrIK → NRDF', 'HybrIK → NRDF', 'HybrIK → NRDF'),
    raw: T('原始 HybrIK，不用 NRDF', 'Raw HybrIK without NRDF', 'HybrIK-Rohschätzung ohne NRDF'),
    circular: T('二维圆中位，不用 NRDF', '2D circular median without NRDF', 'Zirkulärer 2D-Median ohne NRDF'),
    nrdfFirst: T('各自 NRDF → 二维圆中位', 'NRDF for each estimate → 2D circular median', 'NRDF je Schätzung → zirkulärer 2D-Median'),
    midpointFirst: T('三维测地中点 → NRDF', '3D geodesic midpoint → NRDF', 'Geodätischer 3D-Mittelpunkt → NRDF'),
    medoid: T('逐关节 SO(3) medoid → NRDF → 更新老师', 'Per-joint SO(3) medoid → NRDF → teacher update', 'SO(3)-Medoid je Gelenk → NRDF → Teacher aktualisieren')
  };
  const recipes = {
    B0: ['none', 'none', 'none'],
    T4a: ['input', 'shared', 'nrdf'],
    T4r: ['input', 'shared', 'raw'],
    T4m: ['twoB0', 'shared', 'circular'],
    T4mn1: ['twoB0', 'shared', 'nrdfFirst'],
    T4mn2: ['twoB0', 'shared', 'midpointFirst'],
    T4mi: ['seedB0', 'separate', 'circular'],
    T4min1: ['seedB0', 'separate', 'nrdfFirst'],
    T4min2: ['seedB0', 'separate', 'midpointFirst'],
    H3: ['preview', 'separate', 'nrdf'],
    H3m5: ['five', 'separate', 'medoid']
  };
  const models = Object.fromEntries(Object.entries(recipes).map(([id, [s, p, o]]) => [id, [source[s], scope[p], order[o]]]));
  const title = T('老师的 NRDF 顺序与组合', 'NRDF order and teacher combinations', 'NRDF-Reihenfolge und Teacher-Kombinationen');
  const question = T('NRDF 在哪一步有帮助、在哪一步有害？用 B0 终图当老师可靠吗？',
    'When does NRDF help or hurt? How reliable are B0 final images as teachers?',
    'Wann hilft oder schadet NRDF? Wie zuverlässig sind B0-Endbilder als Teacher?');
  const conclusion = T('T4r 的目标在三张图上都准。NRDF 拉平俯拍网球的手臂，B0 老师会继承 B0 的姿态错误。T4min2 最终误差最低，H3m5 与 H3 同样高。',
    'T4r is consistently accurate across all three images. NRDF flattens the overhead-tennis arm, and B0 teachers inherit B0 pose errors. T4min2 has the lowest final error. H3m5 and H3 have similarly high errors.',
    'T4r bleibt bei allen drei Bildern nah an der Referenz. NRDF flacht den Arm beim Tennis aus der Draufsicht ab. B0-Teacher übernehmen B0-Posefehler. T4min2 hat den kleinsten Endfehler. H3m5 und H3 haben ähnlich hohe Fehler.');
  const error = T('原图遮挡区域内可匹配的 OpenPose 关节到终图对应关节的平均像素距离，按整张图的对角线归一化',
    'Mean pixel distance from matched source OpenPose joints inside the mask to their final-image counterparts, normalized by the full image diagonal',
    'Mittlere Pixeldistanz zwischen zugeordneten OpenPose-Gelenken des Originals innerhalb der Maske und den entsprechenden Gelenken des Endbilds, normiert durch die gesamte Bilddiagonale');
  window.NRDF_SPEC = {title, question, conclusion, findings, models, error};
  window.NRDF_TEXT = {
    why: T('为什么做', 'Why run this experiment?', 'Warum dieser Versuch?'),
    motivation: T('上一份报告里，T4a 的俯拍网球补图看着最接近原图，尽管 NRDF 把引导目标的右臂拉平了。这次改变 NRDF 与取中位的顺序，并检验 B0 终图能否提供可靠的目标。',
      'In the previous report, T4a’s overhead-tennis completion looked closest to the original, even though NRDF had flattened the right arm in its guidance target. Here we vary the order of NRDF and median aggregation and test whether B0 final images provide reliable targets.',
      'Im vorherigen Bericht wirkte die Tennisergänzung von T4a aus der Draufsicht dem Original am ähnlichsten, obwohl NRDF den rechten Arm im Guidance-Ziel abgeflacht hatte. Hier variieren wir die Reihenfolge von NRDF und Medianbildung und prüfen B0-Endbilder als Zielquelle.'),
    previous: T('换老师做固定目标', 'Alternative teachers for fixed targets', 'Andere Teacher für feste Ziele'),
    models: T('模型介绍', 'Models', 'Modelle'),
    group: T('组别', 'Group', 'Gruppe'),
    source: T('HybrIK 读取来源', 'HybrIK input', 'Eingabe für HybrIK'),
    scope: T('目标共享', 'Target sharing', 'Gemeinsames Ziel'),
    order: T('组合和 NRDF 顺序', 'Combination and NRDF order', 'Kombination und NRDF-Reihenfolge'),
    setup: T('B0 为无姿态引导的 SDXL。T4 系列在第 0 步固定目标，生成中的 HybrIK／NRDF 只记录。引导组都在第 5、10、…、50 步用 Spatial（RMS 1/s），只更新框内 latent，无 Direct。H3 在引导步用当步的老师。H3m5 在第 1–50 步每步读 HybrIK，每逢引导步按遮挡关节取最近五次旋转的 SO(3) medoid，经 NRDF 后更新老师，当步即使用。二维圆中位按骨段方向计算，三维测地中点按遮挡关节的旋转计算。组合后沿用输入骨长和可见骨架。',
      'B0 is SDXL without pose guidance. The T4 groups fix their targets at step 0 and log HybrIK/NRDF estimates during generation. Guided groups use Spatial (RMS 1/s) at steps 5, 10, …, 50, updating the latent inside the mask, with no Direct guidance. H3 uses the current guidance step’s teacher. H3m5 reads HybrIK at every step from 1 to 50. At each guidance step it selects the SO(3) medoid of the last five rotations for each masked joint, applies NRDF, and uses the updated teacher immediately. The 2D circular median uses bone directions, and the 3D geodesic midpoint uses rotations of masked joints. The combined targets use input bone lengths and the visible skeleton.',
      'B0 ist SDXL ohne Pose-Guidance. Die T4-Gruppen fixieren ihre Ziele in Schritt 0 und protokollieren während der Generierung die HybrIK-/NRDF-Schätzungen. Die geführten Gruppen verwenden Spatial (RMS 1/s) in den Schritten 5, 10, …, 50. Aktualisiert wird das Latent innerhalb der Maske. Direct entfällt. H3 nutzt den Teacher aus dem jeweiligen Guidance-Schritt. H3m5 liest HybrIK in jedem Schritt von 1 bis 50. Bei jedem Guidance-Schritt bestimmt es je maskiertem Gelenk den SO(3)-Medoid der letzten fünf Rotationen, wendet NRDF an und nutzt den aktualisierten Teacher sofort. Der zirkuläre 2D-Median basiert auf Knochenrichtungen, der geodätische 3D-Mittelpunkt auf Rotationen maskierter Gelenke. Die kombinierten Ziele verwenden die Knochenlängen der Eingabe und das sichtbare Skelett.'),
    coco: T('COCO 真值', 'COCO ground truth', 'COCO-Referenz'),
    mapping: T('三张图都有 COCO train2017 人工关键点。此前 OpenPose 未能从俯拍网球原图读出可用骨架。用遮挡框外的可见 RGB 区域做特征配准，分轴拟合缩放和平移，把 COCO 关键点映射到 1024 × 1024 画布。下表是内点数和配准的 RMS 残差。COCO 标注仅用于评估。',
      'All three images have manual COCO train2017 keypoints. OpenPose previously failed to recover a usable skeleton from the original overhead-tennis image. Feature matching in the visible RGB area outside the mask estimates axis-wise scale and translation, mapping COCO keypoints to the 1024 × 1024 canvas. The table gives the inlier count and RMS registration residual. COCO annotations are used only for evaluation.',
      'Für alle drei Bilder liegen manuell annotierte Schlüsselpunkte aus COCO train2017 vor. OpenPose konnte im ursprünglichen Tennisbild aus der Draufsicht kein brauchbares Skelett ermitteln. Merkmale aus dem sichtbaren RGB-Bereich außerhalb der Maske liefern getrennte Skalierungen und Verschiebungen für beide Achsen. So werden die COCO-Punkte auf die Bildfläche von 1024 × 1024 übertragen. Die Tabelle zeigt die Zahl der Inlier und das RMS-Residuum. COCO-Annotationen dienen ausschließlich der Auswertung.'),
    cocoImage: T('COCO 图像 ID', 'COCO image ID', 'COCO-Bild-ID'),
    annotation: T('标注 ID', 'Annotation ID', 'Annotations-ID'),
    inliers: T('内点数', 'Inliers', 'Inlier'),
    rms: T('RMS 残差（px）', 'RMS residual (px)', 'RMS-Residuum (px)'),
    groundTruth: T('俯拍网球 · COCO 原图与真值骨架 · 标注 430225', 'Overhead tennis · COCO original and ground-truth skeleton · annotation 430225', 'Tennis aus der Draufsicht · COCO-Original und Referenzskelett · Annotation 430225'),
    finalOverview: T('最终图总览', 'Final-image overview', 'Übersicht der Endbilder'),
    finalNote: T('每格显示遮挡框，点击看完整终图。', 'Each cell shows the masked crop. Click to open the full final image.', 'Jede Zelle zeigt den Maskenausschnitt. Ein Klick öffnet das vollständige Endbild.'),
    conclusion: T('结论', 'Conclusion', 'Fazit'),
    metrics: T('关键指标', 'Key metrics', 'Wichtige Kennzahlen'),
    finalError: T('最终误差', 'Final error', 'Endfehler'),
    all: T('全部三图', 'All three images', 'Alle drei Bilder'),
    withoutTennis: T('去俯拍网球', 'Excluding overhead tennis', 'Ohne Tennis aus der Draufsicht'),
    errorNote: T('按轨迹等权平均。两列有效样本相同，均只有棒球和女子网球。括号内为有效数 / 总数。',
      'Trajectories have equal weight. Only baseball and women’s tennis provide valid samples in either column. Parentheses give valid / total counts.',
      'Alle Trajektorien gehen gleich gewichtet ein. In beiden Spalten liefern nur Baseball und Damentennis gültige Werte. In Klammern steht die Zahl gültiger Werte im Verhältnis zur Gesamtzahl.'),
    targetAngles: T('COCO 目标角度', 'Target angles against COCO', 'Zielwinkel gegenüber COCO'),
    targetNote: T('每格为遮挡骨段方向对 COCO 真值的平均角差。固定组使用第 0 步，H3m5 使用第 50 步。B0 无引导目标，H3 的目标未列入此评估。T4h / T4d 仅作目标角度参照。',
      'Each cell gives the mean angular error of masked bone directions against COCO. Fixed groups use step 0 and H3m5 uses step 50. B0 has no guidance target. The evaluation has no H3 target angles. T4h and T4d appear here as target references.',
      'Jede Zelle zeigt den mittleren Winkelfehler maskierter Knochenrichtungen gegenüber COCO. Feste Gruppen verwenden Schritt 0, H3m5 verwendet Schritt 50. B0 hat kein Guidance-Ziel. Für H3 liegen hier keine Zielwinkel vor. T4h und T4d erscheinen hier als Zielreferenzen.'),
    finalAngles: T('COCO 最终图角度（俯拍网球仅供参考）', 'Final-image angles against COCO (overhead tennis for reference)', 'Endbildwinkel gegenüber COCO (Draufsicht-Tennis zur Orientierung)'),
    finalAnglesNote: T('终图角度来自 OpenPose，俯拍网球读数不可靠。每格同时给出匹配骨段数 / 应匹配数。— 表示无可用角度。',
      'Final-image angles use OpenPose, whose estimates for overhead tennis are unreliable. Each cell also shows matched / expected bones. A dash marks an unavailable angle.',
      'Die Endbildwinkel stammen aus OpenPose. Beim Tennis aus der Draufsicht sind diese Schätzungen unzuverlässig. Jede Zelle zeigt auch die Zahl der zugeordneten und erwarteten Knochen. Ein Strich kennzeichnet einen fehlenden Winkel.'),
    raw: T('原始数据表', 'Source tables', 'Quelldaten'),
    figures: T('图', 'Figures', 'Abbildungen'),
    gifs: T('六个新组的 GIF 对比', 'GIF comparison of the six new groups', 'GIF-Vergleich der sechs neuen Gruppen'),
    viewer: T('逐步查看', 'Step viewer', 'Schrittansicht'),
    viewerNote: T('从 11 组中选 2–6 组，同步查看第 1–100 步。绿色骨架显示 T4 各组与 H3m5 的实际引导目标，红色显示记录的 NRDF 预览读数。H3m5 的时间轴标记目标更新步，选中更新步可查看所用的五步读数范围。',
      'Select 2–6 of the 11 groups to compare steps 1–100. Green shows the actual guidance targets of the T4 groups and H3m5. Red shows the logged preview NRDF pose. The H3m5 timeline marks target updates. Select an update step to see its five-step input window.',
      '2–6 der 11 Gruppen für den synchronen Vergleich der Schritte 1–100 auswählen. Grün zeigt die tatsächlichen Guidance-Ziele der T4-Gruppen und H3m5. Rot zeigt die protokollierte NRDF-Pose der Vorschau. Die Zeitleiste von H3m5 markiert die Zielaktualisierungen. Ein Aktualisierungsschritt zeigt das verwendete Fünf-Schritt-Fenster.'),
    teacherLayer: T('预览 NRDF', 'Preview NRDF', 'NRDF der Vorschau'),
    targetLayer: T('引导目标', 'Guidance target', 'Guidance-Ziel'),
    update: T('第 {step} 步更新老师（读数 {start}–{step}）', 'Teacher updated at step {step} (estimates {start}–{step})', 'Teacher in Schritt {step} aktualisiert (Schätzungen {start}–{step})'),
    check: T('第 0 步老师核对图', 'Step-0 teacher check', 'Teacher-Kontrollbild aus Schritt 0'),
    notes: T('批次与异常', 'Batches and exceptions', 'Durchläufe und Besonderheiten'),
    stations: T('本报告使用三个数据批次、两台工作站。B0、T4a、H3 从 1124 的 reference_* 取 ws1 终图，逐步媒体来自各自原始批次。T4r / T4m 从 1125 的 teacher_targets 批次复用（ws2）。六个新组在 1126 的 t4m_nrdf 批次运行（ws2）。',
      'The report draws on three data batches and two workstations. B0, T4a and H3 use ws1 final images archived in the 1124 reference folders and step media from their original runs. T4r and T4m reuse the 1125 teacher_targets batch (ws2). The six new groups ran in the 1126 t4m_nrdf batch (ws2).',
      'Der Bericht nutzt drei Datendurchläufe und zwei Workstations. Die ws1-Endbilder von B0, T4a und H3 stammen aus den Referenzordnern des 1124-Durchlaufs, die Schrittmedien aus den ursprünglichen Läufen. T4r und T4m stammen aus dem 1125-Durchlauf teacher_targets (ws2). Die sechs neuen Gruppen liefen im 1126-Durchlauf t4m_nrdf (ws2).'),
    missing: T('每组最终误差有效 4 条，俯拍网球两条仍缺原图 OpenPose 对照。', 'Final error has four valid trajectories per group. The two overhead-tennis trajectories lack a source OpenPose reference.', 'Je Gruppe liegen vier gültige Endfehler vor. Für die beiden Tennis-Trajektorien aus der Draufsicht fehlt die OpenPose-Referenz im Original.')
  };
})();
