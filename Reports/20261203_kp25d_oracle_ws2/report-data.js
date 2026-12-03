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
  "title": {
    "zh": "kp25d v2 首次引导与原图 HybrIK 老师",
    "en": "First guidance with kp25d v2 and an original-image HybrIK teacher",
    "de": "Erste Guidance mit kp25d v2 und HybrIK-Zielpose aus dem Originalbild"
  },
  "question": {
    "zh": "换成无遮挡原图的 HybrIK 骨架后，目标质量、读出头和更新方式分别怎样影响补图？",
    "en": "With a HybrIK skeleton from the unmasked original, how do target quality, the readout head and the update rule affect inpainting?",
    "de": "Wie wirken sich Zielqualität, Readout-Kopf und Update-Regel auf das Inpainting aus, wenn die HybrIK-Zielpose aus dem unmaskierten Originalbild stammt?"
  },
  "scope": {
    "zh": "2026-12-03 · ws2 · FP32 · 网球 430225、棒球 477320 · Seed 100 / 101",
    "en": "2026-12-03 · ws2 · FP32 · Tennis 430225 and baseball 477320 · Seeds 100 / 101",
    "de": "2026-12-03 · ws2 · FP32 · Tennis 430225 und Baseball 477320 · Seeds 100 / 101"
  },
  "why": {
    "zh": "为什么做",
    "en": "Motivation",
    "de": "Motivation"
  },
  "background": {
    "zh": "kp25d v2 给 SMPL 的 24 个关节各输出一张热图和一张深度图。离线评估的遮挡骨误差约 33°，但棒球和女子网球的案例图中，被遮挡的手臂读得对。这是该头首次用于引导。",
    "en": "For each of the 24 SMPL joints, kp25d v2 outputs a heatmap and a depth map. Its offline error on occluded bones was about 33°, yet it read the occluded arms correctly in the baseball and women’s tennis examples. This is its first use for guidance.",
    "de": "kp25d v2 gibt für jedes der 24 SMPL-Gelenke eine Heatmap und eine Tiefenkarte aus. Der Offline-Winkelfehler verdeckter Knochen lag bei etwa 33°. In den Beispielen zu Baseball und Damentennis erfasste der Kopf die verdeckten Arme korrekt. Hier kommt er erstmals für Guidance zum Einsatz."
  },
  "setup": {
    "zh": "用 HybrIK 从无遮挡原图读出 3D 骨架，作为固定老师。引导只用 Spatial，省去 NRDF 和 Direct，并加入官方 RG 更新对照。原图在实际补图时不可用，因此这个老师用来估计目标质量的上限。",
    "en": "HybrIK reads a 3D skeleton from the unmasked original to set the fixed teacher. Guidance runs Spatial without NRDF or Direct and includes an official RG update comparison. The original is unavailable during real inpainting, so this teacher probes the upper bound from better targets.",
    "de": "HybrIK liest das 3D-Skelett aus dem unmaskierten Originalbild als feste Zielpose aus. Die Guidance verwendet Spatial ohne NRDF und Direct und vergleicht auch die offizielle RG-Aktualisierung. Das Originalbild steht beim praktischen Inpainting nicht zur Verfügung. Die Zielpose dient daher als Oracle für die erreichbare Zielqualität."
  },
  "teachers": {
    "zh": "原图 HybrIK 老师",
    "en": "Original-image HybrIK teacher",
    "de": "HybrIK-Zielpose aus dem Originalbild"
  },
  "depth": {
    "zh": "深度以骨盆为零点，换算到画布横向像素尺度后除以画布宽度，与 kp25d 训练标签一致。CPU 热图往返误差约 0.0003 网格像素。",
    "en": "Depth is pelvis-relative, converted to horizontal canvas pixels and divided by canvas width, matching the kp25d training labels. The CPU heatmap round-trip error was about 0.0003 grid pixels.",
    "de": "Die Tiefe wird relativ zum Becken auf die horizontale Pixelskala der Leinwand umgerechnet und durch deren Breite geteilt. Das entspricht den kp25d-Trainingslabels. Der CPU-Rundlauffehler der Heatmaps betrug etwa 0,0003 Rasterpixel."
  },
  "teacherImage": {
    "zh": "原图叠加老师骨架",
    "en": "Teacher skeleton over the original",
    "de": "Zielskelett über dem Originalbild"
  },
  "poseImage": {
    "zh": "彩色骨架目标",
    "en": "Colour skeleton target",
    "de": "Farbiges Zielskelett"
  },
  "groups": {
    "zh": "分组与复用来源",
    "en": "Groups and reused batches",
    "de": "Gruppen und wiederverwendete Batches"
  },
  "group": {
    "zh": "组",
    "en": "Group",
    "de": "Gruppe"
  },
  "head": {
    "zh": "头",
    "en": "Head",
    "de": "Kopf"
  },
  "target": {
    "zh": "目标",
    "en": "Target",
    "de": "Ziel"
  },
  "update": {
    "zh": "更新",
    "en": "Update",
    "de": "Update"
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
  "official": {
    "zh": "官方",
    "en": "Official",
    "de": "Offiziell"
  },
  "step0": {
    "zh": "第 0 步遮挡输入的 HybrIK 2D 骨架",
    "en": "HybrIK 2D skeleton from the masked step-0 input",
    "de": "HybrIK-2D-Skelett aus der maskierten Eingabe bei Schritt 0"
  },
  "oracleColour": {
    "zh": "原图 HybrIK 投影成彩色骨架",
    "en": "Colour skeleton projected from original-image HybrIK",
    "de": "Farbig projiziertes Skelett aus dem Originalbild"
  },
  "oracleJoints": {
    "zh": "原图 HybrIK 的 24 个关节 xy + 深度，沿用训练损失，框内关节 ×2",
    "en": "Original-image HybrIK xy and depth for 24 joints, using the training loss with 2× weight inside the mask box",
    "de": "HybrIK-xy und -Tiefe aus dem Originalbild für 24 Gelenke, mit Trainingsverlust und doppeltem Gewicht im Maskenrechteck"
  },
  "rms0586": {
    "zh": "RMS 1/s · 第 5、10、…、50 步 · Σ 0.586",
    "en": "RMS 1/s · Steps 5, 10, …, 50 · Σ 0.586",
    "de": "RMS 1/s · Schritte 5, 10, …, 50 · Σ 0,586"
  },
  "rms1": {
    "zh": "RMS 1/s · 第 5、10、…、50 步 · Σ 1.0",
    "en": "RMS 1/s · Steps 5, 10, …, 50 · Σ 1.0",
    "de": "RMS 1/s · Schritte 5, 10, …, 50 · Σ 1,0"
  },
  "adamw": {
    "zh": "官方 RG · 第 1–50 采样步每步新建 AdamW · lr 0.02",
    "en": "Official RG · Fresh AdamW at each sampling step 1–50 · lr 0.02",
    "de": "Offizielles RG · Neuer AdamW je Sampling-Schritt 1–50 · lr 0,02"
  },
  "baseline": {
    "zh": "无引导的 SDXL 补图",
    "en": "Unguided SDXL inpainting",
    "de": "SDXL-Inpainting ohne Guidance"
  },
  "final": {
    "zh": "最终图总览与 GIF",
    "en": "Final images and GIFs",
    "de": "Endbilder und GIFs"
  },
  "boardNote": {
    "zh": "总览上排为 seed 100，下排为 seed 101。横向滚动查看各组，点击图像可放大。",
    "en": "The top row is seed 100 and the bottom row is seed 101. Scroll across groups and select an image to enlarge it.",
    "de": "Oben steht Seed 100, unten Seed 101. Horizontal scrollen, um alle Gruppen zu sehen. Zum Vergrößern das Bild auswählen."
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
  "comparison": {
    "zh": "对照",
    "en": "Comparison",
    "de": "Vergleich"
  },
  "gif": {
    "zh": "GIF 对照",
    "en": "GIF comparison",
    "de": "GIF-Vergleich"
  },
  "gifMode": {
    "zh": "播放范围",
    "en": "Playback range",
    "de": "Wiedergabebereich"
  },
  "full": {
    "zh": "完整轨迹",
    "en": "Full trajectory",
    "de": "Vollständiger Verlauf"
  },
  "focus": {
    "zh": "第 40–60 步",
    "en": "Steps 40–60",
    "de": "Schritte 40–60"
  },
  "replay": {
    "zh": "重播 GIF",
    "en": "Replay GIFs",
    "de": "GIFs neu starten"
  },
  "finalFrame": {
    "zh": "终图",
    "en": "Final image",
    "de": "Endbild"
  },
  "close": {
    "zh": "关闭",
    "en": "Close",
    "de": "Schließen"
  },
  "original": {
    "zh": "打开原尺寸图像",
    "en": "Open full-size image",
    "de": "Bild in Originalgröße öffnen"
  },
  "visual": {
    "zh": "放大核对",
    "en": "Visual inspection",
    "de": "Sichtprüfung"
  },
  "heatmaps": {
    "zh": "被遮挡关节热图与距离",
    "en": "Occluded-joint heatmaps and distance",
    "de": "Heatmaps und Abstand verdeckter Gelenke"
  },
  "heatNote": {
    "zh": "每张热图总览从左到右为第 5、30、50 步。行对应三组 kp25d 引导及各自的两个 seed。",
    "en": "Each heatmap board shows steps 5, 30 and 50 from left to right. Its rows cover the three kp25d guidance groups and both seeds.",
    "de": "Jede Heatmap-Übersicht zeigt von links nach rechts Schritt 5, 30 und 50. Die Zeilen zeigen die drei kp25d-Gruppen mit je zwei Seeds."
  },
  "traceTitle": {
    "zh": "K25o · seed 100 · 被遮挡关节到老师的平均 xy 距离",
    "en": "K25o · seed 100 · Mean xy distance from occluded joints to the teacher",
    "de": "K25o · Seed 100 · Mittlerer xy-Abstand verdeckter Gelenke zur Zielpose"
  },
  "traceNote": {
    "zh": "距离来自 Euler 更新前的步骤记录，启用引导的步使用 Spatial 更新后的读出。两个案例到第 50 步均比第 1 步更接近老师，棒球在第 30 步后有所回升。",
    "en": "Distances come from records before the Euler update, using the post-Spatial readout on guided steps. Both cases end step 50 closer to the teacher than at step 1. The baseball distance rises between steps 30 and 50.",
    "de": "Die Abstände stammen aus den Aufzeichnungen vor dem Euler-Update. Bei aktiver Guidance wird der Readout nach dem Spatial-Update verwendet. In beiden Fällen ist der Abstand bei Schritt 50 kleiner als bei Schritt 1. Beim Baseball steigt er zwischen Schritt 30 und 50 wieder etwas an."
  },
  "step": {
    "zh": "采样步",
    "en": "Sampling step",
    "de": "Sampling-Schritt"
  },
  "metrics": {
    "zh": "指标",
    "en": "Metrics",
    "de": "Kennzahlen"
  },
  "metricsNote": {
    "zh": "每格按 seed 100 / 101 排列。两种遮挡区误差都按整张画布的对角线归一化，只统计可匹配关节。棒球用源图姿态标注。网球缺少源图姿态标注，因此列出终图 HybrIK 到原图老师的遮挡骨角度，以及终图 OpenPose 到原图 HybrIK 2D 投影的 oracle 误差。",
    "en": "Each cell lists seed 100 / 101. Both mask errors use matched joints and normalize by the full canvas diagonal. Baseball uses the source pose annotation. Tennis lacks a source pose annotation, so the table reports the angle from final-image HybrIK to the original-image teacher for occluded bones and the oracle error from final OpenPose to the original-image HybrIK 2D projection.",
    "de": "Jede Zelle zeigt Seed 100 / 101. Beide Maskenfehler beziehen sich auf zugeordnete Gelenke und sind mit der Diagonale der gesamten Leinwand normiert. Baseball verwendet die Posenannotation des Quellbilds. Für Tennis fehlt diese Annotation. Die Tabelle zeigt daher den Winkel verdeckter Knochen zwischen HybrIK im Endbild und der Zielpose aus dem Originalbild sowie den Oracle-Fehler zwischen OpenPose im Endbild und der 2D-HybrIK-Projektion aus dem Originalbild."
  },
  "matches": {
    "zh": "匹配 {counts}",
    "en": "Matched {counts}",
    "de": "Zuordnung {counts}"
  },
  "error": {
    "zh": "棒球遮挡区误差",
    "en": "Baseball mask error",
    "de": "Baseball-Maskenfehler"
  },
  "angle": {
    "zh": "到老师的遮挡骨角度",
    "en": "Occluded-bone angle to teacher",
    "de": "Winkel verdeckter Knochen zur Zielpose"
  },
  "oracleError": {
    "zh": "网球 oracle 遮挡区误差",
    "en": "Tennis oracle mask error",
    "de": "Tennis-Oracle-Maskenfehler"
  },
  "metricHint": {
    "zh": "角度与误差越低越接近各自的目标，终图是否画出了完整手臂和多余物体要结合上面的图判断。",
    "en": "Lower angles and errors indicate closer agreement with their respective targets. The images above show whether the arm is complete and whether extra objects appear.",
    "de": "Kleinere Winkel und Fehler bedeuten eine größere Übereinstimmung mit dem jeweiligen Ziel. Ob der Arm vollständig ist und zusätzliche Objekte auftreten, zeigen die Bilder oben."
  },
  "conclusion": {
    "zh": "结论",
    "en": "Conclusions",
    "de": "Fazit"
  },
  "find1": {
    "zh": "原图老师带来最大的整体提升。仅替换官方头的目标（T4a_off → T4o_off），棒球误差从 0.034 / 0.033 降到 0.019 / 0.021，网球角度从 25.5° / 19.3° 降到 9.9° / 11.3°。四条轨迹的手臂都完整清楚，网球 seed 101 底边有一小段字样。结果指向 T4a 当前的主要瓶颈是第 0 步目标质量。",
    "en": "The original-image teacher gave the largest overall gain. Changing only the official head’s target (T4a_off → T4o_off) reduced baseball error from 0.034 / 0.033 to 0.019 / 0.021 and tennis angles from 25.5° / 19.3° to 9.9° / 11.3°. All four arms are complete and clear, with a small text-like mark at the bottom of tennis seed 101. This points to step-0 target quality as the main bottleneck for T4a.",
    "de": "Die Zielpose aus dem Originalbild brachte insgesamt die größte Verbesserung. Beim offiziellen Kopf senkte allein der Zielwechsel (T4a_off → T4o_off) den Baseball-Fehler von 0,034 / 0,033 auf 0,019 / 0,021 und die Tenniswinkel von 25,5° / 19,3° auf 9,9° / 11,3°. In allen vier Endbildern ist der Arm vollständig und klar zu erkennen. Im Tennis-Seed 101 steht am unteren Rand eine kleine schriftartige Spur. Das spricht dafür, dass die Qualität der Zielpose aus Schritt 0 T4a derzeit am stärksten begrenzt."
  },
  "find2": {
    "zh": "kp25d 把部分指标推得更低。网球 seed 100 的最低角度是 6.5–6.7°，但可见拍框状圆圈，seed 101 有多余手臂或球拍状物。棒球 seed 100 的 K25o 和 K25ot1 都生成了漂浮的球，手臂没有伸出。按图像完整性和伪影判断，官方头更稳定。",
    "en": "kp25d brought some scores lower. The lowest tennis seed-100 angles were 6.5–6.7°, with visible racket-like rings. Seed 101 added an extra arm or racket-like object. In baseball seed 100, both K25o and K25ot1 produced a floating ball and failed to extend the arm. The official head was more consistent in arm completeness and artifact control.",
    "de": "kp25d senkte einzelne Messwerte stärker. Die kleinsten Tenniswinkel für Seed 100 lagen bei 6,5–6,7°, mit sichtbaren Schlägerringen. Bei Seed 101 kam ein zusätzlicher Arm oder ein schlägerartiges Objekt hinzu. Im Baseball-Seed 100 erzeugten K25o und K25ot1 einen schwebenden Ball, ohne den Arm auszustrecken. Der offizielle Kopf lieferte gleichmäßigere Ergebnisse bei der Vollständigkeit des Arms und bei Artefakten."
  },
  "find3": {
    "zh": "官方 RG 的每步 AdamW（lr 0.02）在更换老师或头后依旧会出现涂抹、涂鸦或多余物体，与 11 月 23 日的 O1 对照一致。",
    "en": "Official RG’s per-step AdamW update (lr 0.02) still produced smears, scribbles or extra objects after changing the teacher or head, consistent with the Nov. 23 O1 comparison.",
    "de": "Auch nach dem Wechsel der Zielpose oder des Kopfes erzeugte das offizielle RG mit AdamW je Schritt (lr 0,02) Schlieren, Kritzeleien oder zusätzliche Objekte. Das entspricht dem O1-Vergleich vom 23. November."
  },
  "find4": {
    "zh": "原图老师提供 oracle 上限。每组只有 2 案例 × 2 seed，结果只说明方向。下一步是从遮挡输入得到更接近原图骨架的第 0 步目标。",
    "en": "The original-image teacher provides an oracle upper bound. Each group covers two cases and two seeds, so the results indicate a direction. The next step is to estimate a step-0 target closer to the original-image skeleton from the masked input.",
    "de": "Die Zielpose aus dem Originalbild dient als Oracle-Obergrenze. Zwei Fälle mit je zwei Seeds pro Gruppe erlauben eine erste Tendenz. Als Nächstes soll aus der maskierten Eingabe eine Zielpose für Schritt 0 geschätzt werden, die näher am Skelett des Originalbilds liegt."
  },
  "exceptions": {
    "zh": "异常",
    "en": "Exceptions",
    "de": "Besonderheiten"
  },
  "exceptionNote": {
    "zh": "没有失败轨迹。首次 Codex 实现卡住约 1 小时后重启，实验数据未受影响。",
    "en": "No trajectories failed. The first Codex implementation stalled for about an hour and was restarted. The experiment data was unaffected.",
    "de": "Kein Lauf schlug fehl. Die erste Codex-Implementierung hing etwa eine Stunde und wurde neu gestartet. Die Experimentdaten blieben unverändert."
  }
};
window.KP25D_ORACLE_REPORT = {
  "batch": "kp25d_oracle_20261203_071654_ws2",
  "cases": [
    {
      "id": "ann_477320/arm",
      "ann": 477320,
      "label": {
        "zh": "棒球",
        "en": "Baseball",
        "de": "Baseball"
      },
      "final": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/ann_477320_arm_final.png",
      "heatmaps": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/ann_477320_case_hidden_heatmaps.png",
      "teacher": "../../1203/kp25d_oracle_20261203_071654_ws2/targets/ann_477320/arm/oracle_on_original.png",
      "pose": "../../1203/kp25d_oracle_20261203_071654_ws2/targets/ann_477320/arm/oracle_pose.png",
      "trace": [
        49.06526565551758,
        48.68478775024414,
        49.05669403076172,
        51.77119445800781,
        39.26734924316406,
        39.8567008972168,
        41.132694244384766,
        42.420379638671875,
        44.25164031982422,
        31.84540557861328,
        32.54693603515625,
        33.39083480834961,
        34.16331481933594,
        35.680931091308594,
        26.291305541992188,
        26.43794059753418,
        26.809776306152344,
        27.109264373779297,
        27.593799591064453,
        21.555927276611328,
        21.814191818237305,
        22.12167739868164,
        22.328445434570312,
        22.866294860839844,
        19.65001678466797,
        19.785320281982422,
        19.81969451904297,
        19.746559143066406,
        20.583730697631836,
        18.21906280517578,
        18.278799057006836,
        18.242321014404297,
        18.44632339477539,
        18.403057098388672,
        17.680362701416016,
        17.647424697875977,
        17.691659927368164,
        17.77054786682129,
        17.970767974853516,
        17.24117660522461,
        17.5975341796875,
        17.93265151977539,
        18.344463348388672,
        18.736967086791992,
        19.045242309570312,
        19.3147029876709,
        19.67145538330078,
        19.951393127441406,
        20.183349609375,
        21.907331466674805
      ]
    },
    {
      "id": "ann_430225/lower_right_region",
      "ann": 430225,
      "label": {
        "zh": "网球",
        "en": "Tennis",
        "de": "Tennis"
      },
      "final": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/ann_430225_lower_right_region_final.png",
      "heatmaps": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/ann_430225_case_hidden_heatmaps.png",
      "teacher": "../../1203/kp25d_oracle_20261203_071654_ws2/targets/ann_430225/lower_right_region/oracle_on_original.png",
      "pose": "../../1203/kp25d_oracle_20261203_071654_ws2/targets/ann_430225/lower_right_region/oracle_pose.png",
      "trace": [
        301.18463134765625,
        302.274169921875,
        303.2359924316406,
        304.5711364746094,
        296.5597229003906,
        299.0812683105469,
        300.30780029296875,
        305.96405029296875,
        310.13916015625,
        293.2099304199219,
        294.0428771972656,
        295.2381286621094,
        296.91363525390625,
        297.27410888671875,
        282.4762268066406,
        282.4075012207031,
        279.9313049316406,
        280.5163269042969,
        278.4610290527344,
        250.3986358642578,
        247.57931518554688,
        248.3264923095703,
        247.46487426757812,
        245.66455078125,
        227.4542999267578,
        229.6716766357422,
        232.6538848876953,
        238.29104614257812,
        237.45169067382812,
        205.74923706054688,
        207.1407470703125,
        210.8772430419922,
        213.04098510742188,
        219.4862823486328,
        189.0070343017578,
        192.02529907226562,
        192.99575805664062,
        197.13119506835938,
        200.66293334960938,
        172.59375,
        174.6575164794922,
        179.700927734375,
        183.08599853515625,
        187.9557342529297,
        155.7287139892578,
        157.5022430419922,
        157.7369842529297,
        160.33096313476562,
        163.8806610107422,
        144.9729461669922
      ]
    }
  ],
  "groups": [
    {
      "id": "B0_sdxl_baseline",
      "short": "B0",
      "head": null,
      "target": null,
      "update": "baseline",
      "reused": true,
      "source": "readout_pose2d_20261129_063949_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.05183044063164677,
          "hybrik_hidden_to_oracle_deg": 54.252362891679056,
          "oracle_final_mask_error_diag": 0.05886481328265603,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.11818729518438097,
          "hybrik_hidden_to_oracle_deg": 85.43975940230442,
          "oracle_final_mask_error_diag": 0.12740292629903105,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_477320_arm/runs/B0_sdxl_baseline_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 15.374236977077985,
          "oracle_final_mask_error_diag": 0.06479338120304341,
          "oracle_matched_joints": 1,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 19.03908201443076,
          "oracle_final_mask_error_diag": 0.04930843345951538,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/gifs/B0_sdxl_baseline_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/B0_sdxl_baseline/ann_430225_lower_right_region/runs/B0_sdxl_baseline_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.08500886790801387,
        "hybrik_hidden_to_oracle_deg": 43.526360321373055,
        "oracle_final_mask_error_diag": 0.07509238856106146
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "T4a_off",
      "short": "T4a_off",
      "head": "official",
      "target": "step0",
      "update": "rms0586",
      "reused": true,
      "source": "readout_pose2d_20261129_063949_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.034371227050108574,
          "hybrik_hidden_to_oracle_deg": 20.282165338984953,
          "oracle_final_mask_error_diag": 0.033692485391356615,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/runs/T4a_fixed_every5_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.033412818712133925,
          "hybrik_hidden_to_oracle_deg": 16.893223763287583,
          "oracle_final_mask_error_diag": 0.03901311589331223,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/gifs/T4a_fixed_every5_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_477320_arm/runs/T4a_fixed_every5_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 25.548175681961233,
          "oracle_final_mask_error_diag": 0.06076959338514858,
          "oracle_matched_joints": 1,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 19.285877264746574,
          "oracle_final_mask_error_diag": 0.22698802352736663,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/gifs/T4a_fixed_every5_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_off/ann_430225_lower_right_region/runs/T4a_fixed_every5_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03389202288112125,
        "hybrik_hidden_to_oracle_deg": 20.502360512245083,
        "oracle_final_mask_error_diag": 0.09011580454929602
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "T4at1_off",
      "short": "T4at1_off",
      "head": "official",
      "target": "step0",
      "update": "rms1",
      "reused": true,
      "source": "sx_pose2d_20261202_053142_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.04099244922179798,
          "hybrik_hidden_to_oracle_deg": 36.295214015230016,
          "oracle_final_mask_error_diag": 0.036512087526184886,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/gifs/T4at1_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/gifs/T4at1_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/runs/T4at1_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": 0.035919403487336965,
          "hybrik_hidden_to_oracle_deg": 27.089318177734743,
          "oracle_final_mask_error_diag": 0.04110014673443874,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/gifs/T4at1_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/gifs/T4at1_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_477320_arm/runs/T4at1_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 15.440615402438254,
          "oracle_final_mask_error_diag": 0.04852982518902556,
          "oracle_matched_joints": 2,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/gifs/T4at1_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/gifs/T4at1_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/runs/T4at1_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "sx_pose2d_20261202_053142_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 19.135601624400078,
          "oracle_final_mask_error_diag": 0.06994888999720802,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/gifs/T4at1_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/gifs/T4at1_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4at1_off/ann_430225_lower_right_region/runs/T4at1_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.038455926354567474,
        "hybrik_hidden_to_oracle_deg": 24.490187304950773,
        "oracle_final_mask_error_diag": 0.0490227373617143
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "T4a_P2f",
      "short": "T4a_P2f",
      "head": "P2f",
      "target": "step0",
      "update": "rms0586",
      "reused": true,
      "source": "readout_pose2d_20261129_063949_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.039776791643284196,
          "hybrik_hidden_to_oracle_deg": 23.37990958557335,
          "oracle_final_mask_error_diag": 0.04129213939493316,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/gifs/T4a_P2f_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/gifs/T4a_P2f_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/runs/T4a_P2f_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": 0.025653568379602282,
          "hybrik_hidden_to_oracle_deg": 30.400098631908932,
          "oracle_final_mask_error_diag": 0.023465168781961095,
          "oracle_matched_joints": 2,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/gifs/T4a_P2f_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/gifs/T4a_P2f_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_477320_arm/runs/T4a_P2f_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 34.36342272932675,
          "oracle_final_mask_error_diag": 0.08667359459827355,
          "oracle_matched_joints": 1,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/gifs/T4a_P2f_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/gifs/T4a_P2f_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/runs/T4a_P2f_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "readout_pose2d_20261129_063949_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 13.778130893886598,
          "oracle_final_mask_error_diag": 0.22779847146865143,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/gifs/T4a_P2f_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/gifs/T4a_P2f_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/T4a_P2f/ann_430225_lower_right_region/runs/T4a_P2f_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03271518001144324,
        "hybrik_hidden_to_oracle_deg": 25.480390460173908,
        "oracle_final_mask_error_diag": 0.0948073435609548
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "T4o_off",
      "short": "T4o_off",
      "head": "official",
      "target": "oracleColour",
      "update": "rms0586",
      "reused": false,
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.01879561305699181,
          "hybrik_hidden_to_oracle_deg": 18.191578650626397,
          "oracle_final_mask_error_diag": 0.009527571176922376,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/T4o_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.02090537158579356,
          "hybrik_hidden_to_oracle_deg": 21.903013255228785,
          "oracle_final_mask_error_diag": 0.010351390597469645,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/T4o_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 9.948128076858254,
          "oracle_final_mask_error_diag": 0.026761963665151958,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4o_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4o_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4o_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 11.261331065253085,
          "oracle_final_mask_error_diag": 0.2425377979520121,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4o_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4o_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4o_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.019850492321392684,
        "hybrik_hidden_to_oracle_deg": 15.326012761991631,
        "oracle_final_mask_error_diag": 0.07229468084788902
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "K25o",
      "short": "K25o",
      "head": "kp25d v2",
      "target": "oracleJoints",
      "update": "rms0586",
      "reused": false,
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.04431899432863972,
          "hybrik_hidden_to_oracle_deg": 44.483992375056395,
          "oracle_final_mask_error_diag": 0.051179136176510195,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25o_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25o_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25o_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.02000682741169732,
          "hybrik_hidden_to_oracle_deg": 15.140093142289775,
          "oracle_final_mask_error_diag": 0.009618676200331687,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25o_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25o_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25o_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 6.6637451445216325,
          "oracle_final_mask_error_diag": 0.19057581836497328,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25o_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25o_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25o_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 13.984414165685703,
          "oracle_final_mask_error_diag": 0.07163474357529818,
          "oracle_matched_joints": 1,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25o_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25o_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25o_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.03216291087016852,
        "hybrik_hidden_to_oracle_deg": 20.068061206888377,
        "oracle_final_mask_error_diag": 0.08075209357927834
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "K25ot1",
      "short": "K25ot1",
      "head": "kp25d v2",
      "target": "oracleJoints",
      "update": "rms1",
      "reused": false,
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.03500751285938909,
          "hybrik_hidden_to_oracle_deg": 51.84240204450037,
          "oracle_final_mask_error_diag": 0.043188349278301535,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25ot1_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25ot1_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25ot1_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.010830113284276287,
          "hybrik_hidden_to_oracle_deg": 10.334758696744208,
          "oracle_final_mask_error_diag": 0.00736771682167102,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25ot1_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25ot1_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25ot1_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 6.53470196142803,
          "oracle_final_mask_error_diag": 0.19562569349822964,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25ot1_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25ot1_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25ot1_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 11.215129880713459,
          "oracle_final_mask_error_diag": 0.05053708484669837,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25ot1_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25ot1_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25ot1_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.02291881307183269,
        "hybrik_hidden_to_oracle_deg": 19.981748145846517,
        "oracle_final_mask_error_diag": 0.07417971111122515
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "T4oRG_off",
      "short": "T4oRG_off",
      "head": "official",
      "target": "oracleColour",
      "update": "adamw",
      "reused": false,
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.010319099578281121,
          "hybrik_hidden_to_oracle_deg": 7.961681515969046,
          "oracle_final_mask_error_diag": 0.01834563016482554,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4oRG_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4oRG_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/T4oRG_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.03081392153005709,
          "hybrik_hidden_to_oracle_deg": 28.563655513541626,
          "oracle_final_mask_error_diag": 0.020649167123756945,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4oRG_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/T4oRG_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/T4oRG_off_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 12.885253324324447,
          "oracle_final_mask_error_diag": 0.029270472147004678,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4oRG_off_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4oRG_off_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4oRG_off_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 27.9427951844589,
          "oracle_final_mask_error_diag": 0.030262167411510242,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4oRG_off_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/T4oRG_off_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/T4oRG_off_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.020566510554169106,
        "hybrik_hidden_to_oracle_deg": 19.338346384573505,
        "oracle_final_mask_error_diag": 0.024631859211774354
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "K25oRG",
      "short": "K25oRG",
      "head": "kp25d v2",
      "target": "oracleJoints",
      "update": "adamw",
      "reused": false,
      "source": "kp25d_oracle_20261203_071654_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.09553747797351171,
          "hybrik_hidden_to_oracle_deg": 72.61321898959389,
          "oracle_final_mask_error_diag": 0.10325891899346976,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25oRG_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25oRG_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25oRG_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": 0.01794992822721151,
          "hybrik_hidden_to_oracle_deg": 14.376127511005066,
          "oracle_final_mask_error_diag": 0.008033729727738905,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25oRG_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/gifs/K25oRG_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_477320_arm/runs/K25oRG_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 13.359016420712715,
          "oracle_final_mask_error_diag": 0.048754892155178114,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25oRG_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25oRG_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25oRG_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "kp25d_oracle_20261203_071654_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 11.120415326484519,
          "oracle_final_mask_error_diag": 0.27661847755270796,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25oRG_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/gifs/K25oRG_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/outputs/stage1/ann_430225_lower_right_region/runs/K25oRG_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.056743703100361614,
        "hybrik_hidden_to_oracle_deg": 27.86719456194905,
        "oracle_final_mask_error_diag": 0.10916650460727369
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    },
    {
      "id": "O1",
      "short": "O1",
      "head": "official",
      "target": "step0",
      "update": "adamw",
      "reused": true,
      "source": "official_rg_20261123_030107_ws2",
      "runs": [
        {
          "case": "ann_477320/arm",
          "seed": 100,
          "source": "official_rg_20261123_030107_ws2",
          "final_mask_error_diag": 0.037873755846733324,
          "hybrik_hidden_to_oracle_deg": 29.57976788778996,
          "oracle_final_mask_error_diag": 0.03593655047681081,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/gifs/O1_t4a_official_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/gifs/O1_t4a_official_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/runs/O1_t4a_official_seed100/final_composited.jpg"
        },
        {
          "case": "ann_477320/arm",
          "seed": 101,
          "source": "official_rg_20261123_030107_ws2",
          "final_mask_error_diag": 0.11809030633055094,
          "hybrik_hidden_to_oracle_deg": 73.43011972769884,
          "oracle_final_mask_error_diag": 0.12654497654598454,
          "oracle_matched_joints": 3,
          "oracle_source_joints": 3,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/gifs/O1_t4a_official_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/gifs/O1_t4a_official_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_477320_arm/runs/O1_t4a_official_seed101/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 100,
          "source": "official_rg_20261123_030107_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 19.516896340868488,
          "oracle_final_mask_error_diag": 0.05363695558054629,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/gifs/O1_t4a_official_seed100_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/gifs/O1_t4a_official_seed100_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/runs/O1_t4a_official_seed100/final_composited.jpg"
        },
        {
          "case": "ann_430225/lower_right_region",
          "seed": 101,
          "source": "official_rg_20261123_030107_ws2",
          "final_mask_error_diag": null,
          "hybrik_hidden_to_oracle_deg": 22.024797846812145,
          "oracle_final_mask_error_diag": 0.0657547615525893,
          "oracle_matched_joints": 4,
          "oracle_source_joints": 4,
          "full": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/gifs/O1_t4a_official_seed101_full.webp",
          "focus": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/gifs/O1_t4a_official_seed101_steps040-060.webp",
          "final": "../../1203/kp25d_oracle_20261203_071654_ws2/references/O1/ann_430225_lower_right_region/runs/O1_t4a_official_seed101/final_composited.jpg"
        }
      ],
      "metrics": {
        "final_mask_error_diag": 0.07798203108864213,
        "hybrik_hidden_to_oracle_deg": 36.13789545079236,
        "oracle_final_mask_error_diag": 0.07046831103898274
      },
      "metric_n": {
        "final_mask_error_diag": 2,
        "hybrik_hidden_to_oracle_deg": 4,
        "oracle_final_mask_error_diag": 4
      },
      "n": 4
    }
  ],
  "seeds": [
    100,
    101
  ],
  "visual": {
    "T4o_off": [
      {
        "zh": "两条都清楚伸臂，手里有球。Seed 100 的球部分被手遮住。",
        "en": "Both arms extend clearly with a ball in hand. The ball in seed 100 is partly covered by the hand.",
        "de": "Beide Arme sind klar ausgestreckt und halten einen Ball. In Seed 100 verdeckt die Hand den Ball teilweise."
      },
      {
        "zh": "两条遮挡区手臂都画得完整清楚。Seed 101 底边有一小段字样。",
        "en": "The inpainted arm is complete and clear in both seeds. Seed 101 has a small text-like mark at the bottom.",
        "de": "Der ergänzte Arm ist in beiden Seeds vollständig und klar. In Seed 101 steht eine kleine schriftartige Spur am unteren Rand."
      }
    ],
    "K25o": [
      {
        "zh": "漂浮的球，手臂未伸出 / 清楚伸臂并拿球。",
        "en": "Floating ball without an extended arm / clear arm extension holding a ball.",
        "de": "Schwebender Ball ohne ausgestreckten Arm / klar ausgestreckter Arm mit Ball."
      },
      {
        "zh": "手边有红色拍框状圆圈 / 右下方多出一只手和前臂。",
        "en": "Red racket-like ring by the hand / extra hand and forearm entering from the lower right.",
        "de": "Roter schlägerartiger Ring neben der Hand / zusätzliche Hand mit Unterarm unten rechts."
      }
    ],
    "K25ot1": [
      {
        "zh": "漂浮的球和深色手套，手臂未伸出 / 伸臂并拿球，臂下仍有深色手套状物。",
        "en": "Floating ball and dark glove without arm extension / extended arm holding the ball, with a dark glove-like object underneath.",
        "de": "Schwebender Ball und dunkler Handschuh ohne ausgestreckten Arm / ausgestreckter Arm mit Ball und dunklem handschuhartigem Objekt darunter."
      },
      {
        "zh": "手边有红色拍框状圆圈 / 手旁是浅黄色圆弧，肩边有较大的绿球。",
        "en": "Red racket-like ring by the hand / pale yellow arc by the hand and a large green ball by the shoulder.",
        "de": "Roter schlägerartiger Ring neben der Hand / blassgelber Bogen neben der Hand und ein großer grüner Ball an der Schulter."
      }
    ],
    "T4oRG_off": [
      {
        "zh": "伸臂带手套 / 伸臂周围有大片黑色涂鸦，上方有橙色带字的球棒状物。",
        "en": "Extended arm with a glove / extended arm with broad black scribbles and an orange bat-like shape with lettering above it.",
        "de": "Ausgestreckter Arm mit Handschuh / ausgestreckter Arm mit großflächigen schwarzen Kritzeleien und einem orangefarbenen schlägerartigen Objekt mit Schrift darüber."
      },
      {
        "zh": "两条均有橙色涂抹，seed 101 更明显。",
        "en": "Both seeds have orange smears, more prominent in seed 101.",
        "de": "Beide Seeds zeigen orangefarbene Schlieren, in Seed 101 deutlicher."
      }
    ],
    "K25oRG": [
      {
        "zh": "漂浮的球，手臂未伸出 / 清楚伸臂并拿球。",
        "en": "Floating ball without an extended arm / clear arm extension holding a ball.",
        "de": "Schwebender Ball ohne ausgestreckten Arm / klar ausgestreckter Arm mit Ball."
      },
      {
        "zh": "大片涂鸦和绿色色块 / 大黄拍与多余手臂。",
        "en": "Large scribbles and a green patch / oversized yellow racket and an extra arm.",
        "de": "Großflächige Kritzeleien und grüne Fläche / übergroßer gelber Schläger und zusätzlicher Arm."
      }
    ],
    "O1": [
      {
        "zh": "伸臂带手套 / 有漂浮的球和横向棒状物。",
        "en": "Extended arm with a glove / floating ball and a horizontal bat-like object.",
        "de": "Ausgestreckter Arm mit Handschuh / schwebender Ball und waagerechtes schlägerartiges Objekt."
      },
      {
        "zh": "右下方有写字式涂鸦 / 遮挡区有橙色拖影。",
        "en": "Writing-like scribbles in the lower right / orange smearing in the masked area.",
        "de": "Schriftartige Kritzeleien unten rechts / orangefarbene Schlieren im maskierten Bereich."
      }
    ]
  },
  "files": {
    "trajectories": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/trajectories.csv",
    "steps": "../../1203/kp25d_oracle_20261203_071654_ws2/analysis/kp25d_steps.json"
  }
};
