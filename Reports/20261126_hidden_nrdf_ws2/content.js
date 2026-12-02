'use strict';
(() => {
  const tri = (zh, en, de) => ({zh, en, de});
  const title = tri('导师 TODO：NRDF 只改被遮挡关节 + 缝合', 'Supervisor TODO: occluded-only NRDF and pose stitching', 'Betreuer-TODO: NRDF nur für verdeckte Gelenke und kombinierte Posen');
  const question = tri(
    '移动老师为什么不稳？NRDF 改动可见关节是原因吗？',
    'Why is the moving teacher unstable? Do NRDF updates to visible joints cause the instability?',
    'Warum ist der dynamische Teacher instabil? Liegt es daran, dass NRDF sichtbare Gelenke verändert?');
  const findings = [
    tri('约束生效。r1/r2 的可见旋转改动是 0°，r0 的逐步最大改动按轨迹汇总后约 14°。限制后，遮挡旋转的老师修正角从约 10° 增至约 20°。',
      'The constraint worked. Visible rotations changed by 0° with r1/r2. Under r0, the per-step maximum averaged about 14° across runs. The teacher corrected occluded rotations by about 20° with the restriction, up from about 10° under r0.',
      'Die Einschränkung wirkte. Bei r1/r2 änderten sich sichtbare Rotationen um 0°. Bei r0 lag das schrittweise Maximum im Mittel über die Läufe bei etwa 14°. Die Korrektur der verdeckten Rotationen stieg von etwa 10° auf rund 20°.'),
    tri('棒球 seed 100 中，H3 和六个新组都没画出投球手臂，只剩碎屑，S0 留下一团红色。B0 画出一只收在身体旁、握着球的手。只有固定老师 T4a 和 D0 画出伸直的手臂。遮挡旋转取自预览的 HybrIK 读数。早期预览里没有手臂，老师便跟着这套读数走。r1/r2 对可见旋转的约束无法补回缺失的手臂。',
      'In baseball seed 100, H3 and all six new groups missed the throwing arm, leaving fragments. S0 left a red blob. B0 drew a hand holding the ball close to the body. Only the fixed-teacher groups T4a and D0 drew an extended arm. The moving teacher takes occluded rotations from the HybrIK readout of the preview. Early previews lack an arm, so the teacher follows that readout. The restrictions on visible rotations in r1/r2 cannot recover the missing arm.',
      'Bei Baseball mit Seed 100 fehlt der Wurfarm in H3 und allen sechs neuen Gruppen. Es bleiben Fragmente, bei S0 ein roter Fleck. B0 zeichnet eine Hand, die den Ball nah am Körper hält. Nur T4a und D0 mit festem Teacher zeichnen einen ausgestreckten Arm. Der dynamische Teacher übernimmt die verdeckten Rotationen aus der HybrIK-Schätzung der Vorschau. Fehlt der Arm in der frühen Vorschau, übernimmt der Teacher diese Schätzung. Die Einschränkung sichtbarer Rotationen in r1/r2 kann den fehlenden Arm nicht wiederherstellen.'),
    tri('棒球 seed 101 中，P 组和 H3 都画出长而伸直、握球的手臂，P0 还有红色护腕。S 组手臂较短，拳头更靠近身体，和 T4a 接近。网球各组差异较小，seed 101 的 P0/P1 有黄色球状伪影。',
      'In baseball seed 101, the P groups and H3 drew a long, straight arm holding the ball. P0 also drew a red wristband. The S groups drew shorter arms with the fist closer to the body, similar to T4a. The tennis groups looked similar overall, with yellow ball-like artifacts in P0/P1 at seed 101.',
      'Bei Baseball mit Seed 101 zeichnen die P-Gruppen und H3 einen langen, gestreckten Arm mit Ball. P0 zeichnet zusätzlich ein rotes Schweißband. In den S-Gruppen ist der Arm kürzer und die Faust näher am Körper, ähnlich wie bei T4a. Beim Tennis sind die Unterschiede gering. Bei Seed 101 zeigen P0/P1 gelbe, ballartige Artefakte.'),
    tri('最终误差仅用有原图骨架的棒球计算（每组 n=2，仅供参考）。B0 0.085、T4a 0.034、H3 0.069、D0 0.076。P0/P1/P2 为 0.067/0.069/0.070，S0/S1/S2 为 0.071/0.075/0.073。六个新组与 H3 接近，T4a 的误差最低。可见旋转归零后仍复现了缺臂，证据指向预览里的遮挡读数。基于输入图的固定老师 T4a 在本批对比中表现最好。',
      'Final error is available only for baseball, which has an original-image skeleton (n=2 per group, for reference). B0 scored 0.085, T4a 0.034, H3 0.069 and D0 0.076. P0/P1/P2 scored 0.067/0.069/0.070 and S0/S1/S2 scored 0.071/0.075/0.073. All six new groups were near H3. The arm remained missing after visible rotation changes were reduced to zero, pointing to occluded rotations read from the preview. T4a, with its fixed input-image teacher, performed best in this comparison.',
      'Der Endfehler ist nur für Baseball verfügbar, da nur dort ein Skelett des Originalbilds vorliegt (n=2 pro Gruppe, als Anhaltspunkt). B0 erreicht 0,085, T4a 0,034, H3 0,069 und D0 0,076. P0/P1/P2 erreichen 0,067/0,069/0,070 und S0/S1/S2 0,071/0,075/0,073. Alle sechs neuen Gruppen liegen nahe bei H3. Der Arm fehlt auch bei 0° Änderung sichtbarer Rotationen. Das deutet auf die Schätzung der verdeckten Rotationen aus der Vorschau hin. T4a mit dem festen Teacher aus dem Eingabebild schneidet in diesem Vergleich am besten ab.')
  ];
  const rules = [
    tri('现有 NRDF，使用软可见锚点，允许更新全部 21 个旋转。', 'Existing NRDF with soft visible anchors. All 21 rotations can be updated.', 'Bisheriges NRDF mit weichen Ankern an sichtbaren Gelenken. Alle 21 Rotationen können sich ändern.'),
    tri('仅更新遮挡旋转。其余旋转固定为本次 HybrIK 读数。', 'Update only occluded rotations. Keep the remaining rotations from the current HybrIK readout.', 'Nur verdeckte Rotationen aktualisieren. Die übrigen Rotationen stammen aus der aktuellen HybrIK-Schätzung.'),
    tri('先缝合，再仅更新遮挡旋转。遮挡旋转取当前预览，其余旋转、根朝向、体形和相机取第 0 步输入图。', 'Stitch the pose, then update only occluded rotations. Take occluded rotations from the current preview and the remaining rotations, root orientation, body shape and camera from the step-0 input.', 'Pose kombinieren, dann nur verdeckte Rotationen aktualisieren. Verdeckte Rotationen stammen aus der aktuellen Vorschau. Übrige Rotationen, Wurzelausrichtung, Körperform und Kamera stammen aus dem Eingabebild bei Schritt 0.')
  ];
  const metrics = {
    final_mask_error_diag: {...tri('最终误差', 'Final error', 'Endfehler'), digits: 3, better: 'lower'},
    visible_rotation_change_max_deg: {...tri('可见旋转最大改动 (°)', 'Max. visible rotation change (°)', 'Max. Änderung sichtbarer Rotationen (°)'), digits: 1, better: 'none'},
    teacher_correction_deg: {...tri('老师修正角 (°)', 'Teacher correction (°)', 'Teacher-Korrektur (°)'), digits: 1, better: 'none'},
    teacher_drift_deg: {...tri('相邻老师漂移 (°)', 'Teacher drift (°)', 'Drift zwischen Teachern (°)'), digits: 1, better: 'none'},
    direct_acceptance_rate: {...tri('Direct 接受率', 'Direct acceptance rate', 'Direct-Akzeptanzrate'), digits: 1, better: 'higher'}
  };
  const parallel = tri('Idea 2 并行 · P0 / P1 / P2', 'Idea 2 parallel · P0 / P1 / P2', 'Idea 2 parallel · P0 / P1 / P2');
  const sequential = tri('Idea 1 顺序 · S0 / S1 / S2', 'Idea 1 sequential · S0 / S1 / S2', 'Idea 1 sequenziell · S0 / S1 / S2');
  const controls = {
    B0: tri('原始 SDXL 基线', 'Unguided SDXL baseline', 'SDXL-Baseline ohne Guidance'),
    T4a: tri('固定输入图老师，Spatial', 'Fixed input-image teacher, Spatial', 'Fester Teacher aus dem Eingabebild, Spatial'),
    H3: tri('移动 NRDF 老师，Spatial', 'Moving NRDF teacher, Spatial', 'Dynamischer NRDF-Teacher, Spatial'),
    D0: tri('固定输入图老师，Spatial + Direct', 'Fixed input-image teacher, Spatial + Direct', 'Fester Teacher aus dem Eingabebild, Spatial + Direct')
  };
  const plan = tri('P0/P1/P2（Idea 2 并行）与 S0/S1/S2（Idea 1 顺序）分别测试 r0 现有 NRDF、r1 只更新遮挡旋转和 r2 缝合后只更新遮挡旋转。',
    'P0/P1/P2 (Idea 2 parallel) and S0/S1/S2 (Idea 1 sequential) each test r0 existing NRDF, r1 occluded-only updates and r2 occluded-only updates after pose stitching.',
    'P0/P1/P2 (Idea 2 parallel) und S0/S1/S2 (Idea 1 sequenziell) testen jeweils r0 bisheriges NRDF, r1 Updates nur verdeckter Rotationen und r2 dieselben Updates nach dem Kombinieren der Posen.');
  window.HIDDEN_SPEC = {title, question, findings, rules, metrics, parallel, sequential, controls, plan};
  window.HIDDEN_TEXT = {
    why: tri('为什么做', 'Motivation', 'Motivation'),
    models: tri('模型介绍', 'Models', 'Modelle'),
    finalOverview: tri('最终图总览', 'Final-image comparison', 'Vergleich der Endbilder'),
    conclusion: tri('结论', 'Findings', 'Ergebnisse'),
    metrics: tri('关键指标', 'Key metrics', 'Kennzahlen'),
    figures: tri('图与逐步查看', 'GIFs and step viewer', 'GIFs und Schrittansicht'),
    notes: tri('异常', 'Run notes', 'Anmerkungen zu den Läufen'),
    group: tri('组', 'Group', 'Gruppe'),
    rule: tri('规则', 'Rule', 'Regel'),
    rotation: tri('老师构造', 'Teacher construction', 'Teacher-Konstruktion'),
    motivation: tri(
      '导师 11 月 26 日指出，HybrIK 本身给出的姿态合理，NRDF 会改动读数，包括可见关节。导师建议只让 NRDF 改动遮挡关节，并把框外贴回原图。所有 Direct 组已由 differentiable_rgb 把框外像素替换为输入图像素。用户增加了缝合方案，将当前预览的遮挡旋转接到输入图的读数上，再做 NRDF。两种老师更新流程各测试三种规则。',
      'On 26 November, the supervisor observed that HybrIK already produces plausible poses and that NRDF changes the estimates, including visible joints. The supervisor proposed restricting NRDF to occluded joints and restoring the input image outside the mask. All Direct groups already restore the original pixels there through differentiable_rgb. The user added a pose-stitching rule that combines occluded rotations from the current preview with the input-image estimate before NRDF. Both teacher-update flows test all three rules.',
      'Am 26. November merkte der Betreuer an, dass HybrIK bereits plausible Posen liefert und NRDF die Schätzwerte auch an sichtbaren Gelenken verändert. Er schlug vor, NRDF auf verdeckte Gelenke zu begrenzen und außerhalb der Maske die Eingabepixel einzusetzen. In allen Direct-Gruppen setzt differentiable_rgb diese Pixel bereits ein. Der Nutzer ergänzte eine Regel, die verdeckte Rotationen aus der aktuellen Vorschau vor NRDF mit der Schätzung aus dem Eingabebild kombiniert. Beide Abläufe testen alle drei Regeln.'),
    setup: tri(
      '第 0 步用带黑框的输入图建初始老师。第 5、10、…、50 步引导。Spatial 目标拼接老师的遮挡部分 2D 投影和输入图的可见骨架。Direct 只跟踪遮挡旋转。每张图的遮挡旋转集合由输入图读数中落在框内的子关节确定，取这些子关节的父旋转。',
      'The black-masked input image provides the initial teacher at step 0. Guidance runs at steps 5, 10, …, 50. The Spatial target combines the teacher’s 2D projection for the occluded region with the visible input-image skeleton. Direct tracks only occluded rotations. For each image, these are the parent rotations of child joints whose input-image projections fall inside the mask.',
      'Das Eingabebild mit schwarzer Maske liefert den ersten Teacher bei Schritt 0. Guidance greift bei den Schritten 5, 10, …, 50. Das Spatial-Ziel kombiniert die 2D-Projektion des Teachers im verdeckten Bereich mit dem sichtbaren Skelett aus dem Eingabebild. Direct verfolgt nur verdeckte Rotationen. Pro Bild sind das die Elternrotationen der Gelenke, deren Projektion im Eingabebild innerhalb der Maske liegt.'),
    parallelFlow: [
      tri('取 Spatial 更新前的预览', 'Preview before the Spatial update', 'Vorschau vor dem Spatial-Update'),
      tri('按规则建本步老师', 'Build this step’s teacher', 'Teacher für diesen Schritt erstellen'),
      tri('Spatial → Direct，共用本步老师', 'Spatial → Direct, both use this teacher', 'Spatial → Direct, beide mit diesem Teacher')
    ],
    sequentialFlow: [
      tri('Spatial 用上一个老师', 'Spatial uses the previous teacher', 'Spatial nutzt den vorherigen Teacher'),
      tri('从更新后预览建新老师', 'Build a teacher from the updated preview', 'Teacher aus der aktualisierten Vorschau erstellen'),
      tri('Direct 用新老师', 'Direct uses the new teacher', 'Direct nutzt den neuen Teacher'),
      tri('新老师用于下一次 Spatial', 'Reuse this teacher at the next Spatial update', 'Teacher beim nächsten Spatial-Update nutzen')
    ],
    finalNote: tri('每行是同一张图、同一个 seed。格内显示遮挡区域，点击可看完整终图。', 'Each row holds the image and seed constant. Click a crop of the masked region to see the full final image.', 'Jede Zeile zeigt dasselbe Bild mit demselben Seed. Ein Klick auf den Maskenausschnitt öffnet das vollständige Endbild.'),
    zoom: tri('棒球投球手臂放大（seed 100 / 101）', 'Baseball throwing arm close-up (seeds 100 and 101)', 'Vergrößerung des Baseball-Wurfarms (Seeds 100 und 101)'),
    metricNote: tri('每组 4 条轨迹。最终误差为棒球 2 条的均值，按整张图的对角线归一化。可见旋转列取 CSV 中逐轨迹的最大改动指标的组均值。老师修正角与漂移分别衡量遮挡旋转的本步修正和相邻老师之间的变化。B0/T4a/H3 的修正与漂移沿用旧分析记录，T4a 实际引导使用固定老师。— 表示无数据。',
      'Each group has four runs. Final error averages the two baseball runs and is normalized by the diagonal of the full image. The visible rotation column averages the per-run maximum-change metric from the CSV. Teacher correction and drift measure changes to occluded rotations within a teacher update and between successive teachers, respectively. B0/T4a/H3 use the archived correction and drift records. T4a uses a fixed teacher for guidance. A dash indicates missing data.',
      'Jede Gruppe umfasst vier Läufe. Der Endfehler ist der Mittelwert der beiden Baseball-Läufe, normiert durch die Diagonale des gesamten Bildes. Die Spalte zu sichtbaren Rotationen mittelt die Kennzahl zur maximalen Änderung pro Lauf aus der CSV. Korrektur und Drift messen die Änderung verdeckter Rotationen bei einem Update bzw. zwischen aufeinanderfolgenden Teachern. Für B0/T4a/H3 stammen diese Werte aus der früheren Auswertung. T4a nutzt für Guidance einen festen Teacher. Ein Strich steht für fehlende Daten.'),
    gifs: tri('GIF 对比', 'GIF comparison', 'GIF-Vergleich'),
    gifComparison: tri('六个新组 · 完整生成过程', 'Six new groups · full generation', 'Sechs neue Gruppen · vollständige Generierung'),
    gifFull: tri('完整过程', 'Full run', 'Vollständiger Lauf'),
    gifTeacher: tri('NRDF 老师', 'NRDF teacher', 'NRDF-Teacher'),
    gifNote: tri('r2 老师的可见部分来自第 0 步。', 'The visible part of the r2 teacher comes from step 0.', 'Der sichtbare Teil des r2-Teachers stammt aus Schritt 0.'),
    viewer: tri('逐步查看', 'Step viewer', 'Schrittansicht'),
    viewerNote: tri('新组的引导步有两层目标。红色为本步新建的老师，绿色为 Spatial 使用的目标。S 组两层分别来自本步和上一个引导步，第 5 步的绿色目标来自第 0 步。', 'Two target overlays are available at guidance steps for the new groups. Red marks the newly built teacher and green the target used by Spatial. In the S groups, the overlays come from the current and previous guidance steps. At step 5 the green target comes from step 0.', 'Bei den neuen Gruppen gibt es in Guidance-Schritten zwei Zielebenen. Rot zeigt den neu erstellten Teacher, Grün das Spatial-Ziel. In den S-Gruppen stammen die Ebenen aus dem aktuellen und dem vorherigen Guidance-Schritt. Bei Schritt 5 stammt das grüne Ziel aus Schritt 0.'),
    preview: tri('老师使用的预览 · 棒球 seed 100', 'Previews used to build the teacher · baseball seed 100', 'Vorschauen für die Teacher-Erstellung · Baseball mit Seed 100'),
    previewNote: tri('P1 一行取 Spatial 前的预览，S1 一行取 Spatial 更新后的预览。第 0 步为黑框输入图。', 'P1 uses previews before the Spatial update. S1 uses previews after it. Step 0 shows the black-masked input image.', 'P1 nutzt Vorschauen vor dem Spatial-Update, S1 danach. Schritt 0 zeigt das Eingabebild mit schwarzer Maske.'),
    step: tri('步', 'Step', 'Schritt'),
    spatialFrom: tri('Spatial 老师来自第 {step} 步', 'Spatial teacher from step {step}', 'Spatial-Teacher aus Schritt {step}'),
    missingCase: tri('按用户要求停掉女子网球 422536。cases.json 只列完成的两张图，cases_full.json 保留原清单。', 'Women’s tennis 422536 was stopped at the user’s request. cases.json lists the two completed images and cases_full.json preserves the original list.', 'Damentennis 422536 wurde auf Wunsch des Nutzers gestoppt. cases.json führt die zwei abgeschlossenen Bilder auf, cases_full.json enthält die ursprüngliche Liste.'),
    stations: tri('六个新组在 ws2 运行。B0、T4a、H3、D0 为 ws1 旧数据，批次见下。', 'The six new groups ran on ws2. B0, T4a, H3 and D0 use archived ws1 runs from the batches below.', 'Die sechs neuen Gruppen liefen auf ws2. B0, T4a, H3 und D0 stammen aus den unten aufgeführten älteren ws1-Läufen.'),
    retry: tri('棒球因显存不足重启一次。', 'Baseball was restarted once after running out of GPU memory.', 'Baseball wurde nach einem GPU-Speicherfehler einmal neu gestartet.'),
    missingError: tri('网球 430225 无原图骨架，未计算最终误差。', 'Tennis 430225 has no original-image skeleton, so final error is unavailable.', 'Für Tennis 430225 fehlt ein Skelett des Originalbilds. Daher liegt kein Endfehler vor.')
  };
})();
