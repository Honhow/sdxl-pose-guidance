window.REPORT_TEXT = {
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
  "contents": {
    "zh": "目录",
    "en": "Contents",
    "de": "Inhalt"
  },
  "title": {
    "zh": "自训 2D 彩色骨架头",
    "en": "In-house 2D colour skeleton heads",
    "de": "Selbst trainierte 2D-Köpfe für farbige Skelette"
  },
  "question": {
    "zh": "替换 T4a 的官方头后，生成的姿态和图像会改善吗？",
    "en": "Does replacing the official T4a head improve the generated poses and images?",
    "de": "Verbessern sich die erzeugten Posen und Bilder, wenn T4a einen selbst trainierten Kopf verwendet?"
  },
  "scope": {
    "zh": "离线评估 + T4a 引导 · ws2 · 2026-11-29 至 12-02",
    "en": "Offline evaluation and T4a guidance · ws2 · 29 Nov to 2 Dec 2026",
    "de": "Offline-Auswertung und T4a-Guidance · ws2 · 29. Nov. bis 2. Dez. 2026"
  },
  "why": {
    "zh": "为什么做",
    "en": "Why train new heads?",
    "de": "Warum neue Köpfe trainieren?"
  },
  "motivation": {
    "zh": "T4a 是此前图像最干净的一组。它的官方 2D 头在 SDXL base 上训练，使用无黑框的 1.6 万张 VOC 图像，并以 OpenPose 从干净图读出的姿态作标签。训练好的头随后迁到 SDXL Inpainting。本实验用自己的数据和方法重训兼容的头，并比较两种训练输入：带黑框和完整加噪图。",
    "en": "T4a previously produced the cleanest images. Its official 2D head was trained on SDXL base with 16,000 unmasked VOC images, using OpenPose predictions on clean images as labels. The head was then transferred to SDXL Inpainting. We train compatible heads on our own data and compare two training inputs, black rectangles and full noised images.",
    "de": "T4a lieferte bisher die saubersten Bilder. Der offizielle 2D-Kopf wurde auf SDXL Base mit 16.000 unmaskierten VOC-Bildern trainiert. Als Labels dienten OpenPose-Schätzungen aus sauberen Bildern. Anschließend wurde der Kopf auf SDXL Inpainting übertragen. Wir trainieren kompatible Köpfe mit eigenen Daten und vergleichen zwei Trainingseingaben, schwarze Rechtecke und vollständig verrauschte Bilder."
  },
  "heads": {
    "zh": "两个头",
    "en": "Two heads",
    "de": "Zwei Köpfe"
  },
  "item": {
    "zh": "项目",
    "en": "Item",
    "de": "Merkmal"
  },
  "input": {
    "zh": "输入",
    "en": "Input",
    "de": "Eingabe"
  },
  "inputP2b": {
    "zh": "70% 大黑框 + 30% 全黑",
    "en": "70% large black rectangles + 30% full black",
    "de": "70 % große schwarze Rechtecke + 30 % ganz schwarz"
  },
  "inputP2f": {
    "zh": "100% 全黑（mask 全 1，等价于只看加噪图）",
    "en": "100% full black (mask all ones, so only the noised image carries image information)",
    "de": "100 % ganz schwarz (Maske überall 1, damit stammen die Bildinformationen allein aus dem verrauschten Bild)"
  },
  "shared": {
    "zh": "共用设置",
    "en": "Shared setup",
    "de": "Gemeinsamer Aufbau"
  },
  "output": {
    "zh": "输出与损失",
    "en": "Output and loss",
    "de": "Ausgabe und Verlust"
  },
  "outputValue": {
    "zh": "与官方头完全相同的输出格式：128 × 128 三通道彩色骨架图，tanh。沿用官方 AggregationNetwork 和 sparse_loss（前景、背景 MSE 各占一半）。",
    "en": "Exactly the official output format of 128 × 128 three-channel colour skeletons with tanh. Both heads use the official AggregationNetwork and sparse_loss, with equal weight on foreground and background MSE.",
    "de": "Gleiches Ausgabeformat wie beim offiziellen Kopf: farbige Skelette mit 128 × 128 Pixeln, drei Kanälen und tanh. Beide Köpfe nutzen das offizielle AggregationNetwork und sparse_loss mit gleicher Gewichtung von Vorder- und Hintergrund-MSE."
  },
  "labels": {
    "zh": "数据与标签",
    "en": "Data and labels",
    "de": "Daten und Labels"
  },
  "labelsValue": {
    "zh": "MPII + LSPet EFT，沿用 kp25d v2 的翻转、旋转、缩放和构图随机化。将 EFT 关节投影成 OpenPose18，用引导目标同款 render_pose 绘制，遮挡关节也画入标签。",
    "en": "MPII + LSPet EFT with the same flips, rotations, scaling and framing randomisation as kp25d v2. EFT joints are projected to OpenPose18 and drawn with render_pose, the same renderer used for guidance targets. Labels include occluded joints.",
    "de": "MPII + LSPet EFT mit denselben Spiegelungen, Drehungen, Skalierungen und zufälligen Bildausschnitten wie bei kp25d v2. EFT-Gelenke werden auf OpenPose18 projiziert und mit render_pose im Stil des Guidance-Ziels gezeichnet. Die Labels enthalten auch verdeckte Gelenke."
  },
  "training": {
    "zh": "训练",
    "en": "Training",
    "de": "Training"
  },
  "trainingValue": {
    "zh": "SDXL Inpainting U-Net 以 FP16 前向，头为 FP32。各训练 10,000 步，batch 8，两张卡并行，每张约 10 GB。",
    "en": "SDXL Inpainting U-Net forward passes use FP16 and the heads use FP32. Each trains for 10,000 updates with batch size 8, in parallel on separate GPUs at roughly 10 GB per GPU.",
    "de": "SDXL-Inpainting-U-Net-Vorwärtsläufe in FP16, Köpfe in FP32. Beide trainieren parallel je 10.000 Updates mit Batchgröße 8 auf separaten GPUs bei etwa 10 GB pro GPU."
  },
  "validation": {
    "zh": "共用验证集的大黑框 sparse MSE 在第 10,000 步为 P2b {b}、P2f {f}。",
    "en": "At update 10,000, sparse MSE on large rectangles in the shared validation set is {b} for P2b and {f} for P2f.",
    "de": "Nach 10.000 Updates beträgt der Sparse-MSE mit großen Rechtecken im gemeinsamen Validierungssatz {b} für P2b und {f} für P2f."
  },
  "offline": {
    "zh": "离线评估",
    "en": "Offline evaluation",
    "de": "Offline-Auswertung"
  },
  "coco": {
    "zh": "COCO EFT 共 {people} 人，在大黑框和全黑输入下各评估第 5–60 步（每 5 步一次）。以 EFT 渲染骨架为参照，sparse MSE 按人平均，前景与背景按 RGB 通道值划分。",
    "en": "Evaluate {people} COCO EFT people under each input, large black rectangles and full black, at steps 5–60 in increments of five. Sparse MSE against the rendered EFT skeletons is averaged per person, with foreground and background split by RGB channel value.",
    "de": "Auswertung für {people} Personen aus COCO EFT je Eingabe, mit großen schwarzen Rechtecken und mit ganz schwarzer Konditionierung, alle fünf Schritte von 5 bis 60. Der Sparse-MSE gegenüber den gerenderten EFT-Skeletten wird über Personen gemittelt. Die RGB-Kanalwerte bestimmen Vorder- und Hintergrund."
  },
  "sparse": {
    "zh": "Sparse MSE",
    "en": "Sparse MSE",
    "de": "Sparse-MSE"
  },
  "rectangular": {
    "zh": "大黑框",
    "en": "Large black rectangles",
    "de": "Große schwarze Rechtecke"
  },
  "all_black": {
    "zh": "全黑",
    "en": "Full black",
    "de": "Ganz schwarz"
  },
  "step": {
    "zh": "采样步",
    "en": "Sampling step",
    "de": "Sampling-Schritt"
  },
  "average": {
    "zh": "步均值",
    "en": "Mean across steps",
    "de": "Mittel über Schritte"
  },
  "official": {
    "zh": "官方头",
    "en": "Official head",
    "de": "Offizieller Kopf"
  },
  "sparseNote": {
    "zh": "大黑框下，第 5–60 步等权平均，P2b 和 P2f 比官方头的 sparse MSE 低 {b} 和 {f}。P2b 略优于 P2f。全黑时三者更接近，P2f 略低于 P2b。",
    "en": "Across steps 5–60 with equal step weights, sparse MSE on large black rectangles is {b} lower for P2b and {f} lower for P2f than for the official head. P2b has a small edge over P2f. With full black the three scores are closer, and P2f is slightly ahead of P2b.",
    "de": "Bei großen schwarzen Rechtecken ist der Sparse-MSE über die gleich gewichteten Schritte 5–60 bei P2b um {b} und bei P2f um {f} niedriger als beim offiziellen Kopf. P2b liegt knapp vor P2f. Bei ganz schwarzer Konditionierung liegen die drei Werte näher zusammen, mit einem leichten Vorteil für P2f gegenüber P2b."
  },
  "pixels": {
    "zh": "第 30 步关节像素误差与检出率",
    "en": "Joint pixel error and detection rate at step 30",
    "de": "Gelenkfehler in Pixeln und Erkennungsrate bei Schritt 30"
  },
  "parser": {
    "zh": "解析器 probe_readout_skeleton.parse_pose 按色相区间和 OpenPose 骨架树配对，128 网格像素中心坐标乘 8。误差是检出且在画布内的关节的平均欧氏距离，检出率是检出数除以该范围的可评估关节数。",
    "en": "The parser probe_readout_skeleton.parse_pose uses hue bands and the OpenPose tree, then scales pixel centres on the 128 grid by eight. Error is the mean Euclidean distance for detected, on-canvas joints. Detection rate is the detected count divided by eligible joints in each scope.",
    "de": "Der Parser probe_readout_skeleton.parse_pose verwendet Farbtonbereiche und den OpenPose-Skelettbaum. Die Pixelmittelpunkte des 128er-Rasters werden mit acht multipliziert. Der Fehler ist die mittlere euklidische Distanz für erkannte Gelenke innerhalb des Bildes. Die Erkennungsrate setzt erkannte ins Verhältnis zu auswertbaren Gelenken je Bereich."
  },
  "pixelCaveat": {
    "zh": "可见关节误差也超过 100 px，可能是解析时混淆了左右或相邻关节。这张表只用于三个头之间的相对比较。",
    "en": "Even visible-joint errors exceed 100 px, possibly because the parser confuses left and right or adjacent joints. Use the table only to compare the three heads relative to each other.",
    "de": "Selbst die Fehler sichtbarer Gelenke liegen über 100 px. Möglicherweise verwechselt der Parser linke und rechte oder benachbarte Gelenke. Die Tabelle dient nur zum relativen Vergleich der drei Köpfe."
  },
  "visible": {
    "zh": "可见",
    "en": "Visible",
    "de": "Sichtbar"
  },
  "hidden": {
    "zh": "遮挡",
    "en": "Occluded",
    "de": "Verdeckt"
  },
  "swap": {
    "zh": "Latent 置换检查",
    "en": "Latent swap check",
    "de": "Latent-Tauschtest"
  },
  "swapMethod": {
    "zh": "在 {pairs} 对配对样本的共有遮挡关节上，保持接收图的条件，换入供体 latent，两者共用相同的 Euler 噪声 ε。纵轴为供体标签误差减接收图标签误差。低于零表示换入后更接近供体标签。",
    "en": "Keep recipient conditioning and swap in the donor latent for {pairs} matched pairs, using the same Euler noise ε. Evaluate common occluded joints. The vertical axis is donor-label error minus recipient-label error. Values below zero indicate that the swapped readout is closer to the donor labels.",
    "de": "Für {pairs} gepaarte Beispiele bleibt die Konditionierung des Empfängers erhalten, während der Spender-Latent eingesetzt wird. Beide verwenden dasselbe Euler-Rauschen ε. Ausgewertet werden gemeinsam verdeckte Gelenke. Die y-Achse zeigt den Fehler zu Spenderlabels minus den Fehler zu Empfängerlabels. Unter null liegt der Readout näher an den Spenderlabels."
  },
  "swapAxis": {
    "zh": "像素误差差值（px）",
    "en": "Difference in pixel error (px)",
    "de": "Differenz der Pixelfehler (px)"
  },
  "swapResult": {
    "zh": "P2b 和 P2f 都在第 25–30 步由更接近接收图转为更接近供体，线性插值约第 {b} 和 {f} 步。官方头第 5、10 步已略偏供体，第 15、20 步转向接收图，第 25 步起又偏供体。两次交叉约在第 {o1}、{o2} 步。",
    "en": "P2b and P2f both switch from closer to the recipient to closer to the donor between steps 25 and 30, at about {b} and {f} by linear interpolation. The official head slightly favours the donor at steps 5 and 10, the recipient at steps 15 and 20, and the donor again from step 25. Its two crossings are at about {o1} and {o2}.",
    "de": "P2b und P2f wechseln zwischen Schritt 25 und 30 von größerer Nähe zum Empfänger zu größerer Nähe zum Spender. Linear interpoliert liegt der Wechsel etwa bei Schritt {b} und {f}. Der offizielle Kopf liegt bei Schritt 5 und 10 knapp näher am Spender, bei Schritt 15 und 20 näher am Empfänger und ab Schritt 25 wieder näher am Spender. Seine beiden Schnittpunkte liegen etwa bei Schritt {o1} und {o2}."
  },
  "guidance": {
    "zh": "引导设置",
    "en": "Guidance setup",
    "de": "Guidance-Aufbau"
  },
  "guidanceSetup": {
    "zh": "T4a 在第 0 步固定目标，第 5、10、…、50 步用全图 Spatial，更新尺度为 RMS 1/s。三个 T4a 组只换头。网球 430225、棒球 477320，均用 seed 100 和 101。两组自训头共新跑 8 条 FP32 轨迹。",
    "en": "T4a fixes its target at step 0 and applies full-image Spatial guidance at steps 5, 10, …, 50 with RMS 1/s scaling. The three T4a groups differ only in the head. Tennis 430225 and baseball 477320 each use seeds 100 and 101. The two in-house heads account for eight new FP32 runs.",
    "de": "T4a fixiert das Ziel in Schritt 0 und nutzt in Schritt 5, 10, …, 50 Spatial-Guidance auf dem ganzen Bild mit RMS 1/s. Die drei T4a-Gruppen unterscheiden sich allein im Kopf. Tennis 430225 und Baseball 477320 verwenden je Seeds 100 und 101. Für die zwei selbst trainierten Köpfe gibt es acht neue FP32-Läufe."
  },
  "provenance": {
    "zh": "B0 和 T4a_off 从 {reference} 的参照数据复用，原始批次见表。",
    "en": "B0 and T4a_off reuse references from {reference}. The table lists their original batches.",
    "de": "B0 und T4a_off übernehmen Referenzen aus {reference}. Die ursprünglichen Durchläufe stehen in der Tabelle."
  },
  "group": {
    "zh": "组",
    "en": "Group",
    "de": "Gruppe"
  },
  "batch": {
    "zh": "来源批次",
    "en": "Source batch",
    "de": "Quelldurchlauf"
  },
  "B0": {
    "zh": "原始 SDXL，无引导（复用）",
    "en": "Unguided SDXL baseline (reused)",
    "de": "SDXL-Baseline ohne Guidance (übernommen)"
  },
  "T4a_off": {
    "zh": "官方 2D 头（复用）",
    "en": "Official 2D head (reused)",
    "de": "Offizieller 2D-Kopf (übernommen)"
  },
  "T4a_P2b": {
    "zh": "P2b，黑框混合训练（stage1）",
    "en": "P2b, mixed black-mask training (stage1)",
    "de": "P2b, Training mit gemischter Schwarzmaskierung (stage1)"
  },
  "T4a_P2f": {
    "zh": "P2f，全黑训练（stage2）",
    "en": "P2f, full-black training (stage2)",
    "de": "P2f, Training mit ganz schwarzer Konditionierung (stage2)"
  },
  "results": {
    "zh": "最终图总览与 GIF",
    "en": "Final images and GIFs",
    "de": "Endbilder und GIFs"
  },
  "baseball": {
    "zh": "棒球 477320",
    "en": "Baseball 477320",
    "de": "Baseball 477320"
  },
  "tennis": {
    "zh": "网球 430225",
    "en": "Tennis 430225",
    "de": "Tennis 430225"
  },
  "baseballLook": {
    "zh": "B0 的投球手臂收在胸侧。官方头两个 seed 都伸出手臂，seed 100 的手上像多了一只手套。P2b 两个 seed 都没长出伸展的手臂，和 B0 一样。P2f 两个 seed 都伸出手臂，seed 101 多了一根球棒。",
    "en": "B0 keeps the throwing arm tucked close to the chest. The official head extends the arm in both seeds, with what looks like an extra glove in seed 100. P2b fails to extend the arm in both seeds, as with B0. P2f extends the arm in both seeds and adds a bat in seed 101.",
    "de": "Bei B0 bleibt der Wurfarm eng am Brustkorb. Der offizielle Kopf streckt den Arm bei beiden Seeds aus. Bei Seed 100 sieht es nach einem zusätzlichen Handschuh aus. Bei P2b bleibt der ausgestreckte Arm wie bei B0 in beiden Seeds aus. P2f streckt in beiden Seeds den Arm aus und fügt bei Seed 101 einen Schläger hinzu."
  },
  "tennisLook": {
    "zh": "B0 的 seed 101 多出几只手。官方头手臂偏虚、模糊。P2b 两个 seed 的手臂都干净。P2f 的 seed 100 干净，seed 101 框内有一团黄色光斑。",
    "en": "B0 adds several hands in seed 101. The official head produces a faint, blurry arm. Both P2b arms look clean. P2f looks clean in seed 100, and seed 101 has a yellow patch inside the mask.",
    "de": "Bei B0 kommen in Seed 101 mehrere Hände hinzu. Beim offiziellen Kopf wirkt der Arm blass und unscharf. Bei P2b sehen beide Arme sauber aus. P2f ist in Seed 100 sauber und zeigt in Seed 101 einen gelben Fleck im maskierten Bereich."
  },
  "finalNote": {
    "zh": "每张总览从左到右为 B0、T4a_off、T4a_P2b、T4a_P2f，上排 seed 100、下排 seed 101。点击可打开原始 PNG。",
    "en": "Each overview shows B0, T4a_off, T4a_P2b and T4a_P2f from left to right, with seed 100 above seed 101. Select an image to open the original PNG.",
    "de": "Jede Übersicht zeigt von links nach rechts B0, T4a_off, T4a_P2b und T4a_P2f, mit Seed 100 oben und Seed 101 unten. Ein Klick öffnet das Original-PNG."
  },
  "gif": {
    "zh": "生成过程 GIF",
    "en": "Generation GIFs",
    "de": "GIFs zum Generierungsverlauf"
  },
  "gifNote": {
    "zh": "选择案例和 seed，同一行比较四组的完整采样过程。",
    "en": "Select a case and seed to compare all four full sampling runs.",
    "de": "Fall und Seed auswählen, um den vollständigen Sampling-Verlauf aller vier Gruppen zu vergleichen."
  },
  "case": {
    "zh": "案例",
    "en": "Case",
    "de": "Fall"
  },
  "replay": {
    "zh": "重播 GIF",
    "en": "Replay GIFs",
    "de": "GIFs neu starten"
  },
  "metrics": {
    "zh": "引导指标",
    "en": "Guidance metrics",
    "de": "Guidance-Metriken"
  },
  "sample": {
    "zh": "逐 seed 指标",
    "en": "Per-seed metrics",
    "de": "Metriken pro Seed"
  },
  "groupMean": {
    "zh": "组均值",
    "en": "Group means",
    "de": "Gruppenmittelwerte"
  },
  "finalError": {
    "zh": "最终误差",
    "en": "Final error",
    "de": "Endfehler"
  },
  "finalAngle": {
    "zh": "最终 HybrIK → 固定目标",
    "en": "Final HybrIK → fixed target",
    "de": "Finales HybrIK → festes Ziel"
  },
  "metricNote": {
    "zh": "最终误差是遮挡区内匹配关节到源姿态的像素距离，以图像对角线归一化。只有棒球有源姿态，网球留空。最终 HybrIK 角度是最终图在遮挡骨上的平均二维方向误差，以归档的第 0 步固定目标为基准，B0 无归档的最终角度。逐 seed 数值依次为 100 / 101。",
    "en": "Final error is the distance from matched joints inside the mask to the source pose, normalised by the image diagonal. Baseball has a source pose. Tennis entries are blank. The final HybrIK angle is the mean 2D direction error of masked bones in the final image against the archived step-zero target. B0 has no recorded final angle. Seed values are ordered 100 / 101.",
    "de": "Der Endfehler misst die Abstände zugeordneten Gelenke innerhalb der Maske zur Ausgangspose, normiert durch die Bilddiagonale. Eine Ausgangspose liegt für Baseball vor. Die Tennis-Einträge bleiben leer. Der finale HybrIK-Winkel ist der mittlere 2D-Richtungsfehler der maskierten Knochen im Endbild zum archivierten Ziel aus Schritt 0. Für B0 ist kein finaler Winkel archiviert. Die Seed-Werte stehen in der Reihenfolge 100 / 101."
  },
  "groupNote": {
    "zh": "括号内为有效轨迹数 / 总轨迹数。Closer 表示相隔 5 步后比上一个检查点更接近上一个 NRDF 老师的比例，和下列最终图对固定目标的角度是两个指标。",
    "en": "Parentheses give valid runs out of total runs. Closer is the fraction of five-step intervals that ended closer to the previous NRDF teacher than they started. The final-image angle is measured separately against the fixed target.",
    "de": "Klammern geben gültige Läufe im Verhältnis zur Gesamtzahl an. Closer ist der Anteil der Fünf-Schritt-Intervalle, deren Ende näher am vorherigen NRDF-Teacher liegt als ihr Anfang. Der Winkel im Endbild wird separat zum festen Ziel gemessen."
  },
  "closer_fraction": {
    "zh": "更接近上个老师的比例（closer）",
    "en": "Fraction closer to the previous teacher",
    "de": "Anteil näher am vorherigen Teacher"
  },
  "gap_to_previous_teacher_deg": {
    "zh": "到上个老师的角差（°）",
    "en": "Gap to the previous teacher (°)",
    "de": "Winkeldifferenz zum vorherigen Teacher (°)"
  },
  "teacher_correction_deg": {
    "zh": "老师修正角度（°）",
    "en": "Teacher correction angle (°)",
    "de": "Korrekturwinkel des Teachers (°)"
  },
  "teacher_drift_deg": {
    "zh": "老师跨步漂移（°）",
    "en": "Teacher drift (°)",
    "de": "Drift des Teachers (°)"
  },
  "hybrik_turn_10_50": {
    "zh": "HybrIK 第 10–50 步转角（°）",
    "en": "HybrIK turn across steps 10–50 (°)",
    "de": "HybrIK-Drehwinkel von Schritt 10 bis 50 (°)"
  },
  "openpose_turn_10_100": {
    "zh": "OpenPose 第 10–100 步转角（°）",
    "en": "OpenPose turn across steps 10–100 (°)",
    "de": "OpenPose-Drehwinkel von Schritt 10 bis 100 (°)"
  },
  "openpose_turn_30_100": {
    "zh": "OpenPose 第 30–100 步转角（°）",
    "en": "OpenPose turn across steps 30–100 (°)",
    "de": "OpenPose-Drehwinkel von Schritt 30 bis 100 (°)"
  },
  "spatial_drop_pct_median": {
    "zh": "每条轨迹 Spatial 降幅中位数（%）",
    "en": "Per-run median Spatial loss drop (%)",
    "de": "Median der Spatial-Verlustabnahme je Lauf (%)"
  },
  "final_mask_error_diag": {
    "zh": "最终误差（图像对角线归一化）",
    "en": "Final error normalised by image diagonal",
    "de": "Endfehler normiert durch die Bilddiagonale"
  },
  "final_mask_error_diag_minus_b0": {
    "zh": "最终误差减同 seed B0",
    "en": "Final error minus matched B0",
    "de": "Endfehler minus passender B0-Wert"
  },
  "hybrik_to_fixed_target_deg": {
    "zh": "采样中 HybrIK → 固定目标（°）",
    "en": "Sampling HybrIK → fixed target (°)",
    "de": "HybrIK beim Sampling → festes Ziel (°)"
  },
  "hybrik_final_to_fixed_target_deg": {
    "zh": "最终 HybrIK → 固定目标（°）",
    "en": "Final HybrIK → fixed target (°)",
    "de": "Finales HybrIK → festes Ziel (°)"
  },
  "wall_minutes": {
    "zh": "耗时（分钟）",
    "en": "Wall time (min)",
    "de": "Laufzeit (min)"
  },
  "conclusion": {
    "zh": "结论",
    "en": "Conclusions",
    "de": "Fazit"
  },
  "conclusion1": {
    "zh": "自训头在 COCO 大黑框下的 sparse MSE 平均低约 15%，但测到的读出精度增益没有直接转化为更好的引导。",
    "en": "The in-house heads lowered COCO sparse MSE by about 15% with large black rectangles. The gain in offline readout accuracy did not directly translate into better guidance.",
    "de": "Die selbst trainierten Köpfe senken den Sparse-MSE auf COCO mit großen schwarzen Rechtecken um rund 15 %. Die höhere Offline-Genauigkeit schlug sich nicht direkt in besserer Guidance nieder."
  },
  "conclusion2": {
    "zh": "P2b 在网球上最干净，在棒球上两次都没能推出投球手臂。P2f 和官方头表现相当，棒球中各有一处多余物体。",
    "en": "P2b gives the cleanest tennis images and fails to extend the throwing arm in both baseball runs. P2f and the official head perform similarly, each with one extra object in baseball.",
    "de": "P2b liefert die saubersten Tennisbilder, erzeugt beim Baseball aber in beiden Läufen keinen ausgestreckten Wurfarm. P2f und der offizielle Kopf schneiden ähnlich ab, mit je einem zusätzlichen Gegenstand beim Baseball."
  },
  "conclusion3": {
    "zh": "每组只有 2 个案例 × 2 个 seed。差异可能来自 seed 偶然性，需要更多图和 seed 才能定论。",
    "en": "Each group covers just two cases × two seeds. The differences could be seed-dependent. More images and seeds are needed for a firm conclusion.",
    "de": "Jede Gruppe umfasst nur zwei Fälle × zwei Seeds. Die Unterschiede könnten vom Seed abhängen. Für eine belastbare Aussage braucht es mehr Bilder und Seeds."
  },
  "conclusion4": {
    "zh": "未验证的解释：P2b 训练时见过和引导时一样的黑框输入，可能给出更保守的读出和更弱的梯度。P2f 只看加噪图，训练输入更接近官方头。",
    "en": "An untested explanation is that P2b saw black rectangles like those used during guidance and may produce more conservative readouts with weaker gradients. P2f trained with image information only from the noised image, closer to the official head’s training input.",
    "de": "Eine ungeprüfte Erklärung ist, dass P2b schon im Training schwarze Rechtecke wie bei der Guidance sah und deshalb konservativer ausliest, möglicherweise mit schwächeren Gradienten. P2f nutzte nur Bildinformationen aus dem verrauschten Bild. Seine Trainingseingabe ähnelt damit der des offiziellen Kopfes."
  },
  "exceptions": {
    "zh": "异常与恢复",
    "en": "Incidents and recovery",
    "de": "Störungen und Wiederanläufe"
  },
  "gpuFailure": {
    "zh": "第一次启动时，选卡脚本读取 kp25d v1 状态文件所缺的 gpu 字段，导致启动失败。约 12 小时后修复并重启。",
    "en": "The first launch failed when the GPU selector encountered a kp25d v1 status file with no gpu field. The script was fixed and restarted about 12 hours later.",
    "de": "Der erste Start scheiterte, weil das Skript für die GPU-Auswahl in der kp25d-v1-Statusdatei kein Feld gpu fand. Nach rund zwölf Stunden wurde das Skript korrigiert und neu gestartet."
  },
  "parallel": {
    "zh": "为避免空等，resume_pose2d_guidance.sh 把评估和引导改为在两张卡上并行。",
    "en": "To avoid waiting, resume_pose2d_guidance.sh ran evaluation and guidance concurrently on separate GPUs.",
    "de": "Um Wartezeit zu sparen, ließ resume_pose2d_guidance.sh Auswertung und Guidance gleichzeitig auf getrennten GPUs laufen."
  },
  "cacheFailure": {
    "zh": "第一次引导把缓存目录改到批次 tmp，离线 OpenPose 找不到模型，GPU 1 空了约 9 小时。补设 HF_HOME 后，引导重跑成功。首次失败的生成输出留在工作站，本地归档了日志。",
    "en": "The first guidance attempt redirected the cache to the batch tmp directory. OpenPose could not find its model offline, and GPU 1 sat idle for about nine hours. Guidance ran successfully after setting HF_HOME. The failed attempt’s generated outputs remain on the workstation, and the logs are archived locally.",
    "de": "Beim ersten Guidance-Versuch lag der Cache im tmp-Verzeichnis des Durchlaufs. OpenPose fand sein Modell offline nicht, und GPU 1 blieb rund neun Stunden ungenutzt. Nach Setzen von HF_HOME lief die Guidance erfolgreich. Die Ausgaben des fehlgeschlagenen Laufs liegen auf der Workstation, die Protokolle sind lokal archiviert."
  },
  "prefix": {
    "zh": "B0 前缀对照来自 ws1 归档，跨机器 RGB 像素相差 1 个灰度级，符合预期。",
    "en": "The B0 prefix control comes from the ws1 archive. Across machines, RGB pixel values differ by one intensity level, as expected.",
    "de": "Die B0-Präfixreferenz stammt aus dem ws1-Archiv. Zwischen den Maschinen unterscheiden sich die RGB-Pixelwerte erwartungsgemäß um eine Intensitätsstufe."
  },
  "sources": {
    "zh": "来源",
    "en": "Sources",
    "de": "Quellen"
  }
};
window.POSE2D_REPORT = {
  "batch": "readout_pose2d_20261129_063949_ws2",
  "cases": [
    {
      "id": "ann_430225/lower_right_region",
      "ann": "430225",
      "label": "tennis",
      "final": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/ann_430225_final.png"
    },
    {
      "id": "ann_477320/arm",
      "ann": "477320",
      "label": "baseball",
      "final": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/ann_477320_final.png"
    }
  ],
  "seeds": [
    100,
    101
  ],
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "desc": {
        "zh": "原始 SDXL，无引导（复用）",
        "en": "Unguided SDXL baseline (reused)",
        "de": "SDXL-Baseline ohne Guidance (übernommen)"
      },
      "source_batch": "ws1_frozen_rerun_20261118_152243",
      "station": "ws1",
      "n": 4,
      "metrics": {
        "final_mask_error_diag": 0.08500886790801387,
        "final_mask_error_diag_minus_b0": 0,
        "hybrik_final_to_fixed_target_deg": null,
        "hybrik_to_fixed_target_deg": 76.54951199237826,
        "closer_fraction": 0.08333333333333333,
        "gap_to_previous_teacher_deg": 23.099950856632656,
        "teacher_correction_deg": 11.308114528656006,
        "teacher_drift_deg": 18.102011336220635,
        "hybrik_turn_10_50": 34.54983639717102,
        "openpose_turn_10_100": 24.396156492787696,
        "openpose_turn_30_100": 25.23777167679806,
        "spatial_drop_pct_median": null,
        "wall_minutes": 5.201701123874955
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "final_mask_error_diag_minus_b0": 2,
        "hybrik_final_to_fixed_target_deg": 0,
        "hybrik_to_fixed_target_deg": 4,
        "closer_fraction": 4,
        "gap_to_previous_teacher_deg": 4,
        "teacher_correction_deg": 4,
        "teacher_drift_deg": 4,
        "hybrik_turn_10_50": 4,
        "openpose_turn_10_100": 3,
        "openpose_turn_30_100": 3,
        "spatial_drop_pct_median": 0,
        "wall_minutes": 4
      }
    },
    {
      "id": "T4a_off",
      "short": "T4a_off",
      "desc": {
        "zh": "官方 2D 头（复用）",
        "en": "Official 2D head (reused)",
        "de": "Offizieller 2D-Kopf (übernommen)"
      },
      "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
      "station": "ws1",
      "n": 4,
      "metrics": {
        "final_mask_error_diag": 0.03389202288112125,
        "final_mask_error_diag_minus_b0": -0.051116845026892614,
        "hybrik_final_to_fixed_target_deg": 36.48693703013572,
        "hybrik_to_fixed_target_deg": 61.1288938214527,
        "closer_fraction": 0.027777777777777776,
        "gap_to_previous_teacher_deg": 37.531899558173286,
        "teacher_correction_deg": 12.362226593494414,
        "teacher_drift_deg": 33.4516578051779,
        "hybrik_turn_10_50": 100.09967517852783,
        "openpose_turn_10_100": 98.97948407447471,
        "openpose_turn_30_100": 107.08354934169141,
        "spatial_drop_pct_median": 0.8151621991674824,
        "wall_minutes": 4.835712745916672
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "final_mask_error_diag_minus_b0": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "hybrik_to_fixed_target_deg": 4,
        "closer_fraction": 4,
        "gap_to_previous_teacher_deg": 4,
        "teacher_correction_deg": 4,
        "teacher_drift_deg": 4,
        "hybrik_turn_10_50": 4,
        "openpose_turn_10_100": 3,
        "openpose_turn_30_100": 3,
        "spatial_drop_pct_median": 4,
        "wall_minutes": 4
      }
    },
    {
      "id": "T4a_P2b",
      "short": "T4a_P2b",
      "desc": {
        "zh": "P2b，黑框混合训练（stage1）",
        "en": "P2b, mixed black-mask training (stage1)",
        "de": "P2b, Training mit gemischter Schwarzmaskierung (stage1)"
      },
      "source_batch": "readout_pose2d_20261129_063949_ws2",
      "station": "ws2",
      "n": 4,
      "metrics": {
        "final_mask_error_diag": 0.12035852866364032,
        "final_mask_error_diag_minus_b0": 0.03534966075562645,
        "hybrik_final_to_fixed_target_deg": 65.89282333225498,
        "hybrik_to_fixed_target_deg": 83.08076297317804,
        "closer_fraction": 0.16666666666666669,
        "gap_to_previous_teacher_deg": 16.862251043319702,
        "teacher_correction_deg": 10.187654495239258,
        "teacher_drift_deg": 12.42255937721994,
        "hybrik_turn_10_50": 10.437474429607391,
        "openpose_turn_10_100": 57.47298871666559,
        "openpose_turn_30_100": 57.67170885305255,
        "spatial_drop_pct_median": 1.0697039012490444,
        "wall_minutes": 5.941757133970775
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "final_mask_error_diag_minus_b0": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "hybrik_to_fixed_target_deg": 4,
        "closer_fraction": 4,
        "gap_to_previous_teacher_deg": 4,
        "teacher_correction_deg": 4,
        "teacher_drift_deg": 4,
        "hybrik_turn_10_50": 4,
        "openpose_turn_10_100": 4,
        "openpose_turn_30_100": 4,
        "spatial_drop_pct_median": 4,
        "wall_minutes": 4
      }
    },
    {
      "id": "T4a_P2f",
      "short": "T4a_P2f",
      "desc": {
        "zh": "P2f，全黑训练（stage2）",
        "en": "P2f, full-black training (stage2)",
        "de": "P2f, Training mit ganz schwarzer Konditionierung (stage2)"
      },
      "source_batch": "readout_pose2d_20261129_063949_ws2",
      "station": "ws2",
      "n": 4,
      "metrics": {
        "final_mask_error_diag": 0.03271518001144324,
        "final_mask_error_diag_minus_b0": -0.05229368789657063,
        "hybrik_final_to_fixed_target_deg": 54.45579184913021,
        "hybrik_to_fixed_target_deg": 84.81556160469653,
        "closer_fraction": 0.1111111111111111,
        "gap_to_previous_teacher_deg": 33.97425353527069,
        "teacher_correction_deg": 14.078050768375396,
        "teacher_drift_deg": 28.304093301296234,
        "hybrik_turn_10_50": 48.36697509884834,
        "openpose_turn_10_100": 71.66851665977123,
        "openpose_turn_30_100": 71.66637302285773,
        "spatial_drop_pct_median": 1.094661181436825,
        "wall_minutes": 5.9399794326047415
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "final_mask_error_diag_minus_b0": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "hybrik_to_fixed_target_deg": 4,
        "closer_fraction": 4,
        "gap_to_previous_teacher_deg": 4,
        "teacher_correction_deg": 4,
        "teacher_drift_deg": 4,
        "hybrik_turn_10_50": 4,
        "openpose_turn_10_100": 2,
        "openpose_turn_30_100": 2,
        "spatial_drop_pct_median": 4,
        "wall_minutes": 4
      }
    }
  ],
  "samples": [
    {
      "case": "ann_430225/lower_right_region",
      "seed": 100,
      "runs": [
        {
          "id": "B0_sdxl_baseline",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_full.webp",
          "error": null,
          "angle": null,
          "delta": null
        },
        {
          "id": "T4a_off",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed100/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_full.webp",
          "error": null,
          "angle": 67.81387783592976,
          "delta": null
        },
        {
          "id": "T4a_P2b",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4a_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_P2b_seed100_full.webp",
          "error": null,
          "angle": 46.920907935485246,
          "delta": null
        },
        {
          "id": "T4a_P2f",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4a_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4a_P2f_seed100_full.webp",
          "error": null,
          "angle": 141.07041350965844,
          "delta": null
        }
      ]
    },
    {
      "case": "ann_430225/lower_right_region",
      "seed": 101,
      "runs": [
        {
          "id": "B0_sdxl_baseline",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_full.webp",
          "error": null,
          "angle": null,
          "delta": null
        },
        {
          "id": "T4a_off",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed101/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_full.webp",
          "error": null,
          "angle": 60.92816373203616,
          "delta": null
        },
        {
          "id": "T4a_P2b",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4a_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_P2b_seed101_full.webp",
          "error": null,
          "angle": 31.262705720562593,
          "delta": null
        },
        {
          "id": "T4a_P2f",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4a_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4a_P2f_seed101_full.webp",
          "error": null,
          "angle": 59.57659867996579,
          "delta": null
        }
      ]
    },
    {
      "case": "ann_477320/arm",
      "seed": 100,
      "runs": [
        {
          "id": "B0_sdxl_baseline",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_full.webp",
          "error": 0.05183044063164677,
          "angle": null,
          "delta": 0
        },
        {
          "id": "T4a_off",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_477320_arm/runs/T4a_fixed_every5_seed100/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_477320_arm/gifs/T4a_fixed_every5_seed100_full.webp",
          "error": 0.034371227050108574,
          "angle": 5.696892823287613,
          "delta": -0.017459213581538194
        },
        {
          "id": "T4a_P2b",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/runs/T4a_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/gifs/T4a_P2b_seed100_full.webp",
          "error": 0.12105998880510425,
          "angle": 114.27456759897497,
          "delta": 0.06922954817345749
        },
        {
          "id": "T4a_P2f",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/runs/T4a_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/gifs/T4a_P2f_seed100_full.webp",
          "error": 0.039776791643284196,
          "angle": 9.030726772423934,
          "delta": -0.012053648988362572
        }
      ]
    },
    {
      "case": "ann_477320/arm",
      "seed": 101,
      "runs": [
        {
          "id": "B0_sdxl_baseline",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_full.webp",
          "error": 0.11818729518438097,
          "angle": null,
          "delta": 0
        },
        {
          "id": "T4a_off",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_477320_arm/runs/T4a_fixed_every5_seed101/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_477320_arm/gifs/T4a_fixed_every5_seed101_full.webp",
          "error": 0.033412818712133925,
          "angle": 11.50881372928935,
          "delta": -0.08477447647224703
        },
        {
          "id": "T4a_P2b",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/runs/T4a_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/gifs/T4a_P2b_seed101_full.webp",
          "error": 0.11965706852217638,
          "angle": 71.11311207399712,
          "delta": 0.0014697733377954103
        },
        {
          "id": "T4a_P2f",
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/runs/T4a_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/gifs/T4a_P2f_seed101_full.webp",
          "error": 0.025653568379602282,
          "angle": 8.145428434472647,
          "delta": -0.09253372680477868
        }
      ]
    }
  ],
  "files": {
    "configs": [
      "../../1202/readout_pose2d_20261129_063949_ws2/P2b/config.json",
      "../../1202/readout_pose2d_20261129_063949_ws2/P2f/config.json"
    ],
    "training": [
      "../../1202/readout_pose2d_20261129_063949_ws2/P2b/metrics.json",
      "../../1202/readout_pose2d_20261129_063949_ws2/P2f/metrics.json"
    ],
    "protocol": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/coco_protocol.json",
    "sparse": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/coco_sparse_mse.csv",
    "pixels": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/coco_joint_pixels.csv",
    "swap": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/latent_swap_joint_pixels.csv",
    "pairs": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/latent_swap_pairs.csv",
    "cases": "../../1202/readout_pose2d_20261129_063949_ws2/cases.json",
    "groups": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/pose2d_guidance_groups.csv",
    "trajectories": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/pose2d_guidance_trajectories.csv",
    "steps": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/pose2d_guidance_steps.csv",
    "guidance": "../../1202/readout_pose2d_20261129_063949_ws2/analysis/pose2d_guidance_summary.json",
    "launch": "../../1202/readout_pose2d_20261129_063949_ws2/attempt1_failed/launcher.log",
    "resume": "../../1202/readout_pose2d_20261129_063949_ws2/resume_pose2d_guidance.sh",
    "failure": "../../1202/readout_pose2d_20261129_063949_ws2/guidance_attempt1_failed/guidance.log",
    "prefix": "../../1202/readout_pose2d_20261129_063949_ws2/reference_check.log"
  },
  "metricDefs": {
    "final_mask_error_diag": {
      "zh": "最终误差（图像对角线归一化）",
      "en": "Final error normalised by image diagonal",
      "de": "Endfehler normiert durch die Bilddiagonale",
      "better": "lower",
      "digits": 4
    },
    "final_mask_error_diag_minus_b0": {
      "zh": "最终误差减同 seed B0",
      "en": "Final error minus matched B0",
      "de": "Endfehler minus passender B0-Wert",
      "better": "lower",
      "digits": 4
    },
    "hybrik_final_to_fixed_target_deg": {
      "zh": "最终 HybrIK → 固定目标（°）",
      "en": "Final HybrIK → fixed target (°)",
      "de": "Finales HybrIK → festes Ziel (°)",
      "better": "lower",
      "digits": 1
    },
    "hybrik_to_fixed_target_deg": {
      "zh": "采样中 HybrIK → 固定目标（°）",
      "en": "Sampling HybrIK → fixed target (°)",
      "de": "HybrIK beim Sampling → festes Ziel (°)",
      "better": "lower",
      "digits": 1
    },
    "closer_fraction": {
      "zh": "更接近上个老师的比例（closer）",
      "en": "Fraction closer to the previous teacher",
      "de": "Anteil näher am vorherigen Teacher",
      "better": "higher",
      "digits": 3
    },
    "gap_to_previous_teacher_deg": {
      "zh": "到上个老师的角差（°）",
      "en": "Gap to the previous teacher (°)",
      "de": "Winkeldifferenz zum vorherigen Teacher (°)",
      "better": "lower",
      "digits": 1
    },
    "teacher_correction_deg": {
      "zh": "老师修正角度（°）",
      "en": "Teacher correction angle (°)",
      "de": "Korrekturwinkel des Teachers (°)",
      "better": "none",
      "digits": 1
    },
    "teacher_drift_deg": {
      "zh": "老师跨步漂移（°）",
      "en": "Teacher drift (°)",
      "de": "Drift des Teachers (°)",
      "better": "none",
      "digits": 1
    },
    "hybrik_turn_10_50": {
      "zh": "HybrIK 第 10–50 步转角（°）",
      "en": "HybrIK turn across steps 10–50 (°)",
      "de": "HybrIK-Drehwinkel von Schritt 10 bis 50 (°)",
      "better": "none",
      "digits": 1
    },
    "openpose_turn_10_100": {
      "zh": "OpenPose 第 10–100 步转角（°）",
      "en": "OpenPose turn across steps 10–100 (°)",
      "de": "OpenPose-Drehwinkel von Schritt 10 bis 100 (°)",
      "better": "none",
      "digits": 1
    },
    "openpose_turn_30_100": {
      "zh": "OpenPose 第 30–100 步转角（°）",
      "en": "OpenPose turn across steps 30–100 (°)",
      "de": "OpenPose-Drehwinkel von Schritt 30 bis 100 (°)",
      "better": "none",
      "digits": 1
    },
    "spatial_drop_pct_median": {
      "zh": "每条轨迹 Spatial 降幅中位数（%）",
      "en": "Per-run median Spatial loss drop (%)",
      "de": "Median der Spatial-Verlustabnahme je Lauf (%)",
      "better": "higher",
      "digits": 1
    },
    "wall_minutes": {
      "zh": "耗时（分钟）",
      "en": "Wall time (min)",
      "de": "Laufzeit (min)",
      "better": "lower",
      "digits": 1
    }
  },
  "steps": [
    5,
    10,
    15,
    20,
    25,
    30,
    35,
    40,
    45,
    50,
    55,
    60
  ],
  "people": 2000,
  "swapPairs": 500,
  "referenceBatch": "depth_direct_20261124_043002_ws2",
  "sparseTables": {
    "rectangular": {
      "byStep": [
        [
          0.04145715226046741,
          0.04407854443229735,
          0.048908790128305554
        ],
        [
          0.04072035095561296,
          0.04295466332137585,
          0.04779749121237546
        ],
        [
          0.0398685627928935,
          0.04166548642050475,
          0.046642035219818356
        ],
        [
          0.038847211874555795,
          0.04027020784467459,
          0.045411500731483104
        ],
        [
          0.03770003062672913,
          0.03883439421840012,
          0.04424009725265205
        ],
        [
          0.03639564153039828,
          0.03736952304560691,
          0.04312774823699146
        ],
        [
          0.03505560016352683,
          0.03591964212618768,
          0.04211234527826309
        ],
        [
          0.03382903678203002,
          0.03459644668735564,
          0.04117218849342316
        ],
        [
          0.0327034846325405,
          0.033426692854147406,
          0.04040625868458301
        ],
        [
          0.03174290761398151,
          0.03242706745490432,
          0.03978734112717211
        ],
        [
          0.030971138666383922,
          0.03162790029123425,
          0.03930354255717248
        ],
        [
          0.03033182596368715,
          0.030960809867363423,
          0.03886909916158766
        ]
      ],
      "average": [
        0.03580191198856725,
        0.03701094821367102,
        0.04314820317365229
      ]
    },
    "all_black": {
      "byStep": [
        [
          0.053289642153307795,
          0.05302941363118589,
          0.058104590056464074
        ],
        [
          0.05269779068324715,
          0.05228851067926735,
          0.05704653860814869
        ],
        [
          0.05162973629496992,
          0.051178158479742705,
          0.05546191886626184
        ],
        [
          0.05013649944588542,
          0.0496528487931937,
          0.05342513347696513
        ],
        [
          0.0480781825305894,
          0.04762895162496716,
          0.05108635753020644
        ],
        [
          0.04556179473828524,
          0.04518810153659433,
          0.048711759375408295
        ],
        [
          0.04279793933965266,
          0.04250096139265224,
          0.04647817841731012
        ],
        [
          0.040090658486355096,
          0.03985288427723572,
          0.04457273787725717
        ],
        [
          0.0375726731158793,
          0.0374177686451003,
          0.04294300911668688
        ],
        [
          0.03537541816104203,
          0.03531156406179071,
          0.04155065437126905
        ],
        [
          0.03360602648695931,
          0.03360271612927317,
          0.04044318534154445
        ],
        [
          0.03227026296081022,
          0.03232655888004229,
          0.039660824068821966
        ]
      ],
      "average": [
        0.043592218699748636,
        0.04333153651092047,
        0.048290407258862016
      ]
    }
  },
  "pixels": [
    {
      "input": "rectangular",
      "scope": "visible",
      "values": [
        [
          103.37386302449575,
          0.7887442251154977
        ],
        [
          124.62633300647191,
          0.7965140697186056
        ],
        [
          146.68871956983986,
          0.8375682486350273
        ]
      ]
    },
    {
      "input": "rectangular",
      "scope": "hidden",
      "values": [
        [
          151.3647028928959,
          0.8519791509291433
        ],
        [
          160.96230816169222,
          0.8568514881402024
        ],
        [
          178.2080233364181,
          0.8756232059223448
        ]
      ]
    },
    {
      "input": "all_black",
      "scope": "hidden",
      "values": [
        [
          194.1859748444509,
          0.7873055555555556
        ],
        [
          196.4986574068515,
          0.7921666666666667
        ],
        [
          194.24815206605237,
          0.8199722222222222
        ]
      ]
    }
  ],
  "swapCurves": [
    {
      "head": "P2b",
      "values": [
        3.908812029713175,
        3.646809509675876,
        3.4537142254878574,
        2.6618308563747064,
        0.5078888680043292,
        -2.1035669760999554,
        -2.5625609187022746,
        -4.945797918851781,
        -9.627539823135436,
        -12.428048917467748,
        -15.208594123068139,
        -18.055484742218468
      ],
      "crossings": [
        25.972424766727258
      ]
    },
    {
      "head": "P2f",
      "values": [
        2.0270845397171797,
        2.5268835109946792,
        2.7588106756567186,
        2.718689275974299,
        1.7323092881039486,
        -1.615357662517681,
        -3.7866839694197267,
        -6.149868241054321,
        -7.868204168211378,
        -11.321936229345681,
        -13.895830244950048,
        -17.84146736005019
      ],
      "crossings": [
        27.58733815767168
      ]
    },
    {
      "head": "official",
      "values": [
        -0.3729866370768491,
        -0.7738464023787515,
        1.1812043234698137,
        0.6678029334341034,
        -0.8120158964015047,
        -1.8744746793144316,
        -4.205094619790202,
        -4.898120731717199,
        -7.451591655699644,
        -8.270240703998553,
        -10.773216900054678,
        -11.095374604171582
      ],
      "crossings": [
        11.979095458106013,
        22.256367198369443
      ]
    }
  ],
  "heads": [
    "P2b",
    "P2f",
    "official"
  ],
  "validation": [
    0.03844563475685991,
    0.039656534379416755
  ]
};
