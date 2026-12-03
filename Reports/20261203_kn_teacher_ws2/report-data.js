window.REPORT_TEXT = {
  "title": {
    "zh": "kp25d 早期读数 + NRDF 拟合老师（KN）",
    "en": "Early kp25d readouts + NRDF-fitted teacher (KN)",
    "de": "Frühe kp25d-Auslesungen + NRDF-angepasste Zielpose (KN)"
  },
  "question": {
    "zh": "能否用生成早期的 kp25d 读数建一个固定老师，并用它引导 T4a 和 D0？",
    "en": "Can early kp25d readouts supply a fixed teacher for T4a and D0?",
    "de": "Lässt sich aus frühen kp25d-Auslesungen eine feste Zielpose für T4a und D0 gewinnen?"
  },
  "scope": {
    "zh": "网球 430225、棒球 477320 · seed 100 / 101 · ws2 · FP32 · 新跑 20 条，复用 20 条",
    "en": "Tennis 430225 and baseball 477320 · seeds 100 / 101 · ws2 · FP32 · 20 new runs, 20 reused",
    "de": "Tennis 430225 und Baseball 477320 · Seeds 100 / 101 · ws2 · FP32 · 20 neue und 20 wiederverwendete Läufe"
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
    "zh": "打开原尺寸图片",
    "en": "Open full-size image",
    "de": "Bild in Originalgröße öffnen"
  },
  "group": {
    "zh": "组",
    "en": "Group",
    "de": "Gruppe"
  },
  "case": {
    "zh": "案例",
    "en": "Case",
    "de": "Fall"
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
  "teachers": {
    "zh": "老师检查",
    "en": "Teacher check",
    "de": "Prüfung der Zielposen"
  },
  "teacherImage": {
    "zh": "两案例 × 两个 seed 的老师骨架叠图",
    "en": "Teacher overlays for both cases and seeds",
    "de": "Überlagerte Zielskelette für beide Fälle und Seeds"
  },
  "teacher": {
    "zh": "老师",
    "en": "Teacher",
    "de": "Zielpose"
  },
  "teacherMetric": {
    "zh": "被遮挡骨相对原图 HybrIK 老师的角度。每格按 seed 100 / 101 排列。最后一行是 seed 100 的第 1 / 5 / 10 步单独读数。",
    "en": "Occluded-bone angle relative to the original-image HybrIK teacher. Cells show seeds 100 / 101. The last row shows individual readouts at steps 1 / 5 / 10 for seed 100.",
    "de": "Winkel verdeckter Knochen zur HybrIK-Zielpose aus dem Originalbild. Die Zellen zeigen Seeds 100 / 101. Die letzte Zeile zeigt die einzelnen Auslesungen der Schritte 1 / 5 / 10 für Seed 100."
  },
  "black": {
    "zh": "黑框 HybrIK",
    "en": "Black-input HybrIK",
    "de": "HybrIK auf schwarz maskiertem Bild"
  },
  "step0": {
    "zh": "第 0 步 HybrIK + NRDF（D0）",
    "en": "Step-0 HybrIK + NRDF (D0)",
    "de": "HybrIK + NRDF aus Schritt 0 (D0)"
  },
  "spliced": {
    "zh": "kp25d 拼接（未拟合）",
    "en": "Spliced kp25d (before fitting)",
    "de": "Zusammengeführtes kp25d (vor der Anpassung)"
  },
  "fitted": {
    "zh": "KN 拟合",
    "en": "Fitted KN",
    "de": "Angepasstes KN"
  },
  "single": {
    "zh": "kp25d 第 1 / 5 / 10 步单读",
    "en": "kp25d readouts at steps 1 / 5 / 10",
    "de": "kp25d-Einzelauslesungen in Schritt 1 / 5 / 10"
  },
  "teacherFinding": {
    "zh": "早期 kp25d 把网球被挡的右手放到了左手位置，xy 偏约 300 px。棒球伸出的手臂被读成折回胸前。NRDF 先验约束姿态的合理性，这次拟合仍未纠正方向。四种老师里，黑框 HybrIK 直接读出的角度误差最小，KN 最大。用户看过检查结果后，决定跑完原计划的 20 条。",
    "en": "Early kp25d put the occluded right hand at the left hand’s position in tennis, about 300 px off in xy, and read the extended baseball arm as folded across the chest. The NRDF prior encourages plausible poses. The fit left the direction wrong. Raw black-input HybrIK had the smallest angular error of the four teachers and KN the largest. After reviewing the check, the user chose to complete all 20 planned runs.",
    "de": "Frühes kp25d setzte im Tennis die verdeckte rechte Hand an die Position der linken, mit rund 300 px Abweichung in xy. Im Baseball las es den ausgestreckten Arm als vor die Brust angewinkelt aus. Der NRDF-Prior begünstigt plausible Posen. Die Richtung blieb nach der Anpassung fehlerhaft. Von den vier Zielposen hatte HybrIK direkt auf dem maskierten Bild den kleinsten Winkelfehler und KN den größten. Nach der Prüfung entschied der Nutzer, alle 20 geplanten Läufe durchzuführen."
  },
  "why": {
    "zh": "为什么做",
    "en": "Why this experiment",
    "de": "Motivation"
  },
  "background": {
    "zh": "上一批只把 T4a_off 的固定目标换成无遮挡原图的 HybrIK 骨架（T4o_off），终图和指标就明显改善，说明第 0 步老师是瓶颈。本次用 kp25d v2 从早期 latent 读出被遮挡关节，和黑框 HybrIK 的可见关节拼接，再拟合出固定老师 KN。同时测试 kp25d Direct 与 Spatial 联用（KN_D0k），以及用户追加的仅用 kp25d Direct（KN_Dk）。",
    "en": "In the previous batch, replacing the fixed target in T4a_off with the unmasked original’s HybrIK skeleton (T4o_off) improved both images and metrics, identifying the step-0 teacher as a bottleneck. This time, early latent kp25d v2 readouts supply occluded joints, black-input HybrIK supplies visible joints, and the combined pose is fitted to form the fixed KN teacher. The experiment also tests kp25d Direct with Spatial (KN_D0k) and the user-requested Direct-only variant (KN_Dk).",
    "de": "Im vorherigen Batch verbesserte schon der Austausch des festen T4a_off-Ziels durch das HybrIK-Skelett des unmaskierten Originals (T4o_off) sowohl Endbilder als auch Kennzahlen. Damit war die Zielpose aus Schritt 0 ein Engpass. Diesmal liefert kp25d v2 verdeckte Gelenke aus frühen Latents, HybrIK auf dem maskierten Bild liefert die sichtbaren Gelenke. Aus beiden wird die feste Zielpose KN angepasst. Zusätzlich werden kp25d Direct mit Spatial (KN_D0k) und auf Wunsch des Nutzers kp25d Direct allein (KN_Dk) getestet."
  },
  "method": {
    "zh": "老师怎么建",
    "en": "How KN is built",
    "de": "Erstellung der KN-Zielpose"
  },
  "read": {
    "zh": "对无引导 B0 第 1–5 步的 kp25d v2 读数取平均。每个关节的置信度为 1 − 熵 / log(网格面积)。可见关节来自黑框输入上的 HybrIK。",
    "en": "Average kp25d v2 readouts from unguided B0 steps 1–5. Joint confidence is 1 − entropy / log(grid area). Visible joints come from HybrIK on the black-masked input.",
    "de": "kp25d-v2-Auslesungen aus den ungeführten B0-Schritten 1–5 mitteln. Die Konfidenz je Gelenk ist 1 − Entropie / log(Gitterfläche). Sichtbare Gelenke stammen von HybrIK auf dem schwarz maskierten Eingabebild."
  },
  "fit": {
    "zh": "用 L-BFGS 优化 SMPL 的 21 个身体旋转，固定体型、骨长、相机和根的位置与朝向。损失权重为可见二维 ×4、遮挡 xy 和深度各 ×1（再乘关节置信度）、NRDF ×0.25、可见旋转先验 ×0.05。",
    "en": "Use L-BFGS to fit 21 SMPL body rotations with shape, bone lengths, camera, and root position and orientation fixed. Loss weights are 4× for visible 2D joints, 1× each for occluded xy and depth (also scaled by joint confidence), 0.25× for NRDF, and 0.05× for the visible-rotation prior.",
    "de": "L-BFGS passt 21 SMPL-Körperrotationen bei fester Körperform, festen Knochenlängen, fester Kamera sowie fester Wurzelposition und -ausrichtung an. Die Verlustgewichte sind 4× für sichtbare 2D-Gelenke, je 1× für verdeckte xy-Koordinaten und Tiefe (zusätzlich mit Gelenkkonfidenz gewichtet), 0,25× für NRDF und 0,05× für den Prior sichtbarer Rotationen."
  },
  "evaluationOnly": {
    "zh": "构建 KN 只用黑框输入和 B0 早期读数。原图 HybrIK 老师用于评估 KN 和终图。",
    "en": "KN is built from the black-masked input and early B0 readouts. The original-image HybrIK teacher is used to evaluate KN and the final images.",
    "de": "KN entsteht aus dem schwarz maskierten Eingabebild und frühen B0-Auslesungen. Die HybrIK-Zielpose aus dem Originalbild dient zur Bewertung von KN und den Endbildern."
  },
  "groups": {
    "zh": "分组与复用对照",
    "en": "Groups and reused controls",
    "de": "Gruppen und wiederverwendete Kontrollen"
  },
  "spatial": {
    "zh": "第一步 · Spatial",
    "en": "First · Spatial",
    "de": "Zuerst · Spatial"
  },
  "direct": {
    "zh": "第二步 · Direct",
    "en": "Then · Direct",
    "de": "Danach · Direct"
  },
  "dose": {
    "zh": "Spatial 总推动量",
    "en": "Total Spatial step size",
    "de": "Gesamte Spatial-Schrittweite"
  },
  "source": {
    "zh": "来源批次",
    "en": "Source batch",
    "de": "Quellbatch"
  },
  "reused": {
    "zh": "复用",
    "en": "reused",
    "de": "wiederverwendet"
  },
  "groupNote": {
    "zh": "每组 2 案例 × 2 seed。引导在去噪第 5、10、…、50 步执行。同一步里先做 Spatial，再做 Direct。三组新 Direct 共用 D0 的候选步长与下降接受规则。",
    "en": "Each group covers two cases and two seeds. Guidance runs at denoising steps 5, 10, …, 50. Spatial precedes Direct within each step. The three new Direct groups share D0’s candidate step sizes and loss-decrease acceptance rule.",
    "de": "Jede Gruppe umfasst zwei Fälle und zwei Seeds. Guidance läuft in den Entrauschungsschritten 5, 10, …, 50. Innerhalb eines Schritts kommt Spatial vor Direct. Die drei neuen Direct-Gruppen übernehmen die Kandidatenschrittweiten und die Akzeptanzregel für sinkenden Verlust von D0."
  },
  "previous": {
    "zh": "上一批报告 · kp25d v2 与原图老师",
    "en": "Previous report · kp25d v2 and the original-image teacher",
    "de": "Vorheriger Bericht · kp25d v2 und Zielpose aus dem Originalbild"
  },
  "baseline": {
    "zh": "SDXL 基线，无引导",
    "en": "Unguided SDXL baseline",
    "de": "SDXL-Baseline ohne Guidance"
  },
  "officialStep0": {
    "zh": "官方头对齐第 0 步固定骨架",
    "en": "Official head matches the fixed step-0 skeleton",
    "de": "Offizieller Kopf gleicht das feste Skelett aus Schritt 0 ab"
  },
  "officialKN": {
    "zh": "官方头对齐 KN 骨架图",
    "en": "Official head matches the KN skeleton image",
    "de": "Offizieller Kopf gleicht das KN-Skelettbild ab"
  },
  "kpKN": {
    "zh": "kp25d_v2_loss 对齐 KN 关节的 xy 和深度",
    "en": "kp25d_v2_loss matches KN joint xy and depth",
    "de": "kp25d_v2_loss gleicht xy und Tiefe der KN-Gelenke ab"
  },
  "officialOracle": {
    "zh": "官方头对齐原图 HybrIK 骨架",
    "en": "Official head matches the original-image HybrIK skeleton",
    "de": "Offizieller Kopf gleicht das HybrIK-Skelett aus dem Originalbild ab"
  },
  "kpOracle": {
    "zh": "kp25d v2 对齐原图老师关节",
    "en": "kp25d v2 matches original-image teacher joints",
    "de": "kp25d v2 gleicht die Gelenke der Zielpose aus dem Originalbild ab"
  },
  "directD0": {
    "zh": "HybrIK Direct · 第 0 步 HybrIK + NRDF 旋转",
    "en": "HybrIK Direct · step-0 HybrIK + NRDF rotations",
    "de": "HybrIK Direct · Rotationen aus HybrIK + NRDF in Schritt 0"
  },
  "directKN": {
    "zh": "HybrIK Direct · KN 遮挡旋转（21 个身体旋转的 D0 实现）",
    "en": "HybrIK Direct · KN occluded rotations (D0 implementation with 21 body rotations)",
    "de": "HybrIK Direct · verdeckte KN-Rotationen (D0-Implementierung mit 21 Körperrotationen)"
  },
  "directKp": {
    "zh": "kp25d Direct · 当前 latent 的被遮挡关节 xy 和深度对齐 KN",
    "en": "kp25d Direct · match occluded joint xy and depth from the current latent to KN",
    "de": "kp25d Direct · xy und Tiefe verdeckter Gelenke aus dem aktuellen Latent an KN angleichen"
  },
  "final": {
    "zh": "最终图总览与 GIF",
    "en": "Final images and GIFs",
    "de": "Endbilder und GIFs"
  },
  "boardNote": {
    "zh": "每张总览上排为 seed 100，下排为 seed 101。可横向滚动，点击图片可放大。",
    "en": "The top row is seed 100 and the bottom row is seed 101. Scroll horizontally and select an image to enlarge it.",
    "de": "Oben steht Seed 100, unten Seed 101. Die Übersicht lässt sich horizontal scrollen. Ein Klick vergrößert das Bild."
  },
  "gif": {
    "zh": "GIF 对照",
    "en": "GIF comparison",
    "de": "GIF-Vergleich"
  },
  "comparison": {
    "zh": "对照组",
    "en": "Comparison group",
    "de": "Vergleichsgruppe"
  },
  "gifMode": {
    "zh": "GIF 范围",
    "en": "GIF range",
    "de": "GIF-Bereich"
  },
  "full": {
    "zh": "完整过程",
    "en": "Full trajectory",
    "de": "Vollständiger Verlauf"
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
    "zh": "放大核对",
    "en": "Visual inspection",
    "de": "Sichtprüfung"
  },
  "diagnostics": {
    "zh": "Direct 诊断",
    "en": "Direct diagnostics",
    "de": "Direct-Diagnostik"
  },
  "accepted": {
    "zh": "接受步数",
    "en": "Accepted steps",
    "de": "Akzeptierte Schritte"
  },
  "drop": {
    "zh": "平均损失降幅",
    "en": "Mean loss reduction",
    "de": "Mittlere Verlustsenkung"
  },
  "distance": {
    "zh": "遮挡关节到 KN 的 xy 距离",
    "en": "Occluded joint xy distance to KN",
    "de": "xy-Abstand verdeckter Gelenke zu KN"
  },
  "directNote": {
    "zh": "接受率和损失降幅按每组四条轨迹的 40 次 Direct 更新统计。距离比较第 5 步更新前与第 50 步更新后，分别对四条轨迹取平均。图中距离曲线使用各步更新后的值。",
    "en": "Acceptance and loss reduction cover 40 Direct updates across four runs per group. The distance comparison uses the mean across four runs before the step-5 update and after the step-50 update. The plotted distance curves use post-update values at every step.",
    "de": "Akzeptanz und Verlustsenkung beziehen sich auf 40 Direct-Aktualisierungen in vier Läufen je Gruppe. Der Abstandsvergleich nutzt die Mittelwerte der vier Läufe vor der Aktualisierung in Schritt 5 und danach in Schritt 50. Die Kurven verwenden für jeden Schritt die Werte nach der Aktualisierung."
  },
  "metrics": {
    "zh": "终图指标",
    "en": "Final-image metrics",
    "de": "Endbildmetriken"
  },
  "metricsNote": {
    "zh": "每格按 seed 100 / 101 排列。棒球的两列二维误差分别以原图老师和源姿态为参考，均用整张画布对角线归一化。角度由终图的 HybrIK 遮挡骨与原图老师比较得到。",
    "en": "Cells show seeds 100 / 101. The two baseball 2D error columns use the original-image teacher and the source pose as references. Both are normalized by the full canvas diagonal. Angles compare occluded bones estimated by HybrIK in the final image to the original-image teacher.",
    "de": "Die Zellen zeigen Seeds 100 / 101. Die beiden Baseball-2D-Fehler verwenden die Zielpose aus dem Originalbild beziehungsweise die Quellpose als Referenz. Beide sind auf die Diagonale der gesamten Bildfläche normiert. Die Winkel vergleichen die von HybrIK im Endbild geschätzten verdeckten Knochen mit der Zielpose aus dem Originalbild."
  },
  "oracleError": {
    "zh": "原图老师误差",
    "en": "Error to original-image teacher",
    "de": "Fehler zur Zielpose aus dem Originalbild"
  },
  "sourceError": {
    "zh": "源姿态误差",
    "en": "Error to source pose",
    "de": "Fehler zur Quellpose"
  },
  "angle": {
    "zh": "遮挡骨角度",
    "en": "Occluded-bone angle",
    "de": "Winkel verdeckter Knochen"
  },
  "conclusion": {
    "zh": "结论",
    "en": "Conclusions",
    "de": "Fazit"
  },
  "find1": {
    "zh": "本实验的 kp25d 早期读数不足以建老师。第 1–5 步没有读对被遮挡肢体，KN 比黑框 HybrIK 多约 20–24° 的误差。上一批 kp25d 在成图上可以读准，这次在早期 latent 上失准。",
    "en": "The early kp25d readouts did not provide a usable teacher in this experiment. Readouts at steps 1–5 misplaced occluded limbs, and KN added about 20–24° of error over raw black-input HybrIK. kp25d could read the finished images accurately in the previous batch and failed on the early latents here.",
    "de": "Die frühen kp25d-Auslesungen lieferten in diesem Experiment keine brauchbare Zielpose. In Schritt 1–5 wurden verdeckte Gliedmaßen falsch lokalisiert. KN lag rund 20–24° über HybrIK direkt auf dem maskierten Bild. Im früheren Batch konnte kp25d fertige Bilder präzise auslesen. Hier gelang das in frühen Latents nicht."
  },
  "find2": {
    "zh": "KN 老师更差，棒球有些指标仍优于 T4a_off。KN_off 把投球臂伸出，原图老师误差降到 0.014 / 0.027（T4a_off 为 0.034 / 0.039），却多画了一只手套。终图能看出这个关节指标漏掉的错误。",
    "en": "Several KN runs improved the baseball metric over T4a_off despite the worse teacher. KN_off extended the throwing arm and lowered the original-image teacher error to 0.014 / 0.027 from 0.034 / 0.039, while adding a glove. The final images expose an error the joint metric misses.",
    "de": "Mehrere KN-Läufe verbesserten trotz der schlechteren Zielpose die Baseball-Metrik gegenüber T4a_off. KN_off streckte den Wurfarm und senkte den Fehler zur Zielpose aus dem Originalbild von 0,034 / 0,039 auf 0,014 / 0,027, erzeugte dabei aber einen zusätzlichen Handschuh. Die Endbilder zeigen diesen Fehler, den die Gelenkmetrik übersieht."
  },
  "find3": {
    "zh": "仅用 kp25d Direct 几乎没有改善。KN_Dk 的终图接近 B0，棒球仍未伸出投球臂。两组 kp25d Direct 的平均单步损失降幅约为 4–7%，与此前 Direct 单独几乎无作用的观察一致。这组对照显示，伸臂主要来自 Spatial。",
    "en": "kp25d Direct alone produced little improvement. KN_Dk looked much like B0 and failed to extend the throwing arm in baseball. Per-update loss fell by about 4–7% on average across the two kp25d Direct groups, consistent with earlier observations of Direct alone. The comparison attributes most of the arm extension to Spatial.",
    "de": "kp25d Direct allein brachte kaum Verbesserung. KN_Dk sah ähnlich aus wie B0 und streckte den Baseball-Wurfarm nicht. In den beiden kp25d-Direct-Gruppen sank der Verlust je Aktualisierung im Mittel um etwa 4–7 %, im Einklang mit früheren Beobachtungen zu Direct allein. Der Vergleich deutet darauf hin, dass vor allem Spatial den Arm streckt."
  },
  "find4": {
    "zh": "每组只有 2 案例 × 2 seed，结果只提供方向。下一步可直接试黑框 HybrIK 读数作为老师，省去 NRDF。",
    "en": "Each group covers only two cases and two seeds, so the results indicate a trend. A next test could use raw black-input HybrIK as the teacher with no NRDF fit.",
    "de": "Jede Gruppe umfasst nur zwei Fälle und zwei Seeds. Die Ergebnisse zeigen daher eine Tendenz. Ein nächster Versuch könnte HybrIK direkt auf dem maskierten Bild als Zielpose verwenden und die NRDF-Anpassung weglassen."
  },
  "exceptions": {
    "zh": "运行异常",
    "en": "Run incident",
    "de": "Störung beim Lauf"
  },
  "exceptionNote": {
    "zh": "第一次在首个采样步骤因控制器缺少 spatial_step_size 属性而崩溃，完成 0 条。修复后在原批次目录重跑，复用老师和早期读数缓存，20 / 20 完成且无失败。",
    "en": "The first attempt crashed at the initial sampling step because the controller lacked spatial_step_size. No runs completed. After the fix, generation restarted in the same batch directory, reused cached teachers and readouts, and completed 20 / 20 runs without failures.",
    "de": "Der erste Versuch brach im ersten Sampling-Schritt ab, weil dem Controller spatial_step_size fehlte. Kein Lauf wurde abgeschlossen. Nach der Korrektur startete die Generierung im selben Batch-Verzeichnis mit den gespeicherten Zielposen und Auslesungen neu. Alle 20 / 20 Läufe wurden ohne Fehler abgeschlossen."
  },
  "appendix": {
    "zh": "附录 · 网球二维误差",
    "en": "Appendix · Tennis 2D error",
    "de": "Anhang · Tennis-2D-Fehler"
  },
  "appendixNote": {
    "zh": "每格按 seed 100 / 101 排列。网球的原图老师误差在约 0.06 和 0.20 附近跳动，实际范围约为 0.027–0.243。T4o_off 也从 0.027 跳到 0.243，疑似关节配对不稳。",
    "en": "Cells show seeds 100 / 101. The tennis error to the original-image teacher jumps between values around 0.06 and 0.20, with an observed range of about 0.027–0.243. Even T4o_off jumps from 0.027 to 0.243, suggesting unstable joint matching.",
    "de": "Die Zellen zeigen Seeds 100 / 101. Der Tennisfehler zur Zielpose aus dem Originalbild springt zwischen Werten um 0,06 und 0,20. Die beobachtete Spanne reicht von etwa 0,027 bis 0,243. Auch T4o_off springt von 0,027 auf 0,243, was auf instabile Gelenkzuordnung hindeutet."
  }
};
window.KN_TEACHER_REPORT = {
  "batch": "kn_teacher_20261203_090459_ws2",
  "cases": [
    {
      "id": "ann_477320/arm",
      "ann": 477320,
      "label": {
        "zh": "棒球",
        "en": "Baseball",
        "de": "Baseball"
      },
      "final": "../../1203/kn_teacher_20261203_090459_ws2/analysis/ann_477320_arm_final.png",
      "direct": "../../1203/kn_teacher_20261203_090459_ws2/analysis/ann_477320_arm_direct.png"
    },
    {
      "id": "ann_430225/lower_right_region",
      "ann": 430225,
      "label": {
        "zh": "网球",
        "en": "Tennis",
        "de": "Tennis"
      },
      "final": "../../1203/kn_teacher_20261203_090459_ws2/analysis/ann_430225_lower_right_region_final.png",
      "direct": "../../1203/kn_teacher_20261203_090459_ws2/analysis/ann_430225_lower_right_region_direct.png"
    }
  ],
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "spatial": "baseline",
      "source": "sx_pose2d_20261202_053142_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.05183044063164677,
          "oracle_final_mask_error_diag": 0.05886481328265603,
          "hidden_bone_deg": 54.252362891679056,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.11818729518438097,
          "oracle_final_mask_error_diag": 0.12740292629903105,
          "hidden_bone_deg": 85.43975940230442,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06479338120304341,
          "hidden_bone_deg": 15.374236977077985,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.04930843345951538,
          "hidden_bone_deg": 19.03908201443076,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.08500886790801387,
        "hybrik_hidden_to_oracle_deg": 43.526360321373055
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": true
    },
    {
      "id": "T4a_off",
      "spatial": "officialStep0",
      "dose": 0.586,
      "short": "T4a_off",
      "source": "sx_pose2d_20261202_053142_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.034371227050108574,
          "oracle_final_mask_error_diag": 0.033692485391356615,
          "hidden_bone_deg": 20.282165338984953,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/runs/T4a_fixed_every5_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.033412818712133925,
          "oracle_final_mask_error_diag": 0.03901311589331223,
          "hidden_bone_deg": 16.893223763287583,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_477320_arm/runs/T4a_fixed_every5_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06076959338514858,
          "hidden_bone_deg": 25.548175681961233,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.22698802352736663,
          "hidden_bone_deg": 19.285877264746574,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4a_off/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03389202288112125,
        "hybrik_hidden_to_oracle_deg": 20.502360512245083
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": true
    },
    {
      "id": "D0t1_off",
      "spatial": "officialStep0",
      "direct": "directD0",
      "dose": 1,
      "short": "D0t1_off",
      "source": "sx_pose2d_20261202_053142_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.04032115216128411,
          "oracle_final_mask_error_diag": 0.03746842124422252,
          "hidden_bone_deg": 36.93901919850195,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/gifs/D0t1_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/gifs/D0t1_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/runs/D0t1_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.043691573550520675,
          "oracle_final_mask_error_diag": 0.04722225623210018,
          "hidden_bone_deg": 33.90987184732122,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/gifs/D0t1_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/gifs/D0t1_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_477320_arm/runs/D0t1_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06642251065212113,
          "hidden_bone_deg": 22.21585741916384,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/gifs/D0t1_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/gifs/D0t1_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/runs/D0t1_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.08227768670767636,
          "hidden_bone_deg": 38.05911110833453,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/gifs/D0t1_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/gifs/D0t1_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/D0t1_off/ann_430225_lower_right_region/runs/D0t1_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.042006362855902396,
        "hybrik_hidden_to_oracle_deg": 32.780964893330385
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": true
    },
    {
      "id": "KN_off",
      "spatial": "officialKN",
      "dose": 0.586,
      "short": "KN_off",
      "source": "kn_teacher_20261203_090459_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.009427248581584759,
          "oracle_final_mask_error_diag": 0.013668433633625009,
          "hidden_bone_deg": 20.644278155696924,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.02111966708210254,
          "oracle_final_mask_error_diag": 0.027168157497061474,
          "hidden_bone_deg": 33.861582588924406,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06826801371234396,
          "hidden_bone_deg": 14.967098829561333,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.2303077220676354,
          "hidden_bone_deg": 10.84380146474314,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.01527345783184365,
        "hybrik_hidden_to_oracle_deg": 20.07919025973145
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": false
    },
    {
      "id": "KN_k25",
      "spatial": "kpKN",
      "dose": 1,
      "scale": 1.707,
      "short": "KN_k25",
      "source": "kn_teacher_20261203_090459_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.009941171216903317,
          "oracle_final_mask_error_diag": 0.0121090502925549,
          "hidden_bone_deg": 24.689498141522506,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_k25_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_k25_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_k25_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.03949167666004906,
          "oracle_final_mask_error_diag": 0.04766389827649414,
          "hidden_bone_deg": 26.60200090631323,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_k25_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_k25_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_k25_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.19746853224299038,
          "hidden_bone_deg": 43.21878919688307,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_k25_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_k25_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_k25_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.19424816073455575,
          "hidden_bone_deg": 11.22184064761891,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_k25_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_k25_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_k25_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.024716423938476187,
        "hybrik_hidden_to_oracle_deg": 26.433032223084428
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": false
    },
    {
      "id": "KN_D0",
      "spatial": "officialKN",
      "direct": "directKN",
      "dose": 1,
      "short": "KN_D0",
      "source": "kn_teacher_20261203_090459_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.015246327563163289,
          "oracle_final_mask_error_diag": 0.019083037187414845,
          "hidden_bone_deg": 34.38492325129272,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_D0_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.020420999588947938,
          "oracle_final_mask_error_diag": 0.02486277563500382,
          "hidden_bone_deg": 36.0315089695211,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_D0_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.19112946695419314,
          "hidden_bone_deg": 10.671823727378934,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_D0_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06737356288163489,
          "hidden_bone_deg": 15.40210315491267,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_D0_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.017833663576055613,
        "hybrik_hidden_to_oracle_deg": 24.122589775776355
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": false
    },
    {
      "id": "KN_D0k",
      "spatial": "officialKN",
      "direct": "directKp",
      "dose": 1,
      "short": "KN_D0k",
      "source": "kn_teacher_20261203_090459_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.020711521393217233,
          "oracle_final_mask_error_diag": 0.026243988033982674,
          "hidden_bone_deg": 18.486083785446127,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0k_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0k_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_D0k_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.01921360629082817,
          "oracle_final_mask_error_diag": 0.024430319198325324,
          "hidden_bone_deg": 44.98633698700742,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0k_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_D0k_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_D0k_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.1780174587257443,
          "hidden_bone_deg": 18.781087700730847,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0k_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0k_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_D0k_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.06797309774682893,
          "hidden_bone_deg": 13.853477354175189,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0k_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_D0k_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_D0k_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.019962563842022704,
        "hybrik_hidden_to_oracle_deg": 24.026746456839895
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": false
    },
    {
      "id": "KN_Dk",
      "direct": "directKp",
      "short": "KN_Dk",
      "source": "kn_teacher_20261203_090459_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.11942274166431707,
          "oracle_final_mask_error_diag": 0.12811748203587872,
          "hidden_bone_deg": 79.09574783635767,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_Dk_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_Dk_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_Dk_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": 0.11767987636677876,
          "oracle_final_mask_error_diag": 0.1268341006146019,
          "hidden_bone_deg": 83.68558851600102,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_Dk_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/gifs/KN_Dk_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_477320_arm/runs/KN_Dk_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.060281028751959495,
          "hidden_bone_deg": 16.23070623720354,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_Dk_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_Dk_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_Dk_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kn_teacher_20261203_090459_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.22830712793203548,
          "hidden_bone_deg": 17.363262736588176,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_Dk_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/KN_Dk_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/outputs/stage1/ann_430225_lower_right_region/runs/KN_Dk_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.11855130901554792,
        "hybrik_hidden_to_oracle_deg": 49.093826331537606
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": false
    },
    {
      "id": "T4o_off",
      "spatial": "officialOracle",
      "dose": 0.586,
      "short": "T4o_off",
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.01879561305699181,
          "oracle_final_mask_error_diag": 0.009527571176922376,
          "hidden_bone_deg": 18.191578650626397,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.02090537158579356,
          "oracle_final_mask_error_diag": 0.010351390597469645,
          "hidden_bone_deg": 21.903013255228785,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_477320_arm/runs/T4o_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.026761963665151958,
          "hidden_bone_deg": 9.948128076858254,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.2425377979520121,
          "hidden_bone_deg": 11.261331065253085,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/T4o_off/ann_430225_lower_right_region/runs/T4o_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.019850492321392684,
        "hybrik_hidden_to_oracle_deg": 15.326012761991631
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": true
    },
    {
      "id": "K25ot1",
      "spatial": "kpOracle",
      "dose": 1,
      "short": "K25ot1",
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.03500751285938909,
          "oracle_final_mask_error_diag": 0.043188349278301535,
          "hidden_bone_deg": 51.84240204450037,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/gifs/K25ot1_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/gifs/K25ot1_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/runs/K25ot1_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.010830113284276287,
          "oracle_final_mask_error_diag": 0.00736771682167102,
          "hidden_bone_deg": 10.334758696744208,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/gifs/K25ot1_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/gifs/K25ot1_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_477320_arm/runs/K25ot1_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.19562569349822964,
          "hidden_bone_deg": 6.53470196142803,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/gifs/K25ot1_seed100_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/gifs/K25ot1_seed100_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/runs/K25ot1_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "oracle_final_mask_error_diag": 0.05053708484669837,
          "hidden_bone_deg": 11.215129880713459,
          "full": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/gifs/K25ot1_seed101_full.webp",
          "focus": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/gifs/K25ot1_seed101_steps040-060.webp",
          "final": "../../1203/kn_teacher_20261203_090459_ws2/references/K25ot1/ann_430225_lower_right_region/runs/K25ot1_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.02291881307183269,
        "hybrik_hidden_to_oracle_deg": 19.981748145846517
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4
      },
      "n": 4,
      "reused": true
    }
  ],
  "seeds": [
    100,
    101
  ],
  "visual": {
    "KN_off": [
      {
        "zh": "两条都伸臂，末端多出类似棕色手套的物体。原有手套在另一只手上。",
        "en": "Both runs extend the arm and add a brown glove-like object at its end. The other hand already wears a glove.",
        "de": "Beide Läufe strecken den Arm und erzeugen am Ende ein braunes, handschuhähnliches Objekt. Die andere Hand trägt bereits einen Handschuh."
      },
      {
        "zh": "两条都较干净。",
        "en": "Both runs are relatively clean.",
        "de": "Beide Läufe sind vergleichsweise sauber."
      }
    ],
    "KN_k25": [
      {
        "zh": "Seed 100 多出一块写字的牌子。",
        "en": "Seed 100 adds a sign with lettering.",
        "de": "Seed 100 erzeugt ein zusätzliches Schild mit Schrift."
      },
      null
    ],
    "KN_D0": [
      {
        "zh": "投球臂伸出，末端呈手套状。",
        "en": "The throwing arm extends and ends in a glove-like shape.",
        "de": "Der Wurfarm ist ausgestreckt und endet in einer handschuhähnlichen Form."
      },
      {
        "zh": "Seed 100 的手发糊，seed 101 的胸前出现篮子状物体。",
        "en": "The hand is blurry in seed 100. A basket-like object appears at the chest in seed 101.",
        "de": "In Seed 100 ist die Hand unscharf. In Seed 101 erscheint ein korbähnliches Objekt vor der Brust."
      }
    ],
    "KN_D0k": [
      {
        "zh": "投球臂伸出，末端呈手套状。",
        "en": "The throwing arm extends and ends in a glove-like shape.",
        "de": "Der Wurfarm ist ausgestreckt und endet in einer handschuhähnlichen Form."
      },
      {
        "zh": "Seed 101 的胸前出现篮子状物体。",
        "en": "A basket-like object appears at the chest in seed 101.",
        "de": "In Seed 101 erscheint ein korbähnliches Objekt vor der Brust."
      }
    ],
    "KN_Dk": [
      {
        "zh": "两条在投球臂的位置都只留下漂浮的球。B0 同样没有伸出的投球臂，seed 100 仍可见收在身边的手。",
        "en": "A floating ball occupies the throwing-arm region in both runs. B0 also lacks an extended throwing arm, with a tucked hand still visible in seed 100.",
        "de": "In beiden Läufen schwebt ein Ball im Bereich des Wurfarms. Auch bei B0 fehlt der ausgestreckte Wurfarm. In Seed 100 ist dort noch die angezogene Hand sichtbar."
      },
      {
        "zh": "Seed 101 右下角出现额外的两只手，B0 同一 seed 也可见。",
        "en": "Two extra hands appear at the lower right in seed 101, as they do in B0 for the same seed.",
        "de": "In Seed 101 erscheinen rechts unten zwei zusätzliche Hände, wie auch bei B0 mit demselben Seed."
      }
    ],
    "T4o_off": [
      {
        "zh": "两条都干净地伸出未戴手套的投球手，seed 101 的手中可见球。",
        "en": "Both runs show a clean, bare throwing hand on an extended arm. Seed 101 visibly holds a ball.",
        "de": "Beide Läufe zeigen eine sauber ausgeformte Wurfhand ohne Handschuh am ausgestreckten Arm. In Seed 101 hält diese Hand sichtbar einen Ball."
      },
      null
    ]
  },
  "teachers": [
    {
      "id": "black",
      "angles": [
        [
          30.967679297580293,
          30.967679297580293
        ],
        [
          40.52555626630887,
          40.52555626630887
        ]
      ]
    },
    {
      "id": "step0",
      "angles": [
        [
          36.35136569409918,
          36.35136569409918
        ],
        [
          50.780587704197366,
          50.780587704197366
        ]
      ]
    },
    {
      "id": "spliced",
      "angles": [
        [
          44.26385017152478,
          47.920627601047556
        ],
        [
          56.59575045873047,
          55.09356908328791
        ]
      ]
    },
    {
      "id": "fitted",
      "angles": [
        [
          54.72648638459074,
          55.2252701778352
        ],
        [
          63.03484445868044,
          60.10549547646826
        ]
      ]
    },
    {
      "id": "single",
      "angles": [
        [
          41.255967906597824,
          41.77371664493501,
          43.82757669290581
        ],
        [
          42.68602793817399,
          52.13180379478082,
          61.05744720133673
        ]
      ]
    }
  ],
  "direct": [
    {
      "id": "KN_D0",
      "accepted": 40,
      "total": 40,
      "drop": 17.423297503792714,
      "start": 47.128326416015625,
      "end": 48.80116081237793
    },
    {
      "id": "KN_D0k",
      "accepted": 40,
      "total": 40,
      "drop": 4.1061514872145555,
      "start": 47.12836313247681,
      "end": 37.89069747924805
    },
    {
      "id": "KN_Dk",
      "accepted": 40,
      "total": 40,
      "drop": 6.762796210371254,
      "start": 40.63443422317505,
      "end": 36.80156707763672
    }
  ],
  "files": {
    "teacher": "../../1203/kn_teacher_20261203_090459_ws2/teacher_check.csv",
    "teacherImage": "../../1203/kn_teacher_20261203_090459_ws2/teacher_check.png",
    "trajectories": "../../1203/kn_teacher_20261203_090459_ws2/analysis/trajectories.csv",
    "direct": "../../1203/kn_teacher_20261203_090459_ws2/analysis/direct_steps.csv",
    "failure": "../../1203/kn_teacher_20261203_090459_ws2/failed_attempt1/worker.generate.gpu0.log"
  }
};
