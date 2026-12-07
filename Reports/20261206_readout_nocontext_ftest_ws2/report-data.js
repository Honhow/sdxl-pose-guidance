window.REPORT_TEXT = {
  "hub": [
    "报告总览",
    "Report hub",
    "Berichtsübersicht"
  ],
  "language": [
    "报告语言",
    "Report language",
    "Berichtssprache"
  ],
  "title": [
    "去掉框外信息后的读出头",
    "Readout heads trained without outside-mask context",
    "Readout-Heads ohne Kontext außerhalb der Maske"
  ],
  "status": [
    "中期报告 · 2026-12-07",
    "Interim report · 2026-12-07",
    "Zwischenbericht · 07.12.2026"
  ],
  "superseded": [
    "此中期报告已被正式批次报告取代。查看正式报告",
    "This interim report has been superseded. Open the final report",
    "Der Abschlussbericht ersetzt diesen Zwischenbericht. Zum Abschlussbericht"
  ],
  "supersededLabel": [
    "已被正式报告取代",
    "Superseded by the final report",
    "Durch den Abschlussbericht ersetzt"
  ],
  "scope": [
    "全黑版训练和 20 条先行测试已完成。base 版仍在训练，离线 COCO 评估和正式 36 条引导尚未开始。",
    "All-black training and 20 pilot runs are complete. The base heads are still training. Offline COCO evaluation and the 36 formal guidance runs have yet to start.",
    "Das All-Black-Training und 20 Pilotläufe sind abgeschlossen. Das Training der Base-Heads läuft. Die COCO-Offline-Evaluation und die 36 regulären Guidance-Läufe stehen noch aus."
  ],
  "question": [
    "去掉框外的干净图像后，读出头学到了什么？它能否在生成时把被遮挡的手臂推出来？",
    "What does the readout head learn when clean pixels outside the mask are removed from training? Can it guide the model to generate the occluded arm?",
    "Was lernt der Readout-Head beim Training ohne die sauberen Bildpixel außerhalb der Maske? Kann er die Generierung des verdeckten Arms steuern?"
  ],
  "why": [
    "为什么做",
    "Motivation",
    "Motivation"
  ],
  "background": [
    "P2b 用 70% 大黑框训练，棒球的最终误差为 0.121 / 0.120（seed 100 / 101），接近 B0。100% 全黑训练的 P2f 做到 0.040 / 0.026，接近官方头的 0.034 / 0.033。一个可能的解释是，训练时框外的干净图让头学会了从框外猜框内。上一批 S25a 和 S25b 沿用 P2b 的训练输入。",
    "P2b trained with large black rectangles on 70% of its inputs. Its final baseball errors were 0.121 / 0.120 (seeds 100 / 101), close to B0. P2f trained with 100% all-black inputs and reached 0.040 / 0.026, close to the official head’s 0.034 / 0.033. The clean pixels outside the training mask may have let the head infer the masked pose from visible context. The previous S25a and S25b used the P2b training inputs.",
    "P2b wurde bei 70 % der Eingaben mit großen schwarzen Rechtecken trainiert. Die finalen Baseball-Fehler lagen bei 0,121 / 0,120 (Seeds 100 / 101) und damit nahe bei B0. P2f mit 100 % All-Black-Eingaben erreichte 0,040 / 0,026 und lag damit nahe am offiziellen Head (0,034 / 0,033). Die sauberen Bildpixel außerhalb der Trainingsmaske könnten es dem Head ermöglicht haben, die verdeckte Pose aus dem sichtbaren Kontext abzuleiten. S25a und S25b nutzten zuvor dieselben Trainingseingaben wie P2b."
  ],
  "inputs": [
    "这次重训去掉框外信息。F 版用 Inpainting U-Net，训练时遮挡图全黑、mask 全 1。B 版沿用官方头的输入方式，在 SDXL base U-Net 上对整图加噪训练，再接到 Inpainting U-Net 的对应特征层。",
    "The new training runs remove clean outside-mask context. F uses the Inpainting U-Net with a fully black conditioning image and an all-one mask. B follows the official head’s input setup, training on whole-image noise with the SDXL base U-Net and transferring to the corresponding Inpainting U-Net feature layers.",
    "Beim neuen Training entfällt der saubere Kontext außerhalb der Maske. F nutzt das Inpainting-U-Net mit einem komplett schwarzen Konditionierungsbild und einer Maske aus Einsen. B folgt dem Eingabeschema des offiziellen Heads. Das Training läuft mit ganzbildigem Rauschen im SDXL-Base-U-Net, anschließend wird der Head an die entsprechenden Feature-Ebenen des Inpainting-U-Nets angeschlossen."
  ],
  "groups": [
    "组别与 Spatial 项",
    "Groups and Spatial terms",
    "Gruppen und Spatial-Terme"
  ],
  "setup": [
    "引导设置沿用 T4o_off。老师由 HybrIK 从未遮挡的原图提取，在第 0 步固定。第 5、10、…、50 步使用全图 Spatial 损失，遮挡区内更新 latent，RMS 步长 1/s。RGB 与深度同时引导时，两项梯度分别在遮挡区内归一化后相加。",
    "The guidance settings follow T4o_off. HybrIK extracts the teacher from the unmasked original, and the target is fixed at step 0. Guidance uses full-image Spatial loss at steps 5, 10, …, 50, with latent updates inside the mask and an RMS step size of 1/s. For RGB plus depth, the two gradients are normalized inside the mask before summation.",
    "Die Guidance-Einstellungen entsprechen T4o_off. HybrIK extrahiert die Zielpose aus dem unmaskierten Originalbild. Das Ziel bleibt ab Schritt 0 fest. In den Schritten 5, 10, …, 50 gilt der Spatial-Loss über das ganze Bild, mit Latent-Updates innerhalb der Maske und einer RMS-Schrittweite von 1/s. Bei RGB plus Tiefe werden beide Gradienten innerhalb der Maske normalisiert und anschließend addiert."
  ],
  "blackBox": [
    "黑框训练",
    "Black-rectangle training",
    "Training mit schwarzen Rechtecken"
  ],
  "allBlack": [
    "全黑训练",
    "All-black training",
    "All-Black-Training"
  ],
  "spatial": [
    "Spatial 项",
    "Spatial terms",
    "Spatial-Terme"
  ],
  "P2bo": [
    "P2b RGB",
    "P2b RGB",
    "P2b-RGB"
  ],
  "P2fo": [
    "P2f RGB",
    "P2f RGB",
    "P2f-RGB"
  ],
  "S25a": [
    "官方 RGB + S25a 骨架深度",
    "Official RGB + S25a skeleton depth",
    "Offizielles RGB + S25a-Skeletttiefe"
  ],
  "S25aF": [
    "官方 RGB + S25aF 骨架深度",
    "Official RGB + S25aF skeleton depth",
    "Offizielles RGB + S25aF-Skeletttiefe"
  ],
  "S25a_d": [
    "仅 S25a 骨架深度",
    "S25a skeleton depth only",
    "Nur S25a-Skeletttiefe"
  ],
  "S25aF_d": [
    "仅 S25aF 骨架深度",
    "S25aF skeleton depth only",
    "Nur S25aF-Skeletttiefe"
  ],
  "S25b": [
    "S25b 的 RGB + 骨架深度",
    "S25b RGB + skeleton depth",
    "S25b-RGB + Skeletttiefe"
  ],
  "S25bF": [
    "S25bF 的 RGB + 骨架深度",
    "S25bF RGB + skeleton depth",
    "S25bF-RGB + Skeletttiefe"
  ],
  "S25b_rgb": [
    "仅 S25b 的 RGB",
    "S25b RGB only",
    "Nur S25b-RGB"
  ],
  "S25bF_rgb": [
    "仅 S25bF 的 RGB",
    "S25bF RGB only",
    "Nur S25bF-RGB"
  ],
  "B0_sdxl_baseline": [
    "原生 SDXL，无引导",
    "Native SDXL without guidance",
    "Unverändertes SDXL ohne Guidance"
  ],
  "T4o_off": [
    "仅官方 RGB",
    "Official RGB only",
    "Nur offizielles RGB"
  ],
  "controlsNote": [
    "对照为 B0（原生 SDXL）和 T4o_off（仅官方 RGB）。",
    "The controls are B0 (native SDXL) and T4o_off (official RGB only).",
    "Als Kontrollen dienen B0 (unverändertes SDXL) und T4o_off (nur offizielles RGB)."
  ],
  "training": [
    "训练结果",
    "Training results",
    "Trainingsergebnisse"
  ],
  "validationNote": [
    "每 1,000 步验证一次，纵轴为验证 sparse MSE。黑框版只取 all_black 列（验证集内约 30% 的全黑样本），F 版用全部 1,000 个全黑验证样本。B 版验证输入为整图加噪，虚线止于 12-07 01:30 快照中最后一次完整验证。",
    "Validation runs every 1,000 steps. The y-axis shows validation sparse MSE. The black-rectangle curves use only the all_black column (about 30% of their validation set), while F uses all 1,000 all-black validation samples. B uses whole-image noising for validation. Its dashed curves end at the last completed validation in the 01:30 snapshot on 7 December.",
    "Die Validierung erfolgt alle 1.000 Schritte. Die y-Achse zeigt den Sparse-MSE der Validierung. Die Kurven für das Rechtecktraining nutzen die Spalte all_black (rund 30 % des Validierungssatzes). F nutzt alle 1.000 All-Black-Validierungsbeispiele. B wird mit ganzbildigem Rauschen validiert. Die gestrichelten Kurven enden bei der letzten vollständigen Validierung im Stand vom 07.12., 01:30 Uhr."
  ],
  "validationScore": [
    "验证 sparse MSE",
    "Validation sparse MSE",
    "Validierungs-Sparse-MSE"
  ],
  "trainingSteps": [
    "训练步数",
    "Training steps",
    "Trainingsschritte"
  ],
  "inProgress": [
    "训练中",
    "training in progress",
    "Training läuft"
  ],
  "step10000": [
    "第 10,000 步验证",
    "Validation at step 10,000",
    "Validierung bei Schritt 10.000"
  ],
  "family": [
    "家族",
    "Family",
    "Familie"
  ],
  "change": [
    "差异",
    "Difference",
    "Differenz"
  ],
  "same": [
    "相同量级",
    "Effectively equal",
    "Praktisch gleich"
  ],
  "prediction": [
    "验证误差不能可靠预测引导效果。上一批 P2f 的验证误差略高于 P2b，但棒球引导明显更好。",
    "Validation error is a poor predictor of guidance quality. In the previous batch P2f had slightly higher validation error than P2b and guided baseball substantially better.",
    "Der Validierungsfehler liefert keine verlässliche Vorhersage für die Guidance-Qualität. Im vorherigen Batch lag der Validierungsfehler von P2f etwas über dem von P2b, während die Baseball-Guidance deutlich besser war."
  ],
  "final": [
    "最终图总览",
    "Final image comparison",
    "Vergleich der Endbilder"
  ],
  "boardNote": [
    "每张对比裁出遮挡区域及其周边，上排 seed 100，下排 seed 101。橙色边框标出新组。点击任一格查看整图。",
    "Each board zooms in on the masked region and its surroundings. Seed 100 is on top and seed 101 below. Orange borders mark the new groups. Select a tile to open the full image.",
    "Jede Übersicht zeigt einen vergrößerten Ausschnitt der Maskenregion und ihrer Umgebung. Oben steht Seed 100, unten Seed 101. Ein orangefarbener Rand markiert die neuen Gruppen. Ein Klick auf eine Kachel öffnet das vollständige Bild."
  ],
  "baseball": [
    "棒球",
    "Baseball",
    "Baseball"
  ],
  "tennis": [
    "网球",
    "Tennis",
    "Tennis"
  ],
  "baseball100": [
    "s100：P2fo 只补出一个漂浮的球。S25bF 出现写字的牌子。S25aF 去掉了 S25a 的手套碎屑，但仍没有伸臂。S25bF_rgb 伸出了手臂，手腕附近仍有黑色碎片。",
    "s100 shows a floating ball in P2fo and a sign with lettering in S25bF. S25aF removes the glove fragments seen in S25a and still leaves the arm unextended. S25bF_rgb extends the arm, with dark fragments near the wrist.",
    "Bei s100 zeigt P2fo einen schwebenden Ball und S25bF ein beschriftetes Schild. Bei S25aF verschwinden die Handschuhfragmente aus S25a, der Arm bleibt eingezogen. S25bF_rgb streckt den Arm, mit dunklen Fragmenten am Handgelenk."
  ],
  "baseball101": [
    "s101：P2fo、S25bF_rgb 和 S25bF 都生成了完整的伸臂。对应的 P2bo、S25b_rgb 只有短手臂，S25b 没有伸臂。S25aF_d 两个 seed 都没伸臂，与 B0 相近。",
    "s101 shows a fully extended arm in P2fo, S25bF_rgb and S25bF. The corresponding P2bo and S25b_rgb arms are short, and in S25b the arm stays unextended. S25aF_d leaves the arm unextended for both seeds, similar to B0.",
    "Bei s101 zeigen P2fo, S25bF_rgb und S25bF einen vollständig ausgestreckten Arm. Die entsprechenden Arme in P2bo und S25b_rgb sind kurz, bei S25b bleibt der Arm eingezogen. S25aF_d lässt den Arm bei beiden Seeds eingezogen, ähnlich wie B0."
  ],
  "tennisClean": [
    "P2fo、S25aF 和 S25bF_rgb 的两个 seed 都生成了一只手撑地，遮挡区整体较干净。S25bF_rgb s101 的右下角仍有水印状字样。",
    "For both seeds, P2fo, S25aF and S25bF_rgb show one hand braced on the ground and a generally clean masked region. S25bF_rgb s101 has watermark-like text at the lower right.",
    "P2fo, S25aF und S25bF_rgb zeigen bei beiden Seeds eine Hand am Boden und eine weitgehend saubere Maskenregion. Bei S25bF_rgb s101 erscheint unten rechts ein wasserzeichenartiger Schriftzug."
  ],
  "tennisArtifacts": [
    "S25aF_d s100 出现粉色物体和裂缝，s101 出现大块棕色布状物。S25bF s100 多出一只球拍，s101 出现白色圆盘和多余的手。",
    "S25aF_d adds a pink object and cracks at s100 and a large brown cloth-like shape at s101. S25bF adds an extra racket at s100 and a white disc and extra hand at s101.",
    "S25aF_d erzeugt bei s100 ein rosa Objekt und Risse, bei s101 eine große braune, stoffartige Form. S25bF erzeugt bei s100 einen weiteren Schläger und bei s101 eine weiße Scheibe und eine zusätzliche Hand."
  ],
  "readouts": [
    "逐步读出对比",
    "Step-by-step readout comparison",
    "Schrittweiser Readout-Vergleich"
  ],
  "viewerNote": [
    "同一行比较固定老师、黑框组和全黑组。滑块使用文件编号 000、005、…、095、099（从 0 开始），先行测试和对照批次取同一编号。S25a / S25aF 的 RGB 来自官方头。空格表示对应通道未用于该组的 Spatial 引导。",
    "Each row compares the fixed teacher, the black-rectangle group and the all-black group. The slider follows the zero-based file indices 000, 005, …, 095, 099 and uses the same indices for both batches. S25a and S25aF take RGB from the official head. A blank cell indicates a channel unused by the group’s Spatial guidance.",
    "Jede Zeile vergleicht das feste Ziel mit der Rechteck- und der All-Black-Gruppe. Der Regler folgt den nullbasierten Dateiindizes 000, 005, …, 095, 099 für beide Batches. S25a und S25aF nutzen RGB aus dem offiziellen Head. Eine leere Zelle steht für einen Kanal, den die Spatial-Guidance der Gruppe nicht verwendet."
  ],
  "interpretation": [
    "棒球 s101 在 040 就能看到 P2fo 和 S25bF_rgb 的细长手臂读出。到 099，这两组保留了从肩向外的较连贯骨架线，预览图里也保留伸臂。P2bo 和 S25b_rgb 的手臂端出现分散的彩色响应，对应预览里的短臂。S25aF_d 在这两步的深度响应都较淡，也没有形成可见的伸臂。",
    "At baseball s101, P2fo and S25bF_rgb already read out a long arm at 040. At 099, both retain a relatively continuous skeleton line from the shoulder and an extended arm in the preview. P2bo and S25b_rgb show scattered color responses near the end of the arm and short arms in the previews. S25aF_d has faint depth responses at both indices and no visible arm extension.",
    "Bei Baseball s101 lesen P2fo und S25bF_rgb schon bei 040 einen langen Arm aus. Bei 099 behalten beide eine relativ zusammenhängende Skelettlinie ab der Schulter und einen ausgestreckten Arm in der Vorschau. P2bo und S25b_rgb zeigen verstreute Farbsignale am Armende und kurze Arme in der Vorschau. Bei S25aF_d ist der Tiefen-Readout bei beiden Indizes schwach, und eine Armstreckung bleibt aus."
  ],
  "case": [
    "案例",
    "Case",
    "Fall"
  ],
  "step": [
    "步（文件编号）",
    "Step (file index)",
    "Schritt (Dateiindex)"
  ],
  "teacher": [
    "老师目标",
    "Teacher target",
    "Zielpose"
  ],
  "preview": [
    "当步预览",
    "Step preview",
    "Schrittvorschau"
  ],
  "rgb": [
    "RGB 骨架",
    "RGB skeleton",
    "RGB-Skelett"
  ],
  "depth": [
    "深度骨架",
    "Depth skeleton",
    "Tiefenskelett"
  ],
  "diagnostics": [
    "040 与 099 的读出误差",
    "Readout errors at 040 and 099",
    "Readout-Fehler bei 040 und 099"
  ],
  "metricsNote": [
    "这些数值比较遮挡区的读出与老师，衡量 RGB 骨架 MSE、骨方向角误差及深度前景 L1（画布单位）。读数直接取自 observations；部分组还记录了未用于引导的通道。没有对应字段时显示 —。B0 和 T4o_off 只用于终图参照，未提供此查看器所需的逐步帧。",
    "These values compare the readout inside the mask against the teacher. They measure RGB skeleton MSE, bone direction angle error and foreground depth L1 in canvas units. The table uses the recorded observations, including diagnostic channels unused for guidance. A dash indicates a missing field. B0 and T4o_off serve as final-image references and lack the step frames required by this viewer.",
    "Diese Werte vergleichen den Readout innerhalb der Maske mit der Zielpose. Sie messen RGB-Skelett-MSE, den Winkelfehler der Knochenrichtung und den L1-Fehler der Vordergrundtiefe in Canvas-Einheiten. Die Tabelle übernimmt die protokollierten Beobachtungen, einschließlich Kanälen, die allein der Diagnose dienten. Ein Strich kennzeichnet ein fehlendes Feld. B0 und T4o_off dienen als Endbildreferenzen. Für beide fehlen die Schrittbilder für diese Ansicht."
  ],
  "group": [
    "组别",
    "Group",
    "Gruppe"
  ],
  "rgbMetric": [
    "RGB 骨架 MSE",
    "RGB skeleton MSE",
    "RGB-Skelett-MSE"
  ],
  "boneMetric": [
    "骨方向角（°）",
    "Bone direction angle (°)",
    "Knochenrichtungswinkel (°)"
  ],
  "depthMetric": [
    "深度前景 L1",
    "Foreground depth L1",
    "Vordergrundtiefe L1"
  ],
  "conclusion": [
    "阶段性结论",
    "Preliminary conclusions",
    "Vorläufige Schlussfolgerungen"
  ],
  "conclusionScope": [
    "每组只有 2 案例 × 2 seed。以下是看图和读出的方向性判断。先行测试未做生成图的 HybrIK 或正式指标评估。",
    "Each group covers 2 cases × 2 seeds. The images and readouts provide directional evidence. The pilot has no HybrIK evaluation of generated images or formal image metrics.",
    "Jede Gruppe umfasst 2 Fälle × 2 Seeds. Bilder und Readouts liefern erste Anhaltspunkte. Für die generierten Bilder stehen eine HybrIK-Auswertung und formale Bildmetriken noch aus."
  ],
  "find1": [
    "去掉框外信息后，P2fo 和 S25bF_rgb 的 RGB 引导在棒球 s101 推出了完整的手臂。这支持黑框训练让头借助框外信息走捷径的猜测。",
    "After removing outside-mask context from training, RGB guidance from P2fo and S25bF_rgb produced a fully extended arm at baseball s101. This supports the hypothesis that black-rectangle training lets the head take a shortcut via the visible context.",
    "Nach dem Training ohne Kontext außerhalb der Maske erzeugte die RGB-Guidance mit P2fo und S25bF_rgb bei Baseball s101 einen vollständig ausgestreckten Arm. Das stützt die Vermutung, dass der Head beim Rechtecktraining den sichtbaren Kontext als Abkürzung nutzt."
  ],
  "find2": [
    "仅用深度仍未改善伸臂。S25aF_d 的棒球结果接近 B0，网球还出现了伪影。",
    "Depth-only guidance still failed to improve arm extension. S25aF_d stayed close to B0 in baseball and introduced artifacts in tennis.",
    "Guidance allein mit Tiefe verbesserte die Armstreckung weiterhin nicht. S25aF_d lag bei Baseball nahe bei B0 und führte bei Tennis zu Artefakten."
  ],
  "find3": [
    "在 S25bF 中加入深度后更容易生成多余物体。相对 S25bF_rgb，S25bF 生成了写字的牌子、额外的球拍和白色圆盘。",
    "Adding depth in S25bF was associated with more extra objects than in S25bF_rgb, including a lettered sign, an extra racket and a white disc.",
    "Mit Tiefe erzeugte S25bF häufiger zusätzliche Objekte als S25bF_rgb, darunter ein beschriftetes Schild, einen zusätzlichen Schläger und eine weiße Scheibe."
  ],
  "find4": [
    "待全量批次补齐 base 版、离线 COCO 评估（含 latent 置换）、正式 36 条引导和指标。",
    "The full batch will complete the base heads, offline COCO evaluation with latent swaps, and the 36 formal guidance runs with metrics.",
    "Der vollständige Batch umfasst die Base-Heads, die COCO-Offline-Evaluation mit Latent-Tausch sowie die 36 regulären Guidance-Läufe mit Metriken."
  ],
  "notes": [
    "运行与数据来源",
    "Run notes and provenance",
    "Laufhinweise und Datenquellen"
  ],
  "parallel": [
    "12 月 7 日用户允许每卡跑满自己的任务后，先行测试与 base 训练在 ws2 的同一张卡上并行（GPU 0 跑棒球，GPU 1 跑网球，各自与卡上的 base 训练共用）。正式批次会在 outputs/stage1 重跑这五组。",
    "After the 7 December approval to fill each GPU with the project’s own jobs, the pilot shared the ws2 cards with base training. GPU 0 ran baseball and GPU 1 ran tennis alongside their respective base training jobs. The formal batch will rerun these five groups in outputs/stage1.",
    "Nach der Freigabe am 7. Dezember, jede GPU mit eigenen Aufgaben auszulasten, teilte sich der Pilotlauf auf ws2 die Karten mit dem Base-Training. Auf GPU 0 lief Baseball, auf GPU 1 Tennis, jeweils parallel zum Base-Training auf derselben Karte. Der reguläre Batch wiederholt die fünf Gruppen in outputs/stage1."
  ],
  "reuse": [
    "复用批次 readout_skel25d_20261204_012304_ws2 提供黑框组、老师目标、旧训练曲线及 B0 / T4o_off 的本地参照。B0 / T4o_off 原始来源为 kp25d_oracle_20261203_071654_ws2。",
    "The reused batch readout_skel25d_20261204_012304_ws2 supplies the black-rectangle groups, teacher targets, earlier training curves and local copies of B0 and T4o_off. The two controls originated in kp25d_oracle_20261203_071654_ws2.",
    "Der wiederverwendete Batch readout_skel25d_20261204_012304_ws2 liefert die Rechteckgruppen, Zielposen, früheren Trainingskurven und lokalen Kopien von B0 und T4o_off. Die beiden Kontrollgruppen stammen ursprünglich aus kp25d_oracle_20261203_071654_ws2."
  ],
  "close": [
    "关闭",
    "Close",
    "Schließen"
  ],
  "original": [
    "打开原始 PNG",
    "Open original PNG",
    "Original-PNG öffnen"
  ]
};
window.NOCONTEXT_REPORT = {
  "cases": [
    {
      "id": "ann_477320_arm",
      "target": "ann_477320/arm",
      "ann": "477320",
      "label": "baseball",
      "board": {
        "src": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/compare_ann_477320_arm.png",
        "width": 3306,
        "height": 586
      },
      "runs": {
        "B0_sdxl_baseline": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          }
        },
        "T4o_off": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed100/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed101/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          }
        },
        "P2bo": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/P2bo_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/P2bo_seed100",
            "metrics": {
              "040": [
                0.008087447844445705,
                null,
                null
              ],
              "099": [
                0.009366331622004509,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/P2bo_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/P2bo_seed101",
            "metrics": {
              "040": [
                0.007725958712399006,
                null,
                null
              ],
              "099": [
                0.017307423055171967,
                null,
                null
              ]
            }
          }
        },
        "P2fo": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/P2fo_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/P2fo_seed100",
            "metrics": {
              "040": [
                0.00816306285560131,
                null,
                null
              ],
              "099": [
                0.013004361651837826,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/P2fo_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/P2fo_seed101",
            "metrics": {
              "040": [
                0.006229133810847998,
                null,
                null
              ],
              "099": [
                0.00729743205010891,
                null,
                null
              ]
            }
          }
        },
        "S25a": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25a_seed100",
            "metrics": {
              "040": [
                0.010144739411771297,
                18.257008835748362,
                0.03276798129081726
              ],
              "099": [
                0.009845351800322533,
                14.599411649524962,
                0.03323279693722725
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25a_seed101",
            "metrics": {
              "040": [
                0.007944120094180107,
                15.063036476111684,
                0.02957759238779545
              ],
              "099": [
                0.009741125628352165,
                16.180411032499304,
                0.026850759983062744
              ]
            }
          }
        },
        "S25aF": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25aF_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25aF_seed100",
            "metrics": {
              "040": [
                0.010655920021235943,
                23.25154697220646,
                0.037243057042360306
              ],
              "099": [
                0.015203908085823059,
                21.512400159153884,
                0.03731237351894379
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25aF_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25aF_seed101",
            "metrics": {
              "040": [
                0.0058486005291342735,
                13.314018025147748,
                0.031101059168577194
              ],
              "099": [
                0.00710956659168005,
                15.579542213010823,
                0.03752971068024635
              ]
            }
          }
        },
        "S25a_d": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_d_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25a_d_seed100",
            "metrics": {
              "040": [
                0.011130226776003838,
                19.45403282097603,
                0.03430665284395218
              ],
              "099": [
                0.011158226057887077,
                22.980378443644707,
                0.03935471549630165
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25a_d_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25a_d_seed101",
            "metrics": {
              "040": [
                0.010994473472237587,
                24.74863729524384,
                0.0352194644510746
              ],
              "099": [
                0.011433141306042671,
                19.321052211834996,
                0.036598753184080124
              ]
            }
          }
        },
        "S25aF_d": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25aF_d_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25aF_d_seed100",
            "metrics": {
              "040": [
                0.011104400269687176,
                20.1396829374502,
                0.036985769867897034
              ],
              "099": [
                0.011073916219174862,
                20.404361322431118,
                0.037344783544540405
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25aF_d_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25aF_d_seed101",
            "metrics": {
              "040": [
                0.011228123679757118,
                22.423797661390356,
                0.03776082396507263
              ],
              "099": [
                0.011312850750982761,
                20.456654643083663,
                0.037050262093544006
              ]
            }
          }
        },
        "S25b": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25b_seed100",
            "metrics": {
              "040": [
                0.00974534172564745,
                23.478918699476836,
                0.02817589044570923
              ],
              "099": [
                0.011255265213549137,
                19.28773437359982,
                0.03497893735766411
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25b_seed101",
            "metrics": {
              "040": [
                0.008084224537014961,
                26.951886532196273,
                0.02600168250501156
              ],
              "099": [
                0.015885699540376663,
                15.993191856652453,
                0.03204222768545151
              ]
            }
          }
        },
        "S25bF": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25bF_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25bF_seed100",
            "metrics": {
              "040": [
                0.008469878695905209,
                35.40942478714155,
                0.030606921762228012
              ],
              "099": [
                0.015691090375185013,
                28.458426631202062,
                0.038997143507003784
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25bF_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25bF_seed101",
            "metrics": {
              "040": [
                0.006551594939082861,
                22.49663248225343,
                0.0271893497556448
              ],
              "099": [
                0.006934387609362602,
                21.83428914400775,
                0.029090197756886482
              ]
            }
          }
        },
        "S25b_rgb": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_rgb_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25b_rgb_seed100",
            "metrics": {
              "040": [
                0.007889609783887863,
                32.61965415049837,
                0.03492220863699913
              ],
              "099": [
                0.008904930204153061,
                18.821747402602337,
                0.035302434116601944
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/runs/S25b_rgb_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_477320_arm/frames/S25b_rgb_seed101",
            "metrics": {
              "040": [
                0.007681496441364288,
                34.677374771794696,
                0.03306449204683304
              ],
              "099": [
                0.013602754101157188,
                32.02294933771115,
                0.03728899359703064
              ]
            }
          }
        },
        "S25bF_rgb": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25bF_rgb_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25bF_rgb_seed100",
            "metrics": {
              "040": [
                0.00775926373898983,
                26.344007901335086,
                0.030869564041495323
              ],
              "099": [
                0.007626729551702738,
                21.81941949370253,
                0.029971495270729065
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/runs/S25bF_rgb_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/frames/S25bF_rgb_seed101",
            "metrics": {
              "040": [
                0.0061385128647089005,
                26.34346941678629,
                0.02859283797442913
              ],
              "099": [
                0.007133926264941692,
                24.337261070106525,
                0.03177794814109802
              ]
            }
          }
        }
      },
      "teacher": {
        "rgb": "../../1205/readout_skel25d_20261204_012304_ws2/targets/ann_477320/arm/oracle_pose.png",
        "depth": "../../1205/readout_skel25d_20261204_012304_ws2/targets/ann_477320/arm/skeleton_depth.png"
      },
      "protocol": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/protocol.json",
      "complete": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_477320_arm/complete.json"
    },
    {
      "id": "ann_430225_lower_right_region",
      "target": "ann_430225/lower_right_region",
      "ann": "430225",
      "label": "tennis",
      "board": {
        "src": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/compare_ann_430225_lower_right_region.png",
        "width": 3306,
        "height": 586
      },
      "runs": {
        "B0_sdxl_baseline": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          }
        },
        "T4o_off": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed100/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed101/final_composited.jpg",
            "frameRoot": null,
            "metrics": {
              "040": [
                null,
                null,
                null
              ],
              "099": [
                null,
                null,
                null
              ]
            }
          }
        },
        "P2bo": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2bo_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/P2bo_seed100",
            "metrics": {
              "040": [
                0.008480824530124664,
                null,
                null
              ],
              "099": [
                0.008839122019708157,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2bo_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/P2bo_seed101",
            "metrics": {
              "040": [
                0.00774793466553092,
                null,
                null
              ],
              "099": [
                0.00883050262928009,
                null,
                null
              ]
            }
          }
        },
        "P2fo": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/P2fo_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/P2fo_seed100",
            "metrics": {
              "040": [
                0.005377040710300207,
                null,
                null
              ],
              "099": [
                0.006666071247309446,
                null,
                null
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/P2fo_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/P2fo_seed101",
            "metrics": {
              "040": [
                0.006882290355861187,
                null,
                null
              ],
              "099": [
                0.008120276033878326,
                null,
                null
              ]
            }
          }
        },
        "S25a": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25a_seed100",
            "metrics": {
              "040": [
                0.003822831204161048,
                27.50159768345537,
                0.16644610464572906
              ],
              "099": [
                0.004789841361343861,
                19.9724479067866,
                0.21668657660484314
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25a_seed101",
            "metrics": {
              "040": [
                0.006378596182912588,
                27.979625807170436,
                0.15369419753551483
              ],
              "099": [
                0.005933298729360104,
                32.388981530642305,
                0.18211466073989868
              ]
            }
          }
        },
        "S25aF": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25aF_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25aF_seed100",
            "metrics": {
              "040": [
                0.003728097304701805,
                21.840613317809026,
                0.15810765326023102
              ],
              "099": [
                0.004406271036714315,
                22.20632843730845,
                0.2031269669532776
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25aF_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25aF_seed101",
            "metrics": {
              "040": [
                0.006807552184909582,
                27.426206367969343,
                0.17312517762184143
              ],
              "099": [
                0.00669189915060997,
                23.452024101061554,
                0.19707538187503815
              ]
            }
          }
        },
        "S25a_d": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_d_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25a_d_seed100",
            "metrics": {
              "040": [
                0.006757059600204229,
                25.794862265637374,
                0.21008387207984924
              ],
              "099": [
                0.007278164383023977,
                29.66445769006876,
                0.24028897285461426
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25a_d_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25a_d_seed101",
            "metrics": {
              "040": [
                0.007461562752723694,
                23.312253440296132,
                0.20624826848506927
              ],
              "099": [
                0.006162816658616066,
                31.536796543133917,
                0.2186773270368576
              ]
            }
          }
        },
        "S25aF_d": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25aF_d_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25aF_d_seed100",
            "metrics": {
              "040": [
                0.0067447214387357235,
                16.298171948883912,
                0.17633414268493652
              ],
              "099": [
                0.0062810322269797325,
                28.609380835661103,
                0.22792980074882507
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25aF_d_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25aF_d_seed101",
            "metrics": {
              "040": [
                0.008469991385936737,
                9.119776193752344,
                0.19007165729999542
              ],
              "099": [
                0.00810915231704712,
                28.923281407821975,
                0.22653788328170776
              ]
            }
          }
        },
        "S25b": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25b_seed100",
            "metrics": {
              "040": [
                0.006992354989051819,
                18.778034314402394,
                0.19593897461891174
              ],
              "099": [
                0.006949319504201412,
                27.130116189807225,
                0.2130419909954071
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25b_seed101",
            "metrics": {
              "040": [
                0.0069082207046449184,
                12.727933558410527,
                0.20302271842956543
              ],
              "099": [
                0.007124357856810093,
                35.02634091026408,
                0.23669877648353577
              ]
            }
          }
        },
        "S25bF": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25bF_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25bF_seed100",
            "metrics": {
              "040": [
                0.0063389744609594345,
                23.620208955072584,
                0.20202232897281647
              ],
              "099": [
                0.0071962266229093075,
                27.345815073872743,
                0.24506421387195587
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25bF_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25bF_seed101",
            "metrics": {
              "040": [
                0.007957863621413708,
                13.438099187726035,
                0.22249045968055725
              ],
              "099": [
                0.008816991001367569,
                27.402422415698904,
                0.25803959369659424
              ]
            }
          }
        },
        "S25b_rgb": {
          "100": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_rgb_seed100/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25b_rgb_seed100",
            "metrics": {
              "040": [
                0.008289138786494732,
                21.425902225818064,
                0.23325936496257782
              ],
              "099": [
                0.00880410335958004,
                21.45880240863214,
                0.2400684654712677
              ]
            }
          },
          "101": {
            "final": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S25b_rgb_seed101/final_composited.jpg",
            "frameRoot": "../../1205/readout_skel25d_20261204_012304_ws2/outputs/stage1/ann_430225_lower_right_region/frames/S25b_rgb_seed101",
            "metrics": {
              "040": [
                0.007643616758286953,
                9.867588227016643,
                0.21414923667907715
              ],
              "099": [
                0.008570462465286255,
                26.031476049452998,
                0.2427966594696045
              ]
            }
          }
        },
        "S25bF_rgb": {
          "100": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25bF_rgb_seed100/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25bF_rgb_seed100",
            "metrics": {
              "040": [
                0.005531083792448044,
                25.87212051618493,
                0.2251308411359787
              ],
              "099": [
                0.006070476025342941,
                23.614675723782156,
                0.24810022115707397
              ]
            }
          },
          "101": {
            "final": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/runs/S25bF_rgb_seed101/final_composited.jpg",
            "frameRoot": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/frames/S25bF_rgb_seed101",
            "metrics": {
              "040": [
                0.006903683301061392,
                19.468020448262173,
                0.2317977398633957
              ],
              "099": [
                0.007589783053845167,
                33.45884520303856,
                0.25799739360809326
              ]
            }
          }
        }
      },
      "teacher": {
        "rgb": "../../1205/readout_skel25d_20261204_012304_ws2/targets/ann_430225/lower_right_region/oracle_pose.png",
        "depth": "../../1205/readout_skel25d_20261204_012304_ws2/targets/ann_430225/lower_right_region/skeleton_depth.png"
      },
      "protocol": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/protocol.json",
      "complete": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/ann_430225_lower_right_region/complete.json"
    }
  ],
  "training": [
    {
      "head": "S25a",
      "series": [
        {
          "id": "S25a",
          "ongoing": false,
          "points": [
            [
              1000,
              0.001037674415573481
            ],
            [
              2000,
              0.0009211626680293453
            ],
            [
              3000,
              0.000972553979167691
            ],
            [
              4000,
              0.0009149086458602964
            ],
            [
              5000,
              0.0009480165406747968
            ],
            [
              6000,
              0.000931523497437949
            ],
            [
              7000,
              0.0008996779698853581
            ],
            [
              8000,
              0.000894842290325046
            ],
            [
              9000,
              0.0008948064402464879
            ],
            [
              10000,
              0.000891263391749322
            ]
          ],
          "source": "../../1205/readout_skel25d_20261204_012304_ws2/S25a/metrics.json"
        },
        {
          "id": "S25aF",
          "ongoing": false,
          "points": [
            [
              1000,
              0.0014546488594205584
            ],
            [
              2000,
              0.0010810430578385422
            ],
            [
              3000,
              0.001138738088789978
            ],
            [
              4000,
              0.0010773938027268742
            ],
            [
              5000,
              0.00109641072274826
            ],
            [
              6000,
              0.00110114972761221
            ],
            [
              7000,
              0.001071187634661328
            ],
            [
              8000,
              0.00104359921154537
            ],
            [
              9000,
              0.0010406765656880452
            ],
            [
              10000,
              0.0010348028470179998
            ]
          ],
          "source": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/training/S25aF/metrics.json"
        },
        {
          "id": "S25aB",
          "ongoing": true,
          "points": [
            [
              1000,
              0.0012808709988457849
            ],
            [
              2000,
              0.0010763550878255047
            ]
          ],
          "source": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/training/S25aB/metrics.json"
        }
      ]
    },
    {
      "head": "S25b",
      "series": [
        {
          "id": "S25b",
          "ongoing": false,
          "points": [
            [
              1000,
              0.035100724484746146
            ],
            [
              2000,
              0.03431747021584385
            ],
            [
              3000,
              0.03426817461822917
            ],
            [
              4000,
              0.0340216270755647
            ],
            [
              5000,
              0.03414344122367246
            ],
            [
              6000,
              0.033764007409438995
            ],
            [
              7000,
              0.033959314958857637
            ],
            [
              8000,
              0.03363032325101244
            ],
            [
              9000,
              0.03354339442551643
            ],
            [
              10000,
              0.03351926710773386
            ]
          ],
          "source": "../../1205/readout_skel25d_20261204_012304_ws2/S25b/metrics.json"
        },
        {
          "id": "S25bF",
          "ongoing": false,
          "points": [
            [
              1000,
              0.03497292983159423
            ],
            [
              2000,
              0.03443498767260462
            ],
            [
              3000,
              0.03417856912128627
            ],
            [
              4000,
              0.03403136484138668
            ],
            [
              5000,
              0.03416719150915742
            ],
            [
              6000,
              0.03386057888437063
            ],
            [
              7000,
              0.03404307604022324
            ],
            [
              8000,
              0.033537881235592065
            ],
            [
              9000,
              0.033481307725422085
            ],
            [
              10000,
              0.03346883275359869
            ]
          ],
          "source": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/training/S25bF/metrics.json"
        },
        {
          "id": "S25bB",
          "ongoing": true,
          "points": [
            [
              1000,
              0.034982625702396034
            ],
            [
              2000,
              0.03434242878016085
            ]
          ],
          "source": "../../1207/readout_nocontext_20261206_040924_ws2_ftest/training/S25bB/metrics.json"
        }
      ]
    }
  ],
  "batch": "readout_nocontext_20261206_040924_ws2_ftest",
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "reference": true
    },
    {
      "id": "T4o_off",
      "short": "T4o_off",
      "reference": true
    },
    {
      "id": "P2bo",
      "short": "P2bo",
      "pilot": false,
      "channels": {
        "preview": "composite",
        "rgb": "readout"
      }
    },
    {
      "id": "P2fo",
      "short": "P2fo",
      "pilot": true,
      "channels": {
        "preview": "composite",
        "rgb": "readout"
      }
    },
    {
      "id": "S25a",
      "short": "S25a",
      "pilot": false,
      "channels": {
        "preview": "composite",
        "rgb": "readout",
        "depth": "depth"
      }
    },
    {
      "id": "S25aF",
      "short": "S25aF",
      "pilot": true,
      "channels": {
        "preview": "composite",
        "rgb": "readout",
        "depth": "depth"
      }
    },
    {
      "id": "S25a_d",
      "short": "S25a_d",
      "pilot": false,
      "channels": {
        "preview": "composite",
        "depth": "depth"
      }
    },
    {
      "id": "S25aF_d",
      "short": "S25aF_d",
      "pilot": true,
      "channels": {
        "preview": "composite",
        "depth": "depth"
      }
    },
    {
      "id": "S25b",
      "short": "S25b",
      "pilot": false,
      "channels": {
        "preview": "composite",
        "rgb": "readout",
        "depth": "depth"
      }
    },
    {
      "id": "S25bF",
      "short": "S25bF",
      "pilot": true,
      "channels": {
        "preview": "composite",
        "rgb": "readout",
        "depth": "depth"
      }
    },
    {
      "id": "S25b_rgb",
      "short": "S25b_rgb",
      "pilot": false,
      "channels": {
        "preview": "composite",
        "rgb": "readout"
      }
    },
    {
      "id": "S25bF_rgb",
      "short": "S25bF_rgb",
      "pilot": true,
      "channels": {
        "preview": "composite",
        "rgb": "readout"
      }
    }
  ],
  "pairs": [
    [
      "P2bo",
      "P2fo",
      {
        "rgb": "readout"
      }
    ],
    [
      "S25a",
      "S25aF",
      {
        "rgb": "readout",
        "depth": "depth"
      }
    ],
    [
      "S25a_d",
      "S25aF_d",
      {
        "depth": "depth"
      }
    ],
    [
      "S25b",
      "S25bF",
      {
        "rgb": "readout",
        "depth": "depth"
      }
    ],
    [
      "S25b_rgb",
      "S25bF_rgb",
      {
        "rgb": "readout"
      }
    ]
  ],
  "seeds": [
    100,
    101
  ],
  "steps": [
    "000",
    "005",
    "010",
    "015",
    "020",
    "025",
    "030",
    "035",
    "040",
    "045",
    "050",
    "055",
    "060",
    "065",
    "070",
    "075",
    "080",
    "085",
    "090",
    "095",
    "099"
  ],
  "metricSteps": [
    "040",
    "099"
  ],
  "fields": [
    [
      "hidden_rgb_mse",
      "rgbMetric",
      5
    ],
    [
      "hidden_readout_bone_deg",
      "boneMetric",
      1
    ],
    [
      "hidden_foreground_l1_canvas",
      "depthMetric",
      5
    ]
  ],
  "sections": [
    "why",
    "groups",
    "training",
    "final",
    "readouts",
    "conclusion",
    "notes"
  ]
};
