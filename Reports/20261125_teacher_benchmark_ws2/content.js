'use strict';
window.REPORT_TEXT = {
  hub: ['← 实验报告总览', '← Experiment reports', '← Versuchsberichte'],
  title: ['老师基准测试', 'Pose teacher benchmark', 'Benchmark für Pose-Teacher'],
  summaryConclusion: [
    'NRDF 下 b0_final 比 input 准，input 的 HybrIK 原始误差更低。两 seed 的一致性能提示可靠性。HuMR 的 25 个假设几乎总有接近真值的候选，DPoser-X 众数误差较大。',
    'With NRDF, b0_final is more accurate than input. Raw HybrIK improves the input estimate. Seed agreement is a useful reliability cue. HuMR’s 25 hypotheses almost always cover the reference, and the DPoser-X mode has larger errors.',
    'Mit NRDF ist b0_final genauer als input. Die HybrIK-Rohschätzung verbessert input. Die Seed-Übereinstimmung gibt Hinweise auf die Zuverlässigkeit. HuMR deckt die Referenz mit 25 Hypothesen fast immer ab. Der DPoser-X-Modus hat größere Fehler.'
  ],
  subtitle: [
    'COCO val2017 · 40 个全挡实例 · ws2 · 2026-11-25',
    'COCO val2017 · 40 fully occluded limb instances · ws2 · 2026-11-25',
    'COCO val2017 · 40 Instanzen mit vollständig verdeckter Gliedmaße · ws2 · 2026-11-25'
  ],
  whyTitle: ['为什么做', 'Why measure teacher accuracy?', 'Warum die Teacher-Genauigkeit messen?'],
  why: [
    'input 老师从黑框输入图读姿态，b0_final 老师从 SDXL 无姿态引导的补全终图读姿态。两者都可能读错，也可能一致地读错。因此用有人工真值的图直接测量遮挡骨段的方向误差。',
    'The input teacher reads pose from the black-masked input. The b0_final teacher reads pose from the image completed by SDXL without pose guidance. Both can be wrong, even when they agree. Human annotations let us measure the direction errors of the occluded bones directly.',
    'Der input-Teacher liest die Pose aus dem schwarz maskierten Eingabebild. Der b0_final-Teacher liest sie aus dem von SDXL ohne Pose-Guidance ergänzten Endbild. Beide können sich irren, auch wenn sie übereinstimmen. Manuelle Annotationen erlauben es, die Richtungsfehler der verdeckten Knochen direkt zu messen.'
  ],
  methodTitle: ['怎么做', 'Benchmark setup', 'Versuchsaufbau'],
  setup: [
    '从 COCO val2017 选 40 个单人实例，手臂和腿各 20 个。v3 黑色正方形的初始边长等于两段骨长之和。以两处远端关节的中点为中心，按固定随机种子与图像 ID 加入至多 0.15 倍边长的偏移。为使肩或髋露出至少 8 px，先平移，必要时把边长缩到初始值的至少 80%。正方形形状不透露骨段方向，框相对肩或髋的位置仍提示大致方位。',
    'We selected 40 single-person instances from COCO val2017, split evenly between arms and legs. The v3 black square starts with a side length equal to the sum of the two bone lengths. Its center starts at the midpoint of the two distal joints, with a fixed seed and image ID determining the jitter of up to 0.15 times the side length. The square is shifted and may shrink to at least 80% of its initial length to leave 8 px of clearance at the shoulder or hip. The square’s shape gives away no bone direction. Its position relative to the shoulder or hip still gives a rough directional cue.',
    'Aus COCO val2017 wurden 40 Einzelpersonen ausgewählt, je 20 mit verdecktem Arm beziehungsweise Bein. Die anfängliche Kantenlänge des schwarzen v3-Quadrats entspricht der Summe beider Knochenlängen. Der Mittelpunkt liegt zunächst zwischen den beiden distalen Gelenken. Ein fester Seed und die Bild-ID bestimmen einen Versatz von bis zu 0,15 Kantenlängen. Für mindestens 8 px Abstand an Schulter oder Hüfte wird das Quadrat verschoben und bei Bedarf auf mindestens 80 % seiner ursprünglichen Kantenlänge verkleinert. Die quadratische Form verrät keine Knochenrichtung. Die Lage relativ zu Schulter oder Hüfte gibt weiter einen groben Richtungshinweis.'
  ],
  protocol: [
    '1024 × 1024 画布的四周用边缘像素拉伸填充，原生成实验用的是灰色。input 与 b0_final 都保存 HybrIK 原始读数、NRDF 投影及 T4 拼接，b0_final 用 seed 100、101。DPoser-X 固定可见关节的姿态参数，补全 10 个假设。HuMR 从黑框图输出 25 个假设。COCO 关键点用于构造测试遮挡和最终评分，生成与老师推理均不读取真值坐标。',
    'The 1024 × 1024 canvas uses stretched edge pixels as padding. Earlier generation experiments used gray padding. Both input and b0_final save raw HybrIK, NRDF projection and T4 stitching. b0_final uses seeds 100 and 101. DPoser-X completes 10 hypotheses with the observed pose parameters fixed. HuMR produces 25 hypotheses from the masked image. COCO keypoints define the test mask and score predictions. Image generation and teacher inference have no access to the reference coordinates.',
    'Die 1024 × 1024 große Arbeitsfläche wird am Rand mit gestreckten Randpixeln aufgefüllt. In früheren Generierungsversuchen war die Auffüllung grau. Für input und b0_final liegen die HybrIK-Rohschätzung, die NRDF-Projektion und das zusammengesetzte T4-Skelett vor. b0_final verwendet die Seeds 100 und 101. DPoser-X ergänzt bei fixierten beobachteten Poseparametern zehn Hypothesen. HuMR erzeugt aus dem maskierten Bild 25 Hypothesen. COCO-Schlüsselpunkte bestimmen die Testmaske und dienen der Bewertung. Die Bildgenerierung und die Teacher-Inferenz haben keinen Zugriff auf die Referenzkoordinaten.'
  ],
  overviewCaption: [
    'v3 遮挡框预览，手臂和腿各 20 个。', 'v3 mask preview for 20 arms and 20 legs.',
    'Vorschau der v3-Masken für 20 Arme und 20 Beine.'
  ],
  modelTitle: ['模型', 'Models', 'Modelle'],
  dposer: [
    'DPoser-X 是 3D 全身姿态扩散先验。这里把黑框图的 HybrIK 身体旋转映射到 SMPL-X，冻结观测参数，采样 10 套完整身体旋转，再用 HybrIK 相机投到二维。以缺失关节旋转的样本中心姿态（medoid）作为众数。它依赖 HybrIK 初值和相机，补全时也没有直接的 RGB 证据来定位被挡肢体。',
    'DPoser-X is a diffusion prior for 3D whole-body pose. Here it takes the masked-image HybrIK body rotations mapped to SMPL-X, holds the observed parameters fixed and completes 10 sets of body rotations. We project them with the HybrIK camera and use the rotation medoid of the missing joints as the mode. The completion inherits the HybrIK initialization and camera and has no direct RGB evidence for locating the hidden limb.',
    'DPoser-X ist ein Diffusionsprior für 3D-Ganzkörperposen. Die HybrIK-Körperrotationen aus dem maskierten Bild werden auf SMPL-X abgebildet. Das Modell hält die beobachteten Parameter fest und ergänzt zehn vollständige Rotationssätze. Die HybrIK-Kamera projiziert sie in 2D. Als Modus dient der Medoid der Rotationen an den fehlenden Gelenken. Die Ergänzung hängt von HybrIK-Initialisierung und Kamera ab und hat keine direkten RGB-Hinweise auf die Lage der verdeckten Gliedmaße.'
  ],
  humr: [
    'HuMR 是概率式单图 3D 人体网格恢复模型。它用 RGB 和二维姿态检测信息作为条件，通过归一化流生成多个 3D 人体假设。这里以整幅黑框画布为人框，用 ViTPose-H 提供关键点和置信度，保存 25 套二维投影，把零潜变量的第一个样本当作众数。完全遮挡下仍存在多解，当前众数选择也不能保证选中最接近 COCO 的候选。',
    'HuMR is a probabilistic model for 3D human mesh recovery from one image. A normalizing flow uses RGB and 2D pose evidence to generate multiple 3D mesh hypotheses. Here the entire masked canvas serves as the person box, and ViTPose-H supplies keypoints and confidences. We keep 25 2D projections and treat the first, zero-latent sample as the mode. Full occlusion leaves multiple plausible completions, and the mode can miss the candidate closest to COCO.',
    'HuMR ist ein probabilistisches Modell zur 3D-Rekonstruktion eines Körpermeshs aus einem Bild. Ein Normalizing Flow erzeugt mehrere 3D-Mesh-Hypothesen anhand des RGB-Bildes und der 2D-Posedetektion. Hier dient die gesamte maskierte Arbeitsfläche als Personenrahmen. ViTPose-H liefert Schlüsselpunkte und Konfidenzen. Ausgewertet werden 25 2D-Projektionen mit der ersten Stichprobe beim Latentwert null als Modus. Bei vollständiger Verdeckung bleiben mehrere plausible Ergänzungen möglich. Der Modus kann die COCO-nächste Hypothese verfehlen.'
  ],
  hybrik: [
    'HybrIK 用混合的解析和神经逆运动学从单图估计 3D 姿态及体形。',
    'HybrIK uses hybrid analytical and neural inverse kinematics to estimate 3D pose and shape from one image.',
    'HybrIK nutzt hybride analytische und neuronale inverse Kinematik, um 3D-Pose und Körperform aus einem Bild zu schätzen.'
  ],
  nrdf: [
    'NRDF 用神经黎曼距离场把关节旋转推向学习到的合理姿态。T4 再把遮挡区目标拼到可见骨架。',
    'NRDF uses a neural Riemannian distance field to move joint rotations toward poses learned as plausible. T4 stitches the occluded targets into the visible skeleton.',
    'NRDF nutzt ein neuronales Riemannsches Distanzfeld, um Gelenkrotationen in Richtung gelernter plausibler Posen zu verschieben. T4 fügt die Ziele für den verdeckten Bereich in das sichtbare Skelett ein.'
  ],
  resultsTitle: ['结论', 'Findings', 'Ergebnisse'],
  accuracy: [
    '以 NRDF 读数比较，b0_final 单 seed 比 input 准，中位误差 7.8° 对 10.8°，两 seed 圆中位降至 6.7°。NRDF 却让 input 原始读数从 7.1° 升到 10.8°，手臂从 7.2° 升到 14.1°。',
    'With NRDF, single-seed b0_final is more accurate than input, with median errors of 7.8° and 10.8° respectively. The two-seed circular median reaches 6.7°. NRDF raises the input median from 7.1° to 10.8°, and the arm median from 7.2° to 14.1°.',
    'Mit NRDF ist b0_final bei einem Seed genauer als input. Die Medianfehler liegen bei 7,8° und 10,8°. Der zirkuläre Median aus beiden Seeds erreicht 6,7°. NRDF erhöht den Medianfehler der input-Rohschätzung von 7,1° auf 10,8° und bei Armen von 7,2° auf 14,1°.'
  ],
  reliability: [
    '两 seed 夹角 <15° 时，原始 HybrIK 和 NRDF 的圆中位误差为 5.3° 和 6.0°，各有 1/63 根超过 45°。夹角 >60° 时，原始 HybrIK 的中位误差为 56.0°（n=5），NRDF 为 45.3°（n=3）。多假设的方向离散度也能提示众数误差，DPoser-X 和 HuMR 的 Spearman ρ 都约 0.58。',
    'With a seed gap <15°, the circular-median errors are 5.3° for raw HybrIK and 6.0° for NRDF, with 1/63 bones above 45° in each. With a gap >60°, the median errors reach 56.0° (n=5) and 45.3° (n=3), respectively. Hypothesis dispersion also signals mode error. Spearman’s ρ is about 0.58 for both DPoser-X and HuMR.',
    'Bei einem Seed-Winkel <15° betragen die Fehler der zirkulären Medianrichtung 5,3° für die HybrIK-Rohschätzung und 6,0° für NRDF. Jeweils 1/63 Knochen liegt über 45°. Bei einem Winkel >60° liegen die Medianfehler bei 56,0° (n=5) und 45,3° (n=3). Die Streuung der Hypothesen gibt ebenfalls Hinweise auf den Modusfehler. Spearmans ρ beträgt für DPoser-X und HuMR jeweils etwa 0,58.'
  ],
  alternatives: [
    'HuMR 众数尚可（9.7°），25 个假设里几乎总有接近真值的候选。用真值逐骨筛选时中位 0.84°，只 1/80 根超过 45°，每例只选一个整姿时为 3.2°。DPoser-X 众数误差较大（21.0°，手臂 39.7°）。这批 COCO 实例以常见姿势为主，以 input NRDF 骨段误差 >45° 衡量，难例约占 10%。',
    'HuMR’s mode is reasonable at 9.7°, and its 25 hypotheses almost always contain a candidate near the reference. Selection with ground truth gives 0.84° per bone, with only 1/80 above 45°, or 3.2° when choosing one pose per instance. The DPoser-X mode has larger errors at 21.0° overall and 39.7° for arms. This COCO subset mostly contains common poses, with roughly 10% difficult bone estimates by the input NRDF threshold of >45°.',
    'Der HuMR-Modus erreicht 9,7°. Unter den 25 Hypothesen liegt fast immer ein Kandidat nahe an der Referenz. Bei Auswahl anhand der Referenz ergeben sich 0,84° pro Knochen mit nur 1/80 Fehlern über 45° oder 3,2° bei einer ausgewählten Pose pro Instanz. DPoser-X hat größere Modusfehler mit 21,0° insgesamt und 39,7° an Armen. Diese COCO-Auswahl enthält überwiegend häufige Posen. Gemessen an input mit NRDF und der Schwelle >45° sind etwa 10 % der Knochen schwer zu schätzen.'
  ],
  workflow: [
    '对流程的启发是先试 HybrIK 原始读数或放松 NRDF。用多个 b0_final seed 的圆中位作目标，以 seed 间一致性判断可信度。',
    'For the pipeline, try the raw HybrIK estimate or relax NRDF. Use the circular median across b0_final seeds as the target and seed agreement as a confidence cue.',
    'Für die Pipeline bietet sich die HybrIK-Rohschätzung oder eine schwächere NRDF-Korrektur an. Der zirkuläre Median mehrerer b0_final-Seeds kann als Ziel und ihre Übereinstimmung als Vertrauenssignal dienen.'
  ],
  swapConclusion: [
    '左右核查中，17/40 例至少有一个输出在对调后平均误差下降 >30°。其中 16 例符合补全位置或方向错误，1 例交叉腿待定，确认的模型左右标签错误和 COCO 左右标注错误各为 0 例。',
    'The laterality audit flags 17 of 40 instances with a mean error drop >30° in at least one output. Evidence supports placement or direction errors in 16 instances. One crossed-leg case remains unresolved. We confirmed zero model label swaps and zero COCO laterality errors.',
    'Bei 17 von 40 Instanzen sinkt der mittlere Fehler nach dem Tausch in mindestens einer Ausgabe um >30°. Die Befunde sprechen in 16 Fällen für Lage- oder Richtungsfehler. Ein Fall mit gekreuzten Beinen bleibt offen. Bestätigt wurden null Labelvertauschungen im Modell und null Seitenfehler in COCO.'
  ],
  metricsTitle: ['关键指标', 'Key metrics', 'Kennzahlen'],
  metricNote: [
    '每例评估目标肢体的两根骨段，比较投影后骨段从近端指向远端的二维方向与 COCO 真值的夹角。表中为中位数 / 严格 >45° 的比例。通常每行 80 / 40 / 40 根，b0_final 单 seed 行合并两个 seed，为 160 / 80 / 80 次骨段读数。「真值选优」衡量候选覆盖率。',
    'Each instance contributes two target bones. Error is the angle between the projected proximal-to-distal direction and its COCO reference. Cells show the median and the share strictly above 45°. Rows typically contain 80 / 40 / 40 bones. Single-seed b0_final rows pool both seeds, giving 160 / 80 / 80 bone readings. Ground-truth selection measures hypothesis coverage.',
    'Pro Instanz werden zwei Zielknochen bewertet. Der Fehler ist der Winkel zwischen der projizierten Richtung vom proximalen zum distalen Gelenk und der COCO-Referenz. Die Zellen zeigen Median und Anteil strikt über 45°. Üblicherweise gehen 80 / 40 / 40 Knochen je Zeile ein. Die b0_final-Einzelschätzungen bündeln beide Seeds und enthalten 160 / 80 / 80 Knochenmessungen. Die Auswahl anhand der Referenz misst die Abdeckung durch die Hypothesen.'
  ],
  teacher: ['老师与读数', 'Teacher and estimate', 'Teacher und Schätzung'],
  all: ['全部', 'All', 'Alle'],
  arm: ['手臂', 'Arms', 'Arme'],
  leg: ['腿', 'Legs', 'Beine'],
  agreementTitle: ['b0_final 两 seed 的一致性', 'Agreement between b0_final seeds', 'Übereinstimmung der b0_final-Seeds'],
  agreementNote: [
    '每格依次列出骨段数、中位误差及误差 >45° 的比例。两种读数各自按两 seed 夹角分箱。',
    'Each cell gives the number of bones, the median error and the share above 45°. Each pose variant is binned by its own seed gaps.',
    'Jede Zelle zeigt die Knochenzahl, den Medianfehler und den Anteil über 45°. Die Winkelklassen werden für beide Varianten getrennt gebildet.'
  ],
  bin: ['两 seed 夹角', 'Angle between seeds', 'Winkel zwischen Seeds'],
  raw: ['HybrIK 原始', 'Raw HybrIK', 'HybrIK-Rohschätzung'],
  chartCaption: [
    '每个点为一根骨段，横轴为两 seed 的 HybrIK 原始方向夹角，纵轴为圆中位方向相对 COCO 的误差。虚线标出 15° 一致性门槛和 45° 误差门槛。',
    'Each point is one bone. The x-axis shows the gap between the two raw HybrIK seed directions. The y-axis shows the error of their circular-median direction against COCO. Dashed lines mark the 15° agreement and 45° error thresholds.',
    'Jeder Punkt steht für einen Knochen. Auf der x-Achse steht der Winkel zwischen den HybrIK-Rohrichtungen beider Seeds, auf der y-Achse der Fehler der zirkulären Medianrichtung gegenüber COCO. Gestrichelte Linien markieren die Schwellen von 15° für die Übereinstimmung und 45° für den Fehler.'
  ],
  chartY: ['圆中位方向误差', 'Circular-median direction error', 'Fehler der zirkulären Medianrichtung'],
  mode: ['众数', 'mode', 'Modus'],
  hypothesis: ['全部候选', 'all hypotheses', 'alle Hypothesen'],
  single: ['单 seed', 'single seed', 'ein Seed'],
  circular_median_2: ['两 seed 圆中位', 'two-seed circular median', 'zirkulärer Median aus zwei Seeds'],
  best_of_2: ['两 seed 真值选优', 'best of two by ground truth', 'bester von zwei Seeds nach Referenz'],
  best_of_n_pose: ['整姿真值选优', 'best whole pose by ground truth', 'beste Gesamtpose nach Referenz'],
  best_of_n_per_bone: ['逐骨真值选优', 'best per bone by ground truth', 'bester Kandidat je Knochen nach Referenz'],
  always_input: ['总用 input', 'Always use input', 'Immer input'],
  always_b0_final: ['总用 b0_final（单 seed）', 'Always use b0_final (single seed)', 'Immer b0_final (ein Seed)'],
  b0_circular_median_2: ['取 b0_final 两 seed 圆中位', 'Use the b0_final two-seed circular median', 'Zirkulärer Median beider b0_final-Seeds'],
  b0_if_agree_else_input: ['夹角 <15° 用 b0_final 圆中位，否则用 input', 'Use the b0_final circular median if gap <15°, otherwise input', 'Bei Seed-Winkel <15° zirkulären Median von b0_final verwenden, sonst input'],
  mean_input_and_b0: ['取 input 和单 seed b0_final 的平均方向', 'Average input and single-seed b0_final directions', 'Richtungen aus input und einem b0_final-Seed mitteln'],
  csv: ['数据表（CSV）', 'Data table (CSV)', 'Datentabelle (CSV)'],
  dispersionCsv: ['离散度相关性（CSV）', 'Dispersion correlations (CSV)', 'Korrelationen der Streuung (CSV)'],
  pointsCsv: ['逐骨散点数据（CSV）', 'Bone-level scatter data (CSV)', 'Streudiagrammdaten je Knochen (CSV)'],
  ruleTitle: ['NRDF 老师选择规则', 'Rules for choosing NRDF teachers', 'Auswahlregeln für NRDF-Teacher'],
  rule: ['规则', 'Rule', 'Regel'],
  leftTitle: ['左右对调核查', 'Left–right swap audit', 'Prüfung auf Links-rechts-Vertauschungen'],
  leftMethod: [
    '将预测的同类左右关节标签互换，保留所有坐标和原 COCO 目标，重算近端、远端两段骨的方向误差。每个实例以两段误差的平均值衡量改善，严格下降 >30° 记一次。假设全集另列至少一个候选达标的实例数及达标候选数。',
    'We swap corresponding left and right joint labels in the predictions, preserving coordinates and the original COCO targets. For each instance we recompute both direction errors and flag a drop of strictly more than 30° in their mean. For the full hypothesis sets we give both the number of instances with any qualifying candidate and the number of qualifying candidates.',
    'Die entsprechenden Links-rechts-Gelenklabels der Vorhersage werden vertauscht. Koordinaten und COCO-Ziele bleiben dabei fest. Pro Instanz werden beide Richtungsfehler neu berechnet. Eine Abnahme ihres Mittels um strikt mehr als 30° wird gezählt. Bei vollständigen Hypothesensätzen werden Instanzen mit mindestens einem Treffer und die einzelnen Treffer angegeben.'
  ],
  leftFindings: [
    '各来源的实例数先去重。逐预测核对两侧各三个关节到标注位置的平均距离。16 例中，所有带关节坐标的达标输出对调后至少有一侧的位置匹配变差。case_011 的交叉腿中，HuMR 第 4 个候选对调后两侧平均距离缩短约 3 px 和 30 px。遮挡图不足以确认是标签对调还是交叉腿重建偏差。',
    'We deduplicated instances across sources and checked the mean distance to the annotated positions of the three joints on each side. In 16 instances every qualifying prediction with exported coordinates matches the annotation worse on at least one side after the swap. For the crossed legs in case_011, swapping HuMR’s fourth hypothesis reduces the two sides’ mean position errors by about 3 px and 30 px. The masked image leaves both a label swap and a crossed-leg reconstruction error plausible.',
    'Instanzen mit Treffern aus mehreren Quellen wurden nur einmal gezählt. Geprüft wurde der mittlere Abstand der drei Gelenke je Seite zu ihren annotierten Positionen. Bei 16 Instanzen verschlechtert jede Vorhersage mit gespeicherten Koordinaten, die die Schwelle erfüllt, nach dem Tausch auf mindestens einer Seite die Positionsübereinstimmung. Bei den gekreuzten Beinen in case_011 sinkt der mittlere Positionsfehler der vierten HuMR-Hypothese durch den Tausch um etwa 3 px auf einer und 30 px auf der anderen Seite. Das maskierte Bild lässt sowohl einen Labeltausch als auch einen Rekonstruktionsfehler zu.'
  ],
  leftReviewNote: [
    'COCO 左右标注核查基于下载批次里的标注投影和可见的图像证据，算出的角度改善不能独立证实原图标注错误。',
    'The check of COCO laterality uses the projected annotations and visible image evidence in the downloaded batch. An angular improvement alone cannot establish an error in the original annotation.',
    'Die Prüfung der COCO-Seitenzuordnung beruht auf den projizierten Annotationen und den sichtbaren Bildhinweisen des heruntergeladenen Batches. Eine Winkelverbesserung allein belegt keinen Fehler in der ursprünglichen Annotation.'
  ],
  leftReviewCaption: [
    'case_011 的交叉腿核查。三栏为 COCO、HuMR 第 4 个假设和同一个假设交换左右标签。青色表示解剖学左腿，橙色表示右腿。',
    'Crossed-leg review for case_011. The three panels show COCO, HuMR hypothesis 4 and the same hypothesis after a label swap. Teal is the anatomical left leg and orange is the right leg.',
    'Prüfung der gekreuzten Beine in case_011. Die drei Felder zeigen COCO, HuMR-Hypothese 4 und dieselbe Hypothese nach dem Labeltausch. Türkis steht für das anatomisch linke, Orange für das rechte Bein.'
  ],
  instanceCount: ['实例 >30°', 'Instances >30°', 'Instanzen >30°'],
  hypothesisCount: ['候选 >30°', 'Hypotheses >30°', 'Hypothesen >30°'],
  auditLink: ['逐样本对调误差 CSV', 'Swap errors by instance and hypothesis (CSV)', 'Vertauschungsfehler je Instanz und Hypothese (CSV)'],
  examplesTitle: ['代表图', 'Representative cases', 'Beispielbilder'],
  openImage: ['查看原图', 'Open full-size image', 'Bild in Originalgröße öffnen'],
  case030: [
    'case_030。b0_final 两个 seed 的左上臂方向误差都不到 1°。DPoser-X 和 HuMR 把目标左臂伸向框外。对调把 DPoser-X 众数的两段平均角误差从 111.9° 降到 28.2°，但原侧肩部位置更符合标注。HuMR 众数对调后误差由 34.0° 升至 51.7°。两个输出均符合补全错位。',
    'case_030. Both b0_final seeds estimate the left upper-arm direction within 1°. DPoser-X and HuMR extend the target left arm outside the mask. Swapping brings the DPoser-X mode’s two-bone mean error from 111.9° to 28.2°, but the shoulders match the annotation better on their original sides. Swapping the HuMR mode raises its error from 34.0° to 51.7°. Both completions misplace the target arm.',
    'case_030. Beide b0_final-Seeds liegen bei der Richtung des linken Oberarms unter 1° Fehler. DPoser-X und HuMR führen den linken Zielarm aus der Maske heraus. Der Tausch senkt den mittleren Zweiknochenfehler des DPoser-X-Modus von 111,9° auf 28,2°. Die Schultern stimmen in ihrer ursprünglichen Zuordnung besser mit der Annotation überein. Beim HuMR-Modus erhöht sich der Fehler durch den Tausch von 34,0° auf 51,7°. Beide Ergänzungen platzieren den Zielarm falsch.'
  ],
  case015: ['case_015。两 seed 几乎一致，圆中位误差 1.1°。', 'case_015. The two seeds nearly agree and the circular-median error is 1.1°.', 'case_015. Beide Seeds stimmen fast überein. Der Fehler der zirkulären Medianrichtung beträgt 1,1°.'],
  case011: ['case_011。夹角 13.8°，但圆中位误差 53.4°。', 'case_011. The seed gap is 13.8° and the circular-median error is 53.4°.', 'case_011. Der Seed-Winkel beträgt 13,8°, der Fehler der zirkulären Medianrichtung 53,4°.'],
  case012: ['case_012。两 seed 相差 110.8°，圆中位误差仍只有 5.4°。', 'case_012. The seeds differ by 110.8° and the circular-median error is 5.4°.', 'case_012. Die Seeds unterscheiden sich um 110,8°. Der Fehler der zirkulären Medianrichtung beträgt 5,4°.'],
  case035: ['case_035。两 seed 都严重读错同一段前臂，圆中位误差 95.2°。', 'case_035. Both seeds give large errors on the same forearm. The circular-median error is 95.2°.', 'case_035. Beide Seeds haben am selben Unterarm große Fehler. Der Fehler der zirkulären Medianrichtung beträgt 95,2°.']
};
