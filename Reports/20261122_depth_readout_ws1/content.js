'use strict';
(() => {
  const tri = (zh, en, de) => ({zh, en, de});
  const field = (id, label, definition, digits, unit, subsets = false, better = 'lower') =>
    ({id, label, definition, digits, unit, subsets, better});

  window.DEPTH_SPEC = {
    title: tri('ws1 · SDXL 深度 readout', 'ws1 · SDXL depth readout', 'ws1 · SDXL-Tiefen-Readout'),
    question: tri(
      '从 T4a 出发，加上官方深度头，补出的遮挡肢体能否更接近老师的三维方向，同时保持画面自然？',
      'Can adding the released depth head to T4a bring reconstructed limbs closer to the teacher’s 3D directions while keeping the images natural?',
      'Bringt der veröffentlichte Tiefenkopf die ergänzten Gliedmaßen gegenüber T4a näher an die 3D-Richtungen des Lehrers und bleiben die Bilder dabei natürlich?'
    ),
    groups: {
      B0: tri('原始 SDXL 补图，复用。', 'Native SDXL inpainting, reused.', 'Unverändertes SDXL-Inpainting aus dem früheren Batch.'),
      T4a: tri('全图姿态 Spatial，使用第 0 步准备的固定目标，复用。', 'Whole-image pose Spatial with a fixed target prepared at step 0, reused.', 'Pose-Spatial auf dem gesamten Bild mit festem Ziel aus Schritt 0, aus dem früheren Batch.'),
      Z0: tri('只用深度项，权重 1，复用第一轮。', 'Depth only, weight 1, reused from round 1.', 'Nur der Tiefenterm mit Gewicht 1, übernommen aus Runde 1.'),
      Z1n: tri('姿态和深度梯度分别归一化，按 1 : 1 合并。', 'Normalize the pose and depth gradients separately and combine them at 1 : 1.', 'Pose- und Tiefengradienten getrennt normieren und im Verhältnis 1 : 1 kombinieren.'),
      Z4n: tri('姿态和深度梯度分别归一化，按 1 : 4 合并。', 'Normalize the pose and depth gradients separately and combine them at 1 : 4.', 'Pose- und Tiefengradienten getrennt normieren und im Verhältnis 1 : 4 kombinieren.')
    },
    fields: [
      field('final_mask_error_diag', tri('最终误差', 'Final mask error', 'Endfehler in der Maske'),
        tri('框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。',
          'Mean pixel distance from matched final-image OpenPose joints in the mask to the original-image skeleton, divided by the image diagonal.',
          'Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.'), 4, ''),
      field('hybrik_to_fixed_target_deg', tri('HybrIK 到固定目标', 'HybrIK to fixed target', 'HybrIK zum festen Ziel'),
        tri('第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。',
          'Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target.',
          'Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel.'), 1, '°', true),
      field('openpose_to_fixed_target_deg', tri('OpenPose 到固定目标', 'OpenPose to fixed target', 'OpenPose zum festen Ziel'),
        tri('终图 OpenPose 到固定二维目标的匹配遮挡骨段平均夹角。', 'Mean 2D angle between matched occluded bones from OpenPose on the final image and the fixed target.',
          'Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen aus OpenPose im Endbild und im festen Ziel.'), 1, '°', true),
      field('step100_masked_quat_deg', tri('第 100 步 · 关节旋转', 'Step 100 · joint rotations', 'Schritt 100 · Gelenkrotationen'),
        tri('第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。', 'Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.',
          'Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer.'), 1, '°', true),
      field('step100_bone_3d_deg', tri('第 100 步 · 三维骨段', 'Step 100 · 3D bones', 'Schritt 100 · 3D-Knochen'),
        tri('第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。', 'Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.',
          'Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer.'), 1, '°', true),
      field('step100_bone_2d_deg', tri('第 100 步 · 二维骨段', 'Step 100 · 2D bones', 'Schritt 100 · 2D-Knochen'),
        tri('第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。',
          'Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher.',
          'Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers.'), 1, '°', true),
      field('pose_drop_pct_median', tri('姿态项每步降幅', 'Pose loss drop per update', 'Rückgang des Posenverlusts je Update'),
        tri('逐轨迹取每次更新的姿态损失百分比降幅中位数，再对轨迹取均值。', 'Mean across trajectories of their median per-update percentage drop in pose loss.',
          'Mittel über Trajektorien ihrer medianen prozentualen Abnahme des Posenverlusts je Update.'), 1, '%', false, 'none'),
      field('depth_drop_pct_median', tri('深度项每步降幅', 'Depth loss drop per update', 'Rückgang des Tiefenverlusts je Update'),
        tri('逐轨迹取每次更新的深度损失百分比降幅中位数，再对轨迹取均值。', 'Mean across trajectories of their median per-update percentage drop in depth loss.',
          'Mittel über Trajektorien ihrer medianen prozentualen Abnahme des Tiefenverlusts je Update.'), 1, '%', false, 'none'),
      field('depth_pose_gradient_cosine', tri('两项梯度余弦（中位）', 'Pose–depth gradient cosine (median)', 'Kosinus zwischen Pose- und Tiefengradient (Median)'),
        tri('在遮挡框内计算两项梯度的余弦，合并组内所有引导步后取中位数。',
          'Median cosine between the two masked gradients, pooled across all guidance updates in the group.',
          'Median des Kosinus zwischen beiden Gradienten innerhalb der Maske über alle Guidance-Updates der Gruppe.'), 2, '', false, 'none'),
      field('depth_alignment_rmse_median', tri('深度对齐 RMSE', 'Depth alignment RMSE', 'RMSE der Tiefenanpassung'),
        tri('逐轨迹取框外身体像素上的深度拟合 RMSE 中位数，再对轨迹取均值。',
          'Mean across trajectories of their median depth-fit RMSE on body pixels outside the mask.',
          'Mittel über Trajektorien ihres medianen RMSE der Tiefenanpassung auf Körperpixeln außerhalb der Maske.'), 3, ''),
      field('wall_minutes', tri('耗时', 'Wall time', 'Laufzeit'),
        tri('每条轨迹的实际运行时间（分钟）。', 'Elapsed runtime per trajectory in minutes.', 'Verstrichene Laufzeit je Trajektorie in Minuten.'), 1, ' min', false, 'none')
    ]
  };

  window.DEPTH_MODELS = [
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

  window.DEPTH_TEXT = {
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
      'NRDF 探测是每一步用 HybrIK 读当前预览，再用 NRDF 算出老师姿态。探测只记录，不参与引导。T4a 和各 Z 组使用第 0 步准备的固定目标。',
      'An NRDF probe runs HybrIK on the current preview and uses NRDF to compute a teacher pose at each step. The pose is logged for diagnosis. T4a and the Z groups use the fixed target prepared at step 0 for guidance.',
      'Bei der NRDF-Diagnose schätzt HybrIK in jedem Schritt die Pose in der aktuellen Vorschau. NRDF berechnet daraus eine Lehrerpose, die zur Diagnose protokolliert wird. T4a und die Z-Gruppen verwenden für die Guidance das feste Ziel aus Schritt 0.'),
    align: tri(
      '每次引导都用框外的身体像素，把老师逆深度对齐到当前深度 readout。以条件分支三个通道的均值为观测，用最小二乘拟合尺度 a 和偏移 b。更新前后共用该步的对齐结果。深度 MSE 只在框内老师遮挡肢体覆盖区域计算，128 × 128 网格上扩一格，仍限制在框内。',
      'At each guidance step, use body pixels outside the mask to align the teacher’s inverse depth to the current readout. Fit scale a and offset b by least squares against the conditional branch’s channel mean. Reuse that fit for the before and after losses. Depth MSE is confined to the teacher’s occluded-limb support inside the mask, dilated by one cell on the 128 × 128 grid and clipped to the mask.',
      'Bei jedem Guidance-Schritt wird die inverse Tiefe des Lehrers auf Körperpixeln außerhalb der Maske an das aktuelle Readout angepasst. Die Methode der kleinsten Quadrate bestimmt Skalierung a und Versatz b aus dem Kanalmittel des konditionierten Zweigs. Dieselbe Anpassung gilt vor und nach dem Update. Die Tiefen-MSE wird auf der verdeckten Gliedmaße des Lehrers innerhalb der Maske berechnet. Auf dem 128 × 128-Raster wird der Bereich um eine Zelle erweitert und auf die Maske begrenzt.'),
    checks: tri('深度核对图', 'Depth checks', 'Tiefenkontrollen'),
    checksNote: tri(
      '每张图展示 seed 100。核对图含输入、mask、老师肢体覆盖、渲染逆深度和 B0 第 50 步的深度 readout。',
      'Seed 100 is shown for each image. The checks include the input, mask, teacher-limb support, rendered inverse depth and B0’s step-50 depth readout.',
      'Für jedes Bild ist Seed 100 dargestellt. Die Kontrollen zeigen Eingabe, Maske, die Gliedmaßenabdeckung des Lehrers, gerenderte inverse Tiefe und das Tiefen-Readout von B0 bei Schritt 50.'),
    batch: tri('生成设置', 'Generation setup', 'Einstellungen der Generierung'),
    conditions: tri(
      '仅 ws1。第二轮用相同的三张图、seed 100 和 101 跑 Z1n、Z4n，共 12 条新轨迹。Euler 100 步，CFG 7.5，strength 1，逐步估计骨长。',
      'Round 2 ran Z1n and Z4n on ws1 with the same three images and seeds 100 and 101, for 12 new trajectories. Runs used 100 Euler steps, CFG 7.5, strength 1 and per-step bone-length estimates.',
      'In Runde 2 liefen Z1n und Z4n auf ws1 mit denselben drei Bildern und den Seeds 100 und 101. Das ergibt 12 neue Trajektorien. Die Läufe nutzten 100 Euler-Schritte, CFG 7,5, Strength 1 und schrittweise Knochenlängenschätzungen.'),
    normalization: tri(
      '第二轮在每个引导步把姿态梯度和深度梯度各除以自己的框内 RMS，再按 1 : w 相加。Z1n 取 w = 1，Z4n 取 w = 4。合成梯度再除以它的框内 RMS，沿负梯度更新框内 latent 一次，更新 RMS 为 1/s（s 为步号）。',
      'At each guidance step in round 2, divide the pose and depth gradients by their respective RMS inside the mask and sum them at 1 : w, with w = 1 for Z1n and w = 4 for Z4n. Divide the combined gradient by its masked RMS and take one step in the negative direction inside the mask, with update RMS 1/s at step s.',
      'In Runde 2 wird bei jedem Guidance-Schritt jeder der beiden Gradienten durch seinen RMS innerhalb der Maske geteilt. Die normierten Gradienten werden im Verhältnis 1 : w addiert, mit w = 1 für Z1n und w = 4 für Z4n. Der kombinierte Gradient wird erneut durch seinen RMS in der Maske geteilt. Je Schritt s folgt ein Update in negativer Gradientenrichtung innerhalb der Maske mit RMS 1/s.'),
    method: tri('方法', 'Method', 'Methode'),
    steps: tri('引导步', 'Guidance steps', 'Guidance-Schritte'),
    finalOverviewNote: tri(
      '每行是一张图和一个 seed。五列均裁到同一个遮挡框，点击可查看未裁切的终图。',
      'Each row is one image and seed. All five columns show the same mask crop. Click a crop to see the full final image.',
      'Jede Zeile zeigt ein Bild und einen Seed. Alle fünf Spalten zeigen denselben Maskenausschnitt. Ein Klick öffnet das vollständige Endbild.'),
    equivalent: tri(
      '第一轮 Z0、Z1、Z4 的终图几乎完全相同，三组实际上都只受深度头引导，因此这里用 Z0 代表只用深度。',
      'Round 1 produced nearly identical final images for Z0, Z1 and Z4, so Z0 represents the three effectively depth-only groups.',
      'In Runde 1 lieferten Z0, Z1 und Z4 nahezu identische Endbilder. Z0 steht daher für die drei Gruppen, in denen praktisch nur die Tiefen-Guidance wirkte.'),
    dominance: tri(
      '第一轮更新前的深度损失中位数为 {depth}，姿态损失为 {pose}，相差 100 多倍。两项损失先加权求和，再求梯度。即使把合成梯度除以自身 RMS，更新方向仍几乎全由深度决定。实验日志估计姿态项的贡献不到 1%。深度权重从 1 增至 4 几乎没有影响，相当于关掉了 T4a 的姿态引导。',
      'In round 1 the median pre-update depth loss was {depth} and the median pose loss was {pose}, a difference of more than 100-fold. The losses were weighted and summed before differentiation. Depth still dominated the update direction after the combined gradient was divided by its RMS. The experiment log estimates the pose contribution at under 1%. Raising the depth weight from 1 to 4 had little effect, leaving T4a’s pose guidance effectively switched off.',
      'In Runde 1 lag der mediane Tiefenverlust vor dem Update bei {depth} und der mediane Posenverlust bei {pose}. Das entspricht einem Unterschied um mehr als den Faktor 100. Der Gradient wurde aus der gewichteten Summe der Verluste berechnet. Auch nach der Division des kombinierten Gradienten durch seinen RMS bestimmte die Tiefe weitgehend die Update-Richtung. Das Experimentprotokoll schätzt den Beitrag der Pose auf unter 1 %. Die Erhöhung des Tiefengewichts von 1 auf 4 änderte kaum etwas. Damit war die Pose-Guidance von T4a praktisch ausgeschaltet.'),
    baseball: tri(
      '棒球的 Z0 手臂饱满、自然，seed 101 出现伸直拿球的手臂。Z1n 补出的手臂也很自然，seed 101 伸直拿球，seed 100 用手套拿球。',
      'In baseball, Z0 gives the arm a natural sense of volume and shows an extended arm holding the ball at seed 101. The arm in Z1n also looks natural, with an extended arm holding the ball at seed 101 and a glove holding the ball at seed 100.',
      'Beim Baseball wirkt der Arm in Z0 räumlich und natürlich. Bei Seed 101 hält der ausgestreckte Arm den Ball. Auch in Z1n wirkt der Arm natürlich. Bei Seed 101 hält der ausgestreckte Arm den Ball, bei Seed 100 hält ihn der Handschuh.'),
    womensTennis: tri(
      '女子网球中，Z0 补出了完整手臂，手里多出一只球拍。Z1n 和 Z4n 也各多出一只变形的球拍。另一只手原本就拿着球拍。',
      'In women’s tennis, Z0 fills in a complete arm with an extra racket in its hand. Z1n and Z4n each add a distorted extra racket. The other hand already holds a racket.',
      'Im Damentennis ergänzt Z0 einen vollständigen Arm mit einem zusätzlichen Schläger. Z1n und Z4n fügen jeweils einen verformten weiteren Schläger hinzu. Die andere Hand hält bereits einen Schläger.'),
    tennis: tri(
      '网球中，Z0 的 seed 100 多出一堆运动鞋，seed 101 多出另一个人的身体。Z1n 生成网球和手套状物体，Z4n 生成鞋堆、橄榄球和软管。',
      'In tennis, Z0 adds a pile of sneakers at seed 100 and another person’s body at seed 101. Z1n produces a tennis ball and a glove-like object, while Z4n produces a pile of shoes, an American football and a hose.',
      'Beim Tennis erzeugt Z0 bei Seed 100 einen Haufen Sportschuhe und bei Seed 101 den Körper einer weiteren Person. In Z1n erscheinen ein Tennisball und ein handschuhähnliches Objekt, in Z4n ein Schuhhaufen, ein Football und ein Schlauch.'),
    why: tri(
      '加上深度引导后，模型容易在框内填入靠近镜头的物体。手臂、鞋和球拍都可能满足深度对形状和距离的约束。',
      'Depth guidance tends to make the model fill the mask with objects close to the camera. An arm, shoes or a racket can all satisfy its constraints on shape and distance.',
      'Mit Tiefen-Guidance setzt das Modell häufiger Objekte nahe der Kamera in die Maske. Ein Arm, Schuhe oder ein Schläger können die Vorgaben zu Form und Abstand erfüllen.'),
    tennisReadout: tri(
      '网球 430225 的逐步 HybrIK 读数不可靠。画面里出现鞋或球时，HybrIK 有时找不到手臂，会把人读成上下颠倒。逐步查看里打开 HybrIK 骨架即可看到。定量比较以表中「去掉网球」的数值为准。',
      'The stepwise HybrIK estimates for tennis 430225 are unreliable. When shoes or balls appear, HybrIK can miss the arm and estimate the person upside down. The HybrIK overlay in the step viewer shows this. Use the values excluding tennis for quantitative comparisons.',
      'Die schrittweisen HybrIK-Schätzungen für Tennis 430225 sind unzuverlässig. Erscheinen Schuhe oder Bälle, kann HybrIK den Arm verfehlen und die Person auf dem Kopf rekonstruieren. Das zeigt die HybrIK-Überlagerung in der Schrittansicht. Für den Zahlenvergleich gelten die Werte ohne Tennis.'),
    numbers: tri(
      '去掉网球后，每组 n = 4。按 T4a、Z0、Z1n、Z4n 的顺序，最终误差为 {final}（B0 为 {b0}）。第 100 步的二维方向误差为 {bone2d}，三维方向误差为 {bone3d}，遮挡关节四元数角距为 {quat}。Z1n 的四元数角距沿用日志写法，CSV 原值为 {quatExact}°，表格直接取一位小数。',
      'Excluding tennis leaves n = 4 per group. In the order T4a, Z0, Z1n and Z4n, final errors are {final} (B0 is {b0}). At step 100, the 2D direction errors are {bone2d}, the 3D direction errors are {bone3d} and the occluded-joint quaternion distances are {quat}. Z1n’s quaternion distance follows the experiment log here. The table rounds the CSV value of {quatExact}° directly to one decimal.',
      'Ohne Tennis bleiben n = 4 Läufe pro Gruppe. In der Reihenfolge T4a, Z0, Z1n und Z4n betragen die Endfehler {final} (B0 liegt bei {b0}). In Schritt 100 ergeben sich 2D-Richtungsfehler von {bone2d}, 3D-Richtungsfehler von {bone3d} und Quaternionen-Winkelabstände der verdeckten Gelenke von {quat}. Der Quaternionen-Winkelabstand von Z1n folgt hier dem Experimentprotokoll. Die Tabelle rundet den CSV-Wert von {quatExact}° direkt auf eine Nachkommastelle.'),
    updates: tri(
      '按 Z1n、Z4n 的顺序，合并各组的引导步后，姿态损失的中位降幅为 {pose}，深度损失的中位降幅为 {depth}。两项梯度的余弦中位数为 {cosine}，合计范围约为 {cosineMin} 至 {cosineMax}，整体上大致不冲突。',
      'For Z1n and Z4n respectively, the median drop across guidance updates is {pose} for pose loss and {depth} for depth loss. The gradient cosine medians are {cosine}, with an overall range of about {cosineMin} to {cosineMax}. The gradients are broadly compatible.',
      'Für Z1n und Z4n beträgt der mediane Rückgang über die Guidance-Updates {pose} beim Posenverlust und {depth} beim Tiefenverlust. Die Medianwerte des Kosinus zwischen den Gradienten liegen bei {cosine}, mit einer gemeinsamen Spannweite von etwa {cosineMin} bis {cosineMax}. Insgesamt wirken die Gradienten weitgehend in vereinbare Richtungen.'),
    takeaway: tri(
      '去掉网球后，Z1n 的二维方向误差最低，三维方向误差也接近 Z0，兼顾了两种方向指标。',
      'Excluding tennis, Z1n has the lowest 2D direction error and stays close to Z0 in 3D, balancing both direction metrics.',
      'Ohne Tennis erzielt Z1n den geringsten 2D-Richtungsfehler und bleibt in 3D nahe an Z0. Damit verbindet Z1n gute Werte in beiden Richtungsmaßen.'),
    metricNote: tri(
      '表内为轨迹等权均值，括号为有效轨迹数。梯度余弦一行取所有引导步的中位数，括号为引导步数。带两项的单元格依次为全部图片、去掉网球 430225。最终误差仅有两张图的原图骨架可用。— 表示缺失或该项未启用。',
      'Cells give means with equal weight per trajectory, with valid trajectory counts in parentheses. The gradient cosine row gives the median and count of all guidance updates. Paired cells show all cases followed by results excluding tennis 430225. Final mask error is available for the two cases with original-image skeletons. A dash marks an unavailable or inactive term.',
      'Die Tabelle mittelt mit gleichem Gewicht je Trajektorie. In Klammern steht die Zahl gültiger Trajektorien. Die Kosinuszeile gibt den Median und die Anzahl aller Guidance-Updates an. Doppelwerte zeigen erst alle Fälle, dann die Fälle ohne Tennis 430225. Der Endfehler ist für die zwei Fälle mit Originalbildskelett verfügbar. Ein Strich kennzeichnet fehlende oder inaktive Terme.'),
    raw: tri('第 {round} 轮分析文件', 'Round {round} analysis files', 'Analysedateien aus Runde {round}'),
    gifs: tri('GIF 对比', 'GIF comparison', 'GIF-Vergleich'),
    full: tri('生成图 · OpenPose · 姿态 readout', 'Image · OpenPose · pose readout', 'Bild · OpenPose · Pose-Readout'),
    teacherGif: tri('NRDF 老师', 'NRDF teacher', 'NRDF-Lehrer'),
    middle: tri('第 40–60 步', 'Steps 40–60', 'Schritte 40–60'),
    viewer: tri('逐步查看', 'Step viewer', 'Schrittansicht'),
    viewerNote: tri(
      '查看器和 GIF 中的 readout 是二维姿态读数。NRDF 逐步探测仅供诊断。固定二维目标可单独叠加。',
      'The readout shown in the viewer and GIFs is the 2D pose readout. The stepwise NRDF probes are diagnostic. The fixed 2D target is available as a separate overlay.',
      'Die Schrittansicht und die GIFs zeigen das 2D-Pose-Readout. Die schrittweisen NRDF-Abfragen dienen der Diagnose. Das feste 2D-Ziel lässt sich separat einblenden.'),
    teacherLayer: tri('NRDF 探测', 'NRDF probe', 'NRDF-Diagnose'),
    targetLayer: tri('固定二维目标', 'Fixed 2D target', 'Festes 2D-Ziel'),
    losses: tri('引导步更新前后的损失', 'Losses before and after guidance updates', 'Verluste vor und nach den Guidance-Updates'),
    lossHelp: tri(
      '每个刻度对应一次引导。空心圆是更新前，实心圆是更新后。纵轴为对数，画的是加权前的分项 MSE。Z0 只有深度项，T4a 只有姿态项，Z1n、Z4n 各有两项。',
      'Each tick is a guidance update. Hollow markers show values before the update and filled markers show values after. The log axis shows each term’s unweighted MSE. Z0 shows depth, T4a shows pose, and Z1n and Z4n show both.',
      'Jede Markierung entspricht einem Guidance-Update. Offene Punkte zeigen die Werte davor, gefüllte Punkte die Werte danach. Die logarithmische Achse zeigt die ungewichtete MSE jedes Terms. Z0 zeigt den Tiefenterm, T4a den Posenterm, Z1n und Z4n beide Terme.'),
    poseLoss: tri('姿态损失', 'Pose loss', 'Posenverlust'),
    depthLoss: tri('深度损失', 'Depth loss', 'Tiefenverlust'),
    logAxis: tri('MSE（对数轴）', 'MSE (log scale)', 'MSE (logarithmisch)'),
    step: tri('引导步', 'Guidance step', 'Guidance-Schritt'),
    before: tri('更新前', 'Before', 'Vorher'),
    after: tri('更新后', 'After', 'Nachher'),
    values: tri('查看每步数值', 'Show values for each step', 'Werte je Schritt anzeigen'),
    sample: tri(
      '样本很少，每组只有三张图 × 两个 seed。最终误差每组只有四条有效轨迹，关节指标也无法反映多出的鞋、球拍或人。',
      'The sample is small, with three images and two seeds per group. Final error has only four valid trajectories per group. Joint metrics do not capture extra shoes, rackets or people.',
      'Die Stichprobe ist klein und umfasst drei Bilder und zwei Seeds je Gruppe. Für den Endfehler gibt es nur vier gültige Trajektorien je Gruppe. Gelenkmetriken erfassen zusätzliche Schuhe, Schläger oder Personen nicht.'),
    reuse: tri(
      '两轮复用同一份 B0 和 T4a。B0 从 {baseline} 复用至 reference_b0。T4a 从 {originalT4a} 经 {referenceT4a} 复用至 reference_t4a。固定目标来自 {targetBatch}。Z0 来自第一轮 {firstBatch}，Z1n、Z4n 来自第二轮 {batch}。',
      'Both rounds reuse the same B0 and T4a runs. B0 came from {baseline} via reference_b0. T4a came from {originalT4a} via {referenceT4a} and reference_t4a. The fixed target came from {targetBatch}. Z0 came from round 1 ({firstBatch}), and Z1n and Z4n came from round 2 ({batch}).',
      'Beide Runden nutzen dieselben Läufe für B0 und T4a. B0 wurde aus {baseline} in reference_b0 übernommen. T4a stammt aus {originalT4a} und wurde über {referenceT4a} in reference_t4a übernommen. Das feste Ziel stammt aus {targetBatch}. Z0 stammt aus Runde 1 ({firstBatch}), Z1n und Z4n aus Runde 2 ({batch}).'),
    transfer: tri(
      '深度头在 SDXL base 上训练，本实验将它用于 SDXL inpainting。第一轮深度组的引导步合并后，框外身体像素的对齐残差 RMSE 中位数为 {rmse}。',
      'The depth head was trained on SDXL base and used here with SDXL inpainting. Across the guidance steps of the depth groups in round 1, the median alignment RMSE on body pixels outside the mask was {rmse}.',
      'Der Tiefenkopf wurde auf SDXL base trainiert und hier mit SDXL Inpainting eingesetzt. Über die Guidance-Schritte der Tiefengruppen aus Runde 1 lag der mediane RMSE der Anpassung auf Körperpixeln außerhalb der Maske bei {rmse}.')
  };
})();
