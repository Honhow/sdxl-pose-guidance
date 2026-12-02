'use strict';
(() => {
  const tri = (zh, en, de) => ({zh, en, de});
  const field = (id, label, definition, digits, better, unit = '') => ({id, label, definition, digits, better, unit});
  window.T4_SPEC = {
    title: tri('ws1 · T4 固定老师目标', 'ws1 · T4 fixed teacher target', 'ws1 · T4 mit festem Lehrerziel'),
    question: tri('用生成前固定的骨架目标引导补图时，引导时机和损失形式如何影响肢体补全？',
      'How do guidance timing and the loss function affect limb completion with a skeleton target fixed before generation?',
      'Wie beeinflussen Guidance-Zeitplan und Verlustfunktion die Ergänzung von Gliedmaßen mit einem vor der Generierung festgelegten Skelettziel?'),
    groups: {
      B0: tri('原始 SDXL，姿态探测只记录。', 'Native SDXL with log-only pose probes.', 'Natives SDXL mit rein protokollierten Posenmessungen.'),
      T1h: tri('HybrIK 可见骨架线条上的 Spatial + Direct，每个引导步重算老师。',
        'Spatial on visible HybrIK skeleton lines + Direct with a teacher recomputed at every guidance step.',
        'Spatial auf den sichtbaren HybrIK-Skelettlinien + Direct mit neu berechnetem Lehrer bei jedem Guidance-Schritt.'),
      T1h_front: tri('同 T1h，引导步前密后疏。', 'T1h with steps concentrated early.', 'T1h mit dichterer Guidance zu Beginn.'),
      T2h: tri('同 T1h，第 20 步冻结 Direct 老师。', 'T1h with the Direct teacher frozen at step 20.', 'T1h mit bei Schritt 20 eingefrorenem Direct-Lehrer.'),
      T4a: tri('全图 Spatial，使用第 0 步的固定骨架图，无 Direct。',
        'Full-image Spatial with the fixed skeleton raster from step 0, without Direct.',
        'Spatial über das ganze Bild mit festem Skelett-Raster aus Schritt 0, ohne Direct.'),
      T4b: tri('同 T4a，引导步前密后疏。', 'T4a with steps concentrated early.', 'T4a mit dichterer Guidance zu Beginn.'),
      T4c: tri('同 T4b，目标和 readout 先高斯模糊（σ≈3 px）再算 MSE。',
        'T4b with Gaussian blur on both the target and the readout (σ≈3 px) before MSE.',
        'T4b mit Gauß-Weichzeichnung von Ziel und Readout (σ≈3 px) vor der MSE-Berechnung.')
    },
    layers: {
      moving: tri('逐步重算老师', 'Per-step teacher', 'Schrittweise neu berechneter Lehrer'),
      frozen: tri('T2h 冻结老师 · 第 20 步', 'T2h frozen teacher · step 20', 'T2h eingefrorener Lehrer · Schritt 20'),
      fixed: tri('固定二维目标', 'Fixed 2D target', 'Festes 2D-Ziel')
    },
    fields: [
      field('final_mask_error_diag', tri('终图误差', 'Final mask error', 'Endfehler im Maskenbereich'),
        tri('终图 OpenPose 与原图骨架的匹配遮挡关节平均距离，除以图像对角线。',
          'Mean distance between matched occluded joints from final-image OpenPose and the original-image skeleton, divided by the image diagonal.',
          'Mittlerer Abstand zugeordneter verdeckter Gelenke zwischen OpenPose im Endbild und dem Originalbildskelett, geteilt durch die Bilddiagonale.'), 4, 'lower'),
      field('hybrik_to_fixed_target_deg', tri('HybrIK → 固定目标', 'HybrIK → fixed target', 'HybrIK → festes Ziel'),
        tri('第 100 步 HybrIK 预览在遮挡区与固定目标的二维骨段方向平均夹角。',
          'Mean 2D angle between matched occluded bone directions in the step-100 HybrIK preview and the fixed target.',
          'Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochenrichtungen in der HybrIK-Vorschau bei Schritt 100 und dem festen Ziel.'), 1, 'lower', '°'),
      field('openpose_to_fixed_target_deg', tri('OpenPose → 固定目标', 'OpenPose → fixed target', 'OpenPose → festes Ziel'),
        tri('第 100 步 OpenPose 读取终图，在遮挡区与固定目标的二维骨段方向平均夹角。',
          'Mean 2D angle between matched occluded bone directions in final-image OpenPose at step 100 and the fixed target.',
          'Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochenrichtungen von OpenPose im Endbild bei Schritt 100 und dem festen Ziel.'), 1, 'lower', '°'),
      field('closer_fraction', tri('更接近老师的比例', 'Fraction moving closer', 'Anteil mit Annäherung'),
        tri('引导步之间，HybrIK 比上次更接近上次老师的比例。',
          'Fraction of successive guidance checkpoints at which HybrIK is closer to the previous teacher than at the previous checkpoint.',
          'Anteil aufeinanderfolgender Guidance-Messpunkte, an denen HybrIK dem vorherigen Lehrer näher ist als am vorherigen Messpunkt.'), 3, 'higher'),
      field('gap_to_previous_teacher_deg', tri('到上次老师的角距', 'Gap to previous teacher', 'Abstand zum vorherigen Lehrer'),
        tri('当前 HybrIK 与上个引导步老师的遮挡关节四元数角距。',
          'Quaternion angular distance at occluded joints between current HybrIK and the teacher from the preceding guidance step.',
          'Quaternionen-Winkelabstand an verdeckten Gelenken zwischen aktuellem HybrIK und dem Lehrer des vorigen Guidance-Schritts.'), 1, 'lower', '°'),
      field('spatial_drop_pct_median', tri('Spatial 每步降幅', 'Spatial drop per step', 'Spatial-Abnahme je Schritt'),
        tri('各轨迹 Spatial 损失相对降幅的中位数，再按轨迹取均值。',
          'Mean across trajectories of their median relative Spatial loss decrease per update.',
          'Mittelwert über die Trajektorien ihrer medianen relativen Spatial-Verlustabnahme pro Update.'), 2, 'higher', '%'),
      field('direct_drop_pct_median', tri('Direct 每步降幅', 'Direct drop per step', 'Direct-Abnahme je Schritt'),
        tri('各轨迹 Direct 姿态先验损失相对降幅的中位数，再按轨迹取均值。',
          'Mean across trajectories of their median relative Direct pose-prior loss decrease per update.',
          'Mittelwert über die Trajektorien ihrer medianen relativen Abnahme des Direct-Pose-Prior-Verlusts pro Update.'), 2, 'higher', '%'),
      field('wall_minutes', tri('单条实际耗时', 'Wall time per trajectory', 'Laufzeit je Trajektorie'),
        tri('每条轨迹的平均墙钟时间（分钟）。', 'Mean wall-clock time per trajectory in minutes.', 'Mittlere Laufzeit je Trajektorie in Minuten.'), 1, 'lower', ' min')
    ]
  };

  window.T4_MODELS = [
    {name: 'SDXL inpainting', url: 'https://arxiv.org/abs/2307.01952', text: tri(
      'SDXL 在潜空间补图。文本、带黑色遮挡的输入和 mask 为 U-Net 提供条件，U-Net 逐步预测噪声，VAE 将 latent 解码为 RGB 预览及最终图。B0 使用这套原始采样流程。',
      'SDXL fills the masked region in latent space. Text, the black-masked input and the mask condition the U-Net, which predicts noise at each step. The VAE decodes latents into RGB previews and the final image. B0 uses the native sampling process.',
      'SDXL ergänzt den maskierten Bereich im latenten Raum. Text, schwarz maskierte Eingabe und Maske konditionieren das U-Net, das schrittweise das Rauschen vorhersagt. Der VAE dekodiert Latents zu RGB-Vorschauen und zum Endbild. B0 nutzt den nativen Sampling-Ablauf.')},
    {name: 'Readout Guidance', url: 'https://arxiv.org/abs/2312.02150', text: tri(
      '轻量 readout 头读出冻结 U-Net 的当前步特征，预测二维骨架图。该内部表征和 RGB 预览上的 OpenPose 关节分别记录，因此可以同时查看模型内部的读出和最终可见的骨架。',
      'A lightweight readout head predicts a 2D pose raster from the frozen U-Net’s current features. This internal representation and OpenPose joints from the RGB previews are recorded separately, so the viewer can show the readout and the visible image pose.',
      'Ein leichter Readout-Kopf sagt aus den aktuellen Merkmalen des eingefrorenen U-Nets ein 2D-Posenraster voraus. Diese interne Darstellung und OpenPose-Gelenke aus den RGB-Vorschauen werden getrennt erfasst und lassen sich gemeinsam betrachten.')},
    {name: 'HybrIK', url: 'https://arxiv.org/abs/2011.14672', text: tri(
      'HybrIK 用神经预测和解析逆运动学从单张 RGB 图像估计人体形状与姿态，输出 SMPL 局部旋转四元数、三维关节和二维投影。它从遮挡输入提供可见骨架，也在各步的生成预览上估计当前姿态。',
      'HybrIK combines neural prediction with analytical inverse kinematics to estimate body shape and pose from a single RGB image. It yields local SMPL rotation quaternions, 3D joints and 2D projections. It supplies the visible skeleton from the masked input and estimates the pose of each generation preview.',
      'HybrIK kombiniert neuronale Vorhersage mit analytischer inverser Kinematik und schätzt Körperform und Pose aus einem RGB-Bild. Es liefert lokale SMPL-Rotationsquaternionen, 3D-Gelenke und 2D-Projektionen. Es ermittelt das sichtbare Skelett aus der maskierten Eingabe und schätzt die Pose in jeder Vorschau.')},
    {name: 'NRDF', url: 'https://arxiv.org/abs/2403.03122', text: tri(
      'NRDF 学习合理人体旋转的黎曼距离场。它以 HybrIK 姿态为起点，在约束可见姿态的同时优化关节旋转，给遮挡肢体的补全和 Direct 引导提供老师姿态。',
      'NRDF learns a Riemannian distance field for plausible joint rotations. Starting from HybrIK, it optimizes rotations while constraining visible pose and yields teacher poses for occluded-limb completion and Direct guidance.',
      'NRDF lernt ein riemannsches Distanzfeld für plausible Gelenkrotationen. Ausgehend von HybrIK optimiert es die Rotationen unter Vorgaben für die sichtbare Pose und erzeugt Lehrerposen für die Ergänzung verdeckter Gliedmaßen und Direct-Guidance.')},
    {name: 'Spatial', text: tri(
      '用读出的二维骨架图和栅格目标计算均方误差（MSE），把梯度传回 latent。带 Direct 的组只对可见骨架线条像素计算损失，T4 系列在全图计算。',
      'Spatial computes mean squared error (MSE) between the 2D readout and the raster target and backpropagates to the latent. The Direct groups compute the loss on visible skeleton-line pixels. The T4 groups compute it over the whole image.',
      'Spatial berechnet den mittleren quadratischen Fehler (MSE) zwischen dem 2D-Readout und dem Rasterziel und propagiert den Gradienten zum Latent zurück. Die Direct-Gruppen berechnen den Verlust auf sichtbaren Skelettlinien. Die T4-Gruppen berechnen ihn über das ganze Bild.')},
    {name: 'Direct', text: tri(
      'Direct 根据当前 HybrIK 与 NRDF 老师在遮挡关节上的四元数角距更新 latent。T1h 和 T1h_front 逐次重算老师，T2h 从第 20 步起使用冻结的老师旋转。',
      'Direct updates the latent using the quaternion angular distance between current HybrIK and the NRDF teacher at occluded joints. T1h and T1h_front recompute the teacher at each guidance step. T2h uses frozen teacher rotations from step 20 onward.',
      'Direct aktualisiert das Latent anhand des Quaternionen-Winkelabstands zwischen aktueller HybrIK-Pose und NRDF-Lehrer an verdeckten Gelenken. T1h und T1h_front berechnen den Lehrer bei jedem Guidance-Schritt neu. T2h verwendet ab Schritt 20 eingefrorene Lehrerrotationen.')}
  ];

  window.T4_TEXT = {
    models: tri('模型介绍', 'Models and setup', 'Modelle und Versuchsaufbau'),
    finalOverview: tri('最终图总览', 'Final image overview', 'Übersicht der Endbilder'),
    conclusion: tri('结论', 'Conclusions', 'Ergebnisse'),
    metrics: tri('关键指标', 'Key metrics', 'Kennzahlen'),
    figures: tri('图', 'Figures', 'Abbildungen'),
    notes: tri('注意事项', 'Notes', 'Hinweise'),
    input: tri('带黑框的输入', 'Black-masked input', 'Schwarz maskierte Eingabe'),
    preview: tri('RGB 预览', 'RGB preview', 'RGB-Vorschau'),
    teacher: tri('NRDF 老师', 'NRDF teacher', 'NRDF-Lehrer'),
    raster: tri('二维骨架目标', '2D skeleton target', '2D-Skelettziel'),
    spatialFlow: tri('Spatial · 骨架图 MSE', 'Spatial · pose-raster MSE', 'Spatial · MSE der Skelett-Raster'),
    directFlow: tri('Direct · 遮挡关节角距', 'Direct · occluded-joint angles', 'Direct · Winkel an verdeckten Gelenken'),
    latentFlow: tri('更新 latent', 'Update latent', 'Latent aktualisieren'),
    flowNote: tri('Spatial 使用二维骨架栅格，Direct 使用三维关节旋转。', 'Spatial uses 2D skeleton rasters. Direct uses 3D joint rotations.', 'Spatial nutzt 2D-Skelett-Raster. Direct nutzt 3D-Gelenkrotationen.'),
    setup: tri('第 0 步 · 准备目标', 'Step 0 · Target preparation', 'Schritt 0 · Zielvorbereitung'),
    prepare: tri(
      'HybrIK 在带黑框的输入图上提取可见骨架。三种老师来源分别是带黑框的输入图、B0 最终图和 B0 第 20 步预览。每种来源都跑 HybrIK + NRDF，再把老师补出的遮挡肢体接到最近的可见父关节，按可见骨长缩放。',
      'HybrIK extracts the visible skeleton from the black-masked input. Each of the three teacher sources goes through HybrIK + NRDF: the masked input, the B0 final image and the B0 step-20 preview. The occluded limbs from each teacher are attached to the nearest visible parent joint and scaled to the visible bone lengths.',
      'HybrIK extrahiert das sichtbare Skelett aus der schwarz maskierten Eingabe. HybrIK + NRDF werden auf drei Lehrerquellen angewendet: die maskierte Eingabe, das B0-Endbild und die B0-Vorschau bei Schritt 20. Die ergänzten Gliedmaßen werden am nächsten sichtbaren Elterngelenk angesetzt und an die sichtbaren Knochenlängen angepasst.'),
    selection: tri(
      'Claude 和用户看过三种老师来源与原图骨架的比较后，将四张图的老师统一从最初拟用的 B0 最终图改为 input，再开始本批生成。棒球的 input 老师两次均为 17.2°，B0 最终图老师为 61.7° 和 109.4°。',
      'Claude and the user compared all three teacher sources against the original-image skeletons. After reviewing that comparison, they changed the source from the initially planned B0 final image to the input for all four images before this generation batch. In baseball, the input teacher was 17.2° for both seeds and the B0 final-image teacher was 61.7° and 109.4°.',
      'Claude und der Nutzer verglichen alle drei Lehrerquellen mit den Originalbildskeletten. Nach dieser Sichtung wechselten sie vor der Generierung für alle vier Bilder vom ursprünglich vorgesehenen B0-Endbild zur Eingabe. Bei Baseball lag der Winkel des Eingabebild-Lehrers für beide Seeds bei 17,2°, beim Lehrer aus dem B0-Endbild bei 61,7° und 109,4°.'),
    teacherNote: tri('遮挡骨段方向与原图骨架的平均夹角（°）。每格按 seed 100 / 101 排列。原图骨架用于比较。',
      'Mean angle (°) of occluded bone directions to the original-image skeleton. Each cell lists seed 100 / 101. The original-image skeleton serves as the reference.',
      'Mittlerer Winkel (°) der verdeckten Knochenrichtungen zum Originalbildskelett. Jede Zelle zeigt Seed 100 / 101. Das Originalbildskelett dient als Referenz.'),
    b0Pose: tri('B0 终图 HybrIK', 'B0 final HybrIK', 'HybrIK im B0-Endbild'),
    overlays: tri('目标核对图', 'Target overlays', 'Überlagerungen zur Zielprüfung'),
    batch: tri('第 1 步 · 生成', 'Step 1 · Generation', 'Schritt 1 · Generierung'),
    conditions: tri(
      '四张图 × 两个 seed（100、101）× 六个新组，共 48 条新轨迹。Euler 100 步，CFG 7.5，strength 1，逐步估计骨长，Spatial 更新 RMS 为 1/步号。B0 另复用 8 条。',
      'Four images × two seeds (100 and 101) × six new groups yielded 48 new trajectories. Runs used 100 Euler steps, CFG 7.5, strength 1 and per-step bone lengths. Spatial update RMS was 1/step number. Eight B0 trajectories were reused.',
      'Vier Bilder × zwei Seeds (100 und 101) × sechs neue Gruppen ergaben 48 neue Trajektorien. Die Läufe nutzten 100 Euler-Schritte, CFG 7.5, Strength 1 und pro Schritt geschätzte Knochenlängen. Der RMS-Wert des Spatial-Updates betrug 1/Schrittnummer. Acht B0-Trajektorien wurden wiederverwendet.'),
    method: tri('做法', 'Method', 'Methode'),
    steps: tri('引导步', 'Guidance steps', 'Guidance-Schritte'),
    finalOverviewNote: tri('表中按遮挡框裁切，点击任一单元格查看未裁切的最终图。', 'Each thumbnail is cropped to the mask box. Select it to view the full final image.', 'Die Vorschaubilder sind auf das Maskenrechteck zugeschnitten. Ein Klick öffnet das vollständige Endbild.'),
    clean: tri(
      'Claude 看图认为 T4a 最干净。遮挡的肢体画出来了，基本没有多余物体。棒球两枚 seed 的手臂都伸出去了，姿态比较自然。',
      'In Claude’s visual review, T4a produced the cleanest images. It completed the limbs with almost no extra objects. In baseball, the arm extended naturally in both seeds.',
      'Bei Claudes Sichtprüfung lieferte T4a die saubersten Bilder. Die Gliedmaßen wurden ergänzt, und zusätzliche Objekte traten kaum auf. Im Baseballbild war der ausgestreckte Arm bei beiden Seeds recht natürlich.'),
    earlyArtifacts: tri(
      'T4b 和 T4c 与 T4a 使用同一固定目标，均把引导改为前密后疏，T4c 另对 MSE 的两端做模糊。网球 430225 出现红球、红色斑块和黄球，女子网球出现多余的球拍和一个篮球。一个可能原因是 Spatial 沿 RMS 归一化梯度方向按 1/步号更新 latent。第 1、2 步的更新 RMS 为 1.0、0.5，画面布局此时仍在成形。T4a 第 5 步才开始，第一次更新 RMS 为 0.2。',
      'T4b and T4c used the same fixed target as T4a and concentrated guidance early. T4c also blurred both inputs to the MSE. Tennis 430225 showed a red ball, a red blotch and a yellow ball. Women’s tennis showed an extra racket and a basketball. One possible explanation is that Spatial updates the latent along the RMS-normalized gradient with a scale of 1/step number. The update RMS was 1.0 and 0.5 at steps 1 and 2, while the layout was forming. T4a began at step 5 with an update RMS of 0.2.',
      'T4b und T4c verwendeten dasselbe feste Ziel wie T4a und legten mehr Guidance-Schritte an den Anfang. T4c zeichnete zusätzlich beide Eingaben der MSE-Berechnung weich. Im Tennisbild 430225 erschienen ein roter Ball, ein roter Fleck und ein gelber Ball. Im Damentennis erschienen ein zusätzlicher Schläger und ein Basketball. Eine mögliche Erklärung ist, dass Spatial das Latent entlang des RMS-normalisierten Gradienten mit dem Faktor 1/Schrittnummer aktualisiert. Der Update-RMS betrug in den Schritten 1 und 2 während der Bildkomposition 1,0 und 0,5. T4a begann bei Schritt 5 mit einem Update-RMS von 0,2.'),
    directArtifacts: tri('带 Direct 的 T1h、T1h_front、T2h 伪影最多，可见罐子、绿盘子、多只球拍和白块。',
      'T1h, T1h_front and T2h, all using Direct, showed the most artifacts, including cans, green plates, multiple rackets and white blocks.',
      'T1h, T1h_front und T2h mit Direct zeigten die meisten Artefakte, darunter Dosen, grüne Teller, mehrere Schläger und weiße Blöcke.'),
    errorFinding: tri('终图误差 final_mask_error_diag（每组 n=6）从 B0 的 {B0} 降至 T4a 的 {T4a}，为七组最低。T4b 为 {T4b}，T4c 为 {T4c}，T1h 为 {T1h}，T2h 为 {T2h}。T1h_front 的 {T1h_front} 高于 B0。',
      'Final mask error (n=6 per group) fell from {B0} for B0 to {T4a} for T4a, the lowest of the seven groups. T4b scored {T4b}, T4c {T4c}, T1h {T1h} and T2h {T2h}. T1h_front scored {T1h_front}, above B0.',
      'Der Endfehler (n=6 je Gruppe) sank von {B0} bei B0 auf {T4a} bei T4a, den niedrigsten Wert der sieben Gruppen. T4b erreichte {T4b}, T4c {T4c}, T1h {T1h} und T2h {T2h}. T1h_front lag mit {T1h_front} über B0.'),
    angleFinding: tri(
      '原始第 100 步 HybrIK 到固定目标的平均夹角为 B0 {B0}°、T1h {T1h}°、T1h_front {T1h_front}°、T2h {T2h}°、T4a {T4a}°、T4b {T4b}°、T4c {T4c}°。网球 430225 的生成预览上，手臂读数不稳定。去掉网球后的 HybrIK 角度更可靠。此时 T4a 的 HybrIK / OpenPose 角距为 {T4aHy}° / {T4aOp}°，T4c 为 {T4cHy}° / {T4cOp}°。这次最低终图误差与看图选出的 T4a 一致。误差和角度指标只衡量关节位置或骨段方向，无法识别伪影。',
      'The original step-100 mean HybrIK angles to the fixed target were B0 {B0}°, T1h {T1h}°, T1h_front {T1h_front}°, T2h {T2h}°, T4a {T4a}°, T4b {T4b}° and T4c {T4c}°. The arm estimates on generation previews of tennis 430225 are unstable. The HybrIK angles are more reliable when tennis is excluded. In this comparison, the HybrIK / OpenPose angles were {T4aHy}° / {T4aOp}° for T4a and {T4cHy}° / {T4cOp}° for T4c. T4a had the lowest final error and was also Claude’s visual choice. The error and angle metrics measure joint positions or bone directions and cannot detect artifacts.',
      'Die mittleren HybrIK-Winkel zum festen Ziel bei Schritt 100 lagen in der ursprünglichen Auswertung bei B0 {B0}°, T1h {T1h}°, T1h_front {T1h_front}°, T2h {T2h}°, T4a {T4a}°, T4b {T4b}° und T4c {T4c}°. Die Armschätzungen in den Generierungsvorschauen von Tennis 430225 schwanken. Ohne dieses Bild sind die HybrIK-Winkel verlässlicher. In diesem Vergleich betrugen die HybrIK- / OpenPose-Winkel {T4aHy}° / {T4aOp}° für T4a und {T4cHy}° / {T4cOp}° für T4c. T4a hatte den kleinsten Endfehler und lieferte auch bei Claudes Sichtprüfung die besten Bilder. Fehler- und Winkelmaße erfassen Gelenkpositionen oder Knochenrichtungen und erkennen keine Bildartefakte.'),
    metricNote: tri(
      '主列沿用 t4_groups.csv。最后一列的 HybrIK / OpenPose 均值剔除了网球 430225 的两个 seed，使用 t4_steps.csv 的第 100 步。终图误差本身已排除该图。括号内为有效轨迹数，closer / gap 只列 Direct 组。',
      'The main columns follow t4_groups.csv. The last column gives the step-100 HybrIK / OpenPose means from t4_steps.csv after excluding both seeds of tennis 430225. Final mask error already excludes that image. Parentheses show valid trajectory counts. Closer and gap are shown for the Direct groups.',
      'Die Hauptspalten folgen t4_groups.csv. Die letzte Spalte zeigt die HybrIK- / OpenPose-Mittelwerte bei Schritt 100 aus t4_steps.csv ohne die beiden Seeds von Tennis 430225. Der Endfehler schließt dieses Bild bereits aus. Die Zahl in Klammern gibt gültige Trajektorien an. Closer und Gap sind für die Direct-Gruppen aufgeführt.'),
    noTennis: tri('HybrIK / OpenPose · 去掉 430225', 'HybrIK / OpenPose · excluding 430225', 'HybrIK / OpenPose · ohne 430225'),
    raw: tri('原始数据', 'Source data', 'Quelldaten'),
    gifs: tri('GIF 并排对比', 'Side-by-side GIFs', 'GIFs im Direktvergleich'),
    viewer: tri('逐步查看', 'Step viewer', 'Schritte ansehen'),
    viewerNote: tri(
      '可切换 OpenPose、HybrIK、逐步重算老师、T2h 的第 20 步冻结快照和固定二维目标，并同步旋转三维视图。固定目标从第 1 步可看，用于 T4a/b/c 引导。HybrIK 和逐步老师显示引导前记录，OpenPose 显示保存的生成预览，第 100 步使用终图。',
      'Toggle OpenPose, HybrIK, the per-step teacher, T2h’s step-20 snapshot and the fixed 2D target independently. The 3D views support synchronized rotation. The fixed target is visible from step 1 and guides T4a/b/c. HybrIK and the per-step teacher use pre-guidance records. OpenPose uses the saved previews and the final image at step 100.',
      'OpenPose, HybrIK, der schrittweise neu berechnete Lehrer, die T2h-Momentaufnahme aus Schritt 20 und das feste 2D-Ziel lassen sich separat einblenden. Die 3D-Ansichten lassen sich synchron drehen. Das feste Ziel ist ab Schritt 1 sichtbar und steuert T4a/b/c. HybrIK und der schrittweise berechnete Lehrer verwenden Aufzeichnungen vor der Guidance. OpenPose nutzt die gespeicherten Vorschauen und bei Schritt 100 das Endbild.'),
    curves: tri('各引导步 Spatial 损失前后', 'Spatial loss before and after each guidance step', 'Spatial-Verlust vor und nach jedem Guidance-Schritt'),
    curvesNote: tri(
      '每点是同组同一步 8 条轨迹的损失中位数，记录在 Direct 更新之前。各图纵轴随本组数据缩放。可见线条、全图和模糊全图 MSE 的定义不同。',
      'Each point is the median loss across eight trajectories at that step, recorded before any Direct update. Each panel scales its vertical axis to its group. The skeleton-line, full-image and blurred full-image MSEs use different loss definitions.',
      'Jeder Punkt ist der Median des Verlusts über acht Trajektorien bei diesem Schritt, jeweils vor einem möglichen Direct-Update. Die vertikale Achse ist pro Gruppe skaliert. Die MSE auf Skelettlinien, im gesamten Bild und im weichgezeichneten Gesamtbild verwenden unterschiedliche Verlustdefinitionen.'),
    before: tri('Spatial 更新前', 'Before Spatial', 'Vor Spatial'),
    after: tri('Spatial 更新后', 'After Spatial', 'Nach Spatial'),
    early: tri('T1h_front · 早期老师到第 20 步的角距', 'T1h_front · Early teacher angles to step 20', 'T1h_front · Winkel früher Lehrer zu Schritt 20'),
    earlyNote: tri(
      '各步使用 Spatial 更新后实际交给 Direct 的老师，参照第 20 步引导前记录的老师。表中是去掉网球后的轨迹中位数。二维使用匹配遮挡骨段，四元数角距先对 21 个关节求平均。',
      'Each early step uses the teacher passed to Direct after Spatial, compared with the teacher recorded before guidance at step 20. The table gives trajectory medians after excluding tennis. The 2D measure uses matched occluded bones. Quaternion angles are first averaged over 21 joints.',
      'Jeder frühe Schritt verwendet den nach Spatial an Direct übergebenen Lehrer. Die Referenz ist der vor Guidance bei Schritt 20 aufgezeichnete Lehrer. Die Tabelle zeigt Trajektorienmediane ohne Tennis. Das 2D-Maß nutzt zugeordnete verdeckte Knochen. Quaternionen-Winkel werden zunächst über 21 Gelenke gemittelt.'),
    angle2d: tri('二维骨段角距', '2D bone angle', '2D-Knochenwinkel'),
    angleQuat: tri('四元数角距', 'Quaternion angle', 'Quaternionen-Winkel'),
    tennis: tri(
      '网球 430225 是从头前上方俯拍、人趴着，躯干被低下的头挡住、被透视压短。输入图上的 HybrIK 读数基本对。不稳定的是生成中预览图上的读数：同一张图在不同组、不同步上，手臂有时读对、有时读错。所以网球上依赖逐步 HybrIK 的指标（closer/gap、到固定目标的 HybrIK 角度）偏差大，“去掉网球”的列更可靠。',
      'Tennis image 430225 shows a person lying prone, photographed from above and in front of their head. The lowered head hides the torso, which is foreshortened by perspective. The input-image HybrIK readout is broadly correct. On generation previews for the same image, HybrIK sometimes gets the arm right and sometimes gets it wrong across groups and steps. This makes metrics that depend on those readouts, including closer/gap and the HybrIK angle to the fixed target, sensitive to errors on this case. The columns excluding tennis give more reliable values.',
      'Tennisbild 430225 zeigt eine bäuchlings liegende Person, von schräg oben vor dem Kopf fotografiert. Der gesenkte Kopf verdeckt den perspektivisch verkürzten Rumpf. HybrIK erfasst die Pose im Eingabebild weitgehend korrekt. In den Generierungsvorschauen desselben Bildes wird der Arm je nach Gruppe und Schritt mal richtig, mal falsch geschätzt. Dadurch sind Kennzahlen, die auf diesen HybrIK-Schätzungen beruhen, bei diesem Bild fehleranfällig. Das betrifft closer/gap und den HybrIK-Winkel zum festen Ziel. Die Spalten ohne Tennis liefern verlässlichere Werte.'),
    joints: tri(
      '遮挡关节按每条轨迹自己的预览选取，同一张图上的不同组可能选到不同关节。',
      'Occluded joints are selected from each trajectory’s own previews, so groups can use different joints for the same image.',
      'Verdeckte Gelenke werden anhand der Vorschauen jeder Trajektorie gewählt. Gruppen können daher für dasselbe Bild unterschiedliche Gelenke verwenden.'),
    baseline: tri(
      'B0 的图像、逐步记录和耗时复用同在 ws1 运行的 {baseline} 批次。',
      'B0 reuses images, step records and wall times from the {baseline} batch, also run on ws1.',
      'B0 verwendet Bilder, Schrittaufzeichnungen und Laufzeiten aus dem Batch {baseline}, der ebenfalls auf ws1 lief.'),
    ws2: tri(
      '用户于 11 月 19 日决定两台工作站分别跑不同实验，T4 仅在 ws1 执行。',
      'On November 19 the user assigned separate experiments to the two workstations. T4 ran only on ws1.',
      'Am 19. November wies der Nutzer den beiden Workstations unterschiedliche Experimente zu. T4 lief ausschließlich auf ws1.')
  };
})();
