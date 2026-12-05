window.REPORT_TEXT = {
  "title": {
    "zh": "骨架图式 2.5D 头（S25a / S25b）",
    "en": "Skeleton-map 2.5D heads (S25a / S25b)",
    "de": "2,5D-Readout-Köpfe mit Skelettkarten (S25a / S25b)"
  },
  "question": {
    "zh": "把深度画成整根骨段，能否补上被遮挡的手臂，并避免点式目标被局部物体骗过？",
    "en": "Can depth drawn along entire bones help reconstruct an occluded arm and avoid false matches to local objects?",
    "de": "Kann entlang ganzer Knochen kodierte Tiefe einen verdeckten Arm ergänzen und falsche Treffer durch lokale Objekte vermeiden?"
  },
  "scope": {
    "zh": "ws2 · 棒球 477320、网球 430225 · Seed 100 / 101 · FP32 · 24 条新轨迹 + 12 条复用",
    "en": "ws2 · Baseball 477320 and tennis 430225 · Seeds 100 / 101 · FP32 · 24 new and 12 reused trajectories",
    "de": "ws2 · Baseball 477320 und Tennis 430225 · Seeds 100 / 101 · FP32 · 24 neue und 12 wiederverwendete Trajektorien"
  },
  "hub": {
    "zh": "报告总览",
    "en": "Report hub",
    "de": "Berichtsübersicht"
  },
  "language": {
    "zh": "报告语言",
    "en": "Report language",
    "de": "Berichtssprache"
  },
  "close": {
    "zh": "关闭",
    "en": "Close",
    "de": "Schließen"
  },
  "original": {
    "zh": "打开原尺寸 PNG",
    "en": "Open full-size PNG",
    "de": "PNG in Originalgröße öffnen"
  },
  "why": {
    "zh": "为什么做",
    "en": "Motivation",
    "de": "Motivation"
  },
  "background": {
    "zh": "kp25d v2 每关节只设一个点目标。棒球 K25o s100 在第 40 步读出离老师约 17 px，最终图只留下一个漂浮的球，读出到第 100 步偏离 89 px。官方 2D 头用完整骨段作目标，T4o_off 四张图的手臂都完整。这个实验把深度也画成完整的骨段，测试 3D 信息能否改善补图。",
    "en": "kp25d v2 uses one target point per joint. On baseball K25o s100, readout was about 17 px from the teacher at step 40. The final image showed a floating ball, and the readout error reached 89 px at step 100. The official 2D head targets whole bone segments, and T4o_off produced complete arms in all four images. This experiment draws depth along those same segments to test whether 3D information improves inpainting.",
    "de": "kp25d v2 verwendet einen Zielpunkt pro Gelenk. Im Baseball-Lauf K25o s100 lag der Readout in Schritt 40 etwa 17 px von der Zielpose entfernt. Im Endbild schwebte ein Ball, und der Readout-Fehler erreichte in Schritt 100 89 px. Der offizielle 2D-Kopf verwendet vollständige Knochensegmente als Ziel. T4o_off erzeugte in allen vier Bildern vollständige Arme. In diesem Versuch wird auch Tiefe entlang dieser Segmente kodiert, um ihren Nutzen für das Inpainting zu prüfen."
  },
  "method": {
    "zh": "两个头与训练",
    "en": "Heads and training",
    "de": "Köpfe und Training"
  },
  "raster": {
    "zh": "深度骨架图与 render_pose 使用相同的 OpenPose18 骨段、线宽和位置，也画被遮挡关节。沿线对两端关节的骨盆相对深度做线性插值（kp25d v2 单位，+z 远，原点为两髋中点），乘 0.828 映射到 tanh 范围。背景为 0，重叠时近处覆盖远处。",
    "en": "The depth map uses the same OpenPose18 segments, line width and positions as render_pose, including occluded joints. Values along a segment linearly interpolate endpoint depths relative to the hip midpoint (kp25d v2 units, +z farther away). A factor of 0.828 maps values into the tanh range. Background is zero, and nearer segments overwrite farther ones at overlaps.",
    "de": "Die Tiefenkarte nutzt dieselben OpenPose18-Segmente, Strichbreiten und Positionen wie render_pose und zeichnet auch verdeckte Gelenke. Die Tiefe entlang eines Segments wird zwischen den Endgelenken linear interpoliert, relativ zur Hüftmitte (kp25d-v2-Einheiten, +z bedeutet weiter entfernt). Der Faktor 0,828 skaliert in den tanh-Bereich. Der Hintergrund ist null. Bei Überlappungen überdecken nähere Segmente die weiter entfernten."
  },
  "target": {
    "zh": "棒球 477320 · 原图 HybrIK 深度骨架图（128 × 128）。骨段越亮表示越远。",
    "en": "Baseball 477320 · Depth skeleton from original-image HybrIK (128 × 128). Brighter segments are farther away.",
    "de": "Baseball 477320 · Tiefenskelett aus HybrIK auf dem Originalbild (128 × 128). Hellere Segmente sind weiter entfernt."
  },
  "loss": {
    "zh": "训练用逐通道官方 sparse MSE，前景与背景各占一半权重。深度和 RGB 一样在全图计算 MSE，包含目标值为 0 的背景。S25b 四通道等权。",
    "en": "Training uses the official per-channel sparse MSE with half the weight on foreground and half on background. The depth and RGB losses cover the full image, including the zero-valued depth background. All four S25b channels have equal weight.",
    "de": "Beim Training erhält im offiziellen Sparse-MSE je Kanal der Vordergrund die Hälfte des Gewichts und der Hintergrund die andere Hälfte. Die Fehler für Tiefe und RGB werden über das gesamte Bild berechnet, einschließlich des Tiefenhintergrunds mit Zielwert null. Alle vier S25b-Kanäle sind gleich gewichtet."
  },
  "heads": {
    "zh": "S25a 冻结官方 2D 头，另训一个单通道深度头。官方权重训练前后的 SHA-256 一致。S25b 沿用官方 AggregationNetwork、128 × 128 输出和 tanh，随机初始化并联合训练 RGB 骨架与深度骨架四个通道。",
    "en": "S25a freezes the official 2D head and trains a separate one-channel depth head. The official weights have identical SHA-256 hashes before and after training. S25b uses the official AggregationNetwork, 128 × 128 output and tanh, with random initialization and four jointly trained channels for RGB and depth skeletons.",
    "de": "S25a friert den offiziellen 2D-Kopf ein und trainiert einen separaten Einkanal-Tiefenkopf. Die SHA-256-Prüfsummen der offiziellen Gewichte stimmen vor und nach dem Training überein. S25b verwendet das offizielle AggregationNetwork mit 128 × 128 Ausgabe und tanh, startet mit Zufallsgewichten und trainiert vier Kanäle gemeinsam für RGB- und Tiefenskelett."
  },
  "training": {
    "zh": "训练沿用 P2b 的 MPII + LSPet EFT（19,046 人训练、1,000 人验证），70% 大黑框、30% 全黑。AdamW、batch 8、初始学习率 1e-3，第 7,000、9,000 步各降 10 倍。两个头均在第 10,000 步取得最佳验证 sparse MSE。",
    "en": "Both heads follow P2b training on MPII + LSPet EFT (19,046 training and 1,000 validation people), with 70% large black rectangles and 30% fully black inputs. AdamW uses batch size 8 and initial learning rate 1e-3, reduced tenfold at steps 7,000 and 9,000. Both reached their best validation sparse MSE at step 10,000.",
    "de": "Beide Köpfe folgen dem P2b-Training mit MPII + LSPet EFT (19.046 Personen im Training, 1.000 in der Validierung), 70 % großen schwarzen Rechtecken und 30 % vollständig schwarzen Eingaben. AdamW verwendet Batchgröße 8 und startet mit Lernrate 1e-3. Nach 7.000 und 9.000 Schritten sinkt sie jeweils auf ein Zehntel. Beide Köpfe erreichen in Schritt 10.000 ihren besten Validierungs-Sparse-MSE."
  },
  "validation": {
    "zh": "验证 sparse MSE",
    "en": "Validation sparse MSE",
    "de": "Sparse-MSE auf den Validierungsdaten"
  },
  "groups": {
    "zh": "分组与共同设置",
    "en": "Groups and shared setup",
    "de": "Gruppen und gemeinsamer Aufbau"
  },
  "common": {
    "zh": "引导沿用 T4o_off：原图 HybrIK 老师、第 0 步固定目标、第 5、10、…、50 步施加全图 Spatial，RMS 1/s（Σ 0.586）。双项组按 Z1n 做法，将两项梯度分别按框内 RMS 归一化后相加，再作一次更新。",
    "en": "Guidance follows T4o_off with original-image HybrIK as teacher, a fixed target at step 0, and full-image Spatial at steps 5, 10, …, 50 using RMS 1/s (Σ 0.586). Following Z1n, two-term groups normalize each gradient by its RMS inside the box, add them, and apply one update.",
    "de": "Die Guidance folgt T4o_off mit HybrIK auf dem Originalbild als Zielpose, einem in Schritt 0 fixierten Ziel und Spatial auf dem ganzen Bild in den Schritten 5, 10, …, 50 mit RMS 1/s (Σ 0,586). Wie bei Z1n werden bei zwei Termen die Gradienten jeweils mit ihrem RMS innerhalb der Box normiert, addiert und gemeinsam angewendet."
  },
  "group": {
    "zh": "组",
    "en": "Group",
    "de": "Gruppe"
  },
  "spatial": {
    "zh": "Spatial 项",
    "en": "Spatial terms",
    "de": "Spatial-Terme"
  },
  "batch": {
    "zh": "轨迹来源批次",
    "en": "Trajectory source batch",
    "de": "Quellbatch der Trajektorien"
  },
  "reused": {
    "zh": "复用",
    "en": "reused",
    "de": "wiederverwendet"
  },
  "B0_sdxl_baseline": {
    "zh": "原始 SDXL，零引导。",
    "en": "Original SDXL with zero guidance.",
    "de": "Originales SDXL ohne Guidance."
  },
  "T4o_off": {
    "zh": "官方 2D 头 RGB 骨架项。",
    "en": "RGB skeleton term from the official 2D head.",
    "de": "RGB-Skelettterm des offiziellen 2D-Kopfes."
  },
  "K25o": {
    "zh": "kp25d v2 关节点的 XY + 深度项。",
    "en": "Joint XY and depth terms from kp25d v2.",
    "de": "XY- und Tiefenterme für Gelenkpunkte aus kp25d v2."
  },
  "S25a": {
    "zh": "冻结的官方 2D 头 RGB 骨架项 + 独立分支的深度骨架项。",
    "en": "RGB skeleton term from the frozen official 2D head plus the separate branch’s depth skeleton term.",
    "de": "RGB-Skelettterm des eingefrorenen offiziellen 2D-Kopfes plus Tiefenskelettterm des separaten Zweigs."
  },
  "S25a_d": {
    "zh": "只用 S25a 独立分支的深度骨架项。",
    "en": "Depth skeleton term from the separate S25a branch alone.",
    "de": "Nur der Tiefenskelettterm des separaten S25a-Zweigs."
  },
  "S25b": {
    "zh": "自训四通道头的 RGB 骨架项 + 深度骨架项。",
    "en": "RGB and depth skeleton terms from the trained four-channel head.",
    "de": "RGB- und Tiefenskelettterme des selbst trainierten Vierkanalkopfes."
  },
  "S25b_rgb": {
    "zh": "只用自训 S25b 头的三个 RGB 通道。",
    "en": "Only the three RGB channels of the trained S25b head.",
    "de": "Nur die drei RGB-Kanäle des selbst trainierten S25b-Kopfes."
  },
  "Z1o": {
    "zh": "官方 2D 头 + 官方场景深度头 readout_sdxl_spatial_depth.pt。深度目标由原图 HybrIK 老师的 SMPL 网格渲染，对齐与损失沿用 Z1n。",
    "en": "Official 2D head plus official scene-depth head readout_sdxl_spatial_depth.pt. Depth comes from the original-image HybrIK teacher’s rendered SMPL mesh, using Z1n alignment and loss.",
    "de": "Offizieller 2D-Kopf plus offizieller Szenentiefenkopf readout_sdxl_spatial_depth.pt. Das Tiefenziel stammt aus dem gerenderten SMPL-Mesh von HybrIK auf dem Originalbild. Ausrichtung und Verlust folgen Z1n."
  },
  "P2bo": {
    "zh": "在 T4o_off 设置中换用已训练的 P2b RGB 头（readout_pose2d_20261129_063949_ws2）。",
    "en": "T4o_off setup with the previously trained P2b RGB head (readout_pose2d_20261129_063949_ws2).",
    "de": "T4o_off-Aufbau mit dem vortrainierten P2b-RGB-Kopf (readout_pose2d_20261129_063949_ws2)."
  },
  "final": {
    "zh": "最终图总览与 GIF",
    "en": "Final images and GIFs",
    "de": "Endbilder und GIFs"
  },
  "boardNote": {
    "zh": "每张总览上排为 seed 100，下排为 seed 101。横向滚动查看各组，点击放大。",
    "en": "Top row is seed 100 and bottom row is seed 101. Scroll across groups and click to enlarge.",
    "de": "Oben steht Seed 100, unten Seed 101. Horizontal scrollen und zum Vergrößern klicken."
  },
  "gif": {
    "zh": "逐步 GIF 对照",
    "en": "Step-by-step GIF comparison",
    "de": "Schrittweiser GIF-Vergleich"
  },
  "case": {
    "zh": "案例",
    "en": "Case",
    "de": "Fall"
  },
  "comparison": {
    "zh": "对照",
    "en": "Comparison",
    "de": "Vergleich"
  },
  "gifMode": {
    "zh": "步段",
    "en": "Step range",
    "de": "Schrittbereich"
  },
  "full": {
    "zh": "全程",
    "en": "Full run",
    "de": "Gesamter Lauf"
  },
  "focus": {
    "zh": "第 40–60 步",
    "en": "Steps 40–60",
    "de": "Schritte 40–60"
  },
  "replay": {
    "zh": "重播",
    "en": "Replay",
    "de": "Neu abspielen"
  },
  "finalFrame": {
    "zh": "最终图",
    "en": "Final image",
    "de": "Endbild"
  },
  "visual": {
    "zh": "最终图观察",
    "en": "Final-image observations",
    "de": "Beobachtungen an den Endbildern"
  },
  "baseball": {
    "zh": "棒球",
    "en": "Baseball",
    "de": "Baseball"
  },
  "tennis": {
    "zh": "网球",
    "en": "Tennis",
    "de": "Tennis"
  },
  "tennisVisual": {
    "zh": "多数引导组在补图区生成撑地的手，接近 T4o_off。放大时还可见 B0 s101 有额外肢体、K25o s100 有小拍圈、s101 有额外的手。",
    "en": "Most guided runs generate a planted hand in the masked region, similar to T4o_off. At larger scale, B0 s101 shows extra limbs, K25o s100 shows a small racket-like ring, and K25o s101 shows an extra hand.",
    "de": "Die meisten geführten Läufe ergänzen im maskierten Bereich eine aufgestützte Hand, ähnlich wie T4o_off. Vergrößert sind bei B0 s101 zusätzliche Gliedmaßen, bei K25o s100 ein kleiner schlägerartiger Ring und bei K25o s101 eine zusätzliche Hand sichtbar."
  },
  "metrics": {
    "zh": "最终图指标",
    "en": "Final-image metrics",
    "de": "Endbildmetriken"
  },
  "seeds": {
    "zh": "每格按 seed 100 / 101 排列。角度由最终图 HybrIK 的被遮挡骨与原图老师计算。",
    "en": "Cells are ordered seed 100 / 101. Angles compare occluded bones estimated by final-image HybrIK with the original-image teacher.",
    "de": "Pro Zelle steht Seed 100 / 101. Die Winkel vergleichen die von HybrIK im Endbild geschätzten verdeckten Knochen mit der Zielpose aus dem Originalbild."
  },
  "oracleError": {
    "zh": "到原图老师的 2D 误差（图像对角线归一化）",
    "en": "2D error to original-image teacher (image-diagonal normalized)",
    "de": "2D-Fehler zur Zielpose aus dem Originalbild (normiert an der Bilddiagonale)"
  },
  "angle": {
    "zh": "被遮挡骨 3D 角度",
    "en": "Occluded-bone 3D angle",
    "de": "3D-Winkel verdeckter Knochen"
  },
  "offline": {
    "zh": "离线评估与引导后读出",
    "en": "Offline evaluation and post-guidance readout",
    "de": "Offline-Auswertung und Readout nach der Guidance"
  },
  "coco": {
    "zh": "COCO EFT 测试集 2,000 人，FP32 特征，使用全部面积汇总行，对第 5、10、…、60 步等权平均。RGB 表的官方头和 P2b 行复用 readout_pose2d_20261129_063949_ws2。",
    "en": "The COCO EFT test set contains 2,000 people. Results use FP32 features and equally average the all-area rows for steps 5, 10, …, 60. The official and P2b RGB rows come from readout_pose2d_20261129_063949_ws2.",
    "de": "Der COCO-EFT-Testsatz umfasst 2.000 Personen. Die Auswertung nutzt FP32-Merkmale und mittelt die Zeilen für alle Flächen über die Schritte 5, 10, …, 60 gleichgewichtet. Die RGB-Zeilen für den offiziellen Kopf und P2b stammen aus readout_pose2d_20261129_063949_ws2."
  },
  "rgb": {
    "zh": "RGB sparse MSE",
    "en": "RGB sparse MSE",
    "de": "RGB-Sparse-MSE"
  },
  "depth": {
    "zh": "离线被遮挡骨 3D 角度",
    "en": "Offline occluded-bone 3D angle",
    "de": "Offline-3D-Winkel verdeckter Knochen"
  },
  "head": {
    "zh": "头",
    "en": "Head",
    "de": "Kopf"
  },
  "official": {
    "zh": "官方",
    "en": "Official",
    "de": "Offiziell"
  },
  "rectangular": {
    "zh": "大黑框",
    "en": "Large black rectangle",
    "de": "Großes schwarzes Rechteck"
  },
  "all_black": {
    "zh": "全黑",
    "en": "Fully black",
    "de": "Vollständig schwarz"
  },
  "all": {
    "zh": "总体",
    "en": "Overall",
    "de": "Gesamt"
  },
  "cocoRgb": {
    "zh": "多训一个深度通道后，S25b 的 RGB 与 P2b 几乎相同。两者离线误差都低于官方头，但 P2bo 和 S25b_rgb 的棒球引导误差约 0.045，T4o_off 约 0.010。",
    "en": "S25b and P2b have nearly identical RGB errors after training S25b with an extra depth channel. Both beat the official head offline, but baseball guidance errors are around 0.045 for P2bo and S25b_rgb and 0.010 for T4o_off.",
    "de": "Trotz des zusätzlichen Tiefenkanals liegen die RGB-Fehler von S25b und P2b fast gleichauf. Offline liegen beide unter dem offiziellen Kopf, beim Baseball jedoch bei etwa 0,045 für P2bo und S25b_rgb gegenüber 0,010 für T4o_off."
  },
  "cocoDepth": {
    "zh": "三种头都用 EFT 真值 2D 关节与预测 Z 计算角度。在同一口径下，骨架图式深度平均比点式 kp25d v2 差约 7°。",
    "en": "All three heads are scored using ground-truth EFT 2D joints and predicted Z. Under this protocol, skeleton-map depth averages around 7° more error than point-based kp25d v2.",
    "de": "Für alle drei Köpfe wird der Winkel aus den tatsächlichen 2D-Gelenken von EFT und dem vorhergesagten Z berechnet. Dabei liegt der Fehler der Skelettkarten im Mittel rund 7° über dem der punktbasierten kp25d-v2-Tiefe."
  },
  "swap": {
    "zh": "Latent 置换检查（500 人）",
    "en": "Latent-swap check (500 people)",
    "de": "Latent-Austausch (500 Personen)"
  },
  "swapMethod": {
    "zh": "矩形遮挡下使用相同噪声和受体条件。latent_swap 将框内 latent 换成供体内容，unswapped_control 保留原样。表取 all_areas 和第 5、10、…、60 步的均值。RGB 只计被遮挡且成功匹配的关节（hidden），visible 另有记录，面积分箱也另有行。",
    "en": "Both rectangular-mask conditions use identical noise and recipient conditioning. latent_swap replaces the masked latent with donor content, and unswapped_control keeps it intact. The table averages all_areas across steps 5, 10, …, 60. RGB errors cover matched occluded joints only (hidden). The CSV also records visible scope and separate area bins.",
    "de": "Bei beiden Bedingungen mit Rechteckmaske bleiben Rauschen und Konditionierung der Empfängerperson gleich. latent_swap ersetzt das Latent in der Maske durch das der Spenderperson. unswapped_control behält das ursprüngliche Latent. Die Tabelle mittelt all_areas über die Schritte 5, 10, …, 60. RGB-Fehler beziehen sich auf zugeordnete verdeckte Gelenke (hidden). Die CSV führt sichtbare Gelenke und Flächenklassen separat."
  },
  "swapFinding": {
    "zh": "置换后，S25a 和 S25b 对供体、受体的深度角差几乎相同（约 22–23°），符合主要靠平均姿态猜测的解释。原样对照较接近受体。kp25d v2 原样对照明显偏向受体，置换后仍略偏向受体。S25b 置换后的 RGB 离两边都约 185–189 px。",
    "en": "After the swap, S25a and S25b have almost identical depth angles to donor and recipient (about 22–23°), consistent with relying largely on an average pose. The intact controls are closer to the recipient. kp25d v2 strongly favours the recipient in the intact control and still slightly favours it after swapping. Swapped S25b RGB is about 185–189 px from either reference.",
    "de": "Nach dem Austausch sind die Tiefenwinkel von S25a und S25b zur Spender- und Empfängerpose fast gleich (rund 22–23°). Das spricht für eine Schätzung, die sich überwiegend an einer Durchschnittspose orientiert. Ohne Austausch liegen beide näher an der Empfängerpose. kp25d v2 bevorzugt diese in der Kontrolle deutlich und nach dem Austausch noch leicht. Der RGB-Fehler von S25b nach dem Austausch beträgt zu beiden Referenzen rund 185–189 px."
  },
  "condition": {
    "zh": "输入",
    "en": "Input",
    "de": "Eingabe"
  },
  "latent_swap": {
    "zh": "框内 latent 置换",
    "en": "Masked latent swapped",
    "de": "Latent in der Maske ausgetauscht"
  },
  "unswapped_control": {
    "zh": "原样对照",
    "en": "Intact control",
    "de": "Kontrolle ohne Austausch"
  },
  "donor": {
    "zh": "供体",
    "en": "Donor",
    "de": "Spenderpose"
  },
  "recipient": {
    "zh": "受体",
    "en": "Recipient",
    "de": "Empfängerpose"
  },
  "swapMetric": {
    "zh": "头与指标",
    "en": "Head and metric",
    "de": "Kopf und Metrik"
  },
  "readoutMetric": {
    "zh": "读出指标",
    "en": "Readout metric",
    "de": "Readout-Metrik"
  },
  "after": {
    "zh": "棒球引导结束后（第 50 → 100 步）",
    "en": "Baseball after guidance (steps 50 → 100)",
    "de": "Baseball nach der Guidance (Schritte 50 → 100)"
  },
  "afterSeed": {
    "zh": "步骤 50 → 100",
    "en": "Step 50 → 100",
    "de": "Schritt 50 → 100"
  },
  "afterFinding": {
    "zh": "K25o s100 由 22 px 涨到 89 px。四个 S25 组两端读数约 15–37°，没有同样的剧烈反弹。S25a_d 和 S25b 的最终读出仍约 16–23°，图上手臂却几乎没有伸出。这个深度读数对手臂是否真的生成不敏感，无法判定引导是否被局部物体骗过。",
    "en": "K25o s100 rises from 22 px to 89 px. The four S25 groups read roughly 15–37° across the two endpoints, with no comparable jump. S25a_d and S25b still read about 16–23° at the end, even though their arms barely extend in the images. These depth readouts are insensitive to whether the arm was generated and cannot diagnose false matches to local objects.",
    "de": "K25o s100 steigt von 22 px auf 89 px. Bei den vier S25-Gruppen liegen die Readouts an beiden Messpunkten bei rund 15–37°, ohne vergleichbaren Sprung. S25a_d und S25b liefern am Ende noch rund 16–23°, obwohl die Arme in den Bildern kaum ausgestreckt sind. Die Tiefenwerte reagieren zu wenig darauf, ob der Arm tatsächlich ergänzt wurde, und können falsche Treffer auf lokale Objekte daher nicht erkennen."
  },
  "xy": {
    "zh": "遮挡关节 2D 读出",
    "en": "Occluded-joint 2D readout",
    "de": "2D-Readout verdeckter Gelenke"
  },
  "boneReadout": {
    "zh": "遮挡骨角度读出",
    "en": "Occluded-bone angle readout",
    "de": "Winkel-Readout verdeckter Knochen"
  },
  "conclusion": {
    "zh": "结论",
    "en": "Conclusions",
    "de": "Schlussfolgerungen"
  },
  "find1": {
    "zh": "骨架图式深度没有改善引导。S25a_d 与 S25b 的棒球手臂基本未伸出，和 B0 相近。S25a 加深度后在棒球 s100 产生黑手套，误差 0.043，单用官方 RGB 的 T4o_off 为 0.010。",
    "en": "Skeleton-map depth did not improve guidance. S25a_d and S25b barely extended the baseball arm, much like B0. Adding depth in S25a produced a black glove and 0.043 error on baseball s100, compared with 0.010 for the official RGB-only T4o_off.",
    "de": "Skelettkarten mit Tiefe verbesserten die Guidance nicht. Bei S25a_d und S25b blieb der Baseballarm ähnlich wie bei B0 fast ganz zurückgezogen. S25a erzeugte mit Tiefe in Baseball s100 einen schwarzen Handschuh und erreichte 0,043 Fehler. Mit offiziellem RGB allein erreichte T4o_off 0,010."
  },
  "find2": {
    "zh": "深度头的离线角度比 kp25d v2 高约 7°，置换后对供体与受体的误差几乎相同。结果支持平均姿态猜测的解释，也表明这种深度梯度在与 RGB 梯度等权归一化相加时会稀释 RGB 引导。",
    "en": "The depth heads are about 7° worse than kp25d v2 offline and show almost equal errors to donor and recipient after swapping. This is consistent with guessing an average pose. It also suggests that adding the depth gradient at equal normalized weight dilutes RGB guidance.",
    "de": "Die Tiefenköpfe liegen offline rund 7° über kp25d v2 und liefern nach dem Austausch fast gleiche Fehler zur Spender- und Empfängerpose. Das spricht für eine Schätzung nahe der Durchschnittspose. Es deutet auch darauf hin, dass der gleichgewichtet normierte Tiefengradient die RGB-Guidance abschwächt."
  },
  "find3": {
    "zh": "P2b 和 S25b 的离线 RGB sparse MSE 在大黑框下约低 17%（全黑约低 10%），P2bo 与 S25b_rgb 的引导却都弱于官方头。两种自训 RGB 的表现近似，额外深度通道对 S25b 的 RGB 部分影响很小。离线 sparse MSE 无法预测引导效果。",
    "en": "P2b and S25b lower offline RGB sparse MSE by about 17% with large rectangles and 10% with fully black inputs, yet P2bo and S25b_rgb guide worse than the official head. The two trained RGB variants perform similarly, suggesting little effect from the extra depth channel on S25b RGB. Offline sparse MSE does not predict guidance quality.",
    "de": "P2b und S25b senken den Offline-RGB-Sparse-MSE um etwa 17 % bei großen Rechtecken und 10 % bei vollständig schwarzen Eingaben. Bei der Guidance bleiben P2bo und S25b_rgb hinter dem offiziellen Kopf. Die beiden selbst trainierten RGB-Varianten liefern ähnliche Ergebnisse, was für einen geringen Einfluss des zusätzlichen Tiefenkanals spricht. Der Offline-Sparse-MSE sagt die Guidance-Qualität nicht voraus."
  },
  "find4": {
    "zh": "官方场景深度 Z1o 的棒球 2D 误差接近 T4o_off，但两张网球图出现额外球拍或怪异物体，延续了 Z1n 的伪影问题。",
    "en": "Official scene depth in Z1o comes close to T4o_off on baseball 2D error, but produces an extra racket or odd objects in both tennis images, echoing the Z1n artifacts.",
    "de": "Z1o mit offizieller Szenentiefe nähert sich im Baseball beim 2D-Fehler T4o_off an, erzeugt aber in beiden Tennisbildern zusätzliche Schläger oder ungewöhnliche Objekte. Das ähnelt den Artefakten von Z1n."
  },
  "find5": {
    "zh": "每组仅两案例 × 两个 seed，结论是方向性的。T4o_off 的最终图总体最干净。",
    "en": "Each group covers two cases and two seeds, so the findings are directional. T4o_off gives the cleanest final images overall.",
    "de": "Pro Gruppe gibt es zwei Fälle mit je zwei Seeds. Die Ergebnisse zeigen daher eine Tendenz. T4o_off liefert insgesamt die saubersten Endbilder."
  },
  "exceptions": {
    "zh": "异常",
    "en": "Run anomalies",
    "de": "Auffälligkeiten im Ablauf"
  },
  "exceptionNote": {
    "zh": "两张 GPU 在训练期间均被其他任务 100% 占用，训练约用 19.5 小时。本地监控脚本两次随会话中断（exit 4），批次新轨迹 24/24 完成，零失败。",
    "en": "Other jobs kept both GPUs at 100% utilization during training, which took about 19.5 hours. The local monitor stopped twice with its session (exit 4). The batch completed 24/24 new trajectories with zero failures.",
    "de": "Andere Jobs lasteten während des Trainings beide GPUs zu 100 % aus. Das Training dauerte etwa 19,5 Stunden. Die lokale Überwachung brach zweimal mit der Sitzung ab (Exit 4). Der Batch schloss alle 24 neuen Trajektorien fehlerfrei ab."
  },
  "appendix": {
    "zh": "附录 · 网球 2D 误差",
    "en": "Appendix · Tennis 2D error",
    "de": "Anhang · 2D-Fehler im Tennis"
  },
  "appendixNote": {
    "zh": "网球误差波动很大，如 T4o_off 为 0.027 / 0.243。疑似关节配对不稳。主表、总览汇总和配对 B0 对比的最终 2D 误差只使用棒球（每组有效 n=2 / 总数 4）。",
    "en": "Tennis errors fluctuate widely, including 0.027 / 0.243 for T4o_off. Unstable joint matching is a possible cause. The main table, overview and paired B0 error comparisons use baseball only for final 2D error (n=2 of 4 per group).",
    "de": "Die Tennisfehler schwanken stark, bei T4o_off etwa 0,027 / 0,243. Eine mögliche Ursache sind instabile Gelenkzuordnungen. Haupttabelle, Übersicht und der gepaarte B0-Fehlervergleich verwenden für den finalen 2D-Fehler nur Baseball (n=2 von 4 pro Gruppe)."
  }
};
window.SKEL25D_REPORT = {
  "batch": "readout_skel25d_20261204_012304_ws2",
  "cases": [
    {
      "id": "ann_477320/arm",
      "ann": 477320,
      "label": {
        "zh": "棒球",
        "en": "Baseball",
        "de": "Baseball"
      },
      "final": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/ann_477320_arm_final.png"
    },
    {
      "id": "ann_430225/lower_right_region",
      "ann": 430225,
      "label": {
        "zh": "网球",
        "en": "Tennis",
        "de": "Tennis"
      },
      "final": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/ann_430225_lower_right_region_final.png"
    }
  ],
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "source": "kp25d_oracle_20261203_071654_ws2",
      "reused": true,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.05886481328265603,
          "hybrik_hidden_to_oracle_deg": 54.252362891679056,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.12740292629903105,
          "hybrik_hidden_to_oracle_deg": 85.43975940230442,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.06479338120304341,
          "hybrik_hidden_to_oracle_deg": 15.374236977077985,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.04930843345951538,
          "hybrik_hidden_to_oracle_deg": 19.03908201443076,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.09313386979084354,
        "hybrik_hidden_to_oracle_deg": 43.526360321373055
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "T4o_off",
      "short": "T4o_off",
      "source": "kp25d_oracle_20261203_071654_ws2",
      "reused": true,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.009527571176922376,
          "hybrik_hidden_to_oracle_deg": 18.191578650626397,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.010351390597469645,
          "hybrik_hidden_to_oracle_deg": 21.903013255228785,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.026761963665151958,
          "hybrik_hidden_to_oracle_deg": 9.948128076858254,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.2425377979520121,
          "hybrik_hidden_to_oracle_deg": 11.261331065253085,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.009939480887196012,
        "hybrik_hidden_to_oracle_deg": 15.326012761991631
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "K25o",
      "short": "K25o",
      "source": "kp25d_oracle_20261203_071654_ws2",
      "reused": true,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.051179136176510195,
          "hybrik_hidden_to_oracle_deg": 44.483992375056395,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/gifs/K25o_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/gifs/K25o_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/runs/K25o_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              21.907331466674805,
              89.45806121826172
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.009618676200331687,
          "hybrik_hidden_to_oracle_deg": 15.140093142289775,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/gifs/K25o_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/gifs/K25o_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_477320_arm/runs/K25o_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              10.860391616821289,
              18.16449546813965
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.19057581836497328,
          "hybrik_hidden_to_oracle_deg": 6.6637451445216325,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/gifs/K25o_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/gifs/K25o_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/runs/K25o_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              144.9729461669922,
              99.16673278808594
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.07163474357529818,
          "hybrik_hidden_to_oracle_deg": 13.984414165685703,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/gifs/K25o_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/gifs/K25o_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/K25o/ann_430225_lower_right_region/runs/K25o_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              90.03880310058594,
              66.09349822998047
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.030398906188420942,
        "hybrik_hidden_to_oracle_deg": 20.068061206888377
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "S25a",
      "short": "S25a",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.04306116613696603,
          "hybrik_hidden_to_oracle_deg": 36.025095008030746,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              20.362085585446536,
              14.599411649524962
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.008638421226543506,
          "hybrik_hidden_to_oracle_deg": 16.15017692096595,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              17.061401468667363,
              16.180411032499304
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.19426614939579107,
          "hybrik_hidden_to_oracle_deg": 9.256925730077317,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              25.193815187459258,
              19.9724479067866
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.051483702860033544,
          "hybrik_hidden_to_oracle_deg": 24.916168794418894,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              28.05587405700922,
              32.388981530642305
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.025849793681754767,
        "hybrik_hidden_to_oracle_deg": 21.587091613373225
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "S25a_d",
      "short": "S25a_d",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.1317847370474513,
          "hybrik_hidden_to_oracle_deg": 66.88454905505874,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_d_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_d_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_d_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              17.346115206381885,
              22.980378443644707
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.13016851577963362,
          "hybrik_hidden_to_oracle_deg": 86.42865495518359,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_d_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25a_d_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_d_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              25.07716302401782,
              19.321052211834996
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.07011920989803286,
          "hybrik_hidden_to_oracle_deg": 14.535269624731702,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_d_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_d_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_d_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              30.243493508634728,
              29.66445769006876
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.048222930133205805,
          "hybrik_hidden_to_oracle_deg": 25.773652911848664,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_d_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25a_d_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_d_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              22.94454557111785,
              31.536796543133917
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.13097662641354246,
        "hybrik_hidden_to_oracle_deg": 48.405531636705675
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "S25b",
      "short": "S25b",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.12833374135541736,
          "hybrik_hidden_to_oracle_deg": 80.36257755250442,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              24.096091397964297,
              19.28773437359982
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.12779724238327872,
          "hybrik_hidden_to_oracle_deg": 75.61579178234165,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              26.7045706064058,
              15.993191856652453
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.049003444282121514,
          "hybrik_hidden_to_oracle_deg": 8.902437341448845,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              21.394892339026995,
              27.130116189807225
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.22871193420161798,
          "hybrik_hidden_to_oracle_deg": 13.03426273743862,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              12.827981934116156,
              35.02634091026408
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.12806549186934804,
        "hybrik_hidden_to_oracle_deg": 44.47876735343338
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "S25b_rgb",
      "short": "S25b_rgb",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.04643816780224496,
          "hybrik_hidden_to_oracle_deg": 23.727820336708444,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_rgb_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_rgb_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_rgb_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              32.71209815350408,
              18.821747402602337
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.0491712213267093,
          "hybrik_hidden_to_oracle_deg": 36.59091254638423,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_rgb_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/S25b_rgb_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_rgb_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              37.06729359593424,
              32.02294933771115
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.1973109202254009,
          "hybrik_hidden_to_oracle_deg": 13.217060086635987,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_rgb_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_rgb_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_rgb_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              19.795591476249694,
              21.45880240863214
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.0449672511660813,
          "hybrik_hidden_to_oracle_deg": 11.19017046258998,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_rgb_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S25b_rgb_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_rgb_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              10.20308171780636,
              26.031476049452998
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.047804694564477127,
        "hybrik_hidden_to_oracle_deg": 21.18149085807966
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "Z1o",
      "short": "Z1o",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.0131974835327335,
          "hybrik_hidden_to_oracle_deg": 39.56146186111823,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/Z1o_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/Z1o_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/Z1o_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.011955629773248605,
          "hybrik_hidden_to_oracle_deg": 25.893153020424954,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/Z1o_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/Z1o_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/Z1o_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.19645585810773583,
          "hybrik_hidden_to_oracle_deg": 12.326014504957797,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/Z1o_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/Z1o_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/Z1o_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.22598885731575552,
          "hybrik_hidden_to_oracle_deg": 11.53396350512362,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/Z1o_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/Z1o_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/Z1o_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.012576556652991053,
        "hybrik_hidden_to_oracle_deg": 22.328648222906153
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    },
    {
      "id": "P2bo",
      "short": "P2bo",
      "source": "readout_skel25d_20261204_012304_ws2",
      "reused": false,
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.043825440650028226,
          "hybrik_hidden_to_oracle_deg": 20.749404858931356,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/P2bo_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/P2bo_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/P2bo_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.046665081200464406,
          "hybrik_hidden_to_oracle_deg": 35.84737998505642,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/P2bo_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/gifs/P2bo_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/P2bo_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "oracle_final_mask_error_diag": 0.19765786858799794,
          "hybrik_hidden_to_oracle_deg": 13.740670803783336,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2bo_seed100_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2bo_seed100_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2bo_seed100/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "oracle_final_mask_error_diag": 0.048564220984382386,
          "hybrik_hidden_to_oracle_deg": 13.169061735333099,
          "full": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2bo_seed101_full.webp",
          "focus": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2bo_seed101_steps040-060.webp",
          "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2bo_seed101/final_composited.jpg",
          "traces": {
            "hidden_mean_xy_error_px": [
              null,
              null
            ],
            "hidden_readout_bone_deg": [
              null,
              null
            ]
          }
        }
      ],
      "n": 4,
      "metrics": {
        "oracle_final_mask_error_diag": 0.04524526092524632,
        "hybrik_hidden_to_oracle_deg": 20.876629345776053
      },
      "metric_n": {
        "oracle_final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      }
    }
  ],
  "seeds": [
    100,
    101
  ],
  "visual": {
    "B0_sdxl_baseline": [
      {
        "zh": "s100 手臂缩在身侧，s101 几乎无伸臂。",
        "en": "The arm stays close to the body in s100 and barely extends in s101.",
        "de": "In s100 bleibt der Arm am Körper, in s101 ist er kaum ausgestreckt."
      }
    ],
    "T4o_off": [
      {
        "zh": "两条手臂都完整伸出，整体最干净。s101 手中可见浅色球状物。",
        "en": "Both arms extend fully and are the cleanest overall. A light, ball-like object is visible in the s101 hand.",
        "de": "Beide Arme sind vollständig ausgestreckt und wirken insgesamt am saubersten. In s101 ist ein heller, ballartiger Gegenstand in der Hand zu sehen."
      }
    ],
    "K25o": [
      {
        "zh": "s100 是与手臂分离的漂浮球，s101 手臂伸出。",
        "en": "A ball floats apart from the arm in s100. The arm extends in s101.",
        "de": "In s100 schwebt ein Ball getrennt vom Arm. In s101 ist der Arm ausgestreckt."
      }
    ],
    "S25a": [
      {
        "zh": "s100 多出黑手套，周围有碎屑。s101 手臂完整，拳中可见浅色球状物。",
        "en": "s100 adds a black glove with debris around it. s101 has a complete arm and a light, ball-like object in the fist.",
        "de": "In s100 kommen ein schwarzer Handschuh und Partikel hinzu. In s101 ist der Arm vollständig und in der Faust ist ein heller, ballartiger Gegenstand sichtbar."
      }
    ],
    "S25a_d": [
      {
        "zh": "两条手臂都几乎没伸出，接近 B0。",
        "en": "Both arms barely extend, as in B0.",
        "de": "Beide Arme sind wie bei B0 kaum ausgestreckt."
      },
      {
        "zh": "s101 前臂出现绿色袖状伪影，边缘还有额外肢体。",
        "en": "s101 shows a green sleeve-like artifact on the forearm and an extra limb at the edge.",
        "de": "In s101 trägt der Unterarm ein grünes, ärmelartiges Artefakt. Am Rand erscheint eine zusätzliche Gliedmaße."
      }
    ],
    "S25b": [
      {
        "zh": "两条手臂都几乎没伸出，接近 B0。",
        "en": "Both arms barely extend, as in B0.",
        "de": "Beide Arme sind wie bei B0 kaum ausgestreckt."
      }
    ],
    "S25b_rgb": [
      {
        "zh": "两条伸出的手臂都短。s100 末端是黑手套，s101 有浅色和棕色伪影。",
        "en": "Both arms extend only a short way. s100 ends in a black glove, and s101 has pale and brown artifacts.",
        "de": "Beide Arme sind nur kurz ausgestreckt. In s100 endet der Arm in einem schwarzen Handschuh, in s101 treten helle und braune Artefakte auf."
      }
    ],
    "Z1o": [
      {
        "zh": "两个 seed 都伸出手臂，s101 手中可见球状物。",
        "en": "Both seeds extend the arm, with a ball-like object in the s101 hand.",
        "de": "In beiden Seeds ist der Arm ausgestreckt. In s101 ist ein ballartiger Gegenstand in der Hand sichtbar."
      },
      {
        "zh": "两条都有明显伪影。s100 出现一个大圈状的额外拍框，s101 出现腿状物体。",
        "en": "Both show conspicuous artifacts. s100 adds a large racket-like ring and s101 adds a leg-like shape.",
        "de": "Beide zeigen deutliche Artefakte. In s100 erscheint ein großer schlägerartiger Ring, in s101 ein beinartiges Objekt."
      }
    ],
    "P2bo": [
      {
        "zh": "两条伸出的手臂都短。s100 是黑手套加球棒状物，s101 手附近有模糊伪影。",
        "en": "Both arms extend only a short way. s100 adds a black glove and a bat-like object. s101 has blurred artifacts near the hand.",
        "de": "Beide Arme sind nur kurz ausgestreckt. In s100 erscheinen ein schwarzer Handschuh und ein baseballschlägerartiges Objekt. In s101 sind Artefakte nahe der Hand verschwommen."
      }
    ]
  },
  "files": {
    "trajectories.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/trajectories.csv",
    "coco_sparse_mse.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/coco_sparse_mse.csv",
    "coco_depth.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/coco_depth.csv",
    "coco_protocol.json": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/coco_protocol.json",
    "latent_swap_depth.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/latent_swap_depth.csv",
    "latent_swap_rgb.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/latent_swap_rgb.csv",
    "latent_swap_pairs.csv": "../../1205/readout_skel25d_20261204_012304_ws2/analysis/latent_swap_pairs.csv"
  },
  "sections": [
    "why",
    "method",
    "groups",
    "final",
    "metrics",
    "offline",
    "conclusion",
    "exceptions",
    "appendix"
  ],
  "target": "../../1205/readout_skel25d_20261204_012304_ws2/targets/ann_477320/arm/skeleton_depth.png",
  "validation": [
    [
      "S25a",
      [
        0.0009011578248646401,
        0.0009052781695330587,
        0.000891263391749322
      ]
    ],
    [
      "S25b",
      [
        0.030193841729313137,
        0.02880903286067901,
        0.03351926710773386
      ]
    ]
  ],
  "cocoRgb": [
    [
      "official",
      [
        0.04314820317365229,
        0.048290407258862016
      ]
    ],
    [
      "P2b",
      [
        0.03580191198856725,
        0.043592218699748636
      ]
    ],
    [
      "S25b",
      [
        0.03588722987228539,
        0.04366606825361185
      ]
    ]
  ],
  "cocoDepth": [
    [
      "S25a",
      [
        20.055593161719873,
        20.7277434658736
      ]
    ],
    [
      "S25b",
      [
        21.17076474551257,
        21.49741369275875
      ]
    ],
    [
      "kp25d_v2",
      [
        12.978459847755843,
        15.915860105862167
      ]
    ]
  ],
  "swap": [
    {
      "head": "S25a",
      "input": "latent_swap",
      "unit": "°",
      "values": [
        22.26791739602876,
        22.294722964065624
      ]
    },
    {
      "head": "S25b",
      "input": "latent_swap",
      "unit": "°",
      "values": [
        22.639624900600694,
        22.66289173899311
      ]
    },
    {
      "head": "kp25d_v2",
      "input": "latent_swap",
      "unit": "°",
      "values": [
        18.193674438231422,
        17.630306839912837
      ]
    },
    {
      "head": "S25b",
      "input": "latent_swap",
      "unit": "px",
      "values": [
        184.78380364599602,
        188.70423281712235
      ]
    },
    {
      "head": "S25a",
      "input": "unswapped_control",
      "unit": "°",
      "values": [
        24.785363430496698,
        19.84014145604878
      ]
    },
    {
      "head": "S25b",
      "input": "unswapped_control",
      "unit": "°",
      "values": [
        24.858059730604896,
        21.132767815043547
      ]
    },
    {
      "head": "kp25d_v2",
      "input": "unswapped_control",
      "unit": "°",
      "values": [
        22.829980886548146,
        12.952203477933926
      ]
    },
    {
      "head": "S25b",
      "input": "unswapped_control",
      "unit": "px",
      "values": [
        166.39912729457157,
        152.68840337351466
      ]
    }
  ],
  "error": "oracle_final_mask_error_diag",
  "angle": "hybrik_hidden_to_oracle_deg"
};
