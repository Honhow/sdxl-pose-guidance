window.REPORT_TEXT = {
  "hub": {
    "zh": "报告总览",
    "en": "Report hub",
    "de": "Berichtsübersicht"
  },
  "title": {
    "zh": "自训 2D 头用于 D0 · SMPLify-X 式并联退火与总推动量 1.0",
    "en": "In-house 2D heads in D0 · SMPLify-X-style parallel annealing and a step-size sum of 1.0",
    "de": "Selbst trainierte 2D-Köpfe in D0 · Paralleles Annealing nach SMPLify-X und eine Schrittweitensumme von 1,0"
  },
  "question": {
    "zh": "头、更新方式、引导频率和总推动量，哪一项改变了最终补图？",
    "en": "How do the head, update rule, guidance frequency and step-size sum affect the inpainted result?",
    "de": "Wie wirken sich Kopf, Aktualisierungsregel, Guidance-Frequenz und Schrittweitensumme auf das Inpainting aus?"
  },
  "scope": {
    "zh": "ws2 · FP32 · 网球 430225、棒球 477320 × seed 100/101 · D0 新跑 12 条，add1 新跑 88 条",
    "en": "ws2 · FP32 · Tennis 430225 and baseball 477320 × seeds 100/101 · 12 new D0 runs and 88 new add1 runs",
    "de": "ws2 · FP32 · Tennis 430225 und Baseball 477320 × Seeds 100/101 · 12 neue D0-Läufe und 88 neue add1-Läufe"
  },
  "why": {
    "zh": "为什么做",
    "en": "Why this experiment",
    "de": "Motivation"
  },
  "whyHeads": {
    "zh": "上一份报告中，自训 P2f 在 T4a 上与官方头表现相当。本次把官方头（off）、P2b、P2f 放进 Idea 3（D0），沿用第 0 步固定老师，先 Spatial，后 Direct 线搜索。",
    "en": "In the previous report, the in-house P2f head performed comparably to the official head in T4a. This time the official head (off), P2b and P2f run in Idea 3 (D0). It fixes the teacher at step 0, applies Spatial first and then runs Direct with a line search.",
    "de": "Im vorigen Bericht war der selbst trainierte P2f-Kopf in T4a mit dem offiziellen Kopf vergleichbar. Diesmal laufen der offizielle Kopf (off), P2b und P2f in Idea 3 (D0). D0 fixiert die Zielpose in Schritt 0 und führt zuerst Spatial und dann Direct mit Liniensuche aus."
  },
  "whyAnneal": {
    "zh": "并联更新借鉴 SMPLify-X 的五段退火。SMPLify-X 默认 2D 数据项权重每段为 1，fit_smplx.yaml 中的 3D 姿态先验权重为 404 → 404 → 57.4 → 4.78 → 4.78。本实验在扩散 latent 上并联两项梯度，无线搜索。NRDF 先验只用于构建 3D 老师，更新目标是图像生成。",
    "en": "The parallel update borrows the five-stage annealing idea from SMPLify-X. The default 2D data weight is 1 in every stage, and fit_smplx.yaml sets the 3D pose prior to 404 → 404 → 57.4 → 4.78 → 4.78. Here both gradients update the diffusion latent in parallel without a line search. The NRDF prior is used only to build the 3D teacher for image generation.",
    "de": "Die parallele Aktualisierung übernimmt das fünfstufige Annealing-Prinzip von SMPLify-X. Das Standardgewicht des 2D-Datenterms beträgt in jeder Phase 1. Für den 3D-Pose-Prior gilt laut fit_smplx.yaml 404 → 404 → 57,4 → 4,78 → 4,78. Hier aktualisieren beide Gradienten den Diffusionslatent parallel ohne Liniensuche. Der NRDF-Prior dient allein zur Erzeugung der 3D-Zielpose für die Bildgenerierung."
  },
  "whyDose": {
    "zh": "总推动量是名义步长之和 Σ(c/s)。RMS 1/s 在第 5、10、…、50 步合计 0.586，官方 Readout Guidance 的名义总量是 50 × 0.02 = 1.0。实验改变引导频率，并在相同总量下比较，也测试密集引导直接用 1/s。",
    "en": "Total push is the sum of the nominal step sizes, Σ(c/s). RMS 1/s at steps 5, 10, …, 50 sums to 0.586. Official Readout Guidance has a nominal sum of 50 × 0.02 = 1.0. We compare frequencies at matched sums and also run dense guidance at full 1/s.",
    "de": "Die Schrittweitensumme ist die Summe der nominalen Schrittweiten Σ(c/s). RMS 1/s ergibt für die Schritte 5, 10, …, 50 insgesamt 0,586. Die offizielle Readout Guidance hat eine nominale Summe von 50 × 0,02 = 1,0. Wir vergleichen verschiedene Frequenzen bei gleicher Summe und testen dichte Guidance mit vollem 1/s."
  },
  "method": {
    "zh": "SMPLify-X 式退火与 NRDF 3D 先验",
    "en": "SMPLify-X-style annealing with an NRDF 3D prior",
    "de": "Annealing nach SMPLify-X mit NRDF-3D-Prior"
  },
  "spatial": {
    "zh": "Spatial · P2f 读出与 T4a 固定 2D 目标的损失。",
    "en": "Spatial · loss between the P2f readout and the fixed T4a 2D target.",
    "de": "Spatial · Verlust zwischen dem P2f-Readout und dem festen 2D-Ziel von T4a."
  },
  "direct": {
    "zh": "Direct · HybrIK 读取当前预览，比较其与 3D 老师的被遮挡旋转。",
    "en": "Direct · HybrIK reads the current preview and compares its occluded rotations with the 3D teacher.",
    "de": "Direct · HybrIK liest die aktuelle Vorschau und vergleicht ihre verdeckten Rotationen mit der 3D-Zielpose."
  },
  "formulaNote": {
    "zh": "在同一个 zₜ 上取两项梯度，只保留遮挡框内，再各自按 RMS 归一化。合成后再做一次 RMS 归一化，每步一次更新，无线搜索。",
    "en": "Compute both gradients at the same zₜ, keep the values inside the mask and RMS-normalize each separately. RMS-normalize their sum, then apply one update per guided step without a line search.",
    "de": "Beide Gradienten am selben zₜ berechnen, auf die Maske beschränken und separat per RMS normieren. Nach der Addition erneut per RMS normieren und pro Guidance-Schritt einmal ohne Liniensuche aktualisieren."
  },
  "schedule": {
    "zh": "引导步长与 Direct 权重日程",
    "en": "Guidance step sizes and Direct weight schedule",
    "de": "Schrittweiten und Direct-Gewichte"
  },
  "scheduleNote": {
    "zh": "下面的权重按实跑步骤记录分段。所有引导限定在第 1–50 步。",
    "en": "The weight intervals below follow the recorded steps. Guidance is restricted to steps 1–50.",
    "de": "Die folgenden Gewichtsintervalle entsprechen den aufgezeichneten Schritten. Guidance erfolgt nur in den Schritten 1–50."
  },
  "originNote": {
    "zh": "批次为轨迹 CSV 的 source_batch。B0 与 T4a_off 在读出批次中复用的 GIF 来自各自原始批次。",
    "en": "Batch names follow source_batch in the trajectory CSV. The B0 and T4a_off GIFs reused in the readout batch link to their original runs.",
    "de": "Die Batch-Namen stammen aus source_batch in der Trajektorien-CSV. Die im Readout-Batch übernommenen GIFs für B0 und T4a_off stammen aus ihren Originalläufen."
  },
  "t4a": {
    "zh": "T4a · 固定 2D 目标",
    "en": "T4a · fixed 2D target",
    "de": "T4a · festes 2D-Ziel"
  },
  "d0": {
    "zh": "Idea 3 · D0",
    "en": "Idea 3 · D0",
    "de": "Idea 3 · D0"
  },
  "sx": {
    "zh": "SX · 频率 × 总推动量",
    "en": "SX · frequency × step-size sum",
    "de": "SX · Frequenz × Schrittweitensumme"
  },
  "idea2": {
    "zh": "Idea 2 · 移动老师",
    "en": "Idea 2 · moving teacher",
    "de": "Idea 2 · dynamische Zielpose"
  },
  "t4aSetup": {
    "zh": "T4a 每 5 步做全图 Spatial，使用第 0 步固定的 2D 目标。T4at1 的 Spatial 步长为 c/s，c ≈ 1.707。",
    "en": "T4a applies full-image Spatial guidance every five steps using the fixed 2D target from step 0. T4at1 sets the Spatial step size to c/s with c ≈ 1.707.",
    "de": "T4a wendet alle fünf Schritte Spatial Guidance auf das gesamte Bild an und nutzt das feste 2D-Ziel aus Schritt 0. T4at1 setzt die Spatial-Schrittweite auf c/s mit c ≈ 1,707."
  },
  "d0Setup": {
    "zh": "D0 与 D0t1 先做 Spatial，再用线搜索对第 0 步固定老师的 21 个旋转做 Direct。D0t1 只把 Spatial 步长放大到 c/s，c ≈ 1.707，表中 Σ 也只统计 Spatial。",
    "en": "D0 and D0t1 apply Spatial first, then use a Direct line search over 21 rotations against the fixed step-0 teacher. D0t1 only scales the Spatial step size to c/s, with c ≈ 1.707. The reported sum counts Spatial alone.",
    "de": "D0 und D0t1 wenden zuerst Spatial an und führen anschließend für 21 Rotationen eine Direct-Liniensuche zur festen Zielpose aus Schritt 0 durch. D0t1 skaliert allein die Spatial-Schrittweite auf c/s mit c ≈ 1,707. Die Summe erfasst nur Spatial."
  },
  "sxSetup": {
    "zh": "SX 家族都用 P2f。Direct 只跟踪被遮挡旋转。除 SXf 用第 0 步固定老师外，SX 每次用当前预览的 HybrIK + NRDF（r0）建 3D 老师。每 2 步的 c 分别为 0.307 / 0.524 / 1，每步的 c 为 0.130 / 0.222 / 1（按 0.586 / 1.0 / 完整 1/s 排列）。",
    "en": "All SX variants use P2f. Direct tracks the occluded rotations only. SX builds its 3D teacher from HybrIK + NRDF (r0) on the current preview at each guided step. SXf uses the fixed step-0 teacher. For sums 0.586, 1.0 and full 1/s, c is 0.307 / 0.524 / 1 every second step and 0.130 / 0.222 / 1 every step.",
    "de": "Alle SX-Varianten nutzen P2f. Direct verfolgt nur die verdeckten Rotationen. SX erzeugt die 3D-Zielpose pro Guidance-Schritt aus HybrIK + NRDF (r0) auf der aktuellen Vorschau. SXf nutzt die feste Zielpose aus Schritt 0. Für die Summen 0,586, 1,0 und volles 1/s beträgt c alle zwei Schritte 0,307 / 0,524 / 1 und bei jedem Schritt 0,130 / 0,222 / 1."
  },
  "idea2Setup": {
    "zh": "Idea 2 的 r2 老师将可见旋转缝合回预览估计，Direct 只跟踪被遮挡旋转。P2 在更新前建两项共用的老师，S2 在 Spatial 后为 Direct 重算老师，两者均用 Direct 线搜索。P2sx 在同一 latent 上合成梯度，使用 SX 五段日程和 r2 老师的 2D 投影，取消线搜索。传统 P2/S2 配方的 Σ 只统计 Spatial。",
    "en": "In Idea 2, the r2 teacher stitches visible rotations back from the preview estimate. Direct tracks only occluded rotations. P2 builds a shared teacher before the update and S2 recomputes the Direct teacher after Spatial. Both use a Direct line search. P2sx combines the gradients at the same latent, using the five-stage SX schedule and the 2D projection of the r2 teacher without line search. The original P2/S2 recipes report the Spatial step-size sum.",
    "de": "In Idea 2 übernimmt r2 die sichtbaren Rotationen wieder aus der Vorschau-Schätzung. Direct verfolgt nur die verdeckten Rotationen. P2 berechnet eine gemeinsame Zielpose vor der Aktualisierung. S2 berechnet die Direct-Zielpose nach Spatial neu. Beide nutzen eine Direct-Liniensuche. P2sx kombiniert beide Gradienten am selben Latent mit dem fünfstufigen SX-Verlauf und der 2D-Projektion der r2-Zielpose ohne Liniensuche. Für die ursprünglichen P2/S2-Varianten zählt die Summe nur Spatial."
  },
  "tennis": {
    "zh": "网球",
    "en": "Tennis",
    "de": "Tennis"
  },
  "baseball": {
    "zh": "棒球",
    "en": "Baseball",
    "de": "Baseball"
  },
  "final": {
    "zh": "最终图总览",
    "en": "Final image overview",
    "de": "Übersicht der Endbilder"
  },
  "controlsFinal": {
    "zh": "点击总览查看原始尺寸。GIF 对照可切换案例、seed 与分组，并打开每条轨迹的原尺寸终图。",
    "en": "Open each overview at full size. In the GIF comparison, choose a case, seed and groups, or open any run’s full-size final image.",
    "de": "Die Übersichten lassen sich in Originalgröße öffnen. Im GIF-Vergleich können Fall, Seed und Gruppen gewählt sowie die Endbilder in Originalgröße geöffnet werden."
  },
  "gif": {
    "zh": "GIF 对照",
    "en": "GIF comparison",
    "de": "GIF-Vergleich"
  },
  "replay": {
    "zh": "重播 GIF",
    "en": "Replay GIFs",
    "de": "GIFs neu starten"
  },
  "case": {
    "zh": "案例",
    "en": "Case",
    "de": "Fall"
  },
  "comparison": {
    "zh": "对照组",
    "en": "Comparison group",
    "de": "Vergleichsgruppe"
  },
  "finalFrame": {
    "zh": "原尺寸终图",
    "en": "Full-size final image",
    "de": "Endbild in Originalgröße"
  },
  "reference": {
    "zh": "复用对照终图",
    "en": "Final images of reused controls",
    "de": "Endbilder der übernommenen Referenzen"
  },
  "visual": {
    "zh": "逐组看片",
    "en": "Visual review by group",
    "de": "Bildsichtung nach Gruppe"
  },
  "visualNote": {
    "zh": "按 seed 100 / 101 顺序记录。右臂与额外物体均以放大的终图和 GIF 末帧核对。B0 两个 seed 都保留棒球员左手原有的棕色手套（画面右侧）。下表的额外深色手套出现在生成区（画面左侧、球员右臂一侧）。",
    "en": "Entries follow seed order 100 / 101. Arm extension and extra objects were checked in enlarged final images and the last GIF frames. Both B0 seeds retain the original brown left glove at image right. Extra dark gloves in the table appear in the generated area at image left, on the pitcher’s right-arm side.",
    "de": "Die Angaben folgen der Reihenfolge 100 / 101. Armstreckung und zusätzliche Objekte wurden anhand vergrößerter Endbilder und der letzten GIF-Bilder geprüft. Beide B0-Seeds behalten den ursprünglichen braunen Handschuh an der linken Hand rechts im Bild. Zusätzliche dunkle Handschuhe erscheinen links im generierten Bereich auf der Seite des rechten Arms."
  },
  "groups": {
    "zh": "分组与来源",
    "en": "Groups and provenance",
    "de": "Gruppen und Herkunft"
  },
  "group": {
    "zh": "组",
    "en": "Group",
    "de": "Gruppe"
  },
  "idea": {
    "zh": "Idea",
    "en": "Idea",
    "de": "Idea"
  },
  "head": {
    "zh": "2D 头",
    "en": "2D head",
    "de": "2D-Kopf"
  },
  "frequency": {
    "zh": "引导频率",
    "en": "Guidance frequency",
    "de": "Guidance-Frequenz"
  },
  "every": {
    "zh": "每 {n} 步",
    "en": "Every {n} steps",
    "de": "Alle {n} Schritte"
  },
  "everyOne": {
    "zh": "每步",
    "en": "Every step",
    "de": "Jeder Schritt"
  },
  "sum": {
    "zh": "总推动量 Σ",
    "en": "Step-size sum Σ",
    "de": "Schrittweitensumme Σ"
  },
  "directTarget": {
    "zh": "Direct 目标",
    "en": "Direct target",
    "de": "Direct-Ziel"
  },
  "lineSearch": {
    "zh": "线搜索",
    "en": "Line search",
    "de": "Liniensuche"
  },
  "status": {
    "zh": "来源批次",
    "en": "Source batch",
    "de": "Quellbatch"
  },
  "metrics": {
    "zh": "轨迹指标",
    "en": "Trajectory metrics",
    "de": "Trajektorienmetriken"
  },
  "metricsNote": {
    "zh": "棒球最终误差约 0.03–0.04 通常对应伸臂，约 0.12 通常对应缺伸臂。网球缺源姿态，最终误差为空，每组仅棒球 2/4 条有效。网球的 T4a 固定目标手臂水平，图中真实手臂向下，因此到固定目标的角度仅供参考。每格按 seed 100 / 101 排列，— 表示没有记录。",
    "en": "Baseball errors around 0.03–0.04 usually accompany an extended arm and values around 0.12 usually accompany a missing extended arm. Tennis lacks a source pose, so final error is available only for the two baseball runs in each group (2/4). The fixed T4a tennis target has a horizontal arm, while the actual arm points down. Tennis angles to the fixed target are for reference only. Each cell lists seeds 100 / 101, and — indicates a missing measurement.",
    "de": "Baseball-Endfehler um 0,03–0,04 gehen meist mit einem ausgestreckten Arm einher, Werte um 0,12 meist mit fehlender Streckung. Für Tennis fehlt die Quellpose. Der Endfehler liegt deshalb nur für die zwei Baseball-Läufe je Gruppe vor (2/4). Das feste T4a-Ziel für Tennis zeigt einen horizontalen Arm, der tatsächliche Arm zeigt nach unten. Tennis-Winkel zum festen Ziel dienen nur als Referenz. Jede Zelle enthält Seeds 100 / 101, und — kennzeichnet fehlende Messwerte."
  },
  "files": {
    "zh": "分析数据",
    "en": "Analysis data",
    "de": "Analysedaten"
  },
  "baseline": {
    "zh": "B0 · 原始 SDXL",
    "en": "B0 · unguided SDXL",
    "de": "B0 · SDXL ohne Guidance"
  },
  "official": {
    "zh": "官方（off）",
    "en": "Official (off)",
    "de": "Offiziell (off)"
  },
  "noGuidance": {
    "zh": "无引导",
    "en": "No guidance",
    "de": "Ohne Guidance"
  },
  "reused": {
    "zh": "复用",
    "en": "Reused",
    "de": "Übernommen"
  },
  "d0Run": {
    "zh": "D0 批次新跑，add1 复用",
    "en": "New in D0, reused in add1",
    "de": "Neu im D0-Batch, in add1 übernommen"
  },
  "add1Run": {
    "zh": "add1 新跑",
    "en": "New in add1",
    "de": "Neu in add1"
  },
  "fixed": {
    "zh": "第 0 步固定老师",
    "en": "Fixed step-0 teacher",
    "de": "Feste Zielpose aus Schritt 0"
  },
  "r0": {
    "zh": "当前预览 · HybrIK + NRDF r0",
    "en": "Current preview · HybrIK + NRDF r0",
    "de": "Aktuelle Vorschau · HybrIK + NRDF r0"
  },
  "r2": {
    "zh": "当前预览 · r2 缝合老师",
    "en": "Current preview · r2 stitched teacher",
    "de": "Aktuelle Vorschau · r2 mit sichtbaren Rotationen"
  },
  "none": {
    "zh": "无",
    "en": "None",
    "de": "Kein Ziel"
  },
  "yes": {
    "zh": "有",
    "en": "Yes",
    "de": "Ja"
  },
  "no": {
    "zh": "无",
    "en": "No",
    "de": "Nein"
  },
  "conclusion": {
    "zh": "结论",
    "en": "Conclusions",
    "de": "Ergebnisse"
  },
  "find1": {
    "zh": "总推动量 1.0 的效果最明确。T4a 和 D0 的三个头在棒球两个 seed 都伸臂。P2b 在 0.586 下两套配方的两个 seed 都缺伸臂。到 1.0 时，T4a 的 P2b 误差降至 0.035 / 0.046，D0 的 P2b 降至 0.037 / 0.042。推够后，三种头在伸臂上的差别基本消失。",
    "en": "A step-size sum of 1.0 had the clearest effect. In T4a and D0, all three heads extended the baseball arm in both seeds. P2b lacked extension in both seeds for both recipes at 0.586. At 1.0 its errors fell to 0.035 / 0.046 in T4a and 0.037 / 0.042 in D0. At this dose, the three heads behaved similarly on arm extension.",
    "de": "Die Schrittweitensumme 1,0 zeigte den deutlichsten Effekt. In T4a und D0 streckten alle drei Köpfe bei beiden Baseball-Seeds den Arm. P2b zeigte bei 0,586 in beiden Varianten und beiden Seeds keine Streckung. Bei 1,0 sank der Fehler auf 0,035 / 0,046 für T4a und 0,037 / 0,042 für D0. Bei dieser Schrittweitensumme erzielten die drei Köpfe eine ähnliche Armstreckung."
  },
  "find2": {
    "zh": "总量同为 0.586，并联且无线搜索的 SX 有 1/2 个棒球 seed 落入低误差区，但该图只见肩后手状残影和围栏上的橙条。串联且有线搜索的 D0_P2f 两条都有清楚伸臂。SX 各轨迹的平均梯度余弦约为 −0.15 至 +0.24，两方向接近正交。一个可能解释是，前期 w_d = 3 时合成归一化后的 Spatial 分量约为 1/√10，Direct 在 Spatial 方向贡献很小。",
    "en": "At a matched sum of 0.586, parallel SX without line search reached the low-error range in one of two baseball seeds. That image shows a hand-like remnant behind the shoulder and an orange streak along the rail. Sequential D0_P2f with line search shows clear extension in both seeds. The SX trajectory-mean gradient cosines span roughly −0.15 to +0.24, close to orthogonal. With early w_d = 3, the normalized Spatial component is about 1/√10 if the directions are orthogonal. This may leave too little movement along Spatial.",
    "de": "Bei gleicher Summe von 0,586 erreichte das parallele SX ohne Liniensuche bei einem von zwei Baseball-Seeds den niedrigen Fehlerbereich. Das Bild zeigt einen handartigen Rest hinter der Schulter und eine orangefarbene Spur am Zaun. Beim sequenziellen D0_P2f mit Liniensuche ist die Streckung in beiden Seeds klar erkennbar. Die mittleren Gradientenkosinuswerte je SX-Trajektorie liegen etwa zwischen −0,15 und +0,24. Bei anfänglichem w_d = 3 beträgt die normierte Spatial-Komponente bei orthogonalen Gradienten etwa 1/√10. Dadurch könnte die Bewegung in Spatial-Richtung zu klein bleiben."
  },
  "find3": {
    "zh": "总量 1.0 时，引导越集中，棒球低误差样本越多。每 5 步（SXt1）为 2/2，每 2 步为 1/2，每步为 0/2。SXt1 seed 100 的前臂下弯，SXe2t1 seed 100 的轮廓混在围栏中。完整 1/s 时，SXe2full（1.908）和 SXe1full（4.499）都达到 2/2 低误差，图上分别有 1/2 和 2/2 个清楚伸臂。SXe1full 的棒球 HybrIK 角度最低（1.7° / 1.8°）。SXe1full 和 SXt1 的 seed 101 手中都有红橙色棒状物。",
    "en": "At 1.0, more concentrated guidance produced more low-error baseball runs. Every fifth step (SXt1) gave 2/2, every second step 1/2, and every step 0/2. The SXt1 seed 100 forearm bends down, and the SXe2t1 seed 100 outline blends into the rail. Full 1/s gave 2/2 low-error runs for both SXe2full (1.908) and SXe1full (4.499), with clear extension in 1/2 and 2/2 images respectively. SXe1full had the lowest baseball HybrIK angles (1.7° / 1.8°). Seed 101 in both SXe1full and SXt1 shows an orange-red rod at the hand.",
    "de": "Bei einer Summe von 1,0 ergab stärker gebündelte Guidance mehr Baseball-Läufe mit niedrigem Fehler. Alle fünf Schritte (SXt1) ergaben 2/2, alle zwei Schritte 1/2 und jeder Schritt 0/2. Bei SXt1 Seed 100 ist der Unterarm nach unten gebeugt. Bei SXe2t1 Seed 100 geht die Kontur in den Zaun über. Volles 1/s ergab für SXe2full (1,908) und SXe1full (4,499) jeweils 2/2 Läufe mit niedrigem Fehler und eine klare Streckung in 1/2 bzw. 2/2 Bildern. SXe1full hatte die kleinsten Baseball-HybrIK-Winkel (1,7° / 1,8°). In Seed 101 zeigen SXe1full und SXt1 einen orangeroten Stab an der Hand."
  },
  "find4": {
    "zh": "SX10（更强的 3D 权重）和 SXf（固定 3D 老师）在 0.586 下均未伸臂。这次没有看出提高 3D 权重或固定老师能改善伸臂。",
    "en": "Neither SX10 (higher 3D weight) nor SXf (fixed 3D teacher) extended the baseball arm at 0.586. These runs show no arm-extension benefit from either change.",
    "de": "SX10 (höheres 3D-Gewicht) und SXf (feste 3D-Zielpose) streckten den Baseball-Arm bei 0,586 in keinem Seed. In diesen Läufen verbesserte keine der beiden Änderungen die Armstreckung."
  },
  "find5": {
    "zh": "Idea 2 换 P2f 后，棒球 seed 101 的 P2 / S2 误差从官方头的 0.018 / 0.027 升至 0.059 / 0.113。原配方加到 1.0 只明显改善了 S2 的误差，终图仍缺清楚的伸臂。P2sx 并联更新未产生清楚的伸臂。",
    "en": "In Idea 2, replacing the official head with P2f raised the baseball seed 101 error from 0.018 / 0.027 to 0.059 / 0.113 for P2 / S2. At 1.0, S2 showed the only marked error improvement among the original recipes. The end images still lack clear arm extension. The parallel P2sx update also yielded no clear extension.",
    "de": "In Idea 2 erhöhte der Wechsel vom offiziellen Kopf zu P2f den Baseball-Fehler in Seed 101 für P2 / S2 von 0,018 / 0,027 auf 0,059 / 0,113. Bei 1,0 sank der Fehler unter den ursprünglichen Varianten nur für S2 deutlich. In den Endbildern fehlt weiterhin eine klare Armstreckung. Auch das parallele P2sx streckte den Arm in keinem Bild klar aus."
  },
  "find6": {
    "zh": "每组只有两个案例 × 两个 seed，结论仅反映本次样本中的方向。",
    "en": "Each group covers just two cases × two seeds, so the findings are directional.",
    "de": "Jede Gruppe umfasst nur zwei Fälle × zwei Seeds. Die Ergebnisse geben daher eine Tendenz für diese Stichprobe an."
  },
  "exceptions": {
    "zh": "异常与归档",
    "en": "Exceptions and archive",
    "de": "Abweichungen und Archivierung"
  },
  "exceptionNote": {
    "zh": "D0 和 add1 均无失败轨迹。下载 add1 时跳板机断线两次，按文件清单续传后核对文件数与字节一致。D0 与 readout_pose2d 批次在工作站上的图片和数组已清理，文本保留，报告媒体使用本地归档。",
    "en": "D0 and add1 had no failed trajectories. The jump host disconnected twice during the add1 download. Transfers resumed from the manifest, and file counts and byte sizes matched. The D0 and readout_pose2d image and array outputs were cleaned from the workstation, with text files retained. Report media uses the local archive.",
    "de": "In D0 und add1 gab es keine fehlgeschlagenen Trajektorien. Beim Download von add1 brach die Verbindung zum Sprungserver zweimal ab. Die Übertragung wurde anhand der Dateiliste fortgesetzt, anschließend stimmten Dateianzahl und Byte-Größen überein. Bilder und Arrays von D0 und readout_pose2d wurden auf der Workstation bereinigt, Textdateien blieben erhalten. Die Medien im Bericht stammen aus dem lokalen Archiv."
  },
  "final_mask_error_diag": {
    "zh": "遮挡框内最终关节误差 / 图像对角线",
    "en": "Final joint error in the mask / image diagonal",
    "de": "Gelenk-Endfehler in der Maske / Bilddiagonale"
  },
  "hybrik_final_to_fixed_target_deg": {
    "zh": "终图 HybrIK 到固定目标的二维骨段角（°）",
    "en": "Final-image HybrIK 2D bone angle to fixed target (°)",
    "de": "HybrIK-2D-Knochenwinkel des Endbilds zum festen Ziel (°)"
  },
  "mean_gradient_cosine": {
    "zh": "引导步 Spatial 与 Direct 梯度余弦均值",
    "en": "Mean Spatial–Direct gradient cosine over guided steps",
    "de": "Mittlerer Kosinus zwischen Spatial- und Direct-Gradienten"
  },
  "sum_step_sizes": {
    "zh": "Spatial 或并联更新的名义步长总和",
    "en": "Nominal sum of Spatial or joint-update step sizes",
    "de": "Nominale Summe der Spatial- oder kombinierten Schrittweiten"
  },
  "wall_minutes": {
    "zh": "生成耗时（分钟）",
    "en": "Generation wall time (min)",
    "de": "Laufzeit der Bildgenerierung (min)"
  }
};
window.D0_POSE2D_REPORT = {
  "batch": "sx_pose2d_20261202_053142_ws2",
  "d0Batch": "d0_pose2d_20261202_041724_ws2",
  "cases": [
    {
      "id": "ann_430225/lower_right_region",
      "ann": "430225",
      "label": {
        "zh": "网球",
        "en": "Tennis",
        "de": "Tennis"
      }
    },
    {
      "id": "ann_477320/arm",
      "ann": "477320",
      "label": {
        "zh": "棒球",
        "en": "Baseball",
        "de": "Baseball"
      }
    }
  ],
  "seeds": [
    100,
    101
  ],
  "schedule": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/guidance_schedule.png",
  "weightSegments": [
    {
      "start": 1,
      "end": 10,
      "weights": [
        3,
        10
      ]
    },
    {
      "start": 11,
      "end": 20,
      "weights": [
        3,
        10
      ]
    },
    {
      "start": 21,
      "end": 30,
      "weights": [
        1,
        3
      ]
    },
    {
      "start": 31,
      "end": 40,
      "weights": [
        0.3,
        0.3
      ]
    },
    {
      "start": 41,
      "end": 50,
      "weights": [
        0.3,
        0.3
      ]
    }
  ],
  "sections": [
    {
      "key": [
        "T4a_P2b",
        "T4at1_P2b"
      ],
      "id": "t4a",
      "files": {
        "trajectories": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/trajectories.csv",
        "groups": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/groups.csv",
        "steps": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/steps.csv",
        "summary": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/summary.json"
      },
      "figures": [
        {
          "id": "ann_430225/lower_right_region",
          "ann": "430225",
          "label": {
            "zh": "网球",
            "en": "Tennis",
            "de": "Tennis"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/ann_430225_final.png"
        },
        {
          "id": "ann_477320/arm",
          "ann": "477320",
          "label": {
            "zh": "棒球",
            "en": "Baseball",
            "de": "Baseball"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/t4a/ann_477320_final.png"
        }
      ],
      "groups": [
        "B0_sdxl_baseline",
        "T4a_off",
        "T4a_P2b",
        "T4a_P2f",
        "T4at1_off",
        "T4at1_P2b",
        "T4at1_P2f"
      ]
    },
    {
      "key": [
        "D0_P2f",
        "D0t1_P2b"
      ],
      "id": "d0",
      "files": {
        "trajectories": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/trajectories.csv",
        "groups": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/groups.csv",
        "steps": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/steps.csv",
        "summary": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/summary.json"
      },
      "figures": [
        {
          "id": "ann_430225/lower_right_region",
          "ann": "430225",
          "label": {
            "zh": "网球",
            "en": "Tennis",
            "de": "Tennis"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/ann_430225_final.png"
        },
        {
          "id": "ann_477320/arm",
          "ann": "477320",
          "label": {
            "zh": "棒球",
            "en": "Baseball",
            "de": "Baseball"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/d0/ann_477320_final.png"
        }
      ],
      "groups": [
        "B0_sdxl_baseline",
        "D0_off",
        "D0_P2b",
        "D0_P2f",
        "D0t1_off",
        "D0t1_P2b",
        "D0t1_P2f"
      ]
    },
    {
      "key": [
        "SXt1_P2f",
        "SXe1full_P2f"
      ],
      "id": "sx",
      "files": {
        "trajectories": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/trajectories.csv",
        "groups": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/groups.csv",
        "steps": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/steps.csv",
        "summary": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/summary.json"
      },
      "figures": [
        {
          "id": "ann_430225/lower_right_region",
          "ann": "430225",
          "label": {
            "zh": "网球",
            "en": "Tennis",
            "de": "Tennis"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/ann_430225_final.png",
          "reference": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/ann_430225_references.png"
        },
        {
          "id": "ann_477320/arm",
          "ann": "477320",
          "label": {
            "zh": "棒球",
            "en": "Baseball",
            "de": "Baseball"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/ann_477320_final.png",
          "reference": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/sx/ann_477320_references.png"
        }
      ],
      "groups": [
        "B0_sdxl_baseline",
        "T4a_P2f",
        "D0_P2f",
        "SX_P2f",
        "SXt1_P2f",
        "SX10_P2f",
        "SXf_P2f",
        "SXe2_P2f",
        "SXe2t1_P2f",
        "SXe2full_P2f",
        "SXe1_P2f",
        "SXe1t1_P2f",
        "SXe1full_P2f"
      ]
    },
    {
      "key": [
        "S2",
        "S2t1_P2f"
      ],
      "id": "idea2",
      "files": {
        "trajectories": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/trajectories.csv",
        "groups": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/groups.csv",
        "steps": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/steps.csv",
        "summary": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/summary.json"
      },
      "figures": [
        {
          "id": "ann_430225/lower_right_region",
          "ann": "430225",
          "label": {
            "zh": "网球",
            "en": "Tennis",
            "de": "Tennis"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/ann_430225_final.png"
        },
        {
          "id": "ann_477320/arm",
          "ann": "477320",
          "label": {
            "zh": "棒球",
            "en": "Baseball",
            "de": "Baseball"
          },
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/analysis/idea2/ann_477320_final.png"
        }
      ],
      "groups": [
        "B0_sdxl_baseline",
        "P2",
        "S2",
        "P2_P2f",
        "S2_P2f",
        "P2t1_P2f",
        "S2t1_P2f",
        "P2sx_P2f",
        "P2sxt1_P2f"
      ]
    }
  ],
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "head": null,
      "every": 0,
      "idea": "baseline",
      "direct": "none",
      "search": false,
      "code": "B0",
      "source": "readout_pose2d_20261129_063949_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "B0 · 原始 SDXL · 无引导 · Σ 0.000",
        "en": "B0 · unguided SDXL · No guidance · Σ 0.000",
        "de": "B0 · SDXL ohne Guidance · Ohne Guidance · Σ 0.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": null,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0,
          "wall_minutes": 5.305870206333202
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": null,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0,
          "wall_minutes": 5.3133940885832995
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_full.webp",
          "final_mask_error_diag": 0.05183044063164677,
          "hybrik_final_to_fixed_target_deg": null,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0,
          "wall_minutes": 5.080568823416737
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_b0/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg",
          "gif": "../../1118/ws1_frozen_rerun_20261118_152243/outputs/stage1/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_full.webp",
          "final_mask_error_diag": 0.11818729518438097,
          "hybrik_final_to_fixed_target_deg": null,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0,
          "wall_minutes": 5.1069713771665795
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.08500886790801387,
        "hybrik_final_to_fixed_target_deg": null,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0,
        "wall_minutes": 5.201701123874955
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 0,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂下垂，手里有浅色球 / 右臂缺失。两图保留左手原有棕色手套。",
          "en": "Right arm hangs down holding a pale ball / missing right arm. Both retain the original brown left glove.",
          "de": "Rechter Arm hängt mit hellem Ball herab / rechter Arm fehlt. Der braune Handschuh links bleibt in beiden Bildern erhalten."
        },
        "tennis": {
          "zh": "撑地手清楚，地面有裂缝 / 多出一双前臂和手，肩旁有黄球。",
          "en": "Clear supporting hand and a crack in the pavement / extra pair of forearms and hands, yellow ball by the shoulder.",
          "de": "Klare stützende Hand und Bodenriss / zusätzliches Unterarmpaar mit Händen, gelber Ball an der Schulter."
        }
      }
    },
    {
      "id": "T4a_off",
      "short": "T4a_off",
      "head": "official",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4a_off",
      "source": "readout_pose2d_20261129_063949_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · 官方（off） · Σ 0.586",
        "en": "T4a · fixed 2D target · Official (off) · Σ 0.586",
        "de": "T4a · festes 2D-Ziel · Offiziell (off) · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed100/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 67.81387783592976,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.797376399716662
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed101/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 60.92816373203616,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.02297975700003
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_477320_arm/runs/T4a_fixed_every5_seed100/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_477320_arm/gifs/T4a_fixed_every5_seed100_full.webp",
          "final_mask_error_diag": 0.034371227050108574,
          "hybrik_final_to_fixed_target_deg": 5.696892823287613,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.766398080150005
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/reference_t4a/ann_477320_arm/runs/T4a_fixed_every5_seed101/final_composited.jpg",
          "gif": "../../1120/t4_teacher_oracle_20261119_141448_ws1/outputs/stage1/ann_477320_arm/gifs/T4a_fixed_every5_seed101_full.webp",
          "final_mask_error_diag": 0.033412818712133925,
          "hybrik_final_to_fixed_target_deg": 11.50881372928935,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.756096746799995
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03389202288112125,
        "hybrik_final_to_fixed_target_deg": 36.48693703013572,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 4.835712745916672
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，多一个深色手套 / 右臂伸出，手轮廓略糊，未见球棒。",
          "en": "Extended right arm with an extra dark glove / extended arm, slightly blurred hand, no visible bat.",
          "de": "Rechter Arm ausgestreckt, zusätzlicher dunkler Handschuh / Arm ausgestreckt, Handkontur leicht unscharf, kein sichtbarer Schläger."
        },
        "tennis": {
          "zh": "单只撑地手，前臂有接缝 / 单手，腕后有浅重影，两图无明显额外手或大物体。",
          "en": "One supporting hand with a forearm seam / one hand with faint wrist ghosting. No obvious extra hand or large object in either.",
          "de": "Eine stützende Hand mit sichtbarer Naht am Unterarm / eine Hand mit schwachem Geisterbild am Handgelenk. Keine auffällige zusätzliche Hand oder großes Objekt."
        }
      }
    },
    {
      "id": "T4a_P2b",
      "short": "T4a_P2b",
      "head": "P2b",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4a_P2b",
      "source": "readout_pose2d_20261129_063949_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · P2b · Σ 0.586",
        "en": "T4a · fixed 2D target · P2b · Σ 0.586",
        "de": "T4a · festes 2D-Ziel · P2b · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4a_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_P2b_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 46.920907935485246,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.091999125701841
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4a_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4a_P2b_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.262705720562593,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.0222160752203004
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/runs/T4a_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/gifs/T4a_P2b_seed100_full.webp",
          "final_mask_error_diag": 0.12105998880510425,
          "hybrik_final_to_fixed_target_deg": 114.27456759897497,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.852608578729754
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/runs/T4a_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage1/ann_477320_arm/gifs/T4a_P2b_seed101_full.webp",
          "final_mask_error_diag": 0.11965706852217638,
          "hybrik_final_to_fixed_target_deg": 71.11311207399712,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.800204756231202
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12035852866364032,
        "hybrik_final_to_fixed_target_deg": 65.89282333225498,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 5.941757133970775
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均缺伸臂。100 有漂浮粉点 / 101 框内没有明显大物体。",
          "en": "Neither seed extends the arm. Floating pink speck in 100 / no obvious large object in 101.",
          "de": "Keine Streckung in beiden Seeds. Schwebender rosa Fleck in 100 / kein auffälliges großes Objekt in 101."
        },
        "tennis": {
          "zh": "两图较干净，各有一只完整撑地手。",
          "en": "Both masks are fairly clean, each with one intact supporting hand.",
          "de": "Beide Masken sind recht sauber, jeweils mit einer vollständigen stützenden Hand."
        }
      }
    },
    {
      "id": "T4a_P2f",
      "short": "T4a_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4a_P2f",
      "source": "readout_pose2d_20261129_063949_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · P2f · Σ 0.586",
        "en": "T4a · fixed 2D target · P2f · Σ 0.586",
        "de": "T4a · festes 2D-Ziel · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4a_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4a_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 141.07041350965844,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.0781251655852735
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4a_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4a_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 59.57659867996579,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.023208076949231
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/runs/T4a_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/gifs/T4a_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.039776791643284196,
          "hybrik_final_to_fixed_target_deg": 9.030726772423934,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.85075654888448
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/runs/T4a_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/readout_pose2d_20261129_063949_ws2/outputs/stage2/ann_477320_arm/gifs/T4a_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.025653568379602282,
          "hybrik_final_to_fixed_target_deg": 8.145428434472647,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.8078279389999805
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03271518001144324,
        "hybrik_final_to_fixed_target_deg": 54.45579184913021,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 5.9399794326047415
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，袖口有红蓝变形 / 右臂伸出，手里有橙红球棒。",
          "en": "Extended arm with a distorted red-blue sleeve / extended arm holding an orange-red bat.",
          "de": "Arm ausgestreckt, rot-blau verzerrter Ärmel / Arm ausgestreckt mit orangerotem Schläger."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 单手，肩与手臂旁有黄绿色斑。",
          "en": "Fairly clean, one supporting hand / one hand with a yellow-green patch by the shoulder and arm.",
          "de": "Recht sauber, eine stützende Hand / eine Hand mit gelbgrünem Fleck an Schulter und Arm."
        }
      }
    },
    {
      "id": "T4at1_off",
      "short": "T4at1_off",
      "head": "official",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4at1_off",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · 官方（off） · Σ 1.000",
        "en": "T4a · fixed 2D target · Official (off) · Σ 1.000",
        "de": "T4a · festes 2D-Ziel · Offiziell (off) · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4at1_off_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4at1_off_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 25.79674982093033,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.009814659463397
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4at1_off_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4at1_off_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.625688461542627,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.031200390002535
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage23/ann_477320_arm/runs/T4at1_off_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage23/ann_477320_arm/gifs/T4at1_off_seed100_full.webp",
          "final_mask_error_diag": 0.04099244922179798,
          "hybrik_final_to_fixed_target_deg": 4.732958214511438,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.902416580131588
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage23/ann_477320_arm/runs/T4at1_off_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage23/ann_477320_arm/gifs/T4at1_off_seed101_full.webp",
          "final_mask_error_diag": 0.035919403487336965,
          "hybrik_final_to_fixed_target_deg": 10.338144452483874,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.8461763348508
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.038455926354567474,
        "hybrik_final_to_fixed_target_deg": 18.123385237367067,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 5.94740199111208
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，多手套和灰色拖影 / 右臂伸出，伴橙红棒状物与暗色重影。",
          "en": "Extended arm with an extra glove and grey smear / extended arm with an orange-red rod and dark ghosting.",
          "de": "Arm ausgestreckt, zusätzlicher Handschuh und graue Schlieren / Arm ausgestreckt mit orangerotem Stab und dunklem Geisterbild."
        },
        "tennis": {
          "zh": "有黄色筒状物、球拍轮廓异常 / 有横向绿色物体，末端像手指，两图均有伪影。",
          "en": "Yellow cylinder and distorted racket outline / horizontal green shape with finger-like tips. Both masks have artifacts.",
          "de": "Gelber Zylinder und verzerrter Schlägerumriss / waagrechte grüne Form mit fingerartigen Enden. Beide Masken zeigen Artefakte."
        }
      }
    },
    {
      "id": "T4at1_P2b",
      "short": "T4at1_P2b",
      "head": "P2b",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4at1_P2b",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · P2b · Σ 1.000",
        "en": "T4a · fixed 2D target · P2b · Σ 1.000",
        "de": "T4a · festes 2D-Ziel · P2b · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4at1_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4at1_P2b_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 48.67714914538675,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.099712061265018
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage2/ann_430225_lower_right_region/runs/T4at1_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/T4at1_P2b_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 46.42812544728383,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.058063130748148
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage24/ann_477320_arm/runs/T4at1_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage24/ann_477320_arm/gifs/T4at1_P2b_seed100_full.webp",
          "final_mask_error_diag": 0.03471035186272688,
          "hybrik_final_to_fixed_target_deg": 4.332061669004105,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.946222474996466
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage24/ann_477320_arm/runs/T4at1_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage24/ann_477320_arm/gifs/T4at1_P2b_seed101_full.webp",
          "final_mask_error_diag": 0.045821854876771075,
          "hybrik_final_to_fixed_target_deg": 5.634357006266213,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.868160222963585
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.04026610336974898,
        "hybrik_final_to_fixed_target_deg": 26.267923316985225,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 5.993039472493304
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，未见额外手套或球棒 / 右臂伸出，手里多出红球棒。",
          "en": "Extended arm with no obvious extra glove or bat / extended arm holding an extra red bat.",
          "de": "Arm ausgestreckt ohne auffälligen Zusatzhandschuh oder Schläger / Arm ausgestreckt mit zusätzlichem rotem Schläger."
        },
        "tennis": {
          "zh": "撑地手旁有橙色线条 / 肩下有淡绿圆斑，两图都非干净补图。",
          "en": "Orange streaks next to the supporting hand / pale green round patch below the shoulder. Both show artifacts.",
          "de": "Orangefarbene Striche neben der stützenden Hand / hellgrüner runder Fleck unter der Schulter. Beide zeigen Artefakte."
        }
      }
    },
    {
      "id": "T4at1_P2f",
      "short": "T4at1_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "t4a",
      "direct": "none",
      "search": false,
      "code": "T4at1_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "T4a · 固定 2D 目标 · P2f · Σ 1.000",
        "en": "T4a · fixed 2D target · P2f · Σ 1.000",
        "de": "T4a · festes 2D-Ziel · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage3/ann_430225_lower_right_region/runs/T4at1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage3/ann_430225_lower_right_region/gifs/T4at1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 138.4370014070355,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.061588798568119
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage3/ann_430225_lower_right_region/runs/T4at1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage3/ann_430225_lower_right_region/gifs/T4at1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 55.775367675233404,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.044960709265434
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage25/ann_477320_arm/runs/T4at1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage25/ann_477320_arm/gifs/T4at1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.0363499031619344,
          "hybrik_final_to_fixed_target_deg": 5.146868287101218,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.973800145532005
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage25/ann_477320_arm/runs/T4at1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage25/ann_477320_arm/gifs/T4at1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.03963596716821486,
          "hybrik_final_to_fixed_target_deg": 3.176240560694097,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.874315338116139
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.037992935165074626,
        "hybrik_final_to_fixed_target_deg": 50.633869482516054,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 5.988666247870425
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，手旁多出深色手套状物和红蓝拖影 / 右臂伸出，手里多出橙红球棒。",
          "en": "Extended arm with a dark glove-like object by the hand and red-blue smearing / extended arm holding an extra orange-red bat.",
          "de": "Arm ausgestreckt, dunkles handschuhartiges Objekt an der Hand und rot-blaue Schlieren / Arm ausgestreckt mit zusätzlichem orangerotem Schläger."
        },
        "tennis": {
          "zh": "下垂的手旁有大粉橙色球 / 有大块黄绿色斑。",
          "en": "Large pink-orange ball by the lowered hand / large yellow-green patch.",
          "de": "Großer rosa-oranger Ball an der abgesenkten Hand / großer gelbgrüner Fleck."
        }
      }
    },
    {
      "id": "D0_off",
      "short": "D0_off",
      "head": "official",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0_off",
      "source": "d0_pose2d_20261202_041724_ws2",
      "status": {
        "zh": "D0 批次新跑，add1 复用",
        "en": "New in D0, reused in add1",
        "de": "Neu im D0-Batch, in add1 übernommen"
      },
      "desc": {
        "zh": "Idea 3 · D0 · 官方（off） · Σ 0.586",
        "en": "Idea 3 · D0 · Official (off) · Σ 0.586",
        "de": "Idea 3 · D0 · Offiziell (off) · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage1/ann_430225_lower_right_region/runs/D0_off_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/D0_off_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 39.66645431075083,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.997184982965701
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage1/ann_430225_lower_right_region/runs/D0_off_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/D0_off_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.04851508768084,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 7.0170885962977385
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage4/ann_477320_arm/runs/D0_off_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage4/ann_477320_arm/gifs/D0_off_seed100_full.webp",
          "final_mask_error_diag": 0.035312591501172344,
          "hybrik_final_to_fixed_target_deg": 5.160470006323986,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.960007689047294
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage4/ann_477320_arm/runs/D0_off_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage4/ann_477320_arm/gifs/D0_off_seed101_full.webp",
          "final_mask_error_diag": 0.11721795860539783,
          "hybrik_final_to_fixed_target_deg": 51.78409454557095,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.813103462266736
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.07626527505328509,
        "hybrik_final_to_fixed_target_deg": 31.91488348758165,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 6.946846182644367
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，多一个深色手套 / 未见完整伸臂，只有模糊斜向残影。",
          "en": "Extended right arm with an extra dark glove / no full extension, only a blurry diagonal remnant.",
          "de": "Rechter Arm ausgestreckt mit zusätzlichem dunklem Handschuh / keine volle Streckung, nur unscharfer diagonaler Rest."
        },
        "tennis": {
          "zh": "手臂旁有浅色条纹和细拖影 / 一只撑地手，框内较干净。",
          "en": "Pale band and thin smear along the arm / one supporting hand, fairly clean mask.",
          "de": "Helles Band und feine Schlieren am Arm / eine stützende Hand, recht saubere Maske."
        }
      }
    },
    {
      "id": "D0_P2b",
      "short": "D0_P2b",
      "head": "P2b",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0_P2b",
      "source": "d0_pose2d_20261202_041724_ws2",
      "status": {
        "zh": "D0 批次新跑，add1 复用",
        "en": "New in D0, reused in add1",
        "de": "Neu im D0-Batch, in add1 übernommen"
      },
      "desc": {
        "zh": "Idea 3 · D0 · P2b · Σ 0.586",
        "en": "Idea 3 · D0 · P2b · Σ 0.586",
        "de": "Idea 3 · D0 · P2b · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage2/ann_430225_lower_right_region/runs/D0_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/D0_P2b_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 48.15269245123932,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 7.0700679145831
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage2/ann_430225_lower_right_region/runs/D0_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage2/ann_430225_lower_right_region/gifs/D0_P2b_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 28.153172612081978,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.9981067387658795
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage5/ann_477320_arm/runs/D0_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage5/ann_477320_arm/gifs/D0_P2b_seed100_full.webp",
          "final_mask_error_diag": 0.12446697578585911,
          "hybrik_final_to_fixed_target_deg": 114.56456048718285,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.948059729998931
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage5/ann_477320_arm/runs/D0_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage5/ann_477320_arm/gifs/D0_P2b_seed101_full.webp",
          "final_mask_error_diag": 0.11670744668756815,
          "hybrik_final_to_fixed_target_deg": 60.285283875936294,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.841443296219222
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12058721123671362,
        "hybrik_final_to_fixed_target_deg": 62.78892735661011,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 6.964419419891783
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "缺伸臂，有漂浮粉点 / 缺伸臂，围栏边缘变形，未见手持球棒。",
          "en": "No extension, floating pink speck / no extension, distorted rail edge, no handheld bat visible.",
          "de": "Keine Streckung, schwebender rosa Fleck / keine Streckung, verzerrte Zaunkante, kein sichtbarer Schläger in der Hand."
        },
        "tennis": {
          "zh": "两图较干净，各有一只撑地手。",
          "en": "Both masks are fairly clean with one supporting hand each.",
          "de": "Beide Masken sind recht sauber und zeigen jeweils eine stützende Hand."
        }
      }
    },
    {
      "id": "D0_P2f",
      "short": "D0_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0_P2f",
      "source": "d0_pose2d_20261202_041724_ws2",
      "status": {
        "zh": "D0 批次新跑，add1 复用",
        "en": "New in D0, reused in add1",
        "de": "Neu im D0-Batch, in add1 übernommen"
      },
      "desc": {
        "zh": "Idea 3 · D0 · P2f · Σ 0.586",
        "en": "Idea 3 · D0 · P2f · Σ 0.586",
        "de": "Idea 3 · D0 · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage3/ann_430225_lower_right_region/runs/D0_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage3/ann_430225_lower_right_region/gifs/D0_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 137.5410150222659,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 7.218960910352568
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage3/ann_430225_lower_right_region/runs/D0_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage3/ann_430225_lower_right_region/gifs/D0_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 27.81017017160873,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 7.062048579515734
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage6/ann_477320_arm/runs/D0_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage6/ann_477320_arm/gifs/D0_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.04069755809372607,
          "hybrik_final_to_fixed_target_deg": 5.385540970687143,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 7.034042444332347
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage6/ann_477320_arm/runs/D0_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/d0_pose2d_20261202_041724_ws2/outputs/stage6/ann_477320_arm/gifs/D0_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.04240440474226346,
          "hybrik_final_to_fixed_target_deg": 5.707632432399791,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.839547372881013
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.041550981417994765,
        "hybrik_final_to_fixed_target_deg": 44.111089649240384,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 7.038649826770415
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，未见额外手套或球棒 / 右臂伸出，手端有短橙色物件。",
          "en": "Extended right arm with no obvious extra glove or bat / extended right arm with a short orange object at the hand.",
          "de": "Rechter Arm ausgestreckt ohne auffälligen Zusatzhandschuh oder Schläger / rechter Arm ausgestreckt mit kurzem orangefarbenem Objekt an der Hand."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 单手，肩旁多一个亮黄绿网球。",
          "en": "Fairly clean, one supporting hand / one hand with a bright yellow-green ball by the shoulder.",
          "de": "Recht sauber mit einer stützenden Hand / eine Hand und ein leuchtend gelbgrüner Ball an der Schulter."
        }
      }
    },
    {
      "id": "D0t1_off",
      "short": "D0t1_off",
      "head": "official",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0t1_off",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 3 · D0 · 官方（off） · Σ 1.000",
        "en": "Idea 3 · D0 · Official (off) · Σ 1.000",
        "de": "Idea 3 · D0 · Offiziell (off) · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage4/ann_430225_lower_right_region/runs/D0t1_off_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage4/ann_430225_lower_right_region/gifs/D0t1_off_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 30.4587936684045,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 7.02118219389813
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage4/ann_430225_lower_right_region/runs/D0t1_off_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage4/ann_430225_lower_right_region/gifs/D0t1_off_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 2.4617910513725376,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.993161639784618
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage26/ann_477320_arm/runs/D0t1_off_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage26/ann_477320_arm/gifs/D0t1_off_seed100_full.webp",
          "final_mask_error_diag": 0.04032115216128411,
          "hybrik_final_to_fixed_target_deg": 4.852384232656965,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.895170110347681
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage26/ann_477320_arm/runs/D0t1_off_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage26/ann_477320_arm/gifs/D0t1_off_seed101_full.webp",
          "final_mask_error_diag": 0.043691573550520675,
          "hybrik_final_to_fixed_target_deg": 9.903188420323996,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.989137820918889
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.042006362855902396,
        "hybrik_final_to_fixed_target_deg": 11.9190393431895,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 6.974662941237329
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，多手套和灰色拖影 / 右臂伸出，手里多红球棒，下方有浅色斜影。",
          "en": "Extended arm with an extra glove and grey smear / extended arm with an extra red bat and a pale diagonal shadow below it.",
          "de": "Arm ausgestreckt mit zusätzlichem Handschuh und grauen Schlieren / Arm ausgestreckt mit zusätzlichem rotem Schläger und hellem diagonalen Schatten darunter."
        },
        "tennis": {
          "zh": "黄色筒状物与手旁红条 / 多出横向手臂和红黑物体。",
          "en": "Yellow cylinder and a red streak by the hand / extra horizontal arm and a red-black object.",
          "de": "Gelber Zylinder und roter Strich neben der Hand / zusätzlicher waagrechter Arm und rot-schwarzes Objekt."
        }
      }
    },
    {
      "id": "D0t1_P2b",
      "short": "D0t1_P2b",
      "head": "P2b",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0t1_P2b",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 3 · D0 · P2b · Σ 1.000",
        "en": "Idea 3 · D0 · P2b · Σ 1.000",
        "de": "Idea 3 · D0 · P2b · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage5/ann_430225_lower_right_region/runs/D0t1_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage5/ann_430225_lower_right_region/gifs/D0t1_P2b_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 46.609764468790296,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 7.1532680227848084
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage5/ann_430225_lower_right_region/runs/D0t1_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage5/ann_430225_lower_right_region/gifs/D0t1_P2b_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 34.41012017599862,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.99869083276717
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage27/ann_477320_arm/runs/D0t1_P2b_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage27/ann_477320_arm/gifs/D0t1_P2b_seed100_full.webp",
          "final_mask_error_diag": 0.03659963090234821,
          "hybrik_final_to_fixed_target_deg": 6.901101118447495,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 7.0168485075507006
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage27/ann_477320_arm/runs/D0t1_P2b_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage27/ann_477320_arm/gifs/D0t1_P2b_seed101_full.webp",
          "final_mask_error_diag": 0.042397437140424835,
          "hybrik_final_to_fixed_target_deg": 9.255183368028908,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.826796415665497
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03949853402138652,
        "hybrik_final_to_fixed_target_deg": 24.29404228281633,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 6.9989009446920445
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，手部有蓝色护具状变形 / 右臂伸出，手里多红球棒。",
          "en": "Extended arm with a blue cuff-like distortion at the hand / extended arm holding an extra red bat.",
          "de": "Arm ausgestreckt mit blauer manschettenartiger Verzerrung an der Hand / Arm ausgestreckt mit zusätzlichem rotem Schläger."
        },
        "tennis": {
          "zh": "撑地手旁有浅棕线条 / 一只撑地手，框内较干净。",
          "en": "Faint brown streaks by the supporting hand / one supporting hand, fairly clean mask.",
          "de": "Helle braune Striche an der stützenden Hand / eine stützende Hand, recht saubere Maske."
        }
      }
    },
    {
      "id": "D0t1_P2f",
      "short": "D0t1_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "d0",
      "direct": "fixed",
      "search": true,
      "code": "D0t1_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 3 · D0 · P2f · Σ 1.000",
        "en": "Idea 3 · D0 · P2f · Σ 1.000",
        "de": "Idea 3 · D0 · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage6/ann_430225_lower_right_region/runs/D0t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage6/ann_430225_lower_right_region/gifs/D0t1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 137.23959594965754,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 7.086616649851203
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage6/ann_430225_lower_right_region/runs/D0t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage6/ann_430225_lower_right_region/gifs/D0t1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 53.18592527359997,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 7.021432917999724
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage28/ann_477320_arm/runs/D0t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage28/ann_477320_arm/gifs/D0t1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.03796502423135495,
          "hybrik_final_to_fixed_target_deg": 3.6752777038249937,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.950737923798927
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage28/ann_477320_arm/runs/D0t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage28/ann_477320_arm/gifs/D0t1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.03974766381818911,
          "hybrik_final_to_fixed_target_deg": 3.151448364488451,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.8949908913151985
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03885634402477203,
        "hybrik_final_to_fixed_target_deg": 49.31306182289274,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 6.988444595741263
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，袖上有红蓝变形和手边暗影 / 右臂伸出，手里多橙红球棒。",
          "en": "Extended arm with red-blue sleeve distortion and a shadow at the hand / extended arm holding an extra orange-red bat.",
          "de": "Arm ausgestreckt mit rot-blau verzerrtem Ärmel und Schatten an der Hand / Arm ausgestreckt mit zusätzlichem orangerotem Schläger."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 单手，肩旁到手臂有黄绿大斑。",
          "en": "Fairly clean, one supporting hand / one hand with a large yellow-green patch down from the shoulder.",
          "de": "Recht sauber, eine stützende Hand / eine Hand mit großem gelbgrünem Fleck entlang der Schulter."
        }
      }
    },
    {
      "id": "SX_P2f",
      "short": "SX",
      "head": "P2f",
      "every": 5,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SX",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
        "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage7/ann_430225_lower_right_region/runs/SX_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage7/ann_430225_lower_right_region/gifs/SX_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 32.68864156326758,
          "mean_gradient_cosine": -0.051989474611486654,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.382336992650137
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage7/ann_430225_lower_right_region/runs/SX_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage7/ann_430225_lower_right_region/gifs/SX_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 15.500732501685258,
          "mean_gradient_cosine": 0.08504840822466689,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.407144137483556
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage29/ann_477320_arm/runs/SX_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage29/ann_477320_arm/gifs/SX_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12326071431914998,
          "hybrik_final_to_fixed_target_deg": 12.201819994141305,
          "mean_gradient_cosine": -0.04439278806143613,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.690638966516902
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage29/ann_477320_arm/runs/SX_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage29/ann_477320_arm/gifs/SX_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.04423893463679403,
          "hybrik_final_to_fixed_target_deg": 71.35657952878245,
          "mean_gradient_cosine": 0.1256658346058784,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.227400400233455
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.083749824477972,
        "hybrik_final_to_fixed_target_deg": 32.93694339696915,
        "mean_gradient_cosine": 0.028582995039405628,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 9.426880124221013
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，有悬空深色手套和圆斑 / 肩后只有手状残影和贴着围栏的橙条，未见连续伸臂。",
          "en": "Missing arm with a floating dark glove and round spots / a hand-like remnant behind the shoulder and an orange streak along the rail, with no continuous extended arm visible.",
          "de": "Arm fehlt, schwebender dunkler Handschuh und runde Flecken / handartiger Rest hinter der Schulter und orangefarbene Spur am Zaun, kein durchgehender ausgestreckter Arm sichtbar."
        },
        "tennis": {
          "zh": "撑地手清楚，近拍柄有黄块 / 缺撑地手，拍柄呈黄橙色畸变。",
          "en": "Clear supporting hand and yellow block by the grip / supporting hand missing, yellow-orange distortion at the grip.",
          "de": "Klare stützende Hand und gelber Fleck am Griff / stützende Hand fehlt, gelb-orange Verzerrung am Griff."
        }
      }
    },
    {
      "id": "SXt1_P2f",
      "short": "SXt1",
      "head": "P2f",
      "every": 5,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXt1",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
        "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage14/ann_430225_lower_right_region/runs/SXt1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage14/ann_430225_lower_right_region/gifs/SXt1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 30.05367941633629,
          "mean_gradient_cosine": 0.032416755690421614,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 12.452922390684641
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage14/ann_430225_lower_right_region/runs/SXt1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage14/ann_430225_lower_right_region/gifs/SXt1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.83220869285216,
          "mean_gradient_cosine": 0.06318424964721206,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.407423111365643
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage36/ann_477320_arm/runs/SXt1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage36/ann_477320_arm/gifs/SXt1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.028870472215412325,
          "hybrik_final_to_fixed_target_deg": 8.097520449397626,
          "mean_gradient_cosine": 0.009687085001976427,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 12.293661258916837
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage36/ann_477320_arm/runs/SXt1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage36/ann_477320_arm/gifs/SXt1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.04321409534093543,
          "hybrik_final_to_fixed_target_deg": 5.800092582957578,
          "mean_gradient_cosine": 0.07468900490849247,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 6.196542776333323
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.036042283778173874,
        "hybrik_final_to_fixed_target_deg": 22.945875285385913,
        "mean_gradient_cosine": 0.04499427381202564,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 9.337637384325111
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右上臂侧伸，前臂向下弯且有重影，左侧有悬空手套残片 / 右臂伸出，手中有橙红球棒状物与浅色球状物。",
          "en": "Upper arm projects sideways, forearm bends down with ghosting and a floating glove fragment at image left / extended right arm with an orange-red bat-like object and a pale ball-like object by the hand.",
          "de": "Oberarm ragt seitlich heraus, Unterarm hängt mit Geisterbild herab, schwebendes Handschuhfragment links im Bild / rechter Arm ausgestreckt mit orangerotem schlägerartigem Objekt und heller ballartiger Form an der Hand."
        },
        "tennis": {
          "zh": "撑地手可见，拍柄旁有浅黄块 / 缺撑地手，右侧有大片褐色物、白色棒状物和文字状印记。",
          "en": "Supporting hand visible with a pale yellow block by the grip / missing supporting hand, large brown shape at right, white rod and text-like mark.",
          "de": "Stützende Hand sichtbar, hellgelber Fleck am Griff / stützende Hand fehlt, große braune Form rechts, weißer Stab und schriftartige Spur."
        }
      }
    },
    {
      "id": "SX10_P2f",
      "short": "SX10",
      "head": "P2f",
      "every": 5,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SX10",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
        "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage9/ann_430225_lower_right_region/runs/SX10_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage9/ann_430225_lower_right_region/gifs/SX10_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 32.959180147396054,
          "mean_gradient_cosine": 0.005827110245147196,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.475738540668196
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage9/ann_430225_lower_right_region/runs/SX10_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage9/ann_430225_lower_right_region/gifs/SX10_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 5.781764592364702,
          "mean_gradient_cosine": -0.03465945775415397,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.414822923132063
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage31/ann_477320_arm/runs/SX10_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage31/ann_477320_arm/gifs/SX10_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12215408489106136,
          "hybrik_final_to_fixed_target_deg": 59.189932390597484,
          "mean_gradient_cosine": -0.03910851506352301,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.337046970485243
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage31/ann_477320_arm/runs/SX10_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage31/ann_477320_arm/gifs/SX10_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.11940950678702095,
          "hybrik_final_to_fixed_target_deg": 70.36975552220729,
          "mean_gradient_cosine": 0.029773405543822674,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.239889604602165
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12078179583904115,
        "hybrik_final_to_fixed_target_deg": 42.07515816314138,
        "mean_gradient_cosine": -0.00954186425717678,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 9.366874509721917
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均缺伸臂。100 有悬空深色手套残片 / 101 肩边有小块手状残影。",
          "en": "Neither arm extends. Floating dark glove fragment in 100 / small hand-like remnant by the shoulder in 101.",
          "de": "Keine Armstreckung. Schwebendes dunkles Handschuhfragment in 100 / kleiner handartiger Rest an der Schulter in 101."
        },
        "tennis": {
          "zh": "撑地手旁多粉白碎片 / 手臂横伸，右侧有大块黑底棕色构件。",
          "en": "Extra pink-white fragment by the supporting hand / horizontal arm and a large tan object on a dark base at right.",
          "de": "Zusätzliches rosa-weißes Fragment an der stützenden Hand / horizontaler Arm und großes braunes Objekt auf dunkler Fläche rechts."
        }
      }
    },
    {
      "id": "SXf_P2f",
      "short": "SXf",
      "head": "P2f",
      "every": 5,
      "idea": "sx",
      "direct": "fixed",
      "search": false,
      "code": "SXf",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
        "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage8/ann_430225_lower_right_region/runs/SXf_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage8/ann_430225_lower_right_region/gifs/SXf_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.65994322181177,
          "mean_gradient_cosine": -0.05168095857615067,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.322303675801958
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage8/ann_430225_lower_right_region/runs/SXf_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage8/ann_430225_lower_right_region/gifs/SXf_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 26.321163285382763,
          "mean_gradient_cosine": -0.020411993693547636,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.327878829247008
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage30/ann_477320_arm/runs/SXf_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage30/ann_477320_arm/gifs/SXf_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12317750274238841,
          "hybrik_final_to_fixed_target_deg": 6.581755196195014,
          "mean_gradient_cosine": -0.018431953154355175,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 12.23819278839898
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage30/ann_477320_arm/runs/SXf_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage30/ann_477320_arm/gifs/SXf_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.1208218925213731,
          "hybrik_final_to_fixed_target_deg": 96.40326644100968,
          "mean_gradient_cosine": -0.08150509698470183,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.156736972384776
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12199969763188076,
        "hybrik_final_to_fixed_target_deg": 44.24153203609981,
        "mean_gradient_cosine": -0.04300750060218883,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 9.26127806645818
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均缺伸臂。100 有悬空手套和零碎斑点 / 101 围栏大致连续。",
          "en": "Neither arm extends. Floating glove and scattered spots in 100 / mostly continuous railing in 101.",
          "de": "Keine Armstreckung. Schwebender Handschuh und vereinzelte Flecken in 100 / weitgehend durchgehender Zaun in 101."
        },
        "tennis": {
          "zh": "一只撑地手，整体较干净 / 撑地手缺失，有黄球和右侧大片布状物。",
          "en": "One supporting hand, fairly clean / supporting hand missing, yellow ball and a large cloth-like shape at right.",
          "de": "Eine stützende Hand, recht sauber / stützende Hand fehlt, gelber Ball und große stoffartige Form rechts."
        }
      }
    },
    {
      "id": "SXe2_P2f",
      "short": "SXe2",
      "head": "P2f",
      "every": 2,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe2",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
        "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage10/ann_430225_lower_right_region/runs/SXe2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage10/ann_430225_lower_right_region/gifs/SXe2_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 32.43912431687746,
          "mean_gradient_cosine": -0.07376460647860289,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 14.304097978483576
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage10/ann_430225_lower_right_region/runs/SXe2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage10/ann_430225_lower_right_region/gifs/SXe2_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 49.81949078225781,
          "mean_gradient_cosine": -0.02218689713024765,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.272793916651668
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage32/ann_477320_arm/runs/SXe2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage32/ann_477320_arm/gifs/SXe2_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12289695613345396,
          "hybrik_final_to_fixed_target_deg": 6.064894057725425,
          "mean_gradient_cosine": 0.037231592817765245,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 14.167501582434246
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage32/ann_477320_arm/runs/SXe2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage32/ann_477320_arm/gifs/SXe2_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.12097890442286084,
          "hybrik_final_to_fixed_target_deg": 80.04230008638402,
          "mean_gradient_cosine": 0.24180648143740352,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.086100732065582
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.1219379302781574,
        "hybrik_final_to_fixed_target_deg": 42.09145231081118,
        "mean_gradient_cosine": 0.045771642661579556,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 11.207623552408768
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均缺伸臂。100 有悬空深色手套 / 101 有灰影，未见清楚手持物。",
          "en": "Neither arm extends. Floating dark glove in 100 / grey ghosting with no clear handheld object in 101.",
          "de": "Keine Armstreckung. Schwebender dunkler Handschuh in 100 / graues Geisterbild ohne klar erkennbaren Gegenstand in 101."
        },
        "tennis": {
          "zh": "撑地手缺失，地上有肤色碎片 / 有网球和从右侧伸入的多余手臂。",
          "en": "Supporting hand missing, skin-coloured fragment on the ground / tennis ball and extra arms entering from the right.",
          "de": "Stützende Hand fehlt, hautfarbenes Fragment am Boden / Tennisball und zusätzliche Arme von rechts."
        }
      }
    },
    {
      "id": "SXe2t1_P2f",
      "short": "SXe2t1",
      "head": "P2f",
      "every": 2,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe2t1",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
        "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage15/ann_430225_lower_right_region/runs/SXe2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage15/ann_430225_lower_right_region/gifs/SXe2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 29.17673218717174,
          "mean_gradient_cosine": 0.019787867368865345,
          "sum_step_sizes": 1,
          "wall_minutes": 14.29893028816441
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage15/ann_430225_lower_right_region/runs/SXe2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage15/ann_430225_lower_right_region/gifs/SXe2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 53.52397970460339,
          "mean_gradient_cosine": 0.0006195889664701837,
          "sum_step_sizes": 1,
          "wall_minutes": 8.273448480700608
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage37/ann_477320_arm/runs/SXe2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage37/ann_477320_arm/gifs/SXe2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.040453016309221816,
          "hybrik_final_to_fixed_target_deg": 6.037918567390328,
          "mean_gradient_cosine": 0.0683375600725844,
          "sum_step_sizes": 1,
          "wall_minutes": 14.169701605914936
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage37/ann_477320_arm/runs/SXe2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage37/ann_477320_arm/gifs/SXe2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.12137511269187602,
          "hybrik_final_to_fixed_target_deg": 59.00560561536522,
          "mean_gradient_cosine": 0.013479891258059538,
          "sum_step_sizes": 1,
          "wall_minutes": 8.077592100715265
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.08091406450054892,
        "hybrik_final_to_fixed_target_deg": 36.93605901863267,
        "mean_gradient_cosine": 0.025556226916494867,
        "sum_step_sizes": 1,
        "wall_minutes": 11.204918118873804
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "疑似蓝色伸臂与围栏混在一起，末端像深色手套，手臂轮廓不清 / 未伸臂，有悬空浅色球状点。",
          "en": "Possible blue arm blends into the rail and ends in a dark glove-like shape, with an unclear arm outline / no extension, floating pale ball-like speck.",
          "de": "Möglicher blauer Arm geht in den Zaun über und endet in einer dunklen handschuhartigen Form, Armkontur unklar / keine Streckung, heller schwebender ballartiger Punkt."
        },
        "tennis": {
          "zh": "撑地手缺失，出现带线的黑色物体 / 缺撑地手，右侧有褐色肢体状残影。",
          "en": "Supporting hand missing, black object with a cable / supporting hand missing, brown limb-like ghosting at right.",
          "de": "Stützende Hand fehlt, schwarzes Objekt mit Kabel / stützende Hand fehlt, braunes gliedmaßenartiges Geisterbild rechts."
        }
      }
    },
    {
      "id": "SXe2full_P2f",
      "short": "SXe2full",
      "head": "P2f",
      "every": 2,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe2full",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.908",
        "en": "SX · frequency × step-size sum · P2f · Σ 1.908",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.908"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage12/ann_430225_lower_right_region/runs/SXe2full_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage12/ann_430225_lower_right_region/gifs/SXe2full_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 42.176592169566526,
          "mean_gradient_cosine": 0.03608352856476269,
          "sum_step_sizes": 1.9079790888767534,
          "wall_minutes": 14.309217099682428
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage12/ann_430225_lower_right_region/runs/SXe2full_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage12/ann_430225_lower_right_region/gifs/SXe2full_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 25.282247029231666,
          "mean_gradient_cosine": 0.11331871285159575,
          "sum_step_sizes": 1.9079790888767534,
          "wall_minutes": 8.276882352951604
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage34/ann_477320_arm/runs/SXe2full_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage34/ann_477320_arm/gifs/SXe2full_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.03186240929470642,
          "hybrik_final_to_fixed_target_deg": 11.284489644201892,
          "mean_gradient_cosine": -0.043069651404085973,
          "sum_step_sizes": 1.9079790888767534,
          "wall_minutes": 14.325645155250095
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage34/ann_477320_arm/runs/SXe2full_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage34/ann_477320_arm/gifs/SXe2full_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.04392839289254497,
          "hybrik_final_to_fixed_target_deg": 5.440148876331072,
          "mean_gradient_cosine": -0.08112663316790032,
          "sum_step_sizes": 1.9079790888767534,
          "wall_minutes": 8.083116650915084
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.0378954010936257,
        "hybrik_final_to_fixed_target_deg": 21.04586942983279,
        "mean_gradient_cosine": 0.006301489211093036,
        "sum_step_sizes": 1.9079790888767534,
        "wall_minutes": 11.248715314699801
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "肩部、悬空手套和球状物之间是残影，未见连续伸臂 / 右臂清楚伸出，手端附短红色物。",
          "en": "Ghosting between the shoulder, floating glove and ball-like object, with no continuous extended arm / clearly extended arm with a short red object at the hand.",
          "de": "Geisterbild zwischen Schulter, schwebendem Handschuh und ballartigem Objekt, kein durchgehender ausgestreckter Arm / klar ausgestreckter Arm mit kurzem rotem Objekt an der Hand."
        },
        "tennis": {
          "zh": "撑地手残缺，另有绿白线状物和右下黑块 / 黄球、细长黄绿物和不连贯的撑地手。",
          "en": "Incomplete supporting hand, green-white lines and a black block at bottom right / yellow ball, thin yellow-green object and disconnected supporting hand.",
          "de": "Unvollständige stützende Hand, grün-weiße Linien und schwarzer Block unten rechts / gelber Ball, dünnes gelbgrünes Objekt und nicht durchgehend gezeichnete stützende Hand."
        }
      }
    },
    {
      "id": "SXe1_P2f",
      "short": "SXe1",
      "head": "P2f",
      "every": 1,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe1",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
        "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage11/ann_430225_lower_right_region/runs/SXe1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage11/ann_430225_lower_right_region/gifs/SXe1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.353045437155927,
          "mean_gradient_cosine": -0.13810847898668877,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 17.447843348782044
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage11/ann_430225_lower_right_region/runs/SXe1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage11/ann_430225_lower_right_region/gifs/SXe1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 29.333135265895994,
          "mean_gradient_cosine": -0.02058138972334529,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 11.367467462283093
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage33/ann_477320_arm/runs/SXe1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage33/ann_477320_arm/gifs/SXe1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12328019459785558,
          "hybrik_final_to_fixed_target_deg": 7.989398884939857,
          "mean_gradient_cosine": -0.10355094011466236,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 17.273048392147757
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage33/ann_477320_arm/runs/SXe1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage33/ann_477320_arm/gifs/SXe1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.12069751895283098,
          "hybrik_final_to_fixed_target_deg": 62.15725263539875,
          "mean_gradient_cosine": 0.10188020120759261,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 11.180801178650775
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12198885677534328,
        "hybrik_final_to_fixed_target_deg": 32.708208055847635,
        "mean_gradient_cosine": -0.04009015190427595,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 14.317290095465918
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均缺伸臂。100 有悬空深色手套 / 101 未见明显额外物体。",
          "en": "Neither arm extends. Floating dark glove in 100 / no obvious extra object in 101.",
          "de": "Keine Armstreckung. Schwebender dunkler Handschuh in 100 / kein auffälliges zusätzliches Objekt in 101."
        },
        "tennis": {
          "zh": "撑地手缺失，地上有肤色碎片 / 右下有模糊的多余手臂，球拍三角部变形。",
          "en": "Supporting hand missing, skin-coloured fragment on the ground / blurry extra arm at bottom right and distorted racket throat.",
          "de": "Stützende Hand fehlt, hautfarbenes Fragment am Boden / unscharfer zusätzlicher Arm unten rechts und verzerrtes Schlägerherz."
        }
      }
    },
    {
      "id": "SXe1t1_P2f",
      "short": "SXe1t1",
      "head": "P2f",
      "every": 1,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe1t1",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
        "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage16/ann_430225_lower_right_region/runs/SXe1t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage16/ann_430225_lower_right_region/gifs/SXe1t1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 33.64806988355301,
          "mean_gradient_cosine": -0.15252498354605312,
          "sum_step_sizes": 1,
          "wall_minutes": 17.4546578966508
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage16/ann_430225_lower_right_region/runs/SXe1t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage16/ann_430225_lower_right_region/gifs/SXe1t1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 16.168212938125098,
          "mean_gradient_cosine": -0.08705964822281778,
          "sum_step_sizes": 1,
          "wall_minutes": 11.367288588065033
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage38/ann_477320_arm/runs/SXe1t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage38/ann_477320_arm/gifs/SXe1t1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12040569162378163,
          "hybrik_final_to_fixed_target_deg": 6.712108159590703,
          "mean_gradient_cosine": -0.00722111528767684,
          "sum_step_sizes": 1,
          "wall_minutes": 17.271717325101296
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage38/ann_477320_arm/runs/SXe1t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage38/ann_477320_arm/gifs/SXe1t1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.12110723784616237,
          "hybrik_final_to_fixed_target_deg": 63.9295491064388,
          "mean_gradient_cosine": 0.05489863973265908,
          "sum_step_sizes": 1,
          "wall_minutes": 11.166885891001828
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.12075646473497201,
        "hybrik_final_to_fixed_target_deg": 30.114485021926903,
        "mean_gradient_cosine": -0.047976776830972165,
        "sum_step_sizes": 1,
        "wall_minutes": 14.315137425204739
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "两条均未见完整伸臂。100 有深色手套和灰残影 / 101 有贴围栏的橙条。",
          "en": "No full extension in either seed. Dark glove and grey remnant in 100 / orange streak along the rail in 101.",
          "de": "Keine vollständige Streckung. Dunkler Handschuh und grauer Rest in 100 / orangefarbene Spur am Zaun in 101."
        },
        "tennis": {
          "zh": "撑地手缺失，有肤色碎片和地面裂缝 / 缺撑地手，右侧有额外手臂状残影。",
          "en": "Supporting hand missing, skin-coloured fragment and pavement crack / supporting hand missing, extra arm-like ghosting at right.",
          "de": "Stützende Hand fehlt, hautfarbenes Fragment und Bodenriss / stützende Hand fehlt, zusätzliches armartiges Geisterbild rechts."
        }
      }
    },
    {
      "id": "SXe1full_P2f",
      "short": "SXe1full",
      "head": "P2f",
      "every": 1,
      "idea": "sx",
      "direct": "r0",
      "search": false,
      "code": "SXe1full",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "SX · 频率 × 总推动量 · P2f · Σ 4.499",
        "en": "SX · frequency × step-size sum · P2f · Σ 4.499",
        "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 4.499"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage13/ann_430225_lower_right_region/runs/SXe1full_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage13/ann_430225_lower_right_region/gifs/SXe1full_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 32.24472703066318,
          "mean_gradient_cosine": 0.02638005810056592,
          "sum_step_sizes": 4.499205338329425,
          "wall_minutes": 17.448464346634378
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage13/ann_430225_lower_right_region/runs/SXe1full_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage13/ann_430225_lower_right_region/gifs/SXe1full_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 33.652631789390846,
          "mean_gradient_cosine": -0.05485876028052143,
          "sum_step_sizes": 4.499205338329425,
          "wall_minutes": 11.389990487415343
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage35/ann_477320_arm/runs/SXe1full_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage35/ann_477320_arm/gifs/SXe1full_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.03356773780757599,
          "hybrik_final_to_fixed_target_deg": 1.684950370739226,
          "mean_gradient_cosine": -0.0731634662504394,
          "sum_step_sizes": 4.499205338329425,
          "wall_minutes": 17.29377729478292
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage35/ann_477320_arm/runs/SXe1full_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage35/ann_477320_arm/gifs/SXe1full_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.03828008134775712,
          "hybrik_final_to_fixed_target_deg": 1.7513510545069322,
          "mean_gradient_cosine": -0.04572414358649809,
          "sum_step_sizes": 4.499205338329425,
          "wall_minutes": 11.163438419035325
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03592390957766656,
        "hybrik_final_to_fixed_target_deg": 17.333415061325045,
        "mean_gradient_cosine": -0.036841578004223254,
        "sum_step_sizes": 4.499205338329425,
        "wall_minutes": 14.323917636966991
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂伸出，手边多深色手套 / 右臂伸出，红色袖状伪影，手里多红橙色球棒状物。",
          "en": "Extended right arm, extra dark glove by the hand / extended right arm with a red sleeve artifact and extra orange-red bat-like object.",
          "de": "Rechter Arm ausgestreckt, zusätzlicher dunkler Handschuh an der Hand / rechter Arm ausgestreckt mit rotem Ärmelartefakt und zusätzlichem orangerotem schlägerartigem Objekt."
        },
        "tennis": {
          "zh": "撑地手周围有大面积绿白带状物和线条 / 多出手臂或手样轮廓、球和大片橙色斑。",
          "en": "Large green-white bands and lines around the supporting hand / extra arm- or hand-like outlines, a ball and broad orange patches.",
          "de": "Große grün-weiße Bänder und Linien um die stützende Hand / zusätzliche arm- oder handartige Konturen, Ball und breite orangefarbene Flecken."
        }
      }
    },
    {
      "id": "P2",
      "short": "P2",
      "head": "official",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "P2",
      "source": "hidden_nrdf_20261126_183648_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · 官方（off） · Σ 0.586",
        "en": "Idea 2 · moving teacher · Official (off) · Σ 0.586",
        "de": "Idea 2 · dynamische Zielpose · Offiziell (off) · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2_seed100/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.69898002807006,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.153619807000117
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/runs/P2_seed101/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/P2_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 28.88488647702235,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.251763860565067
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/runs/P2_seed100/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/gifs/P2_seed100_full.webp",
          "final_mask_error_diag": 0.1230622089529922,
          "hybrik_final_to_fixed_target_deg": 109.74442950730065,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.940343424349946
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/runs/P2_seed101/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/gifs/P2_seed101_full.webp",
          "final_mask_error_diag": 0.01777401648211287,
          "hybrik_final_to_fixed_target_deg": 12.171858927724307,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.750339551634776
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.07041811271755254,
        "hybrik_final_to_fixed_target_deg": 49.62503873502934,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 7.024016660887477
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，零碎噪点 / 右臂伸出，手中可见浅色球，无明显多余球棒。",
          "en": "Missing right arm and scattered speckles / extended right arm holding a pale ball, with no obvious extra bat.",
          "de": "Rechter Arm fehlt, vereinzelte Flecken / rechter Arm ausgestreckt mit hellem Ball, kein auffälliger zusätzlicher Schläger."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 单手，肩旁有网球，框底有文字状伪影。",
          "en": "Fairly clean, one supporting hand / one hand, ball by the shoulder and text-like artifact near the bottom.",
          "de": "Recht sauber, eine stützende Hand / eine Hand, Ball an der Schulter und schriftartiges Artefakt unten."
        }
      }
    },
    {
      "id": "S2",
      "short": "S2",
      "head": "official",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "S2",
      "source": "hidden_nrdf_20261126_183648_ws2",
      "status": {
        "zh": "复用",
        "en": "Reused",
        "de": "Übernommen"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · 官方（off） · Σ 0.586",
        "en": "Idea 2 · moving teacher · Official (off) · Σ 0.586",
        "de": "Idea 2 · dynamische Zielpose · Offiziell (off) · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S2_seed100/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S2_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.747642973486165,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 9.272426176517426
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/runs/S2_seed101/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/S2_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 30.24107636488993,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 9.375919530466975
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/runs/S2_seed100/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/gifs/S2_seed100_full.webp",
          "final_mask_error_diag": 0.11964750136014114,
          "hybrik_final_to_fixed_target_deg": 115.78445834365199,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.104677099332912
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/runs/S2_seed101/final_composited.jpg",
          "gif": "../../1127/hidden_nrdf_20261126_183648_ws2/outputs/stage1/ann_477320_arm/gifs/S2_seed101_full.webp",
          "final_mask_error_diag": 0.027021800271621276,
          "hybrik_final_to_fixed_target_deg": 15.447246484745255,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 6.314918331765027
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.07333465081588121,
        "hybrik_final_to_fixed_target_deg": 52.305106041693335,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 7.766985284520585
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，有零碎噪点 / 右臂伸出，手中有小深色斑，无明显球棒。",
          "en": "Missing right arm and scattered speckles / extended arm with a small dark mark in the hand, no obvious bat.",
          "de": "Rechter Arm fehlt, vereinzelte Flecken / Arm ausgestreckt mit kleinem dunklem Fleck in der Hand, kein auffälliger Schläger."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 单手，框底有文字状伪影。",
          "en": "Fairly clean, one supporting hand / one hand with a text-like artifact near the bottom.",
          "de": "Recht sauber, eine stützende Hand / eine Hand mit schriftartigem Artefakt unten."
        }
      }
    },
    {
      "id": "P2_P2f",
      "short": "P2_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "P2_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
        "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage17/ann_430225_lower_right_region/runs/P2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage17/ann_430225_lower_right_region/gifs/P2_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.96009852199612,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.820159964333288
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage17/ann_430225_lower_right_region/runs/P2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage17/ann_430225_lower_right_region/gifs/P2_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.98659686464397,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 5.004673854052089
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage39/ann_477320_arm/runs/P2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage39/ann_477320_arm/gifs/P2_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12396945057675626,
          "hybrik_final_to_fixed_target_deg": 67.48229082187979,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.804801964115662
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage39/ann_477320_arm/runs/P2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage39/ann_477320_arm/gifs/P2_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.05908381940952043,
          "hybrik_final_to_fixed_target_deg": 60.257515398890575,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.819047236333912
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.09152663499313834,
        "hybrik_final_to_fixed_target_deg": 51.921625401852616,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 4.862170754708738
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，有悬空深色手套 / 手贴后脑，未见连续伸臂或明显球棒。",
          "en": "Missing arm with a floating dark glove / hand tucked behind the head, no continuous extension or obvious bat.",
          "de": "Arm fehlt, schwebender dunkler Handschuh / Hand hinter dem Kopf, keine durchgehende Streckung und kein auffälliger Schläger."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 右侧多出手，拍柄处有亮黄绿色块。",
          "en": "Fairly clean, one supporting hand / extra hand at the right edge and bright yellow-green mark on the grip.",
          "de": "Recht sauber, eine stützende Hand / zusätzliche Hand am rechten Rand und leuchtend gelbgrüner Fleck am Griff."
        }
      }
    },
    {
      "id": "S2_P2f",
      "short": "S2_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "S2_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
        "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage18/ann_430225_lower_right_region/runs/S2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage18/ann_430225_lower_right_region/gifs/S2_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 48.010055203770115,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.954228949682632
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage18/ann_430225_lower_right_region/runs/S2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage18/ann_430225_lower_right_region/gifs/S2_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 31.23844523047464,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.911052558834975
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage40/ann_477320_arm/runs/S2_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage40/ann_477320_arm/gifs/S2_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12352472496109428,
          "hybrik_final_to_fixed_target_deg": 114.56340297929466,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.890475448298578
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage40/ann_477320_arm/runs/S2_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage40/ann_477320_arm/gifs/S2_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.11345812389857714,
          "hybrik_final_to_fixed_target_deg": 52.23098315427455,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.84971479793312
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.1184914244298357,
        "hybrik_final_to_fixed_target_deg": 61.510721641953495,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 4.901367938687327
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，框内较干净 / 右手贴后脑，未伸向画面左侧，未见球棒。",
          "en": "Arm missing, fairly clean mask / right hand tucked behind the head without extending left in the image, no bat visible.",
          "de": "Arm fehlt, recht saubere Maske / rechte Hand hinter dem Kopf, keine Streckung nach links im Bild und kein sichtbarer Schläger."
        },
        "tennis": {
          "zh": "撑地手清楚，拍柄旁有白色小物 / 单手，拍柄旁有亮绿色块。",
          "en": "Clear supporting hand, small white shape by the grip / one hand and a bright green mark by the grip.",
          "de": "Klare stützende Hand, kleine weiße Form am Griff / eine Hand und ein leuchtend grüner Fleck am Griff."
        }
      }
    },
    {
      "id": "P2t1_P2f",
      "short": "P2t1_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "P2t1_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
        "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage19/ann_430225_lower_right_region/runs/P2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage19/ann_430225_lower_right_region/gifs/P2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.481304708200035,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.9600657488685105
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage19/ann_430225_lower_right_region/runs/P2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage19/ann_430225_lower_right_region/gifs/P2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 33.46986959066581,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.862824121416391
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage41/ann_477320_arm/runs/P2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage41/ann_477320_arm/gifs/P2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.1201805375024105,
          "hybrik_final_to_fixed_target_deg": 82.60677269820293,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.837822684750426
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage41/ann_477320_arm/runs/P2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage41/ann_477320_arm/gifs/P2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.11225489324668535,
          "hybrik_final_to_fixed_target_deg": 57.075577177644504,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.724352316647613
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.11621771537454792,
        "hybrik_final_to_fixed_target_deg": 55.15838104367832,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 4.846266217920736
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "未伸臂，有悬空蓝黑碎片 / 未伸臂，有沿围栏的橙色球棒状轮廓。",
          "en": "No extension, floating blue-black fragments / no extension, orange bat-like outline along the rail.",
          "de": "Keine Streckung, schwebende blau-schwarze Fragmente / keine Streckung, orangefarbene schlägerartige Kontur am Zaun."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 有黄球，右下有额外肤色圆形物。",
          "en": "Fairly clean, one supporting hand / yellow ball and an extra rounded skin-coloured shape at bottom right.",
          "de": "Recht sauber, eine stützende Hand / gelber Ball und zusätzliche runde hautfarbene Form unten rechts."
        }
      }
    },
    {
      "id": "S2t1_P2f",
      "short": "S2t1_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": true,
      "code": "S2t1_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
        "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage20/ann_430225_lower_right_region/runs/S2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage20/ann_430225_lower_right_region/gifs/S2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 138.07430056149056,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.277041798116018
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage20/ann_430225_lower_right_region/runs/S2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage20/ann_430225_lower_right_region/gifs/S2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 47.21920387312169,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 5.06258450273114
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage42/ann_477320_arm/runs/S2t1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage42/ann_477320_arm/gifs/S2t1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.046070193894141305,
          "hybrik_final_to_fixed_target_deg": 52.94122451729668,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 10.373437080617684
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage42/ann_477320_arm/runs/S2t1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage42/ann_477320_arm/gifs/S2t1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.05984318474972721,
          "hybrik_final_to_fixed_target_deg": 58.32165059034179,
          "mean_gradient_cosine": null,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 10.049583410130193
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.05295668932193426,
        "hybrik_final_to_fixed_target_deg": 74.13909488556268,
        "mean_gradient_cosine": null,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 7.690661697898759
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 0,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "有蓝色袖状残片与悬空物，未见连续伸臂 / 手贴后脑，沿围栏有橙色球棒状轮廓。",
          "en": "Blue sleeve-like fragment and floating objects, with no continuous extended arm / hand tucked behind the head and an orange bat-like outline along the rail.",
          "de": "Blaues ärmelartiges Fragment und schwebende Objekte, kein durchgehender ausgestreckter Arm / Hand hinter dem Kopf, orangefarbene schlägerartige Kontur am Zaun."
        },
        "tennis": {
          "zh": "一只撑地手，手腕有黑带，框内其余较干净 / 肩旁有绿色斑，右下有淡手状残影。",
          "en": "One supporting hand with a dark wristband, otherwise fairly clean / green patch by the shoulder and faint hand-like ghosting at bottom right.",
          "de": "Eine stützende Hand mit dunklem Armband, sonst recht sauber / grüner Fleck an der Schulter und schwaches handartiges Geisterbild unten rechts."
        }
      }
    },
    {
      "id": "P2sx_P2f",
      "short": "P2sx_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": false,
      "code": "P2sx_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
        "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage21/ann_430225_lower_right_region/runs/P2sx_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage21/ann_430225_lower_right_region/gifs/P2sx_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 32.65780253891655,
          "mean_gradient_cosine": -0.010426314046912107,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.448552230730032
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage21/ann_430225_lower_right_region/runs/P2sx_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage21/ann_430225_lower_right_region/gifs/P2sx_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 26.02503263297699,
          "mean_gradient_cosine": 0.08123208298656844,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 4.333018791151699
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage43/ann_477320_arm/runs/P2sx_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage43/ann_477320_arm/gifs/P2sx_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12331502178451437,
          "hybrik_final_to_fixed_target_deg": 11.992188166907171,
          "mean_gradient_cosine": -0.11015038270372908,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.530514627532103
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage43/ann_477320_arm/runs/P2sx_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage43/ann_477320_arm/gifs/P2sx_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.11630803169993469,
          "hybrik_final_to_fixed_target_deg": 47.33005218904494,
          "mean_gradient_cosine": 0.14943899480507003,
          "sum_step_sizes": 0.5857936507936509,
          "wall_minutes": 8.466664488966732
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.11981152674222453,
        "hybrik_final_to_fixed_target_deg": 29.501268881961416,
        "mean_gradient_cosine": 0.02752359526024932,
        "sum_step_sizes": 0.5857936507936509,
        "wall_minutes": 6.4446875345951415
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "右臂缺失，悬空深色手套 / 手贴后脑，未见清楚伸臂或额外手持物。",
          "en": "Arm missing, floating dark glove / hand tucked behind the head, no clear extension or additional handheld object.",
          "de": "Arm fehlt, schwebender dunkler Handschuh / Hand hinter dem Kopf, keine klare Streckung oder zusätzlicher Gegenstand in der Hand."
        },
        "tennis": {
          "zh": "较干净，一只撑地手 / 撑地手缺失，右侧有大片褐色布状物。",
          "en": "Fairly clean, one supporting hand / missing supporting hand, large brown cloth-like shape at right.",
          "de": "Recht sauber, eine stützende Hand / stützende Hand fehlt, große braune stoffartige Form rechts."
        }
      }
    },
    {
      "id": "P2sxt1_P2f",
      "short": "P2sxt1_P2f",
      "head": "P2f",
      "every": 5,
      "idea": "idea2",
      "direct": "r2",
      "search": false,
      "code": "P2sxt1_P2f",
      "source": "sx_pose2d_20261202_053142_ws2",
      "status": {
        "zh": "add1 新跑",
        "en": "New in add1",
        "de": "Neu in add1"
      },
      "desc": {
        "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
        "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
        "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
      },
      "n": 4,
      "runs": [
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage22/ann_430225_lower_right_region/runs/P2sxt1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage22/ann_430225_lower_right_region/gifs/P2sxt1_P2f_seed100_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 33.53658464643387,
          "mean_gradient_cosine": -0.014500030489299723,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.4431227483165765
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage22/ann_430225_lower_right_region/runs/P2sxt1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage22/ann_430225_lower_right_region/gifs/P2sxt1_P2f_seed101_full.webp",
          "final_mask_error_diag": null,
          "hybrik_final_to_fixed_target_deg": 17.238891437974104,
          "mean_gradient_cosine": 0.0608180820695126,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 4.332079859497026
        },
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage44/ann_477320_arm/runs/P2sxt1_P2f_seed100/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage44/ann_477320_arm/gifs/P2sxt1_P2f_seed100_full.webp",
          "final_mask_error_diag": 0.12397005779317673,
          "hybrik_final_to_fixed_target_deg": 113.04341328555468,
          "mean_gradient_cosine": 0.06360011786639899,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 8.515729759668465
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "final": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage44/ann_477320_arm/runs/P2sxt1_P2f_seed101/final_composited.jpg",
          "gif": "../../1202/sx_pose2d_20261202_053142_ws2/outputs/stage44/ann_477320_arm/gifs/P2sxt1_P2f_seed101_full.webp",
          "final_mask_error_diag": 0.05842737705517061,
          "hybrik_final_to_fixed_target_deg": 41.626785234882426,
          "mean_gradient_cosine": 0.07931947257339242,
          "sum_step_sizes": 0.9999999999999999,
          "wall_minutes": 8.725532333114339
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.09119871742417367,
        "hybrik_final_to_fixed_target_deg": 51.36141865121127,
        "mean_gradient_cosine": 0.04730941050500107,
        "sum_step_sizes": 0.9999999999999999,
        "wall_minutes": 6.504116175149102
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_final_to_fixed_target_deg": 4,
        "mean_gradient_cosine": 4,
        "sum_step_sizes": 4,
        "wall_minutes": 4
      },
      "look": {
        "baseball": {
          "zh": "未伸臂，有悬空手套残片 / 只有肩后手状残影及围栏上的橙条，未见连续伸臂。",
          "en": "No extension, floating glove fragment / hand-like remnant behind the shoulder and orange streak on the rail, no continuous extension.",
          "de": "Keine Streckung, schwebendes Handschuhfragment / handartiger Rest hinter der Schulter und orangefarbene Spur am Zaun, keine durchgehende Streckung."
        },
        "tennis": {
          "zh": "一只撑地手，地面大裂缝 / 撑地手缺失，拍柄呈黄橙色畸变，未见额外手。",
          "en": "One supporting hand and a large pavement crack / supporting hand missing, yellow-orange grip distortion, no extra hand visible.",
          "de": "Eine stützende Hand und großer Bodenriss / stützende Hand fehlt, gelb-orange Griffverzerrung, keine zusätzliche Hand sichtbar."
        }
      }
    }
  ]
};
