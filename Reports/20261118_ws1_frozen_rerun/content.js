'use strict';
Object.assign(window.REPORT_TEXT,{"chooseGroups":["选择组别","Choose groups","Gruppen wählen"]});
window.FROZEN_TEXT={
  "title": [
    "ws1 冻结老师重跑：双机对照",
    "Frozen-teacher rerun on ws1: machine comparison",
    "Frozen-Teacher-Wiederholung auf ws1: Rechnervergleich"
  ],
  "lead": [
    "在 ws1 全新重跑 B0 / T1 / T2 / T3，与 ws2 的冻结老师实验对照。",
    "Rerun B0 / T1 / T2 / T3 on ws1 and compare with the ws2 frozen-teacher experiment.",
    "B0 / T1 / T2 / T3 auf ws1 neu ausführen und mit dem Frozen-Teacher-Versuch auf ws2 vergleichen."
  ],
  "meta": [
    "本批 4 张图 × 2 个 seed × 4 组 = 32 条，全为新跑；对照 ws2 的 T2/T3 新跑，B0/T1 复用 1117/washout_20261117_1558。",
    "This batch: 4 images × 2 seeds × 4 groups = 32 fresh trajectories; ws2 reran T2/T3 and reused B0/T1 from 1117/washout_20261117_1558.",
    "Dieser Batch: 4 Bilder × 2 Seeds × 4 Gruppen = 32 neue Trajektorien; ws2 führte T2/T3 neu aus und übernahm B0/T1 aus 1117/washout_20261117_1558."
  ],
  "models": [
    "模型介绍",
    "Models",
    "Modelle"
  ],
  "conclusion": [
    "结论",
    "Findings",
    "Ergebnisse"
  ],
  "metrics": [
    "关键指标",
    "Key metrics",
    "Kennzahlen"
  ],
  "figures": [
    "图",
    "Figures",
    "Abbildungen"
  ],
  "anomalies": [
    "异常",
    "Anomalies",
    "Auffälligkeiten"
  ],
  "frozen": [
    "冻结老师 q̄",
    "Frozen teacher q̄",
    "Eingefrorener Lehrer q̄"
  ],
  "construct": [
    "T3 目标的构造",
    "Constructing the T3 target",
    "Konstruktion des T3-Ziels"
  ],
  "groups": [
    "各组差异",
    "Group differences",
    "Gruppenunterschiede"
  ],
  "source": [
    "本批来源",
    "Source in this batch",
    "Quelle dieses Batches"
  ],
  "schedule": [
    "共同设置：Euler 100 步、CFG 7.5、strength 1、黑色遮挡输入、Spatial RMS 1/s，骨长逐步估计。引导步为 5、10、…、50；冻结后的比较区间为 20、25、…、50，51–100 步均不引导。",
    "Shared settings: 100 Euler steps, CFG 7.5, strength 1, black masked input, Spatial RMS 1/s, and bone lengths estimated at each step. Guidance steps are 5, 10, …, 50; the frozen comparison uses 20, 25, …, 50. All groups run without guidance at steps 51–100.",
    "Gemeinsame Einstellungen: 100 Euler-Schritte, CFG 7.5, strength 1, schwarz maskierte Eingabe, Spatial RMS 1/s und schrittweise geschätzte Knochenlängen. Guidance bei 5, 10, …, 50; Vergleich nach dem Einfrieren bei 20, 25, …, 50. Bei 51–100 erfolgt in allen Gruppen keine Guidance."
  ],
  "early": [
    "可见 Spatial + 重算老师 Direct（5 / 10 / 15）",
    "Visible Spatial + Direct with recomputed teacher (5 / 10 / 15)",
    "Sichtbares Spatial + Direct mit neu berechnetem Lehrer (5 / 10 / 15)"
  ],
  "native": [
    "原始 SDXL",
    "Native SDXL",
    "Natives SDXL"
  ],
  "free": [
    "无引导",
    "No guidance",
    "Ohne Guidance"
  ],
  "rowT1": [
    "可见 Spatial + 每次重算老师 Direct",
    "Visible Spatial + Direct with a recomputed teacher",
    "Sichtbares Spatial + Direct mit jeweils neu berechnetem Lehrer"
  ],
  "rowT2": [
    "可见 Spatial + 冻结 q̄ 的 Direct",
    "Visible Spatial + Direct toward frozen q̄",
    "Sichtbares Spatial + Direct zum eingefrorenen q̄"
  ],
  "rowT3": [
    "OpenPose + q̄ 转角 → 一次整图 Spatial；不做 Direct",
    "OpenPose + q̄ turns → one full-image Spatial update; no Direct",
    "OpenPose + q̄-Drehwinkel → ein Spatial-Update für das ganze Bild; ohne Direct"
  ],
  "metricNote": [
    "每格为 ws1 / ws2。前两行取第100步中位数，其余取轨迹等权均值；8条/组，finalErr 缺网球参考，n=6；B0 二维角距 n=7（两机相同）。每条轨迹使用自己的 q̄ 和第20步二维目标；closer 比较前次老师。总览页仍存轨迹均值。",
    "Each cell is ws1 / ws2. The first two rows use step-100 medians; the others use equally weighted trajectory means. There are 8 trajectories/group; finalErr has n=6 without a tennis reference, and B0 2D distance has n=7 on both machines. Targets are trajectory-specific q̄ and step-20 2D directions; closer compares against the previous teacher. The hub retains trajectory means.",
    "Jede Zelle zeigt ws1 / ws2. Die ersten zwei Zeilen verwenden Mediane bei Schritt 100, die übrigen gleich gewichtete Trajektorien-Mittelwerte. 8 Trajektorien/Gruppe; finalErr: n=6 wegen fehlender Tennis-Referenz; B0-2D-Abstand: n=7 auf beiden Rechnern. Ziele sind das jeweilige q̄ und die 2D-Richtungen aus Schritt 20; closer vergleicht mit dem vorherigen Lehrer. Die Übersicht speichert weiterhin Mittelwerte."
  ],
  "raw": [
    "原始 CSV",
    "Raw CSV files",
    "CSV-Rohdaten"
  ],
  "gifs": [
    "四组 GIF 对比",
    "Four-group GIF comparison",
    "GIF-Vergleich der vier Gruppen"
  ],
  "final": [
    "最终图",
    "Final images",
    "Endbilder"
  ],
  "curves": [
    "到冻结老师的角距 · 1–100 步",
    "Distance to frozen teacher · steps 1–100",
    "Abstand zum eingefrorenen Lehrer · Schritte 1–100"
  ],
  "target": [
    "T3 目标骨架逐步查看",
    "T3 target skeleton by guidance step",
    "T3-Zielskelett nach Guidance-Schritt"
  ],
  "viewer": [
    "逐步查看与 3D",
    "Step viewer and 3D",
    "Schrittansicht und 3D"
  ],
  "curvesNote": [
    "每组一图：ws1 实线、ws2 虚线，均为8条轨迹的中位数，四图纵轴相同；色带为第20–50步，竖线为第20步冻结。第1–19步为事后角距对照，当时尚未使用冻结老师。",
    "One chart per group: ws1 solid, ws2 dashed, each the median of 8 trajectories, with a shared y-axis. The band spans 20–50; the vertical line marks freezing at 20. Steps 1–19 are retrospective distances before a frozen teacher was available.",
    "Ein Diagramm je Gruppe: ws1 durchgezogen, ws2 gestrichelt, jeweils Median aus 8 Trajektorien bei gemeinsamer y-Achse. Das Band umfasst 20–50, die senkrechte Linie markiert das Einfrieren bei 20. Schritte 1–19 sind rückblickende Abstände vor Verfügbarkeit des eingefrorenen Lehrers."
  ],
  "viewerNote": [
    "二维图层独立开关：OpenPose、HybrIK、逐步重算老师、冻结老师、T3 目标。冻结层是第20步原相机快照；T3 层取当前或最近的历史引导步，20步前不显示，50步后保持最后目标。红色 3D 老师可切换为冻结 q̄，并按当前 HybrIK 骨盆平移对齐；这不是原图像素投影。HybrIK 记录在引导前，OpenPose 是保存的引导后预览（第100步为最终图），同号记录并非完全相同的更新时刻。",
    "Toggle five independent 2D layers: OpenPose, HybrIK, recomputed teacher, frozen teacher and T3 target. The frozen layer is the original step-20 camera snapshot. The T3 layer holds the latest past guidance target: absent before 20, held after 50. The red 3D teacher can switch to frozen q̄, translated to the current HybrIK pelvis; this is not an original-image pixel projection. HybrIK is recorded before guidance; OpenPose uses saved post-guidance previews (final output at 100), so equal step numbers do not imply identical update states.",
    "Fünf unabhängige 2D-Ebenen: OpenPose, HybrIK, neu berechneter Lehrer, eingefrorener Lehrer und T3-Ziel. Die eingefrorene Ebene zeigt die ursprüngliche Kamera-Momentaufnahme aus Schritt 20. T3 hält das letzte frühere Guidance-Ziel: vor 20 keines, nach 50 das letzte. Der rote 3D-Lehrer lässt sich auf eingefrorenes q̄ umstellen und wird zum aktuellen HybrIK-Becken verschoben; dies ist keine Pixelprojektion ins Originalbild. HybrIK wird vor Guidance erfasst, OpenPose auf gespeicherten Vorschauen danach (bei 100 auf dem Endbild); gleiche Schrittnummern bedeuten daher nicht denselben Aktualisierungszustand."
  ],
  "targetNote": [
    "以下 PNG 是生成时实际保存的整图 Spatial 目标，步号直接使用 020 / 025 / … / 050；上方逐步查看的绿色 T3 图层来自同一 jsonl 的 target_points_px。Δθ 表示同一相机中“当前 HybrIK → 换入 q̄”骨段的有符号二维转角。",
    "These PNGs are the full-image Spatial targets saved during generation, numbered 020 / 025 / … / 050. The green T3 layer above uses target_points_px from the same jsonl. Δθ is the signed 2D bone turn from current HybrIK to the pose with q̄ substituted, under the same camera.",
    "Diese PNGs sind die während der Generierung gespeicherten ganzflächigen Spatial-Ziele mit Nummern 020 / 025 / … / 050. Die grüne T3-Ebene oben verwendet target_points_px aus derselben jsonl. Δθ ist die vorzeichenbehaftete 2D-Knochendrehung von aktuellem HybrIK zur Pose mit eingesetztem q̄ unter derselben Kamera."
  ],
  "fallback": [
    "退路 fallback",
    "Fallback",
    "Ersatzverfahren (fallback)"
  ],
  "yes": [
    "是",
    "Yes",
    "Ja"
  ],
  "no": [
    "否",
    "No",
    "Nein"
  ],
  "targetStep": [
    "目标引导步",
    "Target guidance step",
    "Guidance-Schritt des Ziels"
  ],
  "savedTarget": [
    "实际保存的目标 PNG",
    "Saved target PNG",
    "Gespeichertes Ziel-PNG"
  ],
  "anomaly": [
    "网球 430225 出现 OpenPose 认错人，可见关节位移超过 100 px（visible_drift_px）。相关二维指标会受检测对象切换影响。",
    "OpenPose selects the wrong person in tennis 430225, with visible-joint drift above 100 px (visible_drift_px). This person switch affects the associated 2D metrics.",
    "OpenPose ordnet bei Tennis 430225 die falsche Person zu; sichtbare Gelenke verschieben sich um über 100 px (visible_drift_px). Dieser Personenwechsel beeinflusst die zugehörigen 2D-Kennzahlen."
  ],
  "footer": [
    "20261118_ws1_frozen_rerun · 数据与媒体保留在原始批次目录。",
    "20261118_ws1_frozen_rerun · Data and media remain in their source batch directories.",
    "20261118_ws1_frozen_rerun · Daten und Medien verbleiben in den ursprünglichen Batch-Verzeichnissen."
  ],
  "flowInput": [
    "图像 + mask + 文本",
    "Image + mask + text",
    "Bild + Maske + Text"
  ],
  "flowPreview": [
    "VAE 预览",
    "VAE preview",
    "VAE-Vorschau"
  ],
  "flowFreeze": [
    "第20步 · 更新前",
    "Step 20 · before updates",
    "Schritt 20 · vor Updates"
  ],
  "flowT2": [
    "T2 · 四元数 Direct",
    "T2 · quaternion Direct",
    "T2 · Quaternionen-Direct"
  ],
  "flowTurns": [
    "同相机投影 → Δθ",
    "Same-camera projections → Δθ",
    "Projektion mit gleicher Kamera → Δθ"
  ],
  "flowTarget": [
    "沿 OpenPose 链接目标",
    "Build target along OpenPose chains",
    "Ziel entlang OpenPose-Ketten"
  ],
  "flowSpatial": [
    "T3 · 整图 Spatial",
    "T3 · full-image Spatial",
    "T3 · Spatial im ganzen Bild"
  ],
  "flowLoop": [
    "引导损失的梯度更新 latent，再继续去噪；B0 跳过所有引导。",
    "Guidance gradients update the latent before denoising continues; B0 bypasses guidance.",
    "Guidance-Gradienten aktualisieren das Latent, danach folgt weiteres Entrauschen; B0 überspringt Guidance."
  ],
  "batchDifference": [
    "本批差异",
    "This batch",
    "Unterschiede dieses Batches"
  ],
  "batchNote": [
    "本批在 ws1（2×RTX 4090 24 GB）运行，FP32 不变；主进程在 GPU 1，HybrIK 在 GPU 0。条件张量直接使用 ws2 的参考文件：本机重算差异最大约 3.14×10⁻³，仅 masked_image_latent 非零，其余张量逐位一致；实际采样使用参考张量。B0/T1/T2/T3 全部新跑，共32条，无显存重试。",
    "Run on ws1 (2×RTX 4090 24 GB), retaining FP32: main process on GPU 1, HybrIK on GPU 0. Conditioning uses ws2 reference files directly: local recomputation differs by at most about 3.14×10⁻³, only in masked_image_latent; other tensors agree bitwise. Sampling uses the saved reference tensors. All four groups are fresh: 32 trajectories, no memory retries.",
    "Ausgeführt auf ws1 (2×RTX 4090 24 GB), weiterhin FP32: Hauptprozess auf GPU 1, HybrIK auf GPU 0. Die Konditionierung verwendet direkt die Referenzdateien von ws2: lokale Neuberechnung weicht um höchstens etwa 3.14×10⁻³ ab, ausschließlich bei masked_image_latent; die übrigen Tensoren sind bitgleich. Sampling nutzt die gespeicherten Referenztensoren. Alle vier Gruppen wurden neu gerechnet: 32 Trajektorien ohne Speicherwiederholungen."
  ],
  "gpu": [
    "ws1 显存曲线",
    "ws1 GPU memory",
    "GPU-Speicher auf ws1"
  ],
  "gpuNote": [
    "GPU 1：主进程；GPU 0：HybrIK（前段也包含其他进程占用）。gpu_mem.log 每30秒记录两卡总占用 MiB；上限线为 24 GB（24576 MiB），记录时钟按日志原样显示。采样峰值不等于本进程实际分配或瞬时峰值。",
    "GPU 1: main process; GPU 0: HybrIK (early samples also include other processes). gpu_mem.log samples total device usage in MiB every 30 seconds; the limit line is 24 GB (24576 MiB), and clock labels follow the log. Sampled peaks are not per-process allocations or instantaneous peaks.",
    "GPU 1: Hauptprozess; GPU 0: HybrIK (frühe Werte enthalten auch andere Prozesse). gpu_mem.log erfasst alle 30 Sekunden die gesamte Kartennutzung in MiB; die Grenze liegt bei 24 GB (24576 MiB), die Uhrzeiten entsprechen dem Log. Abgetastete Spitzen sind weder Prozesszuweisungen noch momentane Höchstwerte."
  ],
  "peak": [
    "采样峰值",
    "Sampled peak",
    "Abgetastetes Maximum"
  ]
};
window.FROZEN_MODELS=[
  {
    "name": "SDXL inpainting",
    "url": "https://arxiv.org/abs/2307.01952",
    "text": [
      "潜空间扩散补图模型：输入文本、带黑色遮挡的图像和 mask，U-Net 逐步预测噪声，VAE 解码为 RGB。本实验用它补全遮挡肢体；B0 是不加额外引导的参照。生成先验不保证肢体几何或身份一致，早期预览也可能模糊。",
      "A latent diffusion inpainting model: text, a black-masked image and a mask condition U-Net denoising; the VAE decodes RGB. Here it completes hidden limbs, with unmodified latent sampling as B0. Its image prior does not guarantee limb geometry or identity, and early previews can be blurry.",
      "Ein Inpainting-Modell mit latenter Diffusion: Text, schwarz maskiertes Bild und Maske steuern das U-Net-Entrauschen; der VAE dekodiert RGB. Hier ergänzt es verdeckte Gliedmaßen; B0 verwendet unverändertes Latent-Sampling. Der Bildprior garantiert weder korrekte Körpergeometrie noch Identität; frühe Vorschauen können unscharf sein."
    ]
  },
  {
    "name": "Spatial readout",
    "url": "https://arxiv.org/abs/2312.02150",
    "text": [
      "冻结扩散模型上的轻量读出头，输入当前步 U-Net 特征与时间信息，输出二维骨架表征。引导步将其与骨架栅格目标比较，并将梯度传回 latent；T1/T2 约束可见区域，T3 从20步起约束整图。读出是内部估计，不是 RGB 上的 OpenPose；读出损失下降也不保证图像关节准确。",
      "A lightweight head reads current U-Net features and timestep information into a 2D pose representation. At guidance steps, its raster-target loss backpropagates to the latent: visible regions for T1/T2, the full image for T3 from step 20. It is an internal estimate, distinct from RGB OpenPose; a lower readout loss need not imply accurate image joints.",
      "Ein leichter Auslesekopf bildet aktuelle U-Net-Merkmale und Schrittinformation auf eine 2D-Posenrepräsentation ab. Bei Guidance wird der Raster-Zielverlust zum Latent zurückpropagiert: sichtbare Regionen bei T1/T2, ab Schritt 20 das ganze Bild bei T3. Die interne Schätzung unterscheidet sich von OpenPose auf RGB; geringerer Readout-Verlust garantiert keine korrekten Bildgelenke."
    ]
  },
  {
    "name": "HybrIK",
    "url": "https://arxiv.org/abs/2011.14672",
    "text": [
      "单目人体姿态与形状估计器，结合神经预测和解析逆运动学：输入 RGB 预览，输出 SMPL 局部旋转四元数、形状、三维关节与相机投影。本实验全100步记录，供 NRDF 造老师、Direct 跟踪、T3 算转角与三维角距评估。遮挡、单目深度和相机估计会引入误差，不能当作三维真值。",
      "A monocular pose-and-shape estimator combining neural prediction with analytical inverse kinematics. RGB previews yield SMPL local rotation quaternions, shape, 3D joints and camera projections. Recorded at all 100 steps, it supplies NRDF, Direct tracking, T3 turns and 3D-distance evaluation. Occlusion, monocular depth ambiguity and camera error limit its accuracy; it is not 3D ground truth.",
      "Ein monokularer Posen- und Formschätzer aus neuronaler Vorhersage und analytischer inverser Kinematik. RGB-Vorschauen liefern lokale SMPL-Rotationsquaternionen, Form, 3D-Gelenke und Kameraprojektionen. Die Aufzeichnung aller 100 Schritte dient NRDF, Direct, T3-Drehwinkeln und 3D-Abständen. Verdeckung, monokulare Tiefenmehrdeutigkeit und Kamerafehler begrenzen die Genauigkeit; dies sind keine 3D-Referenzdaten."
    ]
  },
  {
    "name": "NRDF",
    "url": "https://arxiv.org/abs/2403.03122",
    "text": [
      "学习合理人体关节旋转分布的黎曼距离场；输入 HybrIK 的四元数姿态，输出到姿态流形的距离及可求导方向，优化后形成老师姿态。本实验用它修正姿态并约束可见部分；T1 反复更新，T2/T3 在20步保存 q̄。合理姿态不等于原图正确动作，NRDF 也不能修复错误的人体检测或相机。",
      "A learned Riemannian distance field for plausible joint rotations. HybrIK quaternions produce a distance and differentiable direction toward the pose manifold; optimization yields the teacher. This experiment corrects pose while constraining visible parts: T1 recomputes, T2/T3 save q̄ at 20. A plausible pose need not match the original action, and NRDF cannot repair person-selection or camera errors.",
      "Ein gelerntes Riemannsches Distanzfeld für plausible Gelenkrotationen. HybrIK-Quaternionen liefern Abstand und differenzierbare Richtung zur Posenmannigfaltigkeit; die Optimierung erzeugt den Lehrer. Hier wird die Pose unter Nebenbedingungen für sichtbare Teile korrigiert: T1 berechnet neu, T2/T3 speichern q̄ bei 20. Plausibilität garantiert nicht die ursprüngliche Aktion; falsche Personenzuordnung oder Kamerafehler behebt NRDF nicht."
    ]
  },
  {
    "name": "OpenPose",
    "url": "https://arxiv.org/abs/1611.08050",
    "text": [
      "二维多人关节检测器，以关节热图和肢体关联得到骨架；本批次输入完整 RGB 预览，输出选中人的18个二维关节。本实验逐步评估图像关节、计算最终误差，并在 T3 引导步给出目标的锚点和骨长。缺关节、左右混淆和认错人都会污染目标与指标；没有保存的置信度不补造。",
      "A 2D multi-person detector using joint heatmaps and limb associations. Full RGB previews produce 18 joints for the selected person in this batch. It evaluates image joints and final error, and supplies anchors and bone lengths for T3 targets at guidance steps. Missing joints, side swaps and wrong-person selection can corrupt targets and metrics; unavailable confidence values remain unknown.",
      "Ein 2D-Mehrpersonendetektor mit Gelenk-Heatmaps und Gliedmaßenzuordnung. Vollständige RGB-Vorschauen liefern hier 18 Gelenke der ausgewählten Person. Er bewertet Bildgelenke und Endfehler und liefert bei T3-Guidance Anker und Knochenlängen. Fehlende Gelenke, Seitenverwechslungen und falsche Personenzuordnung können Ziele und Kennzahlen verfälschen; nicht gespeicherte Konfidenzen bleiben unbekannt."
    ]
  }
];
window.FROZEN_NEW={
  "frozen": [
    "第20步任何 Spatial / Direct 更新之前，用 NRDF 计算一次老师 q̄ 并保存，此后四元数不再变化。T2 的 Direct 持续跟踪它；T3 只把它作为转角来源。B0/T1 的 q̄ 取各自轨迹第20步 qtarget，仅用于分析。q̄ 固定不代表相机、当前姿态、骨长或 T3 二维目标也固定；早期错误会随冻结保留。",
    "Before any Spatial or Direct update at step 20, NRDF computes and saves q̄ once; its quaternions remain fixed. T2 tracks it with Direct; T3 uses it to derive turns. B0/T1 use their own trajectory’s step-20 qtarget for analysis only. Fixed q̄ does not freeze cameras, current poses, bone lengths or T3 2D targets; early errors persist.",
    "Vor jedem Spatial- oder Direct-Update bei Schritt 20 berechnet und speichert NRDF einmal q̄; seine Quaternionen bleiben fest. T2 folgt ihm mit Direct; T3 leitet daraus Drehwinkel ab. B0/T1 nutzen das eigene qtarget aus Schritt 20 nur zur Analyse. Ein festes q̄ fixiert weder Kameras noch aktuelle Posen, Knochenlängen oder T3-2D-Ziele; frühe Fehler bleiben erhalten."
  ],
  "construct": [
    "每个20–50步引导点，OpenPose 先读取当前整图。用该步同一 HybrIK 相机分别投影当前姿态和“仅遮挡肢体换入 q̄”的姿态，求每段骨头的有符号 Δθ；保留 OpenPose 骨长，旋转方向并沿关节链接出目标，其余关节保留 OpenPose，缺失时以 visible_pose.json 补足。若遮挡链缺关节，从最近可见关节接出，采用老师投影方向与按可见比例缩放的骨长，并记录 fallback。完整骨架栅格进入一次整图 Spatial，不做 Direct；二维投影与检测错误仍可能使它偏离三维 q̄。",
    "At each guidance point from 20–50, OpenPose reads the current full image. The same current HybrIK camera projects the current pose and a pose with only the hidden limb replaced by q̄. Their signed bone turns Δθ rotate OpenPose directions while preserving OpenPose lengths and reconnecting the chain. Other joints retain OpenPose, with visible_pose.json filling gaps. A missing hidden-chain joint triggers extension from the nearest visible anchor using teacher-projected directions and proportionally scaled lengths, logged as fallback. The complete raster drives one full-image Spatial update, without Direct; projection and detection errors can still separate it from 3D q̄.",
    "Bei jedem Guidance-Punkt von 20–50 liest OpenPose das aktuelle Gesamtbild. Dieselbe aktuelle HybrIK-Kamera projiziert die aktuelle Pose und eine Pose, deren verdeckte Extremität durch q̄ ersetzt wurde. Deren vorzeichenbehaftete Knochendrehungen Δθ drehen OpenPose-Richtungen bei unveränderten OpenPose-Längen und verbinden die Kette neu. Andere Gelenke bleiben bei OpenPose; Lücken ergänzt visible_pose.json. Fehlt ein Gelenk der verdeckten Kette, wird vom nächsten sichtbaren Anker mit Lehrer-Projektionsrichtung und proportional skalierten Längen fortgesetzt und fallback protokolliert. Das vollständige Raster steuert ein Spatial-Update des ganzen Bilds ohne Direct; Projektions- und Detektionsfehler können weiterhin vom 3D-q̄ abweichen."
  ]
};
