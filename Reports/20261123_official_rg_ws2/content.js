'use strict';
(() => {
  const tri = (zh, en, de) => ({zh, en, de});
  const field = (id, label, definition, digits, unit, subsets = false, better = 'lower', step100 = false) =>
    ({id, label, definition, digits, unit, subsets, better, step100});
  const noGuidance = tri('无引导', 'No guidance', 'Keine Guidance');
  const pose = tri('全图姿态固定目标', 'Fixed whole-image pose target', 'Festes Posenziel für das gesamte Bild');
  const poseDepth = tri('固定姿态和逆深度目标，梯度分别归一化',
    'Fixed pose and inverse-depth targets with separately normalized gradients',
    'Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten');
  const rms = tri('框内 RMS 归一化，步长 1/s', 'Masked RMS normalization, step size 1/s',
    'RMS-Normierung innerhalb der Maske, Schrittweite 1/s');
  const adam = tri('每步新建 AdamW，lr 0.02，更新一次', 'Fresh AdamW each step, one update at lr 0.02',
    'Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02');
  const recur = tri('框内 RMS 归一化，步长 1/s，自循环 3 次', 'Masked RMS normalization, step size 1/s, 3 recurrence passes',
    'RMS-Normierung innerhalb der Maske, Schrittweite 1/s, 3 Wiederholungen');
  const group = (target, update, step) => ({target, update, step,
    desc: Object.fromEntries(Object.keys(target).map(lang => [lang, [target[lang], update[lang], step].join(' · ')]))
  });

  window.RG_SPEC = {
    title: tri('workstation{machine} · 官方 Readout Guidance 更新与自循环',
      'workstation{machine} · Official Readout Guidance updates and self-recurrence',
      'workstation{machine} · Offizielle Readout-Guidance-Updates und Selbstrekurrenz'),
    question: tri(
      '官方 AdamW 更新或 Universal Guidance 自循环能否让 T4a 与 Z1n 补出的肢体更准确、画面更干净？',
      'Can the official AdamW update or Universal Guidance self-recurrence improve limb accuracy and reduce artifacts in T4a and Z1n?',
      'Können das offizielle AdamW-Update oder die Selbstrekurrenz aus Universal Guidance die ergänzten Gliedmaßen von T4a und Z1n präziser machen und Artefakte reduzieren?'),
    groups: {
      B0: group(tri('原始 SDXL 补图', 'Native SDXL inpainting', 'Ursprüngliches SDXL-Inpainting'), noGuidance, '—'),
      T4a: group(pose, rms, '5, 10, …, 50'),
      Z1n: group(poseDepth, rms, '5, 10, …, 50'),
      O1: group(pose, adam, '0–49'),
      O1s: group(pose, adam, '5–49'),
      O2: group(poseDepth, adam, '0–49'),
      U1: group(pose, recur, '5, 10, …, 50'),
      U2: group(poseDepth, recur, '5, 10, …, 50')
    },
    fields: [
      field('final_mask_error_diag', tri('最终误差', 'Final mask error', 'Endfehler in der Maske'),
        tri('框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。',
          'Mean pixel distance from matched final-image OpenPose joints in the mask to the original-image skeleton, divided by the image diagonal.',
          'Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.'), 4, ''),
      field('hybrik_to_fixed_target_deg', tri('HybrIK 到固定目标', 'HybrIK to fixed target', 'HybrIK zum festen Ziel'),
        tri('第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。',
          'Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target.',
          'Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel.'), 1, '°', true, 'lower', true),
      field('step100_bone_2d_deg', tri('第 100 步 · 二维骨段', 'Step 100 · 2D bones', 'Schritt 100 · 2D-Knochen'),
        tri('第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。',
          'Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher.',
          'Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers.'), 1, '°', true, 'lower', true),
      field('step100_bone_3d_deg', tri('第 100 步 · 三维骨段', 'Step 100 · 3D bones', 'Schritt 100 · 3D-Knochen'),
        tri('第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。', 'Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.',
          'Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer.'), 1, '°', true, 'lower', true),
      field('step100_masked_quat_deg', tri('第 100 步 · 关节旋转', 'Step 100 · joint rotations', 'Schritt 100 · Gelenkrotationen'),
        tri('第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。', 'Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.',
          'Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer.'), 1, '°', true, 'lower', true),
      field('total_guidance_update_rms', tri('总推动量', 'Total guidance update RMS', 'Summierter RMS der Guidance-Updates'),
        tri('每条轨迹中，各步、各次引导更新的框内 RMS 之和。', 'Sum of masked update RMS values across steps and passes for each trajectory.',
          'Summe der RMS-Werte der Updates innerhalb der Maske über alle Schritte und Wiederholungen je Trajektorie.'), 2, '', false, 'none'),
      field('wall_minutes', tri('耗时（分钟）', 'Wall time (min)', 'Laufzeit (min)'),
        tri('每条轨迹的实际运行时间（分钟）。', 'Elapsed runtime per trajectory in minutes.',
          'Verstrichene Laufzeit je Trajektorie in Minuten.'), 1, '', false, 'none')
    ]
  };

  window.RG_MODELS = [
    {name: 'SDXL inpainting', url: 'https://arxiv.org/abs/2307.01952', text: tri(
      'U-Net 以文本、带黑框的输入图和 mask 为条件，逐步去噪。VAE 将 latent 解码为 RGB 预览和最终图。B0 使用 SDXL 原始采样流程。',
      'The U-Net denoises the latent conditioned on text, the black-masked input and the mask. The VAE decodes latents into RGB previews and the final image. B0 uses native SDXL sampling.',
      'Das U-Net entrauscht das Latent mit Text, schwarz maskierter Eingabe und Maske als Bedingungen. Der VAE dekodiert das Latent zu RGB-Vorschauen und zum Endbild. B0 nutzt das ursprüngliche SDXL-Sampling.')},
    {name: 'Readout Guidance', url: 'https://openaccess.thecvf.com/content/CVPR2024/papers/Luo_Readout_Guidance_Learning_Control_from_Diffusion_Features_CVPR_2024_paper.pdf', text: tri(
      '轻量姿态头从冻结 U-Net 的当前步特征预测二维骨架图。OpenPose 另从保存的 RGB 图像读取关节。',
      'A lightweight pose head predicts a 2D skeleton raster from the frozen U-Net’s current features. OpenPose estimates joints from saved RGB images.',
      'Ein leichter Pose-Kopf sagt aus den Merkmalen des eingefrorenen U-Nets ein 2D-Skelettraster voraus. OpenPose schätzt Gelenke in den gespeicherten RGB-Bildern.')},
    {name: 'HybrIK', url: 'https://arxiv.org/abs/2011.14672', text: tri(
      '结合神经预测和解析逆运动学，从单张 RGB 图像估计 SMPL 关节旋转、人体形状、三维关节和二维投影。',
      'HybrIK combines neural prediction with analytical inverse kinematics to estimate SMPL joint rotations, body shape, 3D joints and 2D projections from one RGB image.',
      'HybrIK verbindet neuronale Vorhersage mit analytischer inverser Kinematik und schätzt SMPL-Gelenkrotationen, Körperform, 3D-Gelenke und 2D-Projektionen aus einem RGB-Bild.')},
    {name: 'NRDF', url: 'https://arxiv.org/abs/2403.03122', text: tri(
      '学习合理关节旋转的黎曼距离场。从 HybrIK 姿态出发，在约束可见关节的同时优化旋转，得到老师姿态。',
      'NRDF learns a Riemannian distance field for plausible joint rotations. It optimizes rotations from a HybrIK estimate under visible-joint constraints to obtain the teacher pose.',
      'NRDF lernt ein riemannsches Distanzfeld für plausible Gelenkrotationen. Es optimiert eine HybrIK-Pose unter Vorgaben für sichtbare Gelenke und liefert die Lehrerpose.')},
    {name: 'Spatial', text: tri(
      'T4a 将二维姿态 readout 与全图目标的均方误差（MSE）反传到 latent。深度实验在同一更新流程里引入深度损失。',
      'T4a backpropagates the whole-image pose readout MSE to the latent. The depth experiment adds a depth loss to the same update procedure.',
      'T4a propagiert die MSE des Pose-Readouts über das gesamte Bild zum Latent zurück. Der Tiefenversuch ergänzt denselben Update-Ablauf um einen Tiefenverlust.')},
    {name: 'Direct', text: tri(
      'Direct 将 HybrIK 与老师的关节旋转角距经 HybrIK 和 VAE 反传到 latent。本批次只使用 readout 引导。',
      'Direct backpropagates angular distances between HybrIK and teacher joint rotations through HybrIK and the VAE to the latent. This batch uses readout guidance only.',
      'Direct propagiert die Winkelabstände zwischen Gelenkrotationen von HybrIK und Lehrer über HybrIK und VAE zum Latent zurück. Dieser Batch verwendet ausschließlich Readout Guidance.')},
    {name: 'SDXL Spatial Depth Readout', url: 'https://huggingface.co/g-luo/readout-guidance', text: tri(
      '官方深度头以 MiDaS 相对逆深度监督，在 SDXL base 的特征上训练。它以三个通道输出深度图，训练目标范围为 [−1, 1]。通常近处的逆深度值更大。',
      'The released depth head was trained on SDXL base features with MiDaS relative inverse-depth supervision. It outputs a three-channel map with training targets in [−1, 1]. Nearer surfaces typically have higher inverse-depth values.',
      'Der veröffentlichte Tiefenkopf wurde auf Merkmalen von SDXL base mit relativer inverser Tiefe von MiDaS trainiert. Er gibt eine Karte mit drei Kanälen und Trainingszielen in [−1, 1] aus. Nähere Flächen haben typischerweise höhere inverse Tiefenwerte.')}
  ];

  window.RG_SOURCES = {
    adam: [
      ['rg_pipeline.py', 'https://github.com/google-research/readout_guidance/blob/main/readout_guidance/rg_pipeline.py#L147-L172'],
      ['spatial.yaml', 'https://github.com/google-research/readout_guidance/blob/main/configs/spatial.yaml#L28-L33']
    ],
    recurrence: [
      ['Universal Guidance §3.3', 'https://openaccess.thecvf.com/content/CVPR2023W/GCV/papers/Bansal_Universal_Guidance_for_Diffusion_Models_CVPRW_2023_paper.pdf'],
      ['ddim_with_grad.py', 'https://github.com/arpitbansal297/Universal-Guided-Diffusion/blob/main/stable-diffusion-guided/ldm/models/diffusion/ddim_with_grad.py#L184-L196']
    ]
  };

  window.RG_TEXT = {
    models: tri('模型介绍', 'Models and setup', 'Modelle und Versuchsaufbau'),
    finalOverview: tri('最终图总览', 'Final image overview', 'Übersicht der Endbilder'),
    conclusion: tri('结论', 'Conclusions', 'Ergebnisse'),
    metrics: tri('关键指标', 'Key metrics', 'Kennzahlen'),
    figures: tri('图', 'Figures', 'Abbildungen'),
    notes: tri('注意事项', 'Notes', 'Hinweise'),
    input: tri('带黑框的输入', 'Black-masked input', 'Schwarz maskierte Eingabe'),
    teacher: tri('固定 NRDF 老师', 'Fixed NRDF teacher', 'Fester NRDF-Lehrer'),
    raster: tri('二维骨架图', '2D skeleton raster', '2D-Skelettraster'),
    depthMap: tri('SMPL 逆深度图', 'SMPL inverse-depth map', 'Inverse SMPL-Tiefenkarte'),
    latentFlow: tri('更新框内 latent', 'Update masked latent', 'Latent in der Maske aktualisieren'),
    setup: tri('第 0 步与引导步 · 准备目标', 'Step 0 and guidance steps · targets', 'Schritt 0 und Guidance-Schritte · Ziele'),
    prepare: tri(
      '从黑框输入读一次 HybrIK，用可见二维关节约束 NRDF。老师补出的遮挡肢体接到可见父关节，按可见骨长缩放，得到 T4a 的固定二维骨架目标。用第 0 步老师的 SMPL 网格和 HybrIK 相机渲染整图逆深度及身体覆盖区域。',
      'Run HybrIK once on the black-masked input and use visible 2D joints to constrain NRDF. Attach the teacher’s occluded limbs to visible parent joints and scale them to visible bone lengths to form T4a’s fixed 2D target. Render inverse depth and body coverage across the image from the step-0 teacher’s SMPL mesh and HybrIK camera.',
      'HybrIK liest die schwarz maskierte Eingabe einmal. Sichtbare 2D-Gelenke beschränken NRDF. Die verdeckten Gliedmaßen des Lehrers werden an sichtbare Elterngelenke angesetzt und an sichtbare Knochenlängen angepasst. So entsteht das feste 2D-Ziel von T4a. Das SMPL-Mesh des Lehrers aus Schritt 0 und die HybrIK-Kamera liefern inverse Tiefe und Körperabdeckung im gesamten Bild.'),
    probe: tri(
      'NRDF 探测是每一步用 HybrIK 读当前预览，再用 NRDF 算出老师姿态。探测只记录，不参与引导。所有引导组使用第 0 步准备的固定目标。',
      'An NRDF probe runs HybrIK on the current preview and uses NRDF to compute a teacher pose at each step. The pose is logged for diagnosis. All guided groups use the fixed target prepared at step 0 for guidance.',
      'Bei der NRDF-Diagnose schätzt HybrIK in jedem Schritt die Pose in der aktuellen Vorschau. NRDF berechnet daraus eine Lehrerpose, die zur Diagnose protokolliert wird. Alle Gruppen mit Guidance verwenden für die Guidance das feste Ziel aus Schritt 0.'),
    align: tri(
      '每次引导都用框外的身体像素，把老师逆深度对齐到当前深度 readout。以条件分支三个通道的均值为观测，用最小二乘拟合尺度 a 和偏移 b。更新前后共用该步的对齐结果。深度 MSE 只在框内老师遮挡肢体覆盖区域计算，128 × 128 网格上扩一格，仍限制在框内。',
      'At each guidance step, use body pixels outside the mask to align the teacher’s inverse depth to the current readout. Fit scale a and offset b by least squares against the conditional branch’s channel mean. Reuse that fit for the before and after losses. Depth MSE is confined to the teacher’s occluded-limb support inside the mask, dilated by one cell on the 128 × 128 grid and clipped to the mask.',
      'Bei jedem Guidance-Schritt wird die inverse Tiefe des Lehrers auf Körperpixeln außerhalb der Maske an das aktuelle Readout angepasst. Die Methode der kleinsten Quadrate bestimmt Skalierung a und Versatz b aus dem Kanalmittel des konditionierten Zweigs. Dieselbe Anpassung gilt vor und nach dem Update. Die Tiefen-MSE wird auf der verdeckten Gliedmaße des Lehrers innerhalb der Maske berechnet. Auf dem 128 × 128-Raster wird der Bereich um eine Zelle erweitert und auf die Maske begrenzt.'),
    updates: tri('更新方式', 'Update rules', 'Update-Verfahren'),
    adam: tri(
      '官方 Readout Guidance 每个引导步都新建一次 AdamW（lr 0.02，权重衰减 0），对当前 latent 更新一次，并将 CFG 两个分支的损失相加。首步近似 −0.02 · sign(g)，梯度很小时 ε 会减小实际步长。官方空间配置按 0 起算，在 0–49 步引导。此补图实验把引导更新限制在遮挡框内，官方实现更新整张 latent。',
      'Official Readout Guidance creates a fresh AdamW optimizer at each guided step (lr 0.02, weight decay 0). It sums the losses from both CFG branches and updates the current latent once. The first update is approximately −0.02 · sign(g), with ε reducing the update for very small gradients. The released spatial configuration guides zero-based steps 0–49. This inpainting experiment restricts guidance updates to the occluded box. The official implementation updates the full latent.',
      'Readout Guidance erzeugt pro Guidance-Schritt einen neuen AdamW-Optimierer (Lernrate 0,02, Gewichtszerfall 0). Es summiert die Verluste beider CFG-Zweige und aktualisiert das aktuelle Latent einmal. Das erste Update entspricht näherungsweise −0,02 · sign(g), wobei ε das Update bei sehr kleinen Gradienten abschwächt. Die veröffentlichte Spatial-Konfiguration verwendet die nullbasierten Schritte 0–49. Dieser Inpainting-Versuch beschränkt die Guidance-Updates auf die Maske. Die offizielle Implementierung aktualisiert das gesamte Latent.'),
    normalization: tri(
      'T4a 把梯度除以框内 RMS，再乘 1/s 沿负梯度更新，保留各元素的相对大小。Z1n、O2、U2 先把姿态和深度梯度分别除以各自的框内 RMS，再按 1∶1 相加。Z1n、U2 再归一化合成梯度并乘 1/s，O2 把合成梯度交给 AdamW。',
      'T4a divides the gradient by its RMS inside the mask and takes a step of 1/s along the negative direction, preserving relative magnitudes. Z1n, O2 and U2 normalize pose and depth gradients by their own masked RMS, then sum them with equal weights. Z1n and U2 normalize the sum again and scale it by 1/s. O2 feeds the sum to AdamW.',
      'T4a teilt den Gradienten durch seinen RMS innerhalb der Maske und geht mit Schrittweite 1/s in negativer Gradientenrichtung. Die relativen Beträge bleiben erhalten. Z1n, O2 und U2 normieren Posen- und Tiefengradienten jeweils mit ihrem RMS innerhalb der Maske und addieren sie gleich gewichtet. Z1n und U2 normieren die Summe erneut und skalieren sie mit 1/s. O2 übergibt die Summe an AdamW.'),
    recurrence: tri(
      'U1、U2 每次先引导一次、再用 Euler 去噪一步，然后加方差为 σₜ² − σₜ₋₁² 的高斯噪声，退回当前噪声等级。按 Universal Guidance 论文的自循环做 k = 3 次，第三次直接保留去噪结果。公开 DDIM 代码在退出内循环时用 x_prev 覆盖最后一次加噪赋值，循环内的加噪结果仍供下一轮使用。',
      'Each U1 or U2 pass applies guidance, takes one Euler denoising step and adds Gaussian noise with variance σₜ² − σₜ₋₁² to return to the current noise level. The self-recurrence follows the Universal Guidance paper with k = 3 and keeps the denoised result on the third pass. The released DDIM code overwrites the final re-noising assignment with x_prev when it exits the inner loop. Intermediate re-noised values feed the next pass.',
      'Jeder Durchlauf von U1 oder U2 wendet Guidance an, entrauscht mit einem Euler-Schritt und kehrt durch Gaußrauschen mit Varianz σₜ² − σₜ₋₁² zur aktuellen Rauschstufe zurück. Die Selbstrekurrenz folgt der Veröffentlichung zu Universal Guidance mit k = 3. Der dritte Durchlauf übernimmt das entrauschte Ergebnis. Der veröffentlichte DDIM-Code überschreibt beim Verlassen der inneren Schleife die letzte Rauschzuweisung mit x_prev. Die Zwischenwerte mit erneutem Rauschen gehen in den jeweils nächsten Durchlauf ein.'),
    conditions: tri(
      'workstation{machine} 完成 5 个新组，共 30 条轨迹。三张图各用 seed 100、101。Euler 100 步，CFG 7.5，strength 1，逐步估计骨长。',
      'Workstation{machine} completed 30 trajectories across 5 new groups. Each of the three images uses seeds 100 and 101. Runs used 100 Euler steps, CFG 7.5, strength 1 and per-step bone-length estimates.',
      'Workstation{machine} berechnete 30 Trajektorien in fünf neuen Gruppen. Jedes der drei Bilder verwendet die Seeds 100 und 101. Die Läufe nutzten 100 Euler-Schritte, CFG 7,5, Strength 1 und schrittweise Knochenlängenschätzungen.'),
    target: tri('目标', 'Target', 'Ziel'),
    steps: tri('引导步', 'Guidance steps', 'Guidance-Schritte'),
    indexing: tri(
      'O1、O1s、O2 的安排沿用官方的 0 起算索引。逐步查看器及 CSV 按 1 起算，分别显示为 1–50、6–50、1–50。RMS 组的 1/s 和表里的 5、10、…、50 均使用从 1 起算的步号。',
      'The O1, O1s and O2 schedules use the official zero-based indices. The viewer and CSV use one-based steps and show 1–50, 6–50 and 1–50, respectively. For the RMS groups, 1/s and steps 5, 10, …, 50 use one-based numbering.',
      'Die Zeitpläne für O1, O1s und O2 verwenden die offiziellen nullbasierten Indizes. Schrittansicht und CSV zählen ab eins und zeigen entsprechend 1–50, 6–50 bzw. 1–50. Für die RMS-Gruppen zählen 1/s und die Schritte 5, 10, …, 50 ab eins.'),
    finalOverviewNote: tri(
      '每行对应一张图和一个 seed。八组均裁到同一个遮挡框。点击即可查看完整终图。',
      'Each row shows one image and seed. All eight groups display the same mask crop. Click any crop for the full final image.',
      'Jede Zeile zeigt ein Bild und einen Seed. Alle acht Gruppen zeigen denselben Maskenausschnitt. Ein Klick öffnet das vollständige Endbild.'),
    adamVisual: tri(
      'O1 和 O1s 在网球图上出现手写字状涂鸦，seed 101 还有一片褐色涂抹。女子网球 seed 101 出现细长的粉色棍。',
      'In O1 and O1s the tennis image shows scribbles resembling handwriting, with a brown smear at seed 101. A long, thin pink stick appears in women’s tennis at seed 101.',
      'In O1 und O1s erscheinen beim Tennis Kritzeleien, die an Handschrift erinnern. Bei Seed 101 kommt ein brauner Schmierfleck hinzu. Beim Damentennis erscheint bei Seed 101 ein langer, dünner rosa Stab.'),
    baseballWs1: tri(
      '棒球 seed 101 的 O1 留下一个浮球和一根橙色条状物，手臂缺失。O1s 补出一条伸出去的偏褐色手臂，球仍浮在旁边。',
      'In baseball at seed 101, O1 leaves a floating ball and an orange bar, with the arm missing. O1s generates an extended, brownish arm, and the ball still floats nearby.',
      'Beim Baseball mit Seed 101 bleiben in O1 ein schwebender Ball und ein orangefarbener Streifen übrig. Der Arm fehlt. O1s erzeugt einen ausgestreckten, bräunlichen Arm. Der Ball schwebt weiterhin daneben.'),
    baseballWs2: tri(
      '棒球 seed 101 的 O1 和 O1s 只剩一个浮着的球，手臂缺失。',
      'In baseball at seed 101, O1 and O1s leave a floating ball with the arm missing.',
      'Beim Baseball mit Seed 101 bleibt in O1 und O1s ein schwebender Ball übrig. Der Arm fehlt.'),
    recurseVisual: tri(
      'U1 在棒球 seed 100 生成一块写有字的牌子，seed 101 出现一小段涂鸦文字，女子网球多出球拍。O2 和 U2 也出现额外物体，包括球拍和橙色条。',
      'U1 adds a sign with lettering in baseball at seed 100, a short scribble at seed 101 and an extra racket in women’s tennis. O2 and U2 also add objects, including rackets and orange strips.',
      'U1 fügt beim Baseball bei Seed 100 ein beschriftetes Schild und bei Seed 101 eine kleine Kritzelei hinzu. Beim Damentennis erscheint ein weiterer Schläger. Auch O2 und U2 fügen Objekte wie Schläger und orangefarbene Streifen hinzu.'),
    adamNumbersWs1: tri(
      '去掉网球后，O1 的最终误差为 {o1}，接近 B0 的 {b0}。O1s 降到 {o1s}，二维／三维方向角为 {o1s2d}／{o1s3d}，图中的伪影仍可见。',
      'Excluding tennis, O1’s final error is {o1}, close to B0’s {b0}. O1s reaches {o1s} with 2D and 3D direction errors of {o1s2d} and {o1s3d}. The artifacts are still visible.',
      'Ohne Tennis liegt der Endfehler von O1 bei {o1}, nahe bei B0 mit {b0}. O1s erreicht {o1s} bei 2D- und 3D-Richtungsfehlern von {o1s2d} und {o1s3d}. Die Artefakte sind weiterhin sichtbar.'),
    adamNumbersWs2: tri(
      '去掉网球后，O1 和 O1s 的最终误差为 {o1}、{o1s}，都接近 B0 的 {b0}。两组都有更新量，但对最终姿态的改善很小。跳过前五步收效有限。',
      'Excluding tennis, O1 and O1s have final errors of {o1} and {o1s}, close to B0’s {b0}. Both register measurable updates with little improvement to the final pose. Skipping the first five steps had limited effect.',
      'Ohne Tennis haben O1 und O1s Endfehler von {o1} und {o1s}, nahe bei B0 mit {b0}. Beide weisen messbare Updates auf, die Endpose verbessert sich dabei nur wenig. Das Auslassen der ersten fünf Schritte hatte wenig Wirkung.'),
    adamHypothesis: tri(
      '一种解释是，重建 AdamW 后，弱梯度分量的更新幅度可能接近强分量，近似噪声的分量也能影响结果。RMS 归一化保留这些分量的相对大小。',
      'One possible explanation is that resetting AdamW can give weak gradient components update magnitudes close to those of strong components, allowing noise-like components to influence the result. RMS normalization preserves their relative magnitudes.',
      'Eine mögliche Erklärung ist, dass nach dem Zurücksetzen von AdamW die Updates schwacher Gradientenkomponenten ähnlich groß wie die starker Komponenten sein können. Dadurch können auch rauschähnliche Komponenten das Ergebnis beeinflussen. RMS-Normierung erhält ihre relativen Beträge.'),
    recurseNumbers: tri(
      '去掉网球后，U1 的二维／三维方向角为 {u12d}／{u13d}，最终误差 {u1} 接近 T4a 的 {t4a}。U1、U2 的总推动量为 {u1rms}，约为 T4a、Z1n 的三倍。额外球拍和文字表明，这里的自循环未能减少伪影。O2、U2 的最终误差均高于 Z1n。',
      'Excluding tennis, U1 reaches 2D and 3D direction errors of {u12d} and {u13d}. Its final error of {u1} is close to T4a’s {t4a}. U1 and U2 accumulate {u1rms} in update RMS, about three times T4a and Z1n. The extra rackets and lettering show that self-recurrence failed to reduce artifacts here. O2 and U2 both have higher final errors than Z1n.',
      'Ohne Tennis erreicht U1 2D- und 3D-Richtungsfehler von {u12d} und {u13d}. Der Endfehler von {u1} liegt nahe bei T4a mit {t4a}. U1 und U2 summieren sich auf einen Update-RMS von {u1rms}, etwa das Dreifache von T4a und Z1n. Zusätzliche Schläger und Schrift zeigen, dass die Selbstrekurrenz die Artefakte hier nicht verringerte. O2 und U2 haben höhere Endfehler als Z1n.'),
    machineObservation: tri(
      '总览对比中，棒球 seed 101 这条轨迹贡献了 O1s 两台机器间的大部分指标差异，提示该更新方式可能对运行中的微小数值差异敏感。',
      'In the report hub comparison, the baseball trajectory at seed 101 accounts for most of the gap between machines on O1s, suggesting sensitivity to small numerical differences between runs.',
      'Im Vergleich der Berichtsübersicht erklärt die Baseball-Trajektorie mit Seed 101 den größten Teil des Unterschieds bei O1s zwischen den Workstations, was auf eine Empfindlichkeit gegenüber kleinen numerischen Abweichungen zwischen den Läufen hindeutet.'),
    takeaway: tri(
      '这批补图中，官方 AdamW 更新的画面表现更差。自循环改善了部分方向指标，仍产生伪影。T4a 的终图最干净，Z1n 的最终误差最低，但会多出球拍。',
      'In this inpainting batch, the official AdamW updates gave worse visual results. Self-recurrence improved some angle metrics and still produced artifacts. T4a gave the cleanest images, while Z1n had the lowest final error and sometimes added a racket.',
      'In diesem Inpainting-Batch lieferte das offizielle AdamW-Update schlechtere Bilder. Die Selbstrekurrenz verbesserte einige Winkelmetriken und erzeugte weiterhin Artefakte. T4a lieferte die saubersten Bilder. Z1n hatte den niedrigsten Endfehler und fügte gelegentlich einen Schläger hinzu.'),
    metricNote: tri(
      '各数值是有效轨迹的等权均值，括号内是有效 n。角度行按“全部／去掉网球（430225）”显示。最终误差在网球图上无可用匹配值，各组有效 n 都为 4。总推动量和耗时取全部六条轨迹。',
      'Values are equally weighted means over valid trajectories. Parentheses show the valid n. Angle rows show all cases / excluding tennis (430225). The tennis case has no valid joint matches for the final error, so every group has n = 4 for this metric. Total guidance update RMS and wall time use all six trajectories.',
      'Die Werte sind gleich gewichtete Mittel über gültige Trajektorien. In Klammern steht das gültige n. Winkelzeilen zeigen alle Fälle / ohne Tennis (430225). Für den Endfehler gibt es beim Tennis keine gültigen Gelenkzuordnungen, daher gilt hier n = 4 je Gruppe. Der summierte Update-RMS und die Laufzeit verwenden alle sechs Trajektorien.'),
    withoutTennis: tri('去掉网球（430225）。', 'Excluding tennis (430225).', 'Ohne Tennis (430225).'),
    raw: tri('分析 CSV', 'Analysis CSVs', 'Analyse-CSV-Dateien'),
    gifs: tri('GIF 对比', 'GIF comparison', 'GIF-Vergleich'),
    full: tri('完整 100 步', 'All 100 steps', 'Alle 100 Schritte'),
    teacherGif: tri('NRDF 探测', 'NRDF probes', 'NRDF-Diagnose'),
    middle: tri('第 40–60 步', 'Steps 40–60', 'Schritte 40–60'),
    viewer: tri('逐步查看', 'Step-by-step viewer', 'Schrittansicht'),
    viewerNote: tri(
      '查看器和 GIF 中的 readout 是二维姿态读数。NRDF 逐步探测仅供诊断。固定二维目标可单独叠加。',
      'The readout shown in the viewer and GIFs is the 2D pose readout. The stepwise NRDF probes are diagnostic. The fixed 2D target is available as a separate overlay.',
      'Die Schrittansicht und die GIFs zeigen das 2D-Pose-Readout. Die schrittweisen NRDF-Abfragen dienen der Diagnose. Das feste 2D-Ziel lässt sich separat einblenden.'),
    teacherLayer: tri('NRDF 探测', 'NRDF probe', 'NRDF-Diagnose'),
    targetLayer: tri('固定二维目标', 'Fixed 2D target', 'Festes 2D-Ziel'),
    chart: tri('每步更新的框内 RMS', 'Masked update RMS by step', 'Update-RMS innerhalb der Maske je Schritt'),
    chartHelp: tri(
      '点标出实际发生引导的步，纵轴是该步各次更新的框内 RMS 之和。U1、U2 每步各有三次更新，去噪和回退噪声均不计入。可切换纵轴范围细看 AdamW，或展开表格查看每次更新。',
      'Dots mark guided steps. The y-axis sums the masked RMS across all updates in each step. U1 and U2 make three updates per guided step. The sum excludes denoising and re-noising. Change the y-axis range to inspect AdamW or expand the table for individual updates.',
      'Punkte markieren Schritte mit Guidance. Die y-Achse summiert den RMS der Updates innerhalb der Maske je Schritt. U1 und U2 führen je Guidance-Schritt drei Updates aus. Entrauschen und erneutes Verrauschen gehen nicht in die Summe ein. Der Achsenbereich lässt sich für AdamW ändern. Die Tabelle zeigt die einzelnen Updates.'),
    range: tri('纵轴范围', 'Y-axis range', 'Bereich der y-Achse'),
    allUpdates: tri('全部更新（0–0.60）', 'All updates (0–0.60)', 'Alle Updates (0–0,60)'),
    zoomUpdates: tri('放大低值（0–0.025）', 'Zoom in on small updates (0–0.025)', 'Kleine Updates vergrößern (0–0,025)'),
    axis: tri('框内 RMS', 'Masked RMS', 'RMS in der Maske'),
    step: tri('步号（从 1 起算）', 'Step (one-based)', 'Schritt (ab eins)'),
    passes: tri('各次更新', 'Individual updates', 'Einzelne Updates'),
    values: tri('逐步数值', 'Step values', 'Schrittwerte'),
    sample: tri(
      '样本量小。每组只有三张图 × 两个 seed，去掉网球后是两张图 × 两个 seed。',
      'The sample is small. Each group has three images and two seeds. Excluding tennis leaves two images and two seeds.',
      'Die Stichprobe ist klein. Jede Gruppe umfasst drei Bilder mit je zwei Seeds. Ohne Tennis bleiben zwei Bilder mit je zwei Seeds.'),
    reuse: tri(
      'B0 取自本批次 reference_b0（原批次 {baseline}），T4a 取自本批次 reference_t4a（{referenceT4a} 复用原批次 {originalT4a}），Z1n 取自 {z1n}。',
      'B0 comes from this batch’s reference_b0 (original batch {baseline}). T4a comes from reference_t4a ({referenceT4a} reused the original batch {originalT4a}). Z1n comes from {z1n}.',
      'B0 stammt aus reference_b0 dieses Batchs (ursprünglicher Batch {baseline}). T4a stammt aus reference_t4a ({referenceT4a} übernahm den ursprünglichen Batch {originalT4a}). Z1n stammt aus {z1n}.'),
    reuseWs1: tri('新组与复用组均来自 ws1。',
      'The new and reused groups all come from ws1.',
      'Die neuen und übernommenen Gruppen stammen alle von Workstation1.'),
    reuseWs2: tri('五个新组在 ws2 运行，B0、T4a、Z1n 来自 ws1，因此新组与复用组的比较跨机器。',
      'The five new groups ran on ws2. Comparisons against the reused B0, T4a and Z1n groups from ws1 span two machines.',
      'Die fünf neuen Gruppen liefen auf Workstation2. Vergleiche mit den übernommenen Gruppen B0, T4a und Z1n von Workstation1 erstrecken sich über zwei Maschinen.'),
    tennisNote: tri(
      '网球（430225）的逐步 HybrIK 有肢体错配，读数不可靠。定量解读以“去掉网球”为准，终图总览保留这些图。',
      'Stepwise HybrIK on tennis (430225) sometimes assigns the wrong limbs, so its readings are unreliable. Use the tennis-excluded metrics for quantitative interpretation. The final overview includes these images.',
      'Die schrittweisen HybrIK-Schätzungen ordnen beim Tennis (430225) teilweise Gliedmaßen falsch zu und sind daher unzuverlässig. Für die quantitative Auswertung gelten die Werte ohne Tennis. Die Endbildübersicht enthält auch diese Bilder.')
  };
})();
