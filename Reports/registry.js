window.REPORT_REGISTRY = {
  "reports": [
    {
      "id": "20261206_readout_nocontext_ftest_ws2",
      "experiment": "20261206_readout_nocontext",
      "date": "2026-12-07",
      "status": "partial",
      "title": {
        "zh": "去掉框外信息后的读出头 · 已被正式报告取代",
        "en": "Readout heads trained without outside-mask context · Superseded by the final report",
        "de": "Readout-Heads ohne Kontext außerhalb der Maske · Durch den Abschlussbericht ersetzt"
      },
      "question": {
        "zh": "去掉框外的干净图像后，读出头学到了什么？它能否在生成时把被遮挡的手臂推出来？",
        "en": "What does the readout head learn when clean pixels outside the mask are removed from training? Can it guide the model to generate the occluded arm?",
        "de": "Was lernt der Readout-Head beim Training ohne die sauberen Bildpixel außerhalb der Maske? Kann er die Generierung des verdeckten Arms steuern?"
      },
      "conclusion": {
        "zh": "去掉框外信息后，P2fo 和 S25bF_rgb 的 RGB 引导在棒球 s101 推出了完整的手臂。这支持黑框训练让头借助框外信息走捷径的猜测。",
        "en": "After removing outside-mask context from training, RGB guidance from P2fo and S25bF_rgb produced a fully extended arm at baseball s101. This supports the hypothesis that black-rectangle training lets the head take a shortcut via the visible context.",
        "de": "Nach dem Training ohne Kontext außerhalb der Maske erzeugte die RGB-Guidance mit P2fo und S25bF_rgb bei Baseball s101 einen vollständig ausgestreckten Arm. Das stützt die Vermutung, dass der Head beim Rechtecktraining den sichtbaren Kontext als Abkürzung nutzt."
      },
      "result_dir": "../../1207/readout_nocontext_20261206_040924_ws2_ftest",
      "batch": "readout_nocontext_20261206_040924_ws2_ftest",
      "images": [
        "477320",
        "430225"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {},
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "desc": {
            "zh": "原生 SDXL，无引导 · readout_skel25d_20261204_012304_ws2",
            "en": "Native SDXL without guidance · readout_skel25d_20261204_012304_ws2",
            "de": "Unverändertes SDXL ohne Guidance · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "T4o_off",
          "short": "T4o_off",
          "desc": {
            "zh": "仅官方 RGB · readout_skel25d_20261204_012304_ws2",
            "en": "Official RGB only · readout_skel25d_20261204_012304_ws2",
            "de": "Nur offizielles RGB · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "P2bo",
          "short": "P2bo",
          "desc": {
            "zh": "P2b RGB · readout_skel25d_20261204_012304_ws2",
            "en": "P2b RGB · readout_skel25d_20261204_012304_ws2",
            "de": "P2b-RGB · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "P2fo",
          "short": "P2fo",
          "desc": {
            "zh": "P2f RGB · readout_nocontext_20261206_040924_ws2_ftest",
            "en": "P2f RGB · readout_nocontext_20261206_040924_ws2_ftest",
            "de": "P2f-RGB · readout_nocontext_20261206_040924_ws2_ftest"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25a",
          "short": "S25a",
          "desc": {
            "zh": "官方 RGB + S25a 骨架深度 · readout_skel25d_20261204_012304_ws2",
            "en": "Official RGB + S25a skeleton depth · readout_skel25d_20261204_012304_ws2",
            "de": "Offizielles RGB + S25a-Skeletttiefe · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25aF",
          "short": "S25aF",
          "desc": {
            "zh": "官方 RGB + S25aF 骨架深度 · readout_nocontext_20261206_040924_ws2_ftest",
            "en": "Official RGB + S25aF skeleton depth · readout_nocontext_20261206_040924_ws2_ftest",
            "de": "Offizielles RGB + S25aF-Skeletttiefe · readout_nocontext_20261206_040924_ws2_ftest"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25a_d",
          "short": "S25a_d",
          "desc": {
            "zh": "仅 S25a 骨架深度 · readout_skel25d_20261204_012304_ws2",
            "en": "S25a skeleton depth only · readout_skel25d_20261204_012304_ws2",
            "de": "Nur S25a-Skeletttiefe · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25aF_d",
          "short": "S25aF_d",
          "desc": {
            "zh": "仅 S25aF 骨架深度 · readout_nocontext_20261206_040924_ws2_ftest",
            "en": "S25aF skeleton depth only · readout_nocontext_20261206_040924_ws2_ftest",
            "de": "Nur S25aF-Skeletttiefe · readout_nocontext_20261206_040924_ws2_ftest"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25b",
          "short": "S25b",
          "desc": {
            "zh": "S25b 的 RGB + 骨架深度 · readout_skel25d_20261204_012304_ws2",
            "en": "S25b RGB + skeleton depth · readout_skel25d_20261204_012304_ws2",
            "de": "S25b-RGB + Skeletttiefe · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25bF",
          "short": "S25bF",
          "desc": {
            "zh": "S25bF 的 RGB + 骨架深度 · readout_nocontext_20261206_040924_ws2_ftest",
            "en": "S25bF RGB + skeleton depth · readout_nocontext_20261206_040924_ws2_ftest",
            "de": "S25bF-RGB + Skeletttiefe · readout_nocontext_20261206_040924_ws2_ftest"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25b_rgb",
          "short": "S25b_rgb",
          "desc": {
            "zh": "仅 S25b 的 RGB · readout_skel25d_20261204_012304_ws2",
            "en": "S25b RGB only · readout_skel25d_20261204_012304_ws2",
            "de": "Nur S25b-RGB · readout_skel25d_20261204_012304_ws2"
          },
          "n": 4,
          "metrics": {}
        },
        {
          "id": "S25bF_rgb",
          "short": "S25bF_rgb",
          "desc": {
            "zh": "仅 S25bF 的 RGB · readout_nocontext_20261206_040924_ws2_ftest",
            "en": "S25bF RGB only · readout_nocontext_20261206_040924_ws2_ftest",
            "de": "Nur S25bF-RGB · readout_nocontext_20261206_040924_ws2_ftest"
          },
          "n": 4,
          "metrics": {}
        }
      ],
      "url": "20261206_readout_nocontext_ftest_ws2/index.html"
    },
    {
      "id": "20261206_readout_nocontext_ws2",
      "experiment": "20261206_readout_nocontext",
      "date": "2026-12-07",
      "status": "final",
      "title": {
        "zh": "去掉框外信息训练的头（F 全黑 / B base 整图加噪）",
        "en": "Readout heads trained without outside-box context (fully black F / whole-image noise B)",
        "de": "Readout-Köpfe ohne Kontext außerhalb der Box (vollständig schwarz F / Base mit verrauschtem Gesamtbild B)"
      },
      "question": {
        "zh": "去掉训练时框外的干净信息，能否让自训 RGB 头和骨架图式深度头补出被遮挡的手臂？",
        "en": "Does removing clean outside-box context during training help the trained RGB and skeleton-depth heads reconstruct an occluded arm?",
        "de": "Können selbst trainierte RGB- und Skeletttiefenköpfe einen verdeckten Arm ergänzen, wenn beim Training der unverrauschte Kontext außerhalb der Box entfällt?"
      },
      "conclusion": {
        "zh": "去掉框外干净信息后，自训 RGB 头能把棒球手臂推出来。S25bF_rgb 与 S25bB_rgb 都在两个 seed 伸臂，2D 误差为 0.018 / 0.005 和 0.019 / 0.003，接近或低于 T4o_off 的 0.010 / 0.010。黑框版 S25b_rgb 仍是短臂。F 和 B 的效果相近，支持框外信息可能给了头走捷径的机会。在本实验中，两种训练 U-Net 都能得到这一改善。",
        "en": "Removing clean outside-box context lets the trained RGB heads extend the baseball arm. S25bF_rgb and S25bB_rgb extend it at both seeds, with 2D errors of 0.018 / 0.005 and 0.019 / 0.003, close to or below T4o_off at 0.010 / 0.010. The black-box S25b_rgb leaves a short arm. Similar results for F and B support the outside-context shortcut hypothesis. Both training U-Nets achieved this improvement here.",
        "de": "Ohne unverrauschten Kontext außerhalb der Box können die selbst trainierten RGB-Köpfe den Baseballarm ausstrecken. S25bF_rgb und S25bB_rgb schaffen dies bei beiden Seeds. Ihre 2D-Fehler von 0,018 / 0,005 und 0,019 / 0,003 liegen nahe bei oder unter T4o_off mit 0,010 / 0,010. Bei S25b_rgb mit Box-Training bleibt der Arm kurz. Die ähnlichen Ergebnisse für F und B stützen die Hypothese, dass der Außenkontext eine Abkürzung ermöglicht. Beide Trainings-U-Nets erreichen hier diese Verbesserung."
      },
      "result_dir": "../../1207/readout_nocontext_20261206_040924_ws2",
      "batch": "readout_nocontext_20261206_040924_ws2",
      "images": [
        "477320",
        "430225"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "oracle_final_mask_error_diag": {
          "zh": "原图老师 2D 误差（仅棒球）",
          "en": "2D error to original-image teacher (baseball only)",
          "de": "2D-Fehler zur Zielpose aus dem Originalbild (nur Baseball)",
          "better": "lower",
          "digits": 3
        },
        "hybrik_hidden_to_oracle_deg": {
          "zh": "被遮挡骨 3D 角度",
          "en": "Occluded-bone 3D angle",
          "de": "3D-Winkel verdeckter Knochen",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.09313386979084354,
            "hybrik_hidden_to_oracle_deg": 43.526360321373055
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "原始 SDXL，零引导。 · kp25d_oracle_20261203_071654_ws2",
            "en": "Original SDXL with zero guidance. · kp25d_oracle_20261203_071654_ws2",
            "de": "Originales SDXL ohne Guidance. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "T4o_off",
          "short": "T4o_off",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.009939480887196012,
            "hybrik_hidden_to_oracle_deg": 15.326012761991631
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方 2D 头 RGB 骨架项。 · kp25d_oracle_20261203_071654_ws2",
            "en": "RGB skeleton term from the official 2D head. · kp25d_oracle_20261203_071654_ws2",
            "de": "RGB-Skelettterm des offiziellen 2D-Kopfes. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25o",
          "short": "K25o",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.030398906188420942,
            "hybrik_hidden_to_oracle_deg": 20.068061206888377
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "kp25d v2 关节点的 XY + 深度项。 · kp25d_oracle_20261203_071654_ws2",
            "en": "Joint XY and depth terms from kp25d v2. · kp25d_oracle_20261203_071654_ws2",
            "de": "XY- und Tiefenterme für Gelenkpunkte aus kp25d v2. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "P2bo",
          "short": "P2bo",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.04524526092524632,
            "hybrik_hidden_to_oracle_deg": 20.876629345776053
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "在 T4o_off 设置中换用已训练的 P2b RGB 头（readout_pose2d_20261129_063949_ws2）。 · readout_skel25d_20261204_012304_ws2",
            "en": "T4o_off setup with the previously trained P2b RGB head (readout_pose2d_20261129_063949_ws2). · readout_skel25d_20261204_012304_ws2",
            "de": "T4o_off-Aufbau mit dem vortrainierten P2b-RGB-Kopf (readout_pose2d_20261129_063949_ws2). · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25a",
          "short": "S25a",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.025849793681754767,
            "hybrik_hidden_to_oracle_deg": 21.587091613373225
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "冻结的官方 2D 头 RGB 骨架项 + 独立分支的深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "RGB skeleton term from the frozen official 2D head plus the separate branch’s depth skeleton term. · readout_skel25d_20261204_012304_ws2",
            "de": "RGB-Skelettterm des eingefrorenen offiziellen 2D-Kopfes plus Tiefenskelettterm des separaten Zweigs. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25a_d",
          "short": "S25a_d",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.13097662641354246,
            "hybrik_hidden_to_oracle_deg": 48.405531636705675
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "只用 S25a 独立分支的深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "Depth skeleton term from the separate S25a branch alone. · readout_skel25d_20261204_012304_ws2",
            "de": "Nur der Tiefenskelettterm des separaten S25a-Zweigs. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25b",
          "short": "S25b",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.12806549186934804,
            "hybrik_hidden_to_oracle_deg": 44.47876735343338
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "自训四通道头的 RGB 骨架项 + 深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "RGB and depth skeleton terms from the trained four-channel head. · readout_skel25d_20261204_012304_ws2",
            "de": "RGB- und Tiefenskelettterme des selbst trainierten Vierkanalkopfes. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25b_rgb",
          "short": "S25b_rgb",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.047804694564477127,
            "hybrik_hidden_to_oracle_deg": 21.18149085807966
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "只用自训 S25b 头的三个 RGB 通道。 · readout_skel25d_20261204_012304_ws2",
            "en": "Only the three RGB channels of the trained S25b head. · readout_skel25d_20261204_012304_ws2",
            "de": "Nur die drei RGB-Kanäle des selbst trainierten S25b-Kopfes. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "P2fo",
          "short": "P2fo",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.06239305774583358,
            "hybrik_hidden_to_oracle_deg": 26.097713015525
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "用全黑训练的 P2f RGB 骨架头替换 T4o_off 的官方头。权重来自 readout_pose2d_20261129_063949_ws2。 · readout_nocontext_20261206_040924_ws2",
            "en": "Uses the fully black-trained P2f RGB skeleton head in the T4o_off setup. Weights come from readout_pose2d_20261129_063949_ws2. · readout_nocontext_20261206_040924_ws2",
            "de": "Verwendet im T4o_off-Aufbau den auf vollständig schwarzen Eingaben trainierten P2f-RGB-Skelettkopf. Die Gewichte stammen aus readout_pose2d_20261129_063949_ws2. · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25aF",
          "short": "S25aF",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.06644764377168866,
            "hybrik_hidden_to_oracle_deg": 33.14018633176386
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方 RGB 骨架 + S25aF 的独立深度骨架项（F）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Official RGB skeleton + separate S25aF depth skeleton term (F). · readout_nocontext_20261206_040924_ws2",
            "de": "Offizielles RGB-Skelett + separater S25aF-Tiefenskelettterm (F). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25aF_d",
          "short": "S25aF_d",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.1310390539788855,
            "hybrik_hidden_to_oracle_deg": 49.7624784262753
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "仅用 S25aF 的单通道深度骨架项（F）。 · readout_nocontext_20261206_040924_ws2",
            "en": "One-channel S25aF depth skeleton term only (F). · readout_nocontext_20261206_040924_ws2",
            "de": "Nur der Einkanal-S25aF-Tiefenskelettterm (F). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25bF",
          "short": "S25bF",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.02933560755956713,
            "hybrik_hidden_to_oracle_deg": 18.698540449366924
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "S25bF 四通道头的自训 RGB 骨架项 + 深度骨架项（F）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Trained RGB and depth skeleton terms from the four-channel S25bF head (F). · readout_nocontext_20261206_040924_ws2",
            "de": "Selbst trainierte RGB- und Tiefenskelettterme des Vierkanalkopfes S25bF (F). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25bF_rgb",
          "short": "S25bF_rgb",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.011380542138469963,
            "hybrik_hidden_to_oracle_deg": 8.72817057516178
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "仅用 S25bF 四通道头的三个 RGB 骨架通道（F）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Only the three RGB skeleton channels of the four-channel S25bF head (F). · readout_nocontext_20261206_040924_ws2",
            "de": "Nur die drei RGB-Skelettkanäle des Vierkanalkopfes S25bF (F). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25aB",
          "short": "S25aB",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.12721593730567732,
            "hybrik_hidden_to_oracle_deg": 38.858016282813345
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方 RGB 骨架 + S25aB 的独立深度骨架项（B）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Official RGB skeleton + separate S25aB depth skeleton term (B). · readout_nocontext_20261206_040924_ws2",
            "de": "Offizielles RGB-Skelett + separater S25aB-Tiefenskelettterm (B). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25aB_d",
          "short": "S25aB_d",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.1319855837747494,
            "hybrik_hidden_to_oracle_deg": 55.69996873745903
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "仅用 S25aB 的单通道深度骨架项（B）。 · readout_nocontext_20261206_040924_ws2",
            "en": "One-channel S25aB depth skeleton term only (B). · readout_nocontext_20261206_040924_ws2",
            "de": "Nur der Einkanal-S25aB-Tiefenskelettterm (B). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25bB",
          "short": "S25bB",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.02804779923632204,
            "hybrik_hidden_to_oracle_deg": 18.7366286408471
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "S25bB 四通道头的自训 RGB 骨架项 + 深度骨架项（B）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Trained RGB and depth skeleton terms from the four-channel S25bB head (B). · readout_nocontext_20261206_040924_ws2",
            "de": "Selbst trainierte RGB- und Tiefenskelettterme des Vierkanalkopfes S25bB (B). · readout_nocontext_20261206_040924_ws2"
          }
        },
        {
          "id": "S25bB_rgb",
          "short": "S25bB_rgb",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.011345733596586062,
            "hybrik_hidden_to_oracle_deg": 10.805177360663443
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "仅用 S25bB 四通道头的三个 RGB 骨架通道（B）。 · readout_nocontext_20261206_040924_ws2",
            "en": "Only the three RGB skeleton channels of the four-channel S25bB head (B). · readout_nocontext_20261206_040924_ws2",
            "de": "Nur die drei RGB-Skelettkanäle des Vierkanalkopfes S25bB (B). · readout_nocontext_20261206_040924_ws2"
          }
        }
      ],
      "url": "20261206_readout_nocontext_ws2/index.html"
    },
    {
      "id": "20261207_readout_gallery_ws2",
      "experiment": "20261207_readout_gallery",
      "date": "2026-12-07",
      "status": "final",
      "title": {
        "zh": "各头在 COCO 测试人上读出了什么",
        "en": "What the readout heads see on COCO",
        "de": "Was die Readout-Köpfe auf COCO erkennen"
      },
      "question": {
        "zh": "在相同输入和噪声下，九个头分别读出怎样的 RGB 和深度骨架？",
        "en": "What RGB and depth skeletons do nine heads read out under the same input and noise?",
        "de": "Welche RGB- und Tiefenskelette liefern neun Köpfe bei gleicher Eingabe und gleichem Rauschen?"
      },
      "conclusion": {
        "zh": "16 人目测。深度常是色团或轮廓。大黑框第 5 步可见 RGB 线条清晰度差异，后期主姿态大体相近。",
        "en": "Visual review of 16 people. Depth often gives blobs or outlines. RGB line sharpness differs at step 5 with a black rectangle, with broadly similar main poses later.",
        "de": "Sichtprüfung an 16 Personen. Tiefe zeigt oft Farbflecken oder Umrisse. Mit schwarzem Rechteck variiert die Schärfe der RGB-Linien bei Schritt 5. Später ähneln sich die Hauptposen."
      },
      "result_dir": "../../1207/readout_nocontext_20261206_040924_ws2/gallery",
      "batch": "readout_nocontext_20261206_040924_ws2",
      "cohort": {
        "zh": "16 人 · 108 张图",
        "en": "16 people · 108 images",
        "de": "16 Personen · 108 Bilder"
      },
      "images": [
        "coco:493087",
        "coco:2152969",
        "coco:196235",
        "coco:1695048",
        "coco:537719",
        "coco:2163093",
        "coco:2160596",
        "coco:1721141",
        "coco:517201",
        "coco:431342",
        "coco:1231336",
        "coco:528377",
        "coco:1234660",
        "coco:1704660",
        "coco:465168",
        "coco:466554"
      ],
      "seeds": [
        20281318,
        20281550,
        20281691,
        20281697,
        20281423,
        20282174,
        20282230,
        20282253,
        20281222,
        20281410,
        20282771,
        20282798,
        20281480,
        20281946,
        20282610,
        20282929
      ],
      "groups": [
        {
          "id": "official",
          "short": "official",
          "desc": {
            "zh": "官方 RGB",
            "en": "Official RGB",
            "de": "Offizielles RGB"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "P2b",
          "short": "P2b",
          "desc": {
            "zh": "黑框版 RGB",
            "en": "Black-box RGB",
            "de": "RGB aus Rechteck-Training"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25a",
          "short": "S25a",
          "desc": {
            "zh": "黑框版深度",
            "en": "Black-box depth",
            "de": "Tiefe aus Rechteck-Training"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25b",
          "short": "S25b",
          "desc": {
            "zh": "黑框版 RGB 与深度",
            "en": "Black-box RGB and depth",
            "de": "RGB und Tiefe aus Rechteck-Training"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "P2f",
          "short": "P2f",
          "desc": {
            "zh": "全黑 F RGB",
            "en": "All-black F RGB",
            "de": "RGB aus Training mit vollständig schwarzen Eingaben"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25aF",
          "short": "S25aF",
          "desc": {
            "zh": "全黑 F 深度",
            "en": "All-black F depth",
            "de": "Tiefe aus Training mit vollständig schwarzen Eingaben"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25bF",
          "short": "S25bF",
          "desc": {
            "zh": "全黑 F RGB 与深度",
            "en": "All-black F RGB and depth",
            "de": "RGB und Tiefe aus Training mit vollständig schwarzen Eingaben"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25aB",
          "short": "S25aB",
          "desc": {
            "zh": "SDXL base B 深度",
            "en": "SDXL Base B depth",
            "de": "Tiefe aus SDXL-Base-Training"
          },
          "n": 16,
          "metrics": {}
        },
        {
          "id": "S25bB",
          "short": "S25bB",
          "desc": {
            "zh": "SDXL base B RGB 与深度",
            "en": "SDXL Base B RGB and depth",
            "de": "RGB und Tiefe aus SDXL-Base-Training"
          },
          "n": 16,
          "metrics": {}
        }
      ],
      "metric_defs": {},
      "references": {},
      "url": "20261207_readout_gallery_ws2/index.html"
    },
    {
      "id": "20261203_readout_skel25d_ws2",
      "experiment": "20261203_readout_skel25d",
      "date": "2026-12-05",
      "status": "final",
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
      "conclusion": {
        "zh": "骨架图式深度没有改善引导。S25a_d 与 S25b 的棒球手臂基本未伸出，和 B0 相近。S25a 加深度后在棒球 s100 产生黑手套，误差 0.043，单用官方 RGB 的 T4o_off 为 0.010。",
        "en": "Skeleton-map depth did not improve guidance. S25a_d and S25b barely extended the baseball arm, much like B0. Adding depth in S25a produced a black glove and 0.043 error on baseball s100, compared with 0.010 for the official RGB-only T4o_off.",
        "de": "Skelettkarten mit Tiefe verbesserten die Guidance nicht. Bei S25a_d und S25b blieb der Baseballarm ähnlich wie bei B0 fast ganz zurückgezogen. S25a erzeugte mit Tiefe in Baseball s100 einen schwarzen Handschuh und erreichte 0,043 Fehler. Mit offiziellem RGB allein erreichte T4o_off 0,010."
      },
      "result_dir": "../../1205/readout_skel25d_20261204_012304_ws2",
      "batch": "readout_skel25d_20261204_012304_ws2",
      "images": [
        "477320",
        "430225"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "oracle_final_mask_error_diag": {
          "zh": "原图老师 2D 误差（仅棒球）",
          "en": "2D error to original-image teacher (baseball only)",
          "de": "2D-Fehler zur Zielpose aus dem Originalbild (nur Baseball)",
          "better": "lower",
          "digits": 3
        },
        "hybrik_hidden_to_oracle_deg": {
          "zh": "被遮挡骨 3D 角度",
          "en": "Occluded-bone 3D angle",
          "de": "3D-Winkel verdeckter Knochen",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.09313386979084354,
            "hybrik_hidden_to_oracle_deg": 43.526360321373055
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "原始 SDXL，零引导。 · kp25d_oracle_20261203_071654_ws2",
            "en": "Original SDXL with zero guidance. · kp25d_oracle_20261203_071654_ws2",
            "de": "Originales SDXL ohne Guidance. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "T4o_off",
          "short": "T4o_off",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.009939480887196012,
            "hybrik_hidden_to_oracle_deg": 15.326012761991631
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方 2D 头 RGB 骨架项。 · kp25d_oracle_20261203_071654_ws2",
            "en": "RGB skeleton term from the official 2D head. · kp25d_oracle_20261203_071654_ws2",
            "de": "RGB-Skelettterm des offiziellen 2D-Kopfes. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25o",
          "short": "K25o",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.030398906188420942,
            "hybrik_hidden_to_oracle_deg": 20.068061206888377
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "kp25d v2 关节点的 XY + 深度项。 · kp25d_oracle_20261203_071654_ws2",
            "en": "Joint XY and depth terms from kp25d v2. · kp25d_oracle_20261203_071654_ws2",
            "de": "XY- und Tiefenterme für Gelenkpunkte aus kp25d v2. · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "S25a",
          "short": "S25a",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.025849793681754767,
            "hybrik_hidden_to_oracle_deg": 21.587091613373225
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "冻结的官方 2D 头 RGB 骨架项 + 独立分支的深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "RGB skeleton term from the frozen official 2D head plus the separate branch’s depth skeleton term. · readout_skel25d_20261204_012304_ws2",
            "de": "RGB-Skelettterm des eingefrorenen offiziellen 2D-Kopfes plus Tiefenskelettterm des separaten Zweigs. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25a_d",
          "short": "S25a_d",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.13097662641354246,
            "hybrik_hidden_to_oracle_deg": 48.405531636705675
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "只用 S25a 独立分支的深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "Depth skeleton term from the separate S25a branch alone. · readout_skel25d_20261204_012304_ws2",
            "de": "Nur der Tiefenskelettterm des separaten S25a-Zweigs. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25b",
          "short": "S25b",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.12806549186934804,
            "hybrik_hidden_to_oracle_deg": 44.47876735343338
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "自训四通道头的 RGB 骨架项 + 深度骨架项。 · readout_skel25d_20261204_012304_ws2",
            "en": "RGB and depth skeleton terms from the trained four-channel head. · readout_skel25d_20261204_012304_ws2",
            "de": "RGB- und Tiefenskelettterme des selbst trainierten Vierkanalkopfes. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "S25b_rgb",
          "short": "S25b_rgb",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.047804694564477127,
            "hybrik_hidden_to_oracle_deg": 21.18149085807966
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "只用自训 S25b 头的三个 RGB 通道。 · readout_skel25d_20261204_012304_ws2",
            "en": "Only the three RGB channels of the trained S25b head. · readout_skel25d_20261204_012304_ws2",
            "de": "Nur die drei RGB-Kanäle des selbst trainierten S25b-Kopfes. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "Z1o",
          "short": "Z1o",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.012576556652991053,
            "hybrik_hidden_to_oracle_deg": 22.328648222906153
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方 2D 头 + 官方场景深度头 readout_sdxl_spatial_depth.pt。深度目标由原图 HybrIK 老师的 SMPL 网格渲染，对齐与损失沿用 Z1n。 · readout_skel25d_20261204_012304_ws2",
            "en": "Official 2D head plus official scene-depth head readout_sdxl_spatial_depth.pt. Depth comes from the original-image HybrIK teacher’s rendered SMPL mesh, using Z1n alignment and loss. · readout_skel25d_20261204_012304_ws2",
            "de": "Offizieller 2D-Kopf plus offizieller Szenentiefenkopf readout_sdxl_spatial_depth.pt. Das Tiefenziel stammt aus dem gerenderten SMPL-Mesh von HybrIK auf dem Originalbild. Ausrichtung und Verlust folgen Z1n. · readout_skel25d_20261204_012304_ws2"
          }
        },
        {
          "id": "P2bo",
          "short": "P2bo",
          "n": 4,
          "metrics": {
            "oracle_final_mask_error_diag": 0.04524526092524632,
            "hybrik_hidden_to_oracle_deg": 20.876629345776053
          },
          "metric_n": {
            "oracle_final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "在 T4o_off 设置中换用已训练的 P2b RGB 头（readout_pose2d_20261129_063949_ws2）。 · readout_skel25d_20261204_012304_ws2",
            "en": "T4o_off setup with the previously trained P2b RGB head (readout_pose2d_20261129_063949_ws2). · readout_skel25d_20261204_012304_ws2",
            "de": "T4o_off-Aufbau mit dem vortrainierten P2b-RGB-Kopf (readout_pose2d_20261129_063949_ws2). · readout_skel25d_20261204_012304_ws2"
          }
        }
      ],
      "url": "20261203_readout_skel25d_ws2/index.html"
    },
    {
      "id": "20261203_kn_teacher_ws2",
      "experiment": "20261203_kn_teacher",
      "date": "2026-12-03",
      "status": "final",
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
      "conclusion": {
        "zh": "本实验的 kp25d 早期读数不足以建老师。第 1–5 步没有读对被遮挡肢体，KN 比黑框 HybrIK 多约 20–24° 的误差。上一批 kp25d 在成图上可以读准，这次在早期 latent 上失准。",
        "en": "The early kp25d readouts did not provide a usable teacher in this experiment. Readouts at steps 1–5 misplaced occluded limbs, and KN added about 20–24° of error over raw black-input HybrIK. kp25d could read the finished images accurately in the previous batch and failed on the early latents here.",
        "de": "Die frühen kp25d-Auslesungen lieferten in diesem Experiment keine brauchbare Zielpose. In Schritt 1–5 wurden verdeckte Gliedmaßen falsch lokalisiert. KN lag rund 20–24° über HybrIK direkt auf dem maskierten Bild. Im früheren Batch konnte kp25d fertige Bilder präzise auslesen. Hier gelang das in frühen Latents nicht."
      },
      "result_dir": "../../1203/kn_teacher_20261203_090459_ws2",
      "batch": "kn_teacher_20261203_090459_ws2",
      "images": [
        "477320",
        "430225"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "终图补全区关节平均误差（整图对角线归一化）",
          "en": "Final masked-joint mean error (image-diagonal normalized)",
          "de": "Mittlerer Endfehler verdeckter Gelenke (auf Bilddiagonale normiert)",
          "better": "lower",
          "digits": 4
        },
        "hybrik_hidden_to_oracle_deg": {
          "zh": "终图 HybrIK 遮挡骨到原图老师的角度（°）",
          "en": "Final-image HybrIK occluded-bone angle to the original-image teacher (°)",
          "de": "Winkel verdeckter HybrIK-Knochen im Endbild zur Zielpose aus dem Originalbild (°)",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.08500886790801387,
            "hybrik_hidden_to_oracle_deg": 43.526360321373055
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "SDXL 基线，无引导 · sx_pose2d_20261202_053142_ws2",
            "en": "Unguided SDXL baseline · sx_pose2d_20261202_053142_ws2",
            "de": "SDXL-Baseline ohne Guidance · sx_pose2d_20261202_053142_ws2"
          }
        },
        {
          "id": "T4a_off",
          "short": "T4a_off",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.03389202288112125,
            "hybrik_hidden_to_oracle_deg": 20.502360512245083
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐第 0 步固定骨架 · sx_pose2d_20261202_053142_ws2",
            "en": "Official head matches the fixed step-0 skeleton · sx_pose2d_20261202_053142_ws2",
            "de": "Offizieller Kopf gleicht das feste Skelett aus Schritt 0 ab · sx_pose2d_20261202_053142_ws2"
          }
        },
        {
          "id": "D0t1_off",
          "short": "D0t1_off",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.042006362855902396,
            "hybrik_hidden_to_oracle_deg": 32.780964893330385
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐第 0 步固定骨架 · HybrIK Direct · 第 0 步 HybrIK + NRDF 旋转 · sx_pose2d_20261202_053142_ws2",
            "en": "Official head matches the fixed step-0 skeleton · HybrIK Direct · step-0 HybrIK + NRDF rotations · sx_pose2d_20261202_053142_ws2",
            "de": "Offizieller Kopf gleicht das feste Skelett aus Schritt 0 ab · HybrIK Direct · Rotationen aus HybrIK + NRDF in Schritt 0 · sx_pose2d_20261202_053142_ws2"
          }
        },
        {
          "id": "KN_off",
          "short": "KN_off",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.01527345783184365,
            "hybrik_hidden_to_oracle_deg": 20.07919025973145
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐 KN 骨架图 · kn_teacher_20261203_090459_ws2",
            "en": "Official head matches the KN skeleton image · kn_teacher_20261203_090459_ws2",
            "de": "Offizieller Kopf gleicht das KN-Skelettbild ab · kn_teacher_20261203_090459_ws2"
          }
        },
        {
          "id": "KN_k25",
          "short": "KN_k25",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.024716423938476187,
            "hybrik_hidden_to_oracle_deg": 26.433032223084428
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "kp25d_v2_loss 对齐 KN 关节的 xy 和深度 · kn_teacher_20261203_090459_ws2",
            "en": "kp25d_v2_loss matches KN joint xy and depth · kn_teacher_20261203_090459_ws2",
            "de": "kp25d_v2_loss gleicht xy und Tiefe der KN-Gelenke ab · kn_teacher_20261203_090459_ws2"
          }
        },
        {
          "id": "KN_D0",
          "short": "KN_D0",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.017833663576055613,
            "hybrik_hidden_to_oracle_deg": 24.122589775776355
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐 KN 骨架图 · HybrIK Direct · KN 遮挡旋转（21 个身体旋转的 D0 实现） · kn_teacher_20261203_090459_ws2",
            "en": "Official head matches the KN skeleton image · HybrIK Direct · KN occluded rotations (D0 implementation with 21 body rotations) · kn_teacher_20261203_090459_ws2",
            "de": "Offizieller Kopf gleicht das KN-Skelettbild ab · HybrIK Direct · verdeckte KN-Rotationen (D0-Implementierung mit 21 Körperrotationen) · kn_teacher_20261203_090459_ws2"
          }
        },
        {
          "id": "KN_D0k",
          "short": "KN_D0k",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.019962563842022704,
            "hybrik_hidden_to_oracle_deg": 24.026746456839895
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐 KN 骨架图 · kp25d Direct · 当前 latent 的被遮挡关节 xy 和深度对齐 KN · kn_teacher_20261203_090459_ws2",
            "en": "Official head matches the KN skeleton image · kp25d Direct · match occluded joint xy and depth from the current latent to KN · kn_teacher_20261203_090459_ws2",
            "de": "Offizieller Kopf gleicht das KN-Skelettbild ab · kp25d Direct · xy und Tiefe verdeckter Gelenke aus dem aktuellen Latent an KN angleichen · kn_teacher_20261203_090459_ws2"
          }
        },
        {
          "id": "KN_Dk",
          "short": "KN_Dk",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.11855130901554792,
            "hybrik_hidden_to_oracle_deg": 49.093826331537606
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "kp25d Direct · 当前 latent 的被遮挡关节 xy 和深度对齐 KN · kn_teacher_20261203_090459_ws2",
            "en": "kp25d Direct · match occluded joint xy and depth from the current latent to KN · kn_teacher_20261203_090459_ws2",
            "de": "kp25d Direct · xy und Tiefe verdeckter Gelenke aus dem aktuellen Latent an KN angleichen · kn_teacher_20261203_090459_ws2"
          }
        },
        {
          "id": "T4o_off",
          "short": "T4o_off",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.019850492321392684,
            "hybrik_hidden_to_oracle_deg": 15.326012761991631
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "官方头对齐原图 HybrIK 骨架 · kp25d_oracle_20261203_071654_ws2",
            "en": "Official head matches the original-image HybrIK skeleton · kp25d_oracle_20261203_071654_ws2",
            "de": "Offizieller Kopf gleicht das HybrIK-Skelett aus dem Originalbild ab · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25ot1",
          "short": "K25ot1",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.02291881307183269,
            "hybrik_hidden_to_oracle_deg": 19.981748145846517
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "hybrik_hidden_to_oracle_deg": 4
          },
          "desc": {
            "zh": "kp25d v2 对齐原图老师关节 · kp25d_oracle_20261203_071654_ws2",
            "en": "kp25d v2 matches original-image teacher joints · kp25d_oracle_20261203_071654_ws2",
            "de": "kp25d v2 gleicht die Gelenke der Zielpose aus dem Originalbild ab · kp25d_oracle_20261203_071654_ws2"
          }
        }
      ],
      "url": "20261203_kn_teacher_ws2/index.html"
    },
    {
      "id": "20261203_kp25d_oracle_ws2",
      "experiment": "20261203_kp25d_oracle",
      "date": "2026-12-03",
      "status": "final",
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
      "conclusion": {
        "zh": "原图老师带来最大的整体提升。仅替换官方头的目标（T4a_off → T4o_off），棒球误差从 0.034 / 0.033 降到 0.019 / 0.021，网球角度从 25.5° / 19.3° 降到 9.9° / 11.3°。四条轨迹的手臂都完整清楚，网球 seed 101 底边有一小段字样。结果指向 T4a 当前的主要瓶颈是第 0 步目标质量。",
        "en": "The original-image teacher gave the largest overall gain. Changing only the official head’s target (T4a_off → T4o_off) reduced baseball error from 0.034 / 0.033 to 0.019 / 0.021 and tennis angles from 25.5° / 19.3° to 9.9° / 11.3°. All four arms are complete and clear, with a small text-like mark at the bottom of tennis seed 101. This points to step-0 target quality as the main bottleneck for T4a.",
        "de": "Die Zielpose aus dem Originalbild brachte insgesamt die größte Verbesserung. Beim offiziellen Kopf senkte allein der Zielwechsel (T4a_off → T4o_off) den Baseball-Fehler von 0,034 / 0,033 auf 0,019 / 0,021 und die Tenniswinkel von 25,5° / 19,3° auf 9,9° / 11,3°. In allen vier Endbildern ist der Arm vollständig und klar zu erkennen. Im Tennis-Seed 101 steht am unteren Rand eine kleine schriftartige Spur. Das spricht dafür, dass die Qualität der Zielpose aus Schritt 0 T4a derzeit am stärksten begrenzt."
      },
      "result_dir": "../../1203/kp25d_oracle_20261203_071654_ws2",
      "batch": "kp25d_oracle_20261203_071654_ws2",
      "images": [
        "477320",
        "430225"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "终图 OpenPose 到源图的匹配遮挡关节误差，按整张画布对角线归一化",
          "en": "Final OpenPose error to the source for matched occluded joints, normalized by the full canvas diagonal",
          "de": "OpenPose-Endfehler zugeordneter verdeckter Gelenke zum Quellbild, normiert mit der Diagonale der gesamten Leinwand",
          "better": "lower",
          "digits": 3
        },
        "hybrik_hidden_to_oracle_deg": {
          "zh": "终图 HybrIK 遮挡骨到原图老师的 3D 角度（度）",
          "en": "Final-image HybrIK 3D angle to the original-image teacher for occluded bones (degrees)",
          "de": "3D-Winkel verdeckter Knochen zwischen HybrIK im Endbild und Zielpose aus dem Originalbild (Grad)",
          "better": "lower",
          "digits": 1
        },
        "oracle_final_mask_error_diag": {
          "zh": "终图 OpenPose 到原图 HybrIK 投影的遮挡区误差，按整张画布对角线归一化",
          "en": "Final OpenPose mask error to the original-image HybrIK projection, normalized by the full canvas diagonal",
          "de": "OpenPose-Endfehler im Maskenbereich zur HybrIK-Projektion aus dem Originalbild, normiert mit der Diagonale der gesamten Leinwand",
          "better": "lower",
          "digits": 3
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "n": 4,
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
          "desc": {
            "zh": "无引导的 SDXL 补图 · readout_pose2d_20261129_063949_ws2",
            "en": "Unguided SDXL inpainting · readout_pose2d_20261129_063949_ws2",
            "de": "SDXL-Inpainting ohne Guidance · readout_pose2d_20261129_063949_ws2"
          }
        },
        {
          "id": "T4a_off",
          "short": "T4a_off",
          "n": 4,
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
          "desc": {
            "zh": "第 0 步遮挡输入的 HybrIK 2D 骨架 · RMS 1/s · 第 5、10、…、50 步 · Σ 0.586 · readout_pose2d_20261129_063949_ws2",
            "en": "HybrIK 2D skeleton from the masked step-0 input · RMS 1/s · Steps 5, 10, …, 50 · Σ 0.586 · readout_pose2d_20261129_063949_ws2",
            "de": "HybrIK-2D-Skelett aus der maskierten Eingabe bei Schritt 0 · RMS 1/s · Schritte 5, 10, …, 50 · Σ 0,586 · readout_pose2d_20261129_063949_ws2"
          }
        },
        {
          "id": "T4at1_off",
          "short": "T4at1_off",
          "n": 4,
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
          "desc": {
            "zh": "第 0 步遮挡输入的 HybrIK 2D 骨架 · RMS 1/s · 第 5、10、…、50 步 · Σ 1.0 · sx_pose2d_20261202_053142_ws2",
            "en": "HybrIK 2D skeleton from the masked step-0 input · RMS 1/s · Steps 5, 10, …, 50 · Σ 1.0 · sx_pose2d_20261202_053142_ws2",
            "de": "HybrIK-2D-Skelett aus der maskierten Eingabe bei Schritt 0 · RMS 1/s · Schritte 5, 10, …, 50 · Σ 1,0 · sx_pose2d_20261202_053142_ws2"
          }
        },
        {
          "id": "T4a_P2f",
          "short": "T4a_P2f",
          "n": 4,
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
          "desc": {
            "zh": "第 0 步遮挡输入的 HybrIK 2D 骨架 · RMS 1/s · 第 5、10、…、50 步 · Σ 0.586 · readout_pose2d_20261129_063949_ws2",
            "en": "HybrIK 2D skeleton from the masked step-0 input · RMS 1/s · Steps 5, 10, …, 50 · Σ 0.586 · readout_pose2d_20261129_063949_ws2",
            "de": "HybrIK-2D-Skelett aus der maskierten Eingabe bei Schritt 0 · RMS 1/s · Schritte 5, 10, …, 50 · Σ 0,586 · readout_pose2d_20261129_063949_ws2"
          }
        },
        {
          "id": "T4o_off",
          "short": "T4o_off",
          "n": 4,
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
          "desc": {
            "zh": "原图 HybrIK 投影成彩色骨架 · RMS 1/s · 第 5、10、…、50 步 · Σ 0.586 · kp25d_oracle_20261203_071654_ws2",
            "en": "Colour skeleton projected from original-image HybrIK · RMS 1/s · Steps 5, 10, …, 50 · Σ 0.586 · kp25d_oracle_20261203_071654_ws2",
            "de": "Farbig projiziertes Skelett aus dem Originalbild · RMS 1/s · Schritte 5, 10, …, 50 · Σ 0,586 · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25o",
          "short": "K25o",
          "n": 4,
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
          "desc": {
            "zh": "原图 HybrIK 的 24 个关节 xy + 深度，沿用训练损失，框内关节 ×2 · RMS 1/s · 第 5、10、…、50 步 · Σ 0.586 · kp25d_oracle_20261203_071654_ws2",
            "en": "Original-image HybrIK xy and depth for 24 joints, using the training loss with 2× weight inside the mask box · RMS 1/s · Steps 5, 10, …, 50 · Σ 0.586 · kp25d_oracle_20261203_071654_ws2",
            "de": "HybrIK-xy und -Tiefe aus dem Originalbild für 24 Gelenke, mit Trainingsverlust und doppeltem Gewicht im Maskenrechteck · RMS 1/s · Schritte 5, 10, …, 50 · Σ 0,586 · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25ot1",
          "short": "K25ot1",
          "n": 4,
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
          "desc": {
            "zh": "原图 HybrIK 的 24 个关节 xy + 深度，沿用训练损失，框内关节 ×2 · RMS 1/s · 第 5、10、…、50 步 · Σ 1.0 · kp25d_oracle_20261203_071654_ws2",
            "en": "Original-image HybrIK xy and depth for 24 joints, using the training loss with 2× weight inside the mask box · RMS 1/s · Steps 5, 10, …, 50 · Σ 1.0 · kp25d_oracle_20261203_071654_ws2",
            "de": "HybrIK-xy und -Tiefe aus dem Originalbild für 24 Gelenke, mit Trainingsverlust und doppeltem Gewicht im Maskenrechteck · RMS 1/s · Schritte 5, 10, …, 50 · Σ 1,0 · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "T4oRG_off",
          "short": "T4oRG_off",
          "n": 4,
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
          "desc": {
            "zh": "原图 HybrIK 投影成彩色骨架 · 官方 RG · 第 1–50 采样步每步新建 AdamW · lr 0.02 · kp25d_oracle_20261203_071654_ws2",
            "en": "Colour skeleton projected from original-image HybrIK · Official RG · Fresh AdamW at each sampling step 1–50 · lr 0.02 · kp25d_oracle_20261203_071654_ws2",
            "de": "Farbig projiziertes Skelett aus dem Originalbild · Offizielles RG · Neuer AdamW je Sampling-Schritt 1–50 · lr 0,02 · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "K25oRG",
          "short": "K25oRG",
          "n": 4,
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
          "desc": {
            "zh": "原图 HybrIK 的 24 个关节 xy + 深度，沿用训练损失，框内关节 ×2 · 官方 RG · 第 1–50 采样步每步新建 AdamW · lr 0.02 · kp25d_oracle_20261203_071654_ws2",
            "en": "Original-image HybrIK xy and depth for 24 joints, using the training loss with 2× weight inside the mask box · Official RG · Fresh AdamW at each sampling step 1–50 · lr 0.02 · kp25d_oracle_20261203_071654_ws2",
            "de": "HybrIK-xy und -Tiefe aus dem Originalbild für 24 Gelenke, mit Trainingsverlust und doppeltem Gewicht im Maskenrechteck · Offizielles RG · Neuer AdamW je Sampling-Schritt 1–50 · lr 0,02 · kp25d_oracle_20261203_071654_ws2"
          }
        },
        {
          "id": "O1",
          "short": "O1",
          "n": 4,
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
          "desc": {
            "zh": "第 0 步遮挡输入的 HybrIK 2D 骨架 · 官方 RG · 第 1–50 采样步每步新建 AdamW · lr 0.02 · official_rg_20261123_030107_ws2",
            "en": "HybrIK 2D skeleton from the masked step-0 input · Official RG · Fresh AdamW at each sampling step 1–50 · lr 0.02 · official_rg_20261123_030107_ws2",
            "de": "HybrIK-2D-Skelett aus der maskierten Eingabe bei Schritt 0 · Offizielles RG · Neuer AdamW je Sampling-Schritt 1–50 · lr 0,02 · official_rg_20261123_030107_ws2"
          }
        }
      ],
      "url": "20261203_kp25d_oracle_ws2/index.html"
    },
    {
      "id": "20261202_d0_pose2d_ws2",
      "experiment": "20261202_d0_pose2d",
      "date": "2026-12-02",
      "status": "final",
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
      "conclusion": {
        "zh": "总推动量 1.0 的效果最明确。T4a 和 D0 的三个头在棒球两个 seed 都伸臂。P2b 在 0.586 下两套配方的两个 seed 都缺伸臂。到 1.0 时，T4a 的 P2b 误差降至 0.035 / 0.046，D0 的 P2b 降至 0.037 / 0.042。推够后，三种头在伸臂上的差别基本消失。",
        "en": "A step-size sum of 1.0 had the clearest effect. In T4a and D0, all three heads extended the baseball arm in both seeds. P2b lacked extension in both seeds for both recipes at 0.586. At 1.0 its errors fell to 0.035 / 0.046 in T4a and 0.037 / 0.042 in D0. At this dose, the three heads behaved similarly on arm extension.",
        "de": "Die Schrittweitensumme 1,0 zeigte den deutlichsten Effekt. In T4a und D0 streckten alle drei Köpfe bei beiden Baseball-Seeds den Arm. P2b zeigte bei 0,586 in beiden Varianten und beiden Seeds keine Streckung. Bei 1,0 sank der Fehler auf 0,035 / 0,046 für T4a und 0,037 / 0,042 für D0. Bei dieser Schrittweitensumme erzielten die drei Köpfe eine ähnliche Armstreckung."
      },
      "result_dir": "1202/sx_pose2d_20261202_053142_ws2",
      "batch": "sx_pose2d_20261202_053142_ws2",
      "images": [
        {
          "id": "ann_430225/lower_right_region",
          "label": {
            "zh": "网球",
            "en": "Tennis",
            "de": "Tennis"
          }
        },
        {
          "id": "ann_477320/arm",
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
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "desc": {
            "zh": "B0 · 原始 SDXL · 无引导 · Σ 0.000",
            "en": "B0 · unguided SDXL · No guidance · Σ 0.000",
            "de": "B0 · SDXL ohne Guidance · Ohne Guidance · Σ 0.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4a_off",
          "short": "T4a_off",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · 官方（off） · Σ 0.586",
            "en": "T4a · fixed 2D target · Official (off) · Σ 0.586",
            "de": "T4a · festes 2D-Ziel · Offiziell (off) · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4a_P2b",
          "short": "T4a_P2b",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · P2b · Σ 0.586",
            "en": "T4a · fixed 2D target · P2b · Σ 0.586",
            "de": "T4a · festes 2D-Ziel · P2b · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4a_P2f",
          "short": "T4a_P2f",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · P2f · Σ 0.586",
            "en": "T4a · fixed 2D target · P2f · Σ 0.586",
            "de": "T4a · festes 2D-Ziel · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4at1_off",
          "short": "T4at1_off",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · 官方（off） · Σ 1.000",
            "en": "T4a · fixed 2D target · Official (off) · Σ 1.000",
            "de": "T4a · festes 2D-Ziel · Offiziell (off) · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4at1_P2b",
          "short": "T4at1_P2b",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · P2b · Σ 1.000",
            "en": "T4a · fixed 2D target · P2b · Σ 1.000",
            "de": "T4a · festes 2D-Ziel · P2b · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "T4at1_P2f",
          "short": "T4at1_P2f",
          "desc": {
            "zh": "T4a · 固定 2D 目标 · P2f · Σ 1.000",
            "en": "T4a · fixed 2D target · P2f · Σ 1.000",
            "de": "T4a · festes 2D-Ziel · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0_off",
          "short": "D0_off",
          "desc": {
            "zh": "Idea 3 · D0 · 官方（off） · Σ 0.586",
            "en": "Idea 3 · D0 · Official (off) · Σ 0.586",
            "de": "Idea 3 · D0 · Offiziell (off) · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0_P2b",
          "short": "D0_P2b",
          "desc": {
            "zh": "Idea 3 · D0 · P2b · Σ 0.586",
            "en": "Idea 3 · D0 · P2b · Σ 0.586",
            "de": "Idea 3 · D0 · P2b · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0_P2f",
          "short": "D0_P2f",
          "desc": {
            "zh": "Idea 3 · D0 · P2f · Σ 0.586",
            "en": "Idea 3 · D0 · P2f · Σ 0.586",
            "de": "Idea 3 · D0 · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0t1_off",
          "short": "D0t1_off",
          "desc": {
            "zh": "Idea 3 · D0 · 官方（off） · Σ 1.000",
            "en": "Idea 3 · D0 · Official (off) · Σ 1.000",
            "de": "Idea 3 · D0 · Offiziell (off) · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0t1_P2b",
          "short": "D0t1_P2b",
          "desc": {
            "zh": "Idea 3 · D0 · P2b · Σ 1.000",
            "en": "Idea 3 · D0 · P2b · Σ 1.000",
            "de": "Idea 3 · D0 · P2b · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "D0t1_P2f",
          "short": "D0t1_P2f",
          "desc": {
            "zh": "Idea 3 · D0 · P2f · Σ 1.000",
            "en": "Idea 3 · D0 · P2f · Σ 1.000",
            "de": "Idea 3 · D0 · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SX_P2f",
          "short": "SX",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
            "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXt1_P2f",
          "short": "SXt1",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
            "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SX10_P2f",
          "short": "SX10",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
            "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXf_P2f",
          "short": "SXf",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
            "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe2_P2f",
          "short": "SXe2",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
            "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe2t1_P2f",
          "short": "SXe2t1",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
            "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe2full_P2f",
          "short": "SXe2full",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.908",
            "en": "SX · frequency × step-size sum · P2f · Σ 1.908",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.908"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe1_P2f",
          "short": "SXe1",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 0.586",
            "en": "SX · frequency × step-size sum · P2f · Σ 0.586",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe1t1_P2f",
          "short": "SXe1t1",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 1.000",
            "en": "SX · frequency × step-size sum · P2f · Σ 1.000",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "SXe1full_P2f",
          "short": "SXe1full",
          "desc": {
            "zh": "SX · 频率 × 总推动量 · P2f · Σ 4.499",
            "en": "SX · frequency × step-size sum · P2f · Σ 4.499",
            "de": "SX · Frequenz × Schrittweitensumme · P2f · Σ 4.499"
          },
          "n": 4,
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
          }
        },
        {
          "id": "P2",
          "short": "P2",
          "desc": {
            "zh": "Idea 2 · 移动老师 · 官方（off） · Σ 0.586",
            "en": "Idea 2 · moving teacher · Official (off) · Σ 0.586",
            "de": "Idea 2 · dynamische Zielpose · Offiziell (off) · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "S2",
          "short": "S2",
          "desc": {
            "zh": "Idea 2 · 移动老师 · 官方（off） · Σ 0.586",
            "en": "Idea 2 · moving teacher · Official (off) · Σ 0.586",
            "de": "Idea 2 · dynamische Zielpose · Offiziell (off) · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "P2_P2f",
          "short": "P2_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
            "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "S2_P2f",
          "short": "S2_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
            "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "P2t1_P2f",
          "short": "P2t1_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
            "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "S2t1_P2f",
          "short": "S2t1_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
            "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        },
        {
          "id": "P2sx_P2f",
          "short": "P2sx_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 0.586",
            "en": "Idea 2 · moving teacher · P2f · Σ 0.586",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 0.586"
          },
          "n": 4,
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
          }
        },
        {
          "id": "P2sxt1_P2f",
          "short": "P2sxt1_P2f",
          "desc": {
            "zh": "Idea 2 · 移动老师 · P2f · Σ 1.000",
            "en": "Idea 2 · moving teacher · P2f · Σ 1.000",
            "de": "Idea 2 · dynamische Zielpose · P2f · Σ 1.000"
          },
          "n": 4,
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
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "遮挡框内最终关节误差 / 图像对角线",
          "en": "Final joint error in the mask / image diagonal",
          "de": "Gelenk-Endfehler in der Maske / Bilddiagonale",
          "better": "lower",
          "digits": 3
        },
        "hybrik_final_to_fixed_target_deg": {
          "zh": "终图 HybrIK 到固定目标的二维骨段角（°）",
          "en": "Final-image HybrIK 2D bone angle to fixed target (°)",
          "de": "HybrIK-2D-Knochenwinkel des Endbilds zum festen Ziel (°)",
          "better": "none",
          "digits": 1
        },
        "mean_gradient_cosine": {
          "zh": "引导步 Spatial 与 Direct 梯度余弦均值",
          "en": "Mean Spatial–Direct gradient cosine over guided steps",
          "de": "Mittlerer Kosinus zwischen Spatial- und Direct-Gradienten",
          "better": "none",
          "digits": 2
        },
        "sum_step_sizes": {
          "zh": "Spatial 或并联更新的名义步长总和",
          "en": "Nominal sum of Spatial or joint-update step sizes",
          "de": "Nominale Summe der Spatial- oder kombinierten Schrittweiten",
          "better": "none",
          "digits": 3
        },
        "wall_minutes": {
          "zh": "生成耗时（分钟）",
          "en": "Generation wall time (min)",
          "de": "Laufzeit der Bildgenerierung (min)",
          "better": "none",
          "digits": 1
        }
      },
      "references": {
        "final_mask_error_diag": {
          "value": 0.08500886790801387,
          "source": {
            "zh": "B0 · 棒球两个 seed",
            "en": "B0 · both baseball seeds",
            "de": "B0 · beide Baseball-Seeds"
          }
        },
        "sum_step_sizes": {
          "value": 1,
          "source": {
            "zh": "官方 Readout Guidance 的名义总量",
            "en": "Nominal sum in official Readout Guidance",
            "de": "Nominale Summe der offiziellen Readout Guidance"
          }
        }
      },
      "url": "20261202_d0_pose2d_ws2/index.html"
    },
    {
      "id": "20261129_readout_kp25d_ws2",
      "experiment": "20261129_readout_kp25d_v2",
      "date": "2026-11-29",
      "status": "final",
      "title": {
        "zh": "3D readout 头改成热图 + 深度（两版）",
        "en": "Two 3D readout heads with heatmaps and depth maps",
        "de": "Zwei 3D-Readout-Köpfe mit Heatmaps und Tiefenkarten"
      },
      "question": {
        "zh": "逐关节热图和深度图能否让 readout 更准确地读出被遮挡骨的 3D 方向？",
        "en": "Can per-joint heatmaps and depth maps improve the readout of occluded 3D bone directions?",
        "de": "Verbessern Heatmaps und Tiefenkarten pro Gelenk das Auslesen verdeckter 3D-Knochenrichtungen?"
      },
      "conclusion": {
        "zh": "v2 在同源验证集上改善，COCO 大黑框误差却从第一版的 32.9° 升到 33.4°。两版都落后于 bone3d 的 27.4°。",
        "en": "v2 improved on in-domain validation, but COCO error with rectangular masks rose from 32.9° in v1 to 33.4°. Both versions trailed bone3d at 27.4°.",
        "de": "v2 verbesserte sich bei der Validierung auf Daten derselben Herkunft. Auf COCO mit Rechteckmasken stieg der Fehler von 32,9° in v1 auf 33,4°. Beide Versionen lagen hinter bone3d mit 27,4°."
      },
      "cohort": {
        "zh": "COCO2014-Val EFT 2,000 人 · n 为跨步骨段读数",
        "en": "2,000 COCO2014-Val EFT people · n counts bone readings across steps",
        "de": "2.000 Personen aus COCO2014-Val EFT · n zählt Knochenmessungen über die Schritte"
      },
      "result_dir": "../../1130/readout_kp25d_v2_20261129_060311_ws2",
      "batch": "readout_kp25d_v2_20261129_060311_ws2",
      "result_dirs": {
        "v1": "../../1130/readout_kp25d_20261128_175922_ws2",
        "v2": "../../1130/readout_kp25d_v2_20261129_060311_ws2"
      },
      "batches": {
        "v1": "readout_kp25d_20261128_175922_ws2",
        "v2": "readout_kp25d_v2_20261129_060311_ws2"
      },
      "images": [
        "ann_430225/lower_right_region",
        "ann_477320/arm",
        "ann_422536/arm"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "v2_rect",
          "short": "v2 · Rect.",
          "desc": {
            "zh": "v2 · 大黑框",
            "en": "v2 · Large rectangular mask",
            "de": "v2 · Große Rechteckmaske"
          },
          "n": 412944,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 33.38849413163983
          }
        },
        {
          "id": "v1_rect",
          "short": "v1 · Rect.",
          "desc": {
            "zh": "第一版 · 大黑框",
            "en": "v1 · Large rectangular mask",
            "de": "v1 · Große Rechteckmaske"
          },
          "n": 412944,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 32.85459166006096
          }
        },
        {
          "id": "v2_black",
          "short": "v2 · Full black",
          "desc": {
            "zh": "v2 · 全黑",
            "en": "v2 · Full black",
            "de": "v2 · Ganz schwarz"
          },
          "n": 552000,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 40.32101978528672
          }
        },
        {
          "id": "v1_black",
          "short": "v1 · Full black",
          "desc": {
            "zh": "第一版 · 全黑",
            "en": "v1 · Full black",
            "de": "v1 · Ganz schwarz"
          },
          "n": 552000,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 38.63136472514056
          }
        }
      ],
      "metric_defs": {
        "coco_eft_occluded_bone_error_deg": {
          "zh": "COCO EFT 遮挡骨方向平均角误差（°），按骨数加权，第 5–60 步每 5 步采样。",
          "en": "Mean angular error (°) for occluded bones against COCO EFT, weighted by bone count, at steps 5–60 in increments of five.",
          "de": "Mittlerer Winkelfehler (°) verdeckter Knochen gegenüber COCO EFT, nach Knochenanzahl gewichtet, alle fünf Schritte von 5 bis 60.",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {
        "coco_eft_occluded_bone_error_deg": {
          "value": 13.840743565384793,
          "source": {
            "zh": "HybrIK 干净原图 · 矩形框遮挡骨",
            "en": "HybrIK on clean originals · rectangle-occluded bones",
            "de": "HybrIK auf sauberen Originalbildern · durch Rechtecke verdeckte Knochen"
          }
        }
      },
      "url": "20261129_readout_kp25d_ws2/index.html"
    },
    {
      "id": "20261129_readout_pose2d_ws2",
      "experiment": "20261129_readout_pose2d",
      "date": "2026-11-29",
      "status": "final",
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
      "conclusion": {
        "zh": "自训头在 COCO 大黑框下的 sparse MSE 平均低约 15%，但测到的读出精度增益没有直接转化为更好的引导。 P2b 在网球上最干净，在棒球上两次都没能推出投球手臂。P2f 和官方头表现相当，棒球中各有一处多余物体。 每组只有 2 个案例 × 2 个 seed。差异可能来自 seed 偶然性，需要更多图和 seed 才能定论。",
        "en": "The in-house heads lowered COCO sparse MSE by about 15% with large black rectangles. The gain in offline readout accuracy did not directly translate into better guidance. P2b gives the cleanest tennis images and fails to extend the throwing arm in both baseball runs. P2f and the official head perform similarly, each with one extra object in baseball. Each group covers just two cases × two seeds. The differences could be seed-dependent. More images and seeds are needed for a firm conclusion.",
        "de": "Die selbst trainierten Köpfe senken den Sparse-MSE auf COCO mit großen schwarzen Rechtecken um rund 15 %. Die höhere Offline-Genauigkeit schlug sich nicht direkt in besserer Guidance nieder. P2b liefert die saubersten Tennisbilder, erzeugt beim Baseball aber in beiden Läufen keinen ausgestreckten Wurfarm. P2f und der offizielle Kopf schneiden ähnlich ab, mit je einem zusätzlichen Gegenstand beim Baseball. Jede Gruppe umfasst nur zwei Fälle × zwei Seeds. Die Unterschiede könnten vom Seed abhängen. Für eine belastbare Aussage braucht es mehr Bilder und Seeds."
      },
      "result_dir": "1202/readout_pose2d_20261129_063949_ws2",
      "batch": "readout_pose2d_20261129_063949_ws2",
      "images": [
        "ann_430225",
        "ann_477320"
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
      "metric_defs": {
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
      "references": {},
      "url": "20261129_readout_pose2d_ws2/index.html"
    },
    {
      "id": "20261127_readout_bone3d_ws2",
      "experiment": "20261127_readout_bone3d",
      "date": "2026-11-27",
      "status": "final",
      "title": {
        "zh": "训练 3D readout 头（骨方向回归）",
        "en": "Training a 3D readout head for bone-direction regression",
        "de": "Training eines 3D-Readout-Kopfs zur Regression von Knochenrichtungen"
      },
      "question": {
        "zh": "Readout 能不能直接读出被遮挡肢体的 3D 方向？",
        "en": "Can the readout directly recover the 3D direction of occluded limbs?",
        "de": "Kann der Readout die 3D-Richtung verdeckter Gliedmaßen direkt auslesen?"
      },
      "conclusion": {
        "zh": "COCO 大黑框下，被遮挡骨平均误差 27.4°，低于平均姿态的 39.0°，仍高于 15° 门槛。置换检查表明第 5–35 步主要依赖框外信息。",
        "en": "On COCO, the mean error for occluded bones with large rectangular masks was 27.4°. The mean-pose baseline was 39.0° and the target was 15°. The swap test indicates that steps 5–35 rely primarily on context outside the mask.",
        "de": "Bei großen rechteckigen Masken betrug der mittlere Fehler für verdeckte Knochen auf COCO 27,4°. Die mittlere Pose lag bei 39,0°, die Zielschwelle bei 15°. Laut Latent-Tausch stützen sich die Schritte 5–35 vor allem auf den Kontext außerhalb der Maske."
      },
      "cohort": {
        "zh": "COCO2014-Val EFT 2,000 人 · 每个条件的 n 为跨步骨段读数",
        "en": "2,000 COCO2014-Val EFT people · n counts bone readings across steps per condition",
        "de": "2.000 Personen aus COCO2014-Val EFT · n zählt Knochenmessungen je Bedingung über die Schritte"
      },
      "result_dir": "../../1128/readout_bone3d_20261127_015607_ws2",
      "batch": "readout_bone3d_20261127_015607_ws2",
      "images": [
        "ann_430225/lower_right_region",
        "ann_477320/arm",
        "ann_422536/arm"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "rectangular",
          "short": "Rect.",
          "desc": {
            "zh": "大黑框",
            "en": "Large rectangle",
            "de": "Große Rechteckmaske"
          },
          "n": 412944,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 27.42547465847391
          }
        },
        {
          "id": "all_black",
          "short": "Full black",
          "desc": {
            "zh": "全黑",
            "en": "Full black",
            "de": "Ganz schwarz"
          },
          "n": 552000,
          "metrics": {
            "coco_eft_occluded_bone_error_deg": 33.20876560042561
          }
        }
      ],
      "metric_defs": {
        "coco_eft_occluded_bone_error_deg": {
          "zh": "COCO EFT 遮挡骨方向平均角误差（°），按骨数加权，第 5–60 步每 5 步采样。",
          "en": "Mean angular error (°) for occluded bones against COCO EFT, weighted by bone count, at steps 5–60 in increments of five.",
          "de": "Mittlerer Winkelfehler (°) verdeckter Knochen gegenüber COCO EFT, nach Knochenanzahl gewichtet, alle fünf Schritte von 5 bis 60.",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {
        "coco_eft_occluded_bone_error_deg": {
          "value": 13.840743565384793,
          "source": {
            "zh": "HybrIK 干净原图 · 矩形框遮挡骨",
            "en": "HybrIK on clean originals · rectangle-occluded bones",
            "de": "HybrIK auf sauberen Originalbildern · durch Rechtecke verdeckte Knochen"
          }
        }
      },
      "url": "20261127_readout_bone3d_ws2/index.html"
    },
    {
      "id": "20261126_hidden_nrdf_ws2",
      "experiment": "20261126_hidden_nrdf",
      "date": "2026-11-26",
      "status": "final",
      "title": {
        "zh": "导师 TODO：NRDF 只改被遮挡关节 + 缝合",
        "en": "Supervisor TODO: occluded-only NRDF and pose stitching",
        "de": "Betreuer-TODO: NRDF nur für verdeckte Gelenke und kombinierte Posen"
      },
      "question": {
        "zh": "移动老师为什么不稳？NRDF 改动可见关节是原因吗？",
        "en": "Why is the moving teacher unstable? Do NRDF updates to visible joints cause the instability?",
        "de": "Warum ist der dynamische Teacher instabil? Liegt es daran, dass NRDF sichtbare Gelenke verändert?"
      },
      "conclusion": {
        "zh": "最终误差仅用有原图骨架的棒球计算（每组 n=2，仅供参考）。B0 0.085、T4a 0.034、H3 0.069、D0 0.076。P0/P1/P2 为 0.067/0.069/0.070，S0/S1/S2 为 0.071/0.075/0.073。六个新组与 H3 接近，T4a 的误差最低。可见旋转归零后仍复现了缺臂，证据指向预览里的遮挡读数。基于输入图的固定老师 T4a 在本批对比中表现最好。",
        "en": "Final error is available only for baseball, which has an original-image skeleton (n=2 per group, for reference). B0 scored 0.085, T4a 0.034, H3 0.069 and D0 0.076. P0/P1/P2 scored 0.067/0.069/0.070 and S0/S1/S2 scored 0.071/0.075/0.073. All six new groups were near H3. The arm remained missing after visible rotation changes were reduced to zero, pointing to occluded rotations read from the preview. T4a, with its fixed input-image teacher, performed best in this comparison.",
        "de": "Der Endfehler ist nur für Baseball verfügbar, da nur dort ein Skelett des Originalbilds vorliegt (n=2 pro Gruppe, als Anhaltspunkt). B0 erreicht 0,085, T4a 0,034, H3 0,069 und D0 0,076. P0/P1/P2 erreichen 0,067/0,069/0,070 und S0/S1/S2 0,071/0,075/0,073. Alle sechs neuen Gruppen liegen nahe bei H3. Der Arm fehlt auch bei 0° Änderung sichtbarer Rotationen. Das deutet auf die Schätzung der verdeckten Rotationen aus der Vorschau hin. T4a mit dem festen Teacher aus dem Eingabebild schneidet in diesem Vergleich am besten ab."
      },
      "result_dir": "1127/hidden_nrdf_20261126_183648_ws2",
      "batch": "hidden_nrdf_20261126_183648_ws2",
      "images": [
        "ann_430225",
        "ann_477320"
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
            "zh": "原始 SDXL 基线",
            "en": "Unguided SDXL baseline",
            "de": "SDXL-Baseline ohne Guidance"
          },
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "station": "ws1",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.08500886790801387,
            "visible_rotation_change_max_deg": null,
            "teacher_correction_deg": 11.308114528656006,
            "teacher_drift_deg": 18.102011336220635,
            "direct_acceptance_rate": null
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 0
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "固定输入图老师，Spatial",
            "en": "Fixed input-image teacher, Spatial",
            "de": "Fester Teacher aus dem Eingabebild, Spatial"
          },
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "station": "ws1",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.03389202288112125,
            "visible_rotation_change_max_deg": null,
            "teacher_correction_deg": 12.362226593494414,
            "teacher_drift_deg": 33.4516578051779,
            "direct_acceptance_rate": null
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 0
          }
        },
        {
          "id": "H3_t4a_moving_nrdf",
          "short": "H3",
          "desc": {
            "zh": "移动 NRDF 老师，Spatial",
            "en": "Moving NRDF teacher, Spatial",
            "de": "Dynamischer NRDF-Teacher, Spatial"
          },
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.06857926872289452,
            "visible_rotation_change_max_deg": null,
            "teacher_correction_deg": 10.197208547592163,
            "teacher_drift_deg": 17.27511082755195,
            "direct_acceptance_rate": null
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 0
          }
        },
        {
          "id": "D0_t4a_direct",
          "short": "D0",
          "desc": {
            "zh": "固定输入图老师，Spatial + Direct",
            "en": "Fixed input-image teacher, Spatial + Direct",
            "de": "Fester Teacher aus dem Eingabebild, Spatial + Direct"
          },
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.07630267803748891,
            "visible_rotation_change_max_deg": null,
            "teacher_correction_deg": 59.992029142379764,
            "teacher_drift_deg": 0,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "P0",
          "short": "P0",
          "desc": {
            "zh": "Idea 2 并行 · 现有 NRDF，使用软可见锚点，允许更新全部 21 个旋转。",
            "en": "Idea 2 parallel · Existing NRDF with soft visible anchors. All 21 rotations can be updated.",
            "de": "Idea 2 parallel · Bisheriges NRDF mit weichen Ankern an sichtbaren Gelenken. Alle 21 Rotationen können sich ändern."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "parallel",
          "rule": 0,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.0674258232298856,
            "visible_rotation_change_max_deg": 14.024556116958022,
            "teacher_correction_deg": 9.823574354978485,
            "teacher_drift_deg": 21.636588797931623,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "P1",
          "short": "P1",
          "desc": {
            "zh": "Idea 2 并行 · 仅更新遮挡旋转。其余旋转固定为本次 HybrIK 读数。",
            "en": "Idea 2 parallel · Update only occluded rotations. Keep the remaining rotations from the current HybrIK readout.",
            "de": "Idea 2 parallel · Nur verdeckte Rotationen aktualisieren. Die übrigen Rotationen stammen aus der aktuellen HybrIK-Schätzung."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "parallel",
          "rule": 1,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.06947127311615978,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 20.40322507817985,
            "teacher_drift_deg": 18.71267974005703,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "P2",
          "short": "P2",
          "desc": {
            "zh": "Idea 2 并行 · 先缝合，再仅更新遮挡旋转。遮挡旋转取当前预览，其余旋转、根朝向、体形和相机取第 0 步输入图。",
            "en": "Idea 2 parallel · Stitch the pose, then update only occluded rotations. Take occluded rotations from the current preview and the remaining rotations, root orientation, body shape and camera from the step-0 input.",
            "de": "Idea 2 parallel · Pose kombinieren, dann nur verdeckte Rotationen aktualisieren. Verdeckte Rotationen stammen aus der aktuellen Vorschau. Übrige Rotationen, Wurzelausrichtung, Körperform und Kamera stammen aus dem Eingabebild bei Schritt 0."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "parallel",
          "rule": 2,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.07041811271755254,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 20.503424056724644,
            "teacher_drift_deg": 17.161706018075346,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "S0",
          "short": "S0",
          "desc": {
            "zh": "Idea 1 顺序 · 现有 NRDF，使用软可见锚点，允许更新全部 21 个旋转。",
            "en": "Idea 1 sequential · Existing NRDF with soft visible anchors. All 21 rotations can be updated.",
            "de": "Idea 1 sequenziell · Bisheriges NRDF mit weichen Ankern an sichtbaren Gelenken. Alle 21 Rotationen können sich ändern."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "sequential",
          "rule": 0,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.07065658552955281,
            "visible_rotation_change_max_deg": 14.41164130113871,
            "teacher_correction_deg": 10.510608055695778,
            "teacher_drift_deg": 25.489136508251736,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "S1",
          "short": "S1",
          "desc": {
            "zh": "Idea 1 顺序 · 仅更新遮挡旋转。其余旋转固定为本次 HybrIK 读数。",
            "en": "Idea 1 sequential · Update only occluded rotations. Keep the remaining rotations from the current HybrIK readout.",
            "de": "Idea 1 sequenziell · Nur verdeckte Rotationen aktualisieren. Die übrigen Rotationen stammen aus der aktuellen HybrIK-Schätzung."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "sequential",
          "rule": 1,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.07525320791465392,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 21.384196901575795,
            "teacher_drift_deg": 21.945197673224737,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        },
        {
          "id": "S2",
          "short": "S2",
          "desc": {
            "zh": "Idea 1 顺序 · 先缝合，再仅更新遮挡旋转。遮挡旋转取当前预览，其余旋转、根朝向、体形和相机取第 0 步输入图。",
            "en": "Idea 1 sequential · Stitch the pose, then update only occluded rotations. Take occluded rotations from the current preview and the remaining rotations, root orientation, body shape and camera from the step-0 input.",
            "de": "Idea 1 sequenziell · Pose kombinieren, dann nur verdeckte Rotationen aktualisieren. Verdeckte Rotationen stammen aus der aktuellen Vorschau. Übrige Rotationen, Wurzelausrichtung, Körperform und Kamera stammen aus dem Eingabebild bei Schritt 0."
          },
          "source_batch": "hidden_nrdf_20261126_183648_ws2",
          "station": "ws2",
          "flow": "sequential",
          "rule": 2,
          "n": 4,
          "metrics": {
            "final_mask_error_diag": 0.07333465081588121,
            "visible_rotation_change_max_deg": 0,
            "teacher_correction_deg": 21.80587412574273,
            "teacher_drift_deg": 20.769291712297782,
            "direct_acceptance_rate": 1
          },
          "metric_n": {
            "final_mask_error_diag": 2,
            "visible_rotation_change_max_deg": 4,
            "teacher_correction_deg": 4,
            "teacher_drift_deg": 4,
            "direct_acceptance_rate": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "最终误差",
          "en": "Final error",
          "de": "Endfehler",
          "digits": 3,
          "better": "lower"
        },
        "visible_rotation_change_max_deg": {
          "zh": "可见旋转最大改动 (°)",
          "en": "Max. visible rotation change (°)",
          "de": "Max. Änderung sichtbarer Rotationen (°)",
          "digits": 1,
          "better": "none"
        },
        "teacher_correction_deg": {
          "zh": "老师修正角 (°)",
          "en": "Teacher correction (°)",
          "de": "Teacher-Korrektur (°)",
          "digits": 1,
          "better": "none"
        },
        "teacher_drift_deg": {
          "zh": "相邻老师漂移 (°)",
          "en": "Teacher drift (°)",
          "de": "Drift zwischen Teachern (°)",
          "digits": 1,
          "better": "none"
        },
        "direct_acceptance_rate": {
          "zh": "Direct 接受率",
          "en": "Direct acceptance rate",
          "de": "Direct-Akzeptanzrate",
          "digits": 1,
          "better": "higher"
        }
      },
      "references": {},
      "url": "20261126_hidden_nrdf_ws2/index.html"
    },
    {
      "id": "20261126_t4m_nrdf_ws2",
      "experiment": "20261126_t4m_nrdf",
      "date": "2026-11-26",
      "status": "final",
      "title": {
        "zh": "老师的 NRDF 顺序与组合",
        "en": "NRDF order and teacher combinations",
        "de": "NRDF-Reihenfolge und Teacher-Kombinationen"
      },
      "question": {
        "zh": "NRDF 在哪一步有帮助、在哪一步有害？用 B0 终图当老师可靠吗？",
        "en": "When does NRDF help or hurt? How reliable are B0 final images as teachers?",
        "de": "Wann hilft oder schadet NRDF? Wie zuverlässig sind B0-Endbilder als Teacher?"
      },
      "conclusion": {
        "zh": "T4r 的目标在三张图上都准。NRDF 拉平俯拍网球的手臂，B0 老师会继承 B0 的姿态错误。T4min2 最终误差最低，H3m5 与 H3 同样高。",
        "en": "T4r is consistently accurate across all three images. NRDF flattens the overhead-tennis arm, and B0 teachers inherit B0 pose errors. T4min2 has the lowest final error. H3m5 and H3 have similarly high errors.",
        "de": "T4r bleibt bei allen drei Bildern nah an der Referenz. NRDF flacht den Arm beim Tennis aus der Draufsicht ab. B0-Teacher übernehmen B0-Posefehler. T4min2 hat den kleinsten Endfehler. H3m5 und H3 haben ähnlich hohe Fehler."
      },
      "result_dir": "1126/t4m_nrdf_20261126_020205_ws2",
      "batch": "t4m_nrdf_20261126_020205_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "station": "ws1",
          "desc": {
            "zh": "SDXL",
            "en": "SDXL",
            "de": "SDXL"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "final_mask_error_diag_without_tennis": 0.0545823139066564
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "station": "ws1",
          "desc": {
            "zh": "黑框输入图 · 两 seed 共用 · HybrIK → NRDF",
            "en": "Black-masked input · Shared across seeds · HybrIK → NRDF",
            "de": "Schwarz maskierte Eingabe · Für beide Seeds gemeinsam · HybrIK → NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "final_mask_error_diag_without_tennis": 0.026528368831366868
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4r",
          "short": "T4r",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "黑框输入图 · 两 seed 共用 · 原始 HybrIK，不用 NRDF",
            "en": "Black-masked input · Shared across seeds · Raw HybrIK without NRDF",
            "de": "Schwarz maskierte Eingabe · Für beide Seeds gemeinsam · HybrIK-Rohschätzung ohne NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.021450477437627524,
            "final_mask_error_diag_without_tennis": 0.021450477437627524
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4m",
          "short": "T4m",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "两 seed 的 B0 终图 · 两 seed 共用 · 二维圆中位，不用 NRDF",
            "en": "B0 final images from both seeds · Shared across seeds · 2D circular median without NRDF",
            "de": "B0-Endbilder beider Seeds · Für beide Seeds gemeinsam · Zirkulärer 2D-Median ohne NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022831308732440186,
            "final_mask_error_diag_without_tennis": 0.022831308732440186
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4mn1",
          "short": "T4mn1",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "两 seed 的 B0 终图 · 两 seed 共用 · 各自 NRDF → 二维圆中位",
            "en": "B0 final images from both seeds · Shared across seeds · NRDF for each estimate → 2D circular median",
            "de": "B0-Endbilder beider Seeds · Für beide Seeds gemeinsam · NRDF je Schätzung → zirkulärer 2D-Median"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.02162938649648907,
            "final_mask_error_diag_without_tennis": 0.02162938649648907
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4mn2",
          "short": "T4mn2",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "两 seed 的 B0 终图 · 两 seed 共用 · 三维测地中点 → NRDF",
            "en": "B0 final images from both seeds · Shared across seeds · 3D geodesic midpoint → NRDF",
            "de": "B0-Endbilder beider Seeds · Für beide Seeds gemeinsam · Geodätischer 3D-Mittelpunkt → NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0282810739763255,
            "final_mask_error_diag_without_tennis": 0.0282810739763255
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4mi",
          "short": "T4mi",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "本 seed 的 B0 终图 + 黑框输入图 · 各 seed 独立 · 二维圆中位，不用 NRDF",
            "en": "Same-seed B0 final image + black-masked input · Separate for each seed · 2D circular median without NRDF",
            "de": "B0-Endbild desselben Seeds + schwarz maskierte Eingabe · Für jeden Seed separat · Zirkulärer 2D-Median ohne NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.023145254961712564,
            "final_mask_error_diag_without_tennis": 0.023145254961712564
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4min1",
          "short": "T4min1",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "本 seed 的 B0 终图 + 黑框输入图 · 各 seed 独立 · 各自 NRDF → 二维圆中位",
            "en": "Same-seed B0 final image + black-masked input · Separate for each seed · NRDF for each estimate → 2D circular median",
            "de": "B0-Endbild desselben Seeds + schwarz maskierte Eingabe · Für jeden Seed separat · NRDF je Schätzung → zirkulärer 2D-Median"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.021262803737338708,
            "final_mask_error_diag_without_tennis": 0.021262803737338708
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "T4min2",
          "short": "T4min2",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "本 seed 的 B0 终图 + 黑框输入图 · 各 seed 独立 · 三维测地中点 → NRDF",
            "en": "Same-seed B0 final image + black-masked input · Separate for each seed · 3D geodesic midpoint → NRDF",
            "de": "B0-Endbild desselben Seeds + schwarz maskierte Eingabe · Für jeden Seed separat · Geodätischer 3D-Mittelpunkt → NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.017609834709136653,
            "final_mask_error_diag_without_tennis": 0.017609834709136653
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "H3_t4a_moving_nrdf",
          "short": "H3",
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "desc": {
            "zh": "引导步的当前预览 · 各 seed 独立 · HybrIK → NRDF",
            "en": "Current preview at each guidance step · Separate for each seed · HybrIK → NRDF",
            "de": "Aktuelle Vorschau im jeweiligen Guidance-Schritt · Für jeden Seed separat · HybrIK → NRDF"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.049790505306286204,
            "final_mask_error_diag_without_tennis": 0.049790505306286204
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        },
        {
          "id": "H3m5",
          "short": "H3m5",
          "source_batch": "t4m_nrdf_20261126_020205_ws2",
          "station": "ws2",
          "desc": {
            "zh": "每步读取当前预览，组合最近 5 次 · 各 seed 独立 · 逐关节 SO(3) medoid → NRDF → 更新老师",
            "en": "Read each preview and combine the latest five estimates · Separate for each seed · Per-joint SO(3) medoid → NRDF → teacher update",
            "de": "Vorschau in jedem Schritt lesen und die letzten fünf Schätzungen kombinieren · Für jeden Seed separat · SO(3)-Medoid je Gelenk → NRDF → Teacher aktualisieren"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.050597982329182827,
            "final_mask_error_diag_without_tennis": 0.050597982329182827
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "final_mask_error_diag_without_tennis": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "原图遮挡区域内可匹配的 OpenPose 关节到终图对应关节的平均像素距离，按整张图的对角线归一化",
          "en": "Mean pixel distance from matched source OpenPose joints inside the mask to their final-image counterparts, normalized by the full image diagonal",
          "de": "Mittlere Pixeldistanz zwischen zugeordneten OpenPose-Gelenken des Originals innerhalb der Maske und den entsprechenden Gelenken des Endbilds, normiert durch die gesamte Bilddiagonale",
          "digits": 4,
          "better": "lower"
        },
        "final_mask_error_diag_without_tennis": {
          "digits": 4,
          "better": "lower",
          "zh": "原图遮挡区域内可匹配的 OpenPose 关节到终图对应关节的平均像素距离，按整张图的对角线归一化（去俯拍网球）",
          "en": "Mean pixel distance from matched source OpenPose joints inside the mask to their final-image counterparts, normalized by the full image diagonal (excluding overhead tennis)",
          "de": "Mittlere Pixeldistanz zwischen zugeordneten OpenPose-Gelenken des Originals innerhalb der Maske und den entsprechenden Gelenken des Endbilds, normiert durch die gesamte Bilddiagonale (ohne Tennis aus der Draufsicht)"
        }
      },
      "references": {},
      "url": "20261126_t4m_nrdf_ws2/index.html"
    },
    {
      "id": "20261125_t4_projection_ws2",
      "experiment": "20261125_t4_projection",
      "date": "2026-11-25",
      "status": "final",
      "title": {
        "zh": "拼接目标与整身 NRDF 投影",
        "en": "Stitched targets and whole-body NRDF projection",
        "de": "Zusammengesetzte Ziele und NRDF-Ganzkörperprojektion"
      },
      "question": {
        "zh": "Spatial 补图的表现主要取决于怎样构建目标，还是何时重算目标？",
        "en": "Does Spatial outpainting depend more on how the target is built or on when it is recomputed?",
        "de": "Hängt Spatial-Outpainting stärker von der Zielkonstruktion oder vom Zeitpunkt der Neuberechnung ab?"
      },
      "conclusion": {
        "zh": "在这六张终图中，拼接与整身投影几乎无差别；固定还是重算目标是决定性因素。",
        "en": "Across these six matched samples, stitching and whole-body projection made little difference. Fixing or recomputing the target was decisive.",
        "de": "In diesen sechs gepaarten Beispielen machte die Zielkonstruktion kaum einen Unterschied. Entscheidend war, ob das Ziel fest blieb oder neu berechnet wurde."
      },
      "result_dir": "1125/t4_projection_20261125_040404_ws2",
      "batch": "t4_projection_20261125_040404_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "station": "ws1",
          "desc": {
            "zh": "原始 SDXL，无引导",
            "en": "Original SDXL, unguided",
            "de": "Ursprüngliches SDXL ohne Guidance"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_final_to_fixed_target_deg": 46.96011042262069,
            "final_mask_error_diag_without_tennis": 0.0545823139066564,
            "hybrik_final_to_fixed_target_deg_without_tennis": 50.31691044486062
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "station": "ws1",
          "desc": {
            "zh": "第 0 步固定，拼接骨架",
            "en": "Step-0 fixed, stitched skeleton",
            "de": "Seit Schritt 0 fest, zusammengesetztes Skelett"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_final_to_fixed_target_deg": 28.155209843344725,
            "final_mask_error_diag_without_tennis": 0.026528368831366868,
            "hybrik_final_to_fixed_target_deg_without_tennis": 10.04730437302561
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4
          }
        },
        {
          "id": "T4p_fixed_projection",
          "short": "T4p",
          "source_batch": "t4_projection_20261125_040404_ws2",
          "station": "ws2",
          "desc": {
            "zh": "第 0 步固定，整身 NRDF 投影",
            "en": "Step-0 fixed, whole-body NRDF projection",
            "de": "Seit Schritt 0 fest, NRDF-Ganzkörperprojektion"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026733091209787646,
            "hybrik_final_to_fixed_target_deg": 30.84062104273234,
            "final_mask_error_diag_without_tennis": 0.026733091209787646,
            "hybrik_final_to_fixed_target_deg_without_tennis": 10.652982610722232
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4
          }
        },
        {
          "id": "H3_t4a_moving_nrdf",
          "short": "H3",
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "desc": {
            "zh": "每 5 步重算，拼接骨架",
            "en": "Recomputed every 5 steps, stitched skeleton",
            "de": "Alle 5 Schritte neu berechnet, zusammengesetztes Skelett"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.049790505306286204,
            "hybrik_final_to_fixed_target_deg": 38.16263737946135,
            "final_mask_error_diag_without_tennis": 0.049790505306286204,
            "hybrik_final_to_fixed_target_deg_without_tennis": 38.54303132235073
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4
          }
        },
        {
          "id": "H3p_moving_projection",
          "short": "H3p",
          "source_batch": "t4_projection_20261125_040404_ws2",
          "station": "ws2",
          "desc": {
            "zh": "每 5 步重算，整身 NRDF 投影",
            "en": "Recomputed every 5 steps, whole-body NRDF projection",
            "de": "Alle 5 Schritte neu berechnet, NRDF-Ganzkörperprojektion"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0493506468346988,
            "hybrik_final_to_fixed_target_deg": 39.38189421211157,
            "final_mask_error_diag_without_tennis": 0.0493506468346988,
            "hybrik_final_to_fixed_target_deg_without_tennis": 39.994680066595805
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4
          }
        },
        {
          "id": "C4_nrdf2d_each_5to50",
          "short": "C4",
          "source_batch": "dose_study_20261116_1340_final",
          "station": "ws2",
          "desc": {
            "zh": "第 5–50 步逐步重算，整身投影（旧批次）",
            "en": "Whole-body projection recomputed at every step from 5 to 50 (earlier batch)",
            "de": "Ganzkörperprojektion in jedem Schritt von 5 bis 50 neu berechnet (früherer Durchlauf)"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.051188524366287354,
            "hybrik_final_to_fixed_target_deg": null,
            "final_mask_error_diag_without_tennis": 0.051188524366287354,
            "hybrik_final_to_fixed_target_deg_without_tennis": null
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 0,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 0
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "遮挡框内匹配的 OpenPose 关节平均像素误差，除以遮挡框对角线",
          "en": "Mean pixel error of matched OpenPose joints inside the mask, divided by the mask diagonal",
          "de": "Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske, geteilt durch die Maskendiagonale",
          "digits": 4,
          "better": "lower"
        },
        "final_mask_error_diag_without_tennis": {
          "digits": 4,
          "better": "lower",
          "zh": "遮挡框内匹配的 OpenPose 关节平均像素误差，除以遮挡框对角线（去网球）",
          "en": "Mean pixel error of matched OpenPose joints inside the mask, divided by the mask diagonal (excluding overhead tennis)",
          "de": "Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske, geteilt durch die Maskendiagonale (ohne Tennis aus der Draufsicht)"
        },
        "hybrik_final_to_fixed_target_deg": {
          "zh": "终图 HybrIK 遮挡骨段与同一固定老师目标之间的平均三维方向角差",
          "en": "Mean 3D angular difference between occluded bone directions estimated by HybrIK on the final image and the common fixed teacher target",
          "de": "Mittlere 3D-Winkelabweichung zwischen den mit HybrIK im Endbild geschätzten verdeckten Knochenrichtungen und dem gemeinsamen festen Teacher-Ziel",
          "digits": 1,
          "better": "lower"
        },
        "hybrik_final_to_fixed_target_deg_without_tennis": {
          "digits": 1,
          "better": "lower",
          "zh": "终图 HybrIK 遮挡骨段与同一固定老师目标之间的平均三维方向角差（去网球）",
          "en": "Mean 3D angular difference between occluded bone directions estimated by HybrIK on the final image and the common fixed teacher target (excluding overhead tennis)",
          "de": "Mittlere 3D-Winkelabweichung zwischen den mit HybrIK im Endbild geschätzten verdeckten Knochenrichtungen und dem gemeinsamen festen Teacher-Ziel (ohne Tennis aus der Draufsicht)"
        }
      },
      "references": {},
      "url": "20261125_t4_projection_ws2/index.html"
    },
    {
      "id": "20261125_teacher_benchmark_ws2",
      "experiment": "20261125_teacher_benchmark",
      "date": "2026-11-25",
      "status": "final",
      "title": {
        "zh": "老师基准测试",
        "en": "Pose teacher benchmark",
        "de": "Benchmark für Pose-Teacher"
      },
      "question": {
        "zh": "input 老师从黑框输入图读姿态，b0_final 老师从 SDXL 无姿态引导的补全终图读姿态。两者都可能读错，也可能一致地读错。因此用有人工真值的图直接测量遮挡骨段的方向误差。",
        "en": "The input teacher reads pose from the black-masked input. The b0_final teacher reads pose from the image completed by SDXL without pose guidance. Both can be wrong, even when they agree. Human annotations let us measure the direction errors of the occluded bones directly.",
        "de": "Der input-Teacher liest die Pose aus dem schwarz maskierten Eingabebild. Der b0_final-Teacher liest sie aus dem von SDXL ohne Pose-Guidance ergänzten Endbild. Beide können sich irren, auch wenn sie übereinstimmen. Manuelle Annotationen erlauben es, die Richtungsfehler der verdeckten Knochen direkt zu messen."
      },
      "conclusion": {
        "zh": "NRDF 下 b0_final 比 input 准，input 的 HybrIK 原始误差更低。两 seed 的一致性能提示可靠性。HuMR 的 25 个假设几乎总有接近真值的候选，DPoser-X 众数误差较大。",
        "en": "With NRDF, b0_final is more accurate than input. Raw HybrIK improves the input estimate. Seed agreement is a useful reliability cue. HuMR’s 25 hypotheses almost always cover the reference, and the DPoser-X mode has larger errors.",
        "de": "Mit NRDF ist b0_final genauer als input. Die HybrIK-Rohschätzung verbessert input. Die Seed-Übereinstimmung gibt Hinweise auf die Zuverlässigkeit. HuMR deckt die Referenz mit 25 Hypothesen fast immer ab. Der DPoser-X-Modus hat größere Fehler."
      },
      "cohort": {
        "zh": "40 个实例 · 每组 n 为骨段读数",
        "en": "40 instances · group n counts bone readings",
        "de": "40 Instanzen · Gruppen-n zählt Knochenmessungen"
      },
      "result_dir": "../../1125/teacher_benchmark_20261125_130146_ws2",
      "batch": "teacher_benchmark_20261125_130146_ws2",
      "images": [
        "case_001",
        "case_002",
        "case_003",
        "case_004",
        "case_005",
        "case_006",
        "case_007",
        "case_008",
        "case_009",
        "case_010",
        "case_011",
        "case_012",
        "case_013",
        "case_014",
        "case_015",
        "case_016",
        "case_017",
        "case_018",
        "case_019",
        "case_020",
        "case_021",
        "case_022",
        "case_023",
        "case_024",
        "case_025",
        "case_026",
        "case_027",
        "case_028",
        "case_029",
        "case_030",
        "case_031",
        "case_032",
        "case_033",
        "case_034",
        "case_035",
        "case_036",
        "case_037",
        "case_038",
        "case_039",
        "case_040"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "input_hybrik_single",
          "short": "input · HybrIK",
          "desc": {
            "zh": "input · HybrIK，黑框输入",
            "en": "input · HybrIK, black-masked input",
            "de": "input · HybrIK, schwarz maskiertes Eingabebild"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 16.97465326953,
            "teacher_bone_gt45_pct": 7.5
          }
        },
        {
          "id": "input_nrdf_single",
          "short": "input · NRDF",
          "desc": {
            "zh": "input · NRDF，黑框输入",
            "en": "input · NRDF, black-masked input",
            "de": "input · NRDF, schwarz maskiertes Eingabebild"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 18.727206581975,
            "teacher_bone_gt45_pct": 10
          }
        },
        {
          "id": "input_t4_single",
          "short": "input · T4",
          "desc": {
            "zh": "input · T4，黑框输入",
            "en": "input · T4, black-masked input",
            "de": "input · T4, schwarz maskiertes Eingabebild"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 18.757493851486252,
            "teacher_bone_gt45_pct": 10
          }
        },
        {
          "id": "b0_final_hybrik_circular_median_2",
          "short": "b0_final · HybrIK",
          "desc": {
            "zh": "b0_final · HybrIK，两 seed 圆中位",
            "en": "b0_final · HybrIK, two-seed circular median",
            "de": "b0_final · HybrIK, zirkulärer Median aus zwei Seeds"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 13.641328514651244,
            "teacher_bone_gt45_pct": 5
          }
        },
        {
          "id": "b0_final_nrdf_circular_median_2",
          "short": "b0_final · NRDF",
          "desc": {
            "zh": "b0_final · NRDF，两 seed 圆中位",
            "en": "b0_final · NRDF, two-seed circular median",
            "de": "b0_final · NRDF, zirkulärer Median aus zwei Seeds"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 14.392164877963747,
            "teacher_bone_gt45_pct": 7.5
          }
        },
        {
          "id": "b0_final_t4_circular_median_2",
          "short": "b0_final · T4",
          "desc": {
            "zh": "b0_final · T4，两 seed 圆中位",
            "en": "b0_final · T4, two-seed circular median",
            "de": "b0_final · T4, zirkulärer Median aus zwei Seeds"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 14.770695670793748,
            "teacher_bone_gt45_pct": 7.5
          }
        },
        {
          "id": "dposer_projected_mode",
          "short": "DPoser-X · mode",
          "desc": {
            "zh": "DPoser-X，投影众数",
            "en": "DPoser-X, projected mode",
            "de": "DPoser-X, projizierter Modus"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 40.86988409673502,
            "teacher_bone_gt45_pct": 30
          }
        },
        {
          "id": "humr_projected_mode",
          "short": "HuMR · mode",
          "desc": {
            "zh": "HuMR，投影众数",
            "en": "HuMR, projected mode",
            "de": "HuMR, projizierter Modus"
          },
          "n": 80,
          "metrics": {
            "teacher_bone_error_deg": 19.570990952390005,
            "teacher_bone_gt45_pct": 13.750000000000002
          }
        }
      ],
      "metric_defs": {
        "teacher_bone_error_deg": {
          "zh": "平均骨段方向误差（度）",
          "en": "Mean bone direction error (degrees)",
          "de": "Mittlerer Knochenrichtungsfehler (Grad)",
          "better": "lower",
          "digits": 1
        },
        "teacher_bone_gt45_pct": {
          "zh": "骨段误差 >45°（%）",
          "en": "Bone errors above 45° (%)",
          "de": "Knochenfehler über 45° (%)",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "url": "20261125_teacher_benchmark_ws2/index.html"
    },
    {
      "id": "20261125_teacher_targets_ws2",
      "experiment": "20261125_teacher_targets",
      "date": "2026-11-25",
      "status": "final",
      "title": {
        "zh": "换老师做固定目标",
        "en": "Alternative teachers for fixed targets",
        "de": "Andere Teacher für feste Ziele"
      },
      "question": {
        "zh": "基准测试里更准的老师，换进 T4a 后能让生成更好吗？",
        "en": "Do teachers that score better in the benchmark produce better images in T4a?",
        "de": "Erzeugen Teacher mit besseren Benchmark-Ergebnissen in T4a bessere Bilder?"
      },
      "conclusion": {
        "zh": "T4r 的终图和姿态指标最好。T4m 在基准中最准，但会继承 B0 的姿态错误。HuMR 和 DPoser-X 的众数目标偏离原图，生成也没有跟上。",
        "en": "T4r gives the best final images and pose metrics. T4m leads the benchmark but inherits pose errors from B0. HuMR and DPoser-X give offset targets that the generated poses follow poorly.",
        "de": "T4r liefert die besten Endbilder und Pose-Kennzahlen. T4m führt im Benchmark, übernimmt aber Posefehler von B0. Die Ziele von HuMR und DPoser-X weichen vom Original ab, und die erzeugten Posen folgen ihnen nur schlecht."
      },
      "result_dir": "1125/teacher_targets_20261125_201015_ws2",
      "batch": "teacher_targets_20261125_201015_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "station": "ws1",
          "desc": {
            "zh": "原始 SDXL，无姿态引导。",
            "en": "Original SDXL without pose guidance.",
            "de": "Ursprüngliches SDXL ohne Pose-Guidance."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_final_to_fixed_target_deg": 46.96011042262069,
            "closer_fraction": 0.2037037037037037,
            "gap_to_previous_teacher_deg": 16.061710203135455,
            "wall_minutes": 5.162345408044429,
            "final_mask_error_diag_without_tennis": 0.0545823139066564,
            "hybrik_final_to_fixed_target_deg_without_tennis": 50.31691044486062,
            "closer_fraction_without_tennis": 0.25,
            "gap_to_previous_teacher_deg_without_tennis": 10.097723199261559,
            "wall_minutes_without_tennis": 5.088702038337518
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "station": "ws1",
          "desc": {
            "zh": "黑框输入图由 HybrIK 读取，再经 NRDF 得到固定目标。",
            "en": "HybrIK reads the black-masked input, then NRDF produces the fixed target.",
            "de": "HybrIK liest das schwarz maskierte Eingabebild, anschließend liefert NRDF das feste Ziel."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_final_to_fixed_target_deg": 28.155209843344725,
            "closer_fraction": 0.1851851851851852,
            "gap_to_previous_teacher_deg": 22.21604218306365,
            "wall_minutes": 4.807727010483333,
            "final_mask_error_diag_without_tennis": 0.026528368831366868,
            "hybrik_final_to_fixed_target_deg_without_tennis": 10.04730437302561,
            "closer_fraction_without_tennis": 0.25,
            "gap_to_previous_teacher_deg_without_tennis": 8.912250333362156,
            "wall_minutes_without_tennis": 4.756501476545827
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        },
        {
          "id": "T4r",
          "short": "T4r",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "直接用黑框输入图上的 HybrIK 原始读数，不经 NRDF。",
            "en": "Use the raw HybrIK estimate from the black-masked input, bypassing NRDF.",
            "de": "Die HybrIK-Rohschätzung aus dem schwarz maskierten Eingabebild geht direkt in das Ziel ein."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.021450477437627524,
            "hybrik_final_to_fixed_target_deg": 7.051801496575926,
            "closer_fraction": 0.2222222222222222,
            "gap_to_previous_teacher_deg": 12.709138539102343,
            "wall_minutes": 6.97144378048122,
            "final_mask_error_diag_without_tennis": 0.021450477437627524,
            "hybrik_final_to_fixed_target_deg_without_tennis": 8.859110362497393,
            "closer_fraction_without_tennis": 0.3055555555555555,
            "gap_to_previous_teacher_deg_without_tennis": 8.59272176027298,
            "wall_minutes_without_tennis": 6.939576416480122
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        },
        {
          "id": "T4m",
          "short": "T4m",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "以两 seed 的 B0 终图的原始 HybrIK 读数取遮挡骨段方向的圆中位，沿用 input 骨长，生成两 seed 共用的目标。",
            "en": "Build a shared target for both seeds using the circular median of each occluded bone direction from the two raw B0 final-image HybrIK estimates and the input bone lengths.",
            "de": "Beide Seeds nutzen dasselbe Ziel aus der zirkulären Medianrichtung jedes verdeckten Knochens in den zwei B0-Rohschätzungen von HybrIK und den Knochenlängen der Eingabe."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022831308732440186,
            "hybrik_final_to_fixed_target_deg": 38.539006629758966,
            "closer_fraction": 0.16666666666666666,
            "gap_to_previous_teacher_deg": 19.062739570935566,
            "wall_minutes": 6.84296942650528,
            "final_mask_error_diag_without_tennis": 0.022831308732440186,
            "hybrik_final_to_fixed_target_deg_without_tennis": 47.46023149917822,
            "closer_fraction_without_tennis": 0.19444444444444442,
            "gap_to_previous_teacher_deg_without_tennis": 8.866401784949833,
            "wall_minutes_without_tennis": 6.848872016220412
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        },
        {
          "id": "T4h",
          "short": "T4h",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "在黑框输入图上以整张画布为人框，取 HuMR 的零潜变量众数假设，不经 NRDF。",
            "en": "Run HuMR on the black-masked input with the full canvas as the person box and use its zero-latent mode directly.",
            "de": "HuMR liest das schwarz maskierte Eingabebild mit der gesamten Bildfläche als Personenbox. Die Hypothese mit Null-Latent dient direkt als Modus."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.032186699426050916,
            "hybrik_final_to_fixed_target_deg": 52.45641114738178,
            "closer_fraction": 0.12962962962962962,
            "gap_to_previous_teacher_deg": 22.033131881996436,
            "wall_minutes": 6.524218085166326,
            "final_mask_error_diag_without_tennis": 0.032186699426050916,
            "hybrik_final_to_fixed_target_deg_without_tennis": 47.3881467435942,
            "closer_fraction_without_tennis": 0.19444444444444442,
            "gap_to_previous_teacher_deg_without_tennis": 9.24262653456794,
            "wall_minutes_without_tennis": 6.772917813295013
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        },
        {
          "id": "T4d",
          "short": "T4d",
          "source_batch": "teacher_targets_20261125_201015_ws2",
          "station": "ws2",
          "desc": {
            "zh": "从黑框输入图出发，用 DPoser-X 采样 10 个补全，取遮挡关节旋转距离最居中的样本（medoid），不经 NRDF。",
            "en": "Use the medoid of ten DPoser-X completions from the black-masked input, selecting the sample with the smallest total occluded-joint rotation distance.",
            "de": "Von zehn DPoser-X-Ergänzungen des schwarz maskierten Eingabebilds dient die Stichprobe mit dem kleinsten Gesamtabstand der Rotationen an verdeckten Gelenken direkt als Medoid."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.029850289214327544,
            "hybrik_final_to_fixed_target_deg": 79.64037293822275,
            "closer_fraction": 0.0925925925925926,
            "gap_to_previous_teacher_deg": 18.002342043099578,
            "wall_minutes": 6.176115882100162,
            "final_mask_error_diag_without_tennis": 0.029850289214327544,
            "hybrik_final_to_fixed_target_deg_without_tennis": 74.27537257208962,
            "closer_fraction_without_tennis": 0.1111111111111111,
            "gap_to_previous_teacher_deg_without_tennis": 8.50689744287067,
            "wall_minutes_without_tennis": 6.284234914858341
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_final_to_fixed_target_deg": 6,
            "closer_fraction": 6,
            "gap_to_previous_teacher_deg": 6,
            "wall_minutes": 6,
            "final_mask_error_diag_without_tennis": 4,
            "hybrik_final_to_fixed_target_deg_without_tennis": 4,
            "closer_fraction_without_tennis": 4,
            "gap_to_previous_teacher_deg_without_tennis": 4,
            "wall_minutes_without_tennis": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "遮挡框内匹配的 OpenPose 关节相对原图的平均像素误差，除以框对角线",
          "en": "Mean pixel error of matched OpenPose joints inside the mask against the source image, divided by the mask diagonal",
          "de": "Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske gegenüber dem Original, geteilt durch die Maskendiagonale",
          "digits": 4,
          "better": "lower"
        },
        "final_mask_error_diag_without_tennis": {
          "digits": 4,
          "better": "lower",
          "zh": "遮挡框内匹配的 OpenPose 关节相对原图的平均像素误差，除以框对角线（去网球）",
          "en": "Mean pixel error of matched OpenPose joints inside the mask against the source image, divided by the mask diagonal (excluding overhead tennis)",
          "de": "Mittlerer Pixelfehler zugeordneter OpenPose-Gelenke in der Maske gegenüber dem Original, geteilt durch die Maskendiagonale (ohne Tennis aus der Draufsicht)"
        },
        "hybrik_final_to_fixed_target_deg": {
          "zh": "实际终图 HybrIK 与本组固定目标的遮挡骨段方向角差（二维）",
          "en": "2D angular error of occluded bone directions between HybrIK on the actual final image and the group’s fixed target",
          "de": "2D-Winkelfehler der verdeckten Knochenrichtungen zwischen HybrIK im tatsächlichen Endbild und dem festen Ziel der Gruppe",
          "digits": 1,
          "better": "none"
        },
        "hybrik_final_to_fixed_target_deg_without_tennis": {
          "digits": 1,
          "better": "none",
          "zh": "实际终图 HybrIK 与本组固定目标的遮挡骨段方向角差（二维）（去网球）",
          "en": "2D angular error of occluded bone directions between HybrIK on the actual final image and the group’s fixed target (excluding overhead tennis)",
          "de": "2D-Winkelfehler der verdeckten Knochenrichtungen zwischen HybrIK im tatsächlichen Endbild und dem festen Ziel der Gruppe (ohne Tennis aus der Draufsicht)"
        },
        "closer_fraction": {
          "zh": "下一检查点比上一检查点更接近上一检查点老师的比例",
          "en": "Fraction of checkpoint transitions that move closer to the previous checkpoint’s teacher",
          "de": "Anteil der Übergänge zwischen Prüfpunkten, die sich dem Teacher des vorherigen Prüfpunkts annähern",
          "digits": 3,
          "better": "higher"
        },
        "closer_fraction_without_tennis": {
          "digits": 3,
          "better": "higher",
          "zh": "下一检查点比上一检查点更接近上一检查点老师的比例（去网球）",
          "en": "Fraction of checkpoint transitions that move closer to the previous checkpoint’s teacher (excluding overhead tennis)",
          "de": "Anteil der Übergänge zwischen Prüfpunkten, die sich dem Teacher des vorherigen Prüfpunkts annähern (ohne Tennis aus der Draufsicht)"
        },
        "gap_to_previous_teacher_deg": {
          "zh": "检查点的 HybrIK 姿态到上一检查点老师的平均关节角距",
          "en": "Mean joint rotation distance from the HybrIK pose at a checkpoint to the previous checkpoint’s teacher",
          "de": "Mittlerer Gelenkrotationsabstand von der HybrIK-Pose an einem Prüfpunkt zum Teacher des vorherigen Prüfpunkts",
          "digits": 1,
          "better": "lower"
        },
        "gap_to_previous_teacher_deg_without_tennis": {
          "digits": 1,
          "better": "lower",
          "zh": "检查点的 HybrIK 姿态到上一检查点老师的平均关节角距（去网球）",
          "en": "Mean joint rotation distance from the HybrIK pose at a checkpoint to the previous checkpoint’s teacher (excluding overhead tennis)",
          "de": "Mittlerer Gelenkrotationsabstand von der HybrIK-Pose an einem Prüfpunkt zum Teacher des vorherigen Prüfpunkts (ohne Tennis aus der Draufsicht)"
        },
        "wall_minutes": {
          "zh": "单条轨迹耗时",
          "en": "Elapsed time per trajectory",
          "de": "Laufzeit pro Trajektorie",
          "digits": 1,
          "better": "none"
        },
        "wall_minutes_without_tennis": {
          "digits": 1,
          "better": "none",
          "zh": "单条轨迹耗时（去网球）",
          "en": "Elapsed time per trajectory (excluding overhead tennis)",
          "de": "Laufzeit pro Trajektorie (ohne Tennis aus der Draufsicht)"
        }
      },
      "references": {},
      "url": "20261125_teacher_targets_ws2/index.html"
    },
    {
      "id": "20261124_depth_direct_ws2",
      "experiment": "20261124_depth_direct",
      "date": "2026-11-24",
      "status": "final",
      "title": {
        "zh": "姿态与深度引导 + Direct · ws2",
        "en": "Pose and depth guidance with Direct · ws2",
        "de": "Posen- und Tiefenführung mit Direct · ws2"
      },
      "question": {
        "zh": "比较两种 Direct 接法和逐步重算目标，并检验官方 readout 能否在引导阶段读出 2.5D 骨架。",
        "en": "Compare two ways of adding Direct and a variant that recomputes targets. Test whether the official readouts provide a 2.5D skeleton during guidance.",
        "de": "Zwei Varianten für Direct und die schrittweise Zielberechnung vergleichen sowie die offiziellen Readouts während der Guidance auf 2,5D-Skelette prüfen."
      },
      "conclusion": {
        "zh": "seq 接近 Z1n，joint 重现球棒，移动目标减少额外球拍。渲染拟合的可见骨段二维误差约 2°，遮挡骨段为 13–30°。三维仍不可靠，加入深度会使遮挡骨段的三维方向偏差增大。",
        "en": "Sequential Direct resembles Z1n, joint Direct brings back the bat, and moving targets reduce extra rackets. Rendering-based fitting gives 2D direction errors of about 2° for visible bones and 13–30° for occluded bones. 3D remains unreliable, and adding depth increases 3D direction errors for occluded bones.",
        "de": "Sequenzielles Direct ähnelt Z1n, gemeinsames Direct erzeugt erneut den Baseballschläger, und bewegliche Ziele reduzieren zusätzliche Tennisschläger. Die Anpassung per Rendering ergibt 2D-Richtungsfehler von rund 2° für sichtbare und 13–30° für verdeckte Knochen. 3D bleibt unzuverlässig, und Tiefe vergrößert die 3D-Richtungsfehler verdeckter Knochen."
      },
      "result_dir": "1124/depth_direct_20261124_043002_ws2",
      "batch": "depth_direct_20261124_043002_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
      ],
      "seeds": [
        100,
        101
      ],
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "station": "ws1",
          "desc": {
            "zh": "原始 SDXL 补图 · 无引导",
            "en": "Native SDXL inpainting · No guidance",
            "de": "Natives SDXL-Inpainting · Keine Guidance"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "step100_bone_2d_deg": 48.77388151486715,
            "step100_bone_3d_deg": 46.36359482646892,
            "step100_masked_quat_deg": 52.40201053038936,
            "final_mask_error_diag_without_tennis": 0.0545823139066564,
            "step100_bone_2d_deg_without_tennis": 51.46440780162811,
            "step100_bone_3d_deg_without_tennis": 52.10348710969687,
            "step100_masked_quat_deg_without_tennis": 56.140052185388924
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "desc": {
            "zh": "第 0 步固定姿态 · 姿态 Spatial，框内 RMS 步长 1/s",
            "en": "Fixed step-0 pose · Pose Spatial, masked RMS step size 1/s",
            "de": "Feste Pose aus Schritt 0 · Pose-Spatial, RMS-Schrittweite 1/s in der Maske"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "step100_bone_2d_deg": 45.435400578710755,
            "step100_bone_3d_deg": 40.6388020911784,
            "step100_masked_quat_deg": 51.936780597102484,
            "final_mask_error_diag_without_tennis": 0.026528368831366868,
            "step100_bone_2d_deg_without_tennis": 10.055731991926828,
            "step100_bone_3d_deg_without_tennis": 22.262303128368256,
            "step100_masked_quat_deg_without_tennis": 36.09950501713662
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "Z1n_pose_depth_norm",
          "short": "Z1n",
          "source_batch": "depth_readout_20261122_220054_ws1",
          "station": "ws1",
          "desc": {
            "zh": "第 0 步固定姿态和逆深度 · 姿态和深度梯度各除以框内 RMS 后相加，合成方向走 1/s。",
            "en": "Fixed step-0 pose and inverse depth · Divide each pose and depth gradient by its masked RMS, sum them, and take a step of size 1/s.",
            "de": "Feste Pose und inverse Tiefe aus Schritt 0 · Posen- und Tiefengradient jeweils durch ihren RMS in der Maske teilen, addieren und mit Schrittweite 1/s aktualisieren."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022958805556415728,
            "step100_bone_2d_deg": 18.83291684029003,
            "step100_bone_3d_deg": 26.430018134480036,
            "step100_masked_quat_deg": 40.93526301624767,
            "final_mask_error_diag_without_tennis": 0.022958805556415728,
            "step100_bone_2d_deg_without_tennis": 8.706824438335994,
            "step100_bone_3d_deg_without_tennis": 20.214197425238027,
            "step100_masked_quat_deg_without_tennis": 32.64862339098434
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "D0_t4a_direct",
          "short": "D0",
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "desc": {
            "zh": "第 0 步固定姿态 · T4a 一步后接固定老师 Direct 一步。",
            "en": "Fixed step-0 pose · One T4a step followed by one fixed-teacher Direct step.",
            "de": "Feste Pose aus Schritt 0 · Ein T4a-Schritt, gefolgt von einem Direct-Schritt mit festem Lehrer."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.04871592362225549,
            "step100_bone_2d_deg": 24.61631327867508,
            "step100_bone_3d_deg": 24.101549950132124,
            "step100_masked_quat_deg": 42.8347181632929,
            "final_mask_error_diag_without_tennis": 0.04871592362225549,
            "step100_bone_2d_deg_without_tennis": 20.88983628153801,
            "step100_bone_3d_deg_without_tennis": 22.101548245356092,
            "step100_masked_quat_deg_without_tennis": 38.76018953589594
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "ZD1n_seq",
          "short": "ZD1n_seq",
          "source_batch": "depth_direct_20261124_043002_ws2",
          "station": "ws2",
          "desc": {
            "zh": "第 0 步固定姿态和逆深度 · 先走一步 Z1n Spatial，再在更新后的 latent 上走一步 Direct。Direct 从 0.02 开始，减半回退，HybrIK 旋转损失下降才接受。",
            "en": "Fixed step-0 pose and inverse depth · Take one Z1n Spatial step, then one Direct step from the updated latent. Direct starts at 0.02 and halves the step until the HybrIK rotation loss decreases.",
            "de": "Feste Pose und inverse Tiefe aus Schritt 0 · Erst ein Z1n-Spatial-Schritt, dann ein Direct-Schritt auf dem aktualisierten Latent. Direct beginnt bei 0,02 und halbiert die Schrittweite, bis der HybrIK-Rotationsverlust sinkt."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.02304903190052237,
            "step100_bone_2d_deg": 30.974031170209248,
            "step100_bone_3d_deg": 32.95702975912913,
            "step100_masked_quat_deg": 33.00210459837208,
            "final_mask_error_diag_without_tennis": 0.02304903190052237,
            "step100_bone_2d_deg_without_tennis": 10.12671560049057,
            "step100_bone_3d_deg_without_tennis": 18.011138911473964,
            "step100_masked_quat_deg_without_tennis": 29.261483416129245
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "ZD1n_joint",
          "short": "ZD1n_joint",
          "source_batch": "depth_direct_20261124_043002_ws2",
          "station": "ws2",
          "desc": {
            "zh": "第 0 步固定姿态和逆深度 · 在同一 latent 上计算姿态、深度和 Direct 梯度，各除以框内 RMS 后相加，合成方向走 1/s。Direct 分量约为 (1/s)/√3，无回退。",
            "en": "Fixed step-0 pose and inverse depth · Compute pose, depth and Direct gradients at the same latent. Divide each by its masked RMS, sum them, and take a single step of size 1/s. The Direct component is about (1/s)/√3, with no backtracking.",
            "de": "Feste Pose und inverse Tiefe aus Schritt 0 · Posen-, Tiefen- und Direct-Gradient am selben Latent berechnen, jeweils durch ihren RMS in der Maske teilen und addieren. Ein gemeinsamer Schritt mit Weite 1/s, davon ungefähr (1/s)/√3 für Direct, ohne Backtracking."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.047971252666742896,
            "step100_bone_2d_deg": 19.214947323004406,
            "step100_bone_3d_deg": 28.31141665951593,
            "step100_masked_quat_deg": 37.709229893443506,
            "final_mask_error_diag_without_tennis": 0.047971252666742896,
            "step100_bone_2d_deg_without_tennis": 11.65192985534668,
            "step100_bone_3d_deg_without_tennis": 26.025158580016374,
            "step100_masked_quat_deg_without_tennis": 32.847207702193344
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "ZM1n_moving",
          "short": "ZM1n_moving",
          "source_batch": "depth_direct_20261124_043002_ws2",
          "station": "ws2",
          "desc": {
            "zh": "每个引导步重算姿态和逆深度 · H3 加深度。当前预览 → HybrIK → NRDF → 新姿态图和逆深度图，再走一步姿态＋深度 Spatial。",
            "en": "Pose and inverse depth recomputed at each guidance step · H3 plus depth. Current preview → HybrIK → NRDF → new pose and inverse-depth maps, followed by one pose-plus-depth Spatial step.",
            "de": "Neue Pose und inverse Tiefe bei jedem Guidance-Schritt · H3 mit Tiefe. Aktuelle Vorschau → HybrIK → NRDF → neue Posen- und inverse Tiefenkarte, gefolgt von einem gemeinsamen Spatial-Schritt."
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.02481485118824352,
            "step100_bone_2d_deg": 38.64722749590873,
            "step100_bone_3d_deg": 40.287793894248125,
            "step100_masked_quat_deg": 51.676394127061435,
            "final_mask_error_diag_without_tennis": 0.02481485118824352,
            "step100_bone_2d_deg_without_tennis": 18.631401161352795,
            "step100_bone_3d_deg_without_tennis": 29.705160617789023,
            "step100_masked_quat_deg_without_tennis": 39.19631171416973
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "H3_t4a_moving_nrdf",
          "short": "H3",
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "station": "ws1",
          "desc": {
            "zh": "每个引导步重算姿态 · 姿态 Spatial，框内 RMS 步长 1/s",
            "en": "Pose recomputed at each guidance step · Pose Spatial, masked RMS step size 1/s",
            "de": "Neue Pose bei jedem Guidance-Schritt · Pose-Spatial, RMS-Schrittweite 1/s in der Maske"
          },
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.049790505306286204,
            "step100_bone_2d_deg": 39.515455259217156,
            "step100_bone_3d_deg": 36.60983162068556,
            "step100_masked_quat_deg": 44.80044623805866,
            "final_mask_error_diag_without_tennis": 0.049790505306286204,
            "step100_bone_2d_deg_without_tennis": 39.300850888093315,
            "step100_bone_3d_deg_without_tennis": 37.2546537875743,
            "step100_masked_quat_deg_without_tennis": 46.004960049695924
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "final_mask_error_diag_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。",
          "en": "Mean pixel distance from matched final-image OpenPose joints inside the mask to the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "final_mask_error_diag_without_tennis": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。 排除俯拍网球（430225）。",
          "en": "Mean pixel distance from matched final-image OpenPose joints inside the mask to the original-image skeleton, divided by the image diagonal. Excludes overhead tennis (430225).",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale. Ohne Tennis-Draufsicht (430225).",
          "digits": 4,
          "better": "lower"
        },
        "step100_bone_2d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。",
          "en": "Mean 2D direction angle of projected occluded bones between step-100 HybrIK and the fixed teacher.",
          "de": "Mittlerer 2D-Richtungswinkel projizierter verdeckter Knochen zwischen HybrIK bei Schritt 100 und dem festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。 排除俯拍网球（430225）。",
          "en": "Mean 2D direction angle of projected occluded bones between step-100 HybrIK and the fixed teacher. Excludes overhead tennis (430225).",
          "de": "Mittlerer 2D-Richtungswinkel projizierter verdeckter Knochen zwischen HybrIK bei Schritt 100 und dem festen Lehrer. Ohne Tennis-Draufsicht (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK bei Schritt 100 und dem festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。 排除俯拍网球（430225）。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher. Excludes overhead tennis (430225).",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK bei Schritt 100 und dem festen Lehrer. Ohne Tennis-Draufsicht (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen bei Schritt 100 zum festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。 排除俯拍网球（430225）。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher. Excludes overhead tennis (430225).",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen bei Schritt 100 zum festen Lehrer. Ohne Tennis-Draufsicht (430225).",
          "digits": 1,
          "better": "lower"
        }
      },
      "references": {},
      "url": "20261124_depth_direct_ws2/index.html"
    },
    {
      "id": "20261123_official_rg_ws1",
      "experiment": "20261123_official_rg",
      "date": "2026-11-23",
      "status": "final",
      "title": {
        "zh": "ws1 · 官方 Readout Guidance 更新与自循环",
        "en": "ws1 · Official Readout Guidance updates and self-recurrence",
        "de": "ws1 · Offizielle Readout-Guidance-Updates und Selbstrekurrenz"
      },
      "question": {
        "zh": "官方 AdamW 更新或 Universal Guidance 自循环能否让 T4a 与 Z1n 补出的肢体更准确、画面更干净？",
        "en": "Can the official AdamW update or Universal Guidance self-recurrence improve limb accuracy and reduce artifacts in T4a and Z1n?",
        "de": "Können das offizielle AdamW-Update oder die Selbstrekurrenz aus Universal Guidance die ergänzten Gliedmaßen von T4a und Z1n präziser machen und Artefakte reduzieren?"
      },
      "conclusion": {
        "zh": "这批补图中，官方 AdamW 更新的画面表现更差。自循环改善了部分方向指标，仍产生伪影。T4a 的终图最干净，Z1n 的最终误差最低，但会多出球拍。",
        "en": "In this inpainting batch, the official AdamW updates gave worse visual results. Self-recurrence improved some angle metrics and still produced artifacts. T4a gave the cleanest images, while Z1n had the lowest final error and sometimes added a racket.",
        "de": "In diesem Inpainting-Batch lieferte das offizielle AdamW-Update schlechtere Bilder. Die Selbstrekurrenz verbesserte einige Winkelmetriken und erzeugte weiterhin Artefakte. T4a lieferte die saubersten Bilder. Z1n hatte den niedrigsten Endfehler und fügte gelegentlich einen Schläger hinzu."
      },
      "result_dir": "1123/official_rg_20261123_023723_ws1",
      "batch": "official_rg_20261123_023723_ws1",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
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
            "zh": "原始 SDXL 补图 · 无引导 · —",
            "en": "Native SDXL inpainting · No guidance · —",
            "de": "Ursprüngliches SDXL-Inpainting · Keine Guidance · —"
          },
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_to_fixed_target_deg": 46.979224129501056,
            "step100_bone_2d_deg": 48.77388151486715,
            "step100_bone_3d_deg": 46.36359482646892,
            "step100_masked_quat_deg": 52.40201053038936,
            "total_guidance_update_rms": 0,
            "wall_minutes": 5.162345408044429,
            "hybrik_to_fixed_target_deg_without_tennis": 50.318970326489634,
            "step100_bone_2d_deg_without_tennis": 51.46440780162811,
            "step100_bone_3d_deg_without_tennis": 52.10348710969687,
            "step100_masked_quat_deg_without_tennis": 56.140052185388924
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "全图姿态固定目标 · 框内 RMS 归一化，步长 1/s · 5, 10, …, 50",
            "en": "Fixed whole-image pose target · Masked RMS normalization, step size 1/s · 5, 10, …, 50",
            "de": "Festes Posenziel für das gesamte Bild · RMS-Normierung innerhalb der Maske, Schrittweite 1/s · 5, 10, …, 50"
          },
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_to_fixed_target_deg": 28.207630315534445,
            "step100_bone_2d_deg": 45.435400578710755,
            "step100_bone_3d_deg": 40.6388020911784,
            "step100_masked_quat_deg": 51.936780597102484,
            "total_guidance_update_rms": 0.5857936652998129,
            "wall_minutes": 4.807727010483333,
            "hybrik_to_fixed_target_deg_without_tennis": 10.05691406543928,
            "step100_bone_2d_deg_without_tennis": 10.055731991926828,
            "step100_bone_3d_deg_without_tennis": 22.262303128368256,
            "step100_masked_quat_deg_without_tennis": 36.09950501713662
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "Z1n_pose_depth_norm",
          "short": "Z1n",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 框内 RMS 归一化，步长 1/s · 5, 10, …, 50",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Masked RMS normalization, step size 1/s · 5, 10, …, 50",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · RMS-Normierung innerhalb der Maske, Schrittweite 1/s · 5, 10, …, 50"
          },
          "source_batch": "depth_readout_20261122_220054_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022958805556415728,
            "hybrik_to_fixed_target_deg": 17.542826438320258,
            "step100_bone_2d_deg": 18.83291684029003,
            "step100_bone_3d_deg": 26.430018134480036,
            "step100_masked_quat_deg": 40.93526301624767,
            "total_guidance_update_rms": 0.5857936646789312,
            "wall_minutes": 5.076879784102817,
            "hybrik_to_fixed_target_deg_without_tennis": 8.535881284386388,
            "step100_bone_2d_deg_without_tennis": 8.706824438335994,
            "step100_bone_3d_deg_without_tennis": 20.214197425238027,
            "step100_masked_quat_deg_without_tennis": 32.64862339098434
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O1_t4a_official",
          "short": "O1",
          "desc": {
            "zh": "全图姿态固定目标 · 每步新建 AdamW，lr 0.02，更新一次 · 0–49",
            "en": "Fixed whole-image pose target · Fresh AdamW each step, one update at lr 0.02 · 0–49",
            "de": "Festes Posenziel für das gesamte Bild · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 0–49"
          },
          "source_batch": "official_rg_20261123_023723_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.05086928039248233,
            "hybrik_to_fixed_target_deg": 34.5686462034785,
            "step100_bone_2d_deg": 39.12773436970181,
            "step100_bone_3d_deg": 34.35406494516474,
            "step100_masked_quat_deg": 47.78584116390682,
            "total_guidance_update_rms": 0.8514064769260585,
            "wall_minutes": 5.640698991952782,
            "hybrik_to_fixed_target_deg_without_tennis": 27.700696863978536,
            "step100_bone_2d_deg_without_tennis": 28.000046928723652,
            "step100_bone_3d_deg_without_tennis": 28.266615913136924,
            "step100_masked_quat_deg_without_tennis": 41.16230961711394
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O1s_t4a_official_skip5",
          "short": "O1s",
          "desc": {
            "zh": "全图姿态固定目标 · 每步新建 AdamW，lr 0.02，更新一次 · 5–49",
            "en": "Fixed whole-image pose target · Fresh AdamW each step, one update at lr 0.02 · 5–49",
            "de": "Festes Posenziel für das gesamte Bild · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 5–49"
          },
          "source_batch": "official_rg_20261123_023723_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.031122650498055543,
            "hybrik_to_fixed_target_deg": 23.007446210395926,
            "step100_bone_2d_deg": 23.323596749040817,
            "step100_bone_3d_deg": 26.552584500412348,
            "step100_masked_quat_deg": 37.71210416815395,
            "total_guidance_update_rms": 0.7757205978656808,
            "wall_minutes": 5.3814828567751745,
            "hybrik_to_fixed_target_deg_without_tennis": 9.342308131082472,
            "step100_bone_2d_deg_without_tennis": 9.623097012440363,
            "step100_bone_3d_deg_without_tennis": 16.09401635814182,
            "step100_masked_quat_deg_without_tennis": 28.904350512569387
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O2_z1n_official",
          "short": "O2",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 每步新建 AdamW，lr 0.02，更新一次 · 0–49",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Fresh AdamW each step, one update at lr 0.02 · 0–49",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 0–49"
          },
          "source_batch": "official_rg_20261123_023723_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.029524305725287234,
            "hybrik_to_fixed_target_deg": 21.246126791369935,
            "step100_bone_2d_deg": 22.404620870947838,
            "step100_bone_3d_deg": 22.51102817594357,
            "step100_masked_quat_deg": 35.206979848373884,
            "total_guidance_update_rms": 1.0000024267161887,
            "wall_minutes": 6.791358215808415,
            "hybrik_to_fixed_target_deg_without_tennis": 11.15804111846013,
            "step100_bone_2d_deg_without_tennis": 11.421649473408857,
            "step100_bone_3d_deg_without_tennis": 18.316710595807816,
            "step100_masked_quat_deg_without_tennis": 30.204022974613345
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "U1_t4a_recur3",
          "short": "U1",
          "desc": {
            "zh": "全图姿态固定目标 · 框内 RMS 归一化，步长 1/s，自循环 3 次 · 5, 10, …, 50",
            "en": "Fixed whole-image pose target · Masked RMS normalization, step size 1/s, 3 recurrence passes · 5, 10, …, 50",
            "de": "Festes Posenziel für das gesamte Bild · RMS-Normierung innerhalb der Maske, Schrittweite 1/s, 3 Wiederholungen · 5, 10, …, 50"
          },
          "source_batch": "official_rg_20261123_023723_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026831020836102636,
            "hybrik_to_fixed_target_deg": 12.043498474000897,
            "step100_bone_2d_deg": 13.646728803714113,
            "step100_bone_3d_deg": 22.099717097523214,
            "step100_masked_quat_deg": 36.619604235371455,
            "total_guidance_update_rms": 1.7573809859653313,
            "wall_minutes": 4.970915852780551,
            "hybrik_to_fixed_target_deg_without_tennis": 8.136205718278047,
            "step100_bone_2d_deg_without_tennis": 8.561055834094685,
            "step100_bone_3d_deg_without_tennis": 17.817863386974835,
            "step100_masked_quat_deg_without_tennis": 33.677904902723846
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "U2_z1n_recur3",
          "short": "U2",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 框内 RMS 归一化，步长 1/s，自循环 3 次 · 5, 10, …, 50",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Masked RMS normalization, step size 1/s, 3 recurrence passes · 5, 10, …, 50",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · RMS-Normierung innerhalb der Maske, Schrittweite 1/s, 3 Wiederholungen · 5, 10, …, 50"
          },
          "source_batch": "official_rg_20261123_023723_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.03283213486346029,
            "hybrik_to_fixed_target_deg": 14.015199361160626,
            "step100_bone_2d_deg": 21.6929880703489,
            "step100_bone_3d_deg": 24.843705292391274,
            "step100_masked_quat_deg": 40.46952131928197,
            "total_guidance_update_rms": 1.757380982550482,
            "wall_minutes": 5.624265784352772,
            "hybrik_to_fixed_target_deg_without_tennis": 10.41709837153482,
            "step100_bone_2d_deg_without_tennis": 10.72756040096283,
            "step100_bone_3d_deg_without_tennis": 20.269821411760027,
            "step100_masked_quat_deg_without_tennis": 31.479716244584253
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。",
          "en": "Mean pixel distance from matched final-image OpenPose joints in the mask to the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。",
          "en": "Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。 去掉网球（430225）。",
          "en": "Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target. Excluding tennis (430225).",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。",
          "en": "Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher.",
          "de": "Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。 去掉网球（430225）。",
          "en": "Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。 去掉网球（430225）。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。 去掉网球（430225）。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "total_guidance_update_rms": {
          "zh": "每条轨迹中，各步、各次引导更新的框内 RMS 之和。",
          "en": "Sum of masked update RMS values across steps and passes for each trajectory.",
          "de": "Summe der RMS-Werte der Updates innerhalb der Maske über alle Schritte und Wiederholungen je Trajektorie.",
          "digits": 2,
          "better": "none"
        },
        "wall_minutes": {
          "zh": "每条轨迹的实际运行时间（分钟）。",
          "en": "Elapsed runtime per trajectory in minutes.",
          "de": "Verstrichene Laufzeit je Trajektorie in Minuten.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {},
      "url": "20261123_official_rg_ws1/index.html"
    },
    {
      "id": "20261123_official_rg_ws2",
      "experiment": "20261123_official_rg",
      "date": "2026-11-23",
      "status": "final",
      "title": {
        "zh": "ws2 · 官方 Readout Guidance 更新与自循环",
        "en": "ws2 · Official Readout Guidance updates and self-recurrence",
        "de": "ws2 · Offizielle Readout-Guidance-Updates und Selbstrekurrenz"
      },
      "question": {
        "zh": "官方 AdamW 更新或 Universal Guidance 自循环能否让 T4a 与 Z1n 补出的肢体更准确、画面更干净？",
        "en": "Can the official AdamW update or Universal Guidance self-recurrence improve limb accuracy and reduce artifacts in T4a and Z1n?",
        "de": "Können das offizielle AdamW-Update oder die Selbstrekurrenz aus Universal Guidance die ergänzten Gliedmaßen von T4a und Z1n präziser machen und Artefakte reduzieren?"
      },
      "conclusion": {
        "zh": "这批补图中，官方 AdamW 更新的画面表现更差。自循环改善了部分方向指标，仍产生伪影。T4a 的终图最干净，Z1n 的最终误差最低，但会多出球拍。",
        "en": "In this inpainting batch, the official AdamW updates gave worse visual results. Self-recurrence improved some angle metrics and still produced artifacts. T4a gave the cleanest images, while Z1n had the lowest final error and sometimes added a racket.",
        "de": "In diesem Inpainting-Batch lieferte das offizielle AdamW-Update schlechtere Bilder. Die Selbstrekurrenz verbesserte einige Winkelmetriken und erzeugte weiterhin Artefakte. T4a lieferte die saubersten Bilder. Z1n hatte den niedrigsten Endfehler und fügte gelegentlich einen Schläger hinzu."
      },
      "result_dir": "1123/official_rg_20261123_030107_ws2",
      "batch": "official_rg_20261123_030107_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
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
            "zh": "原始 SDXL 补图 · 无引导 · —",
            "en": "Native SDXL inpainting · No guidance · —",
            "de": "Ursprüngliches SDXL-Inpainting · Keine Guidance · —"
          },
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_to_fixed_target_deg": 46.979224129501056,
            "step100_bone_2d_deg": 48.77388151486715,
            "step100_bone_3d_deg": 46.36359482646892,
            "step100_masked_quat_deg": 52.40201053038936,
            "total_guidance_update_rms": 0,
            "wall_minutes": 5.162345408044429,
            "hybrik_to_fixed_target_deg_without_tennis": 50.318970326489634,
            "step100_bone_2d_deg_without_tennis": 51.46440780162811,
            "step100_bone_3d_deg_without_tennis": 52.10348710969687,
            "step100_masked_quat_deg_without_tennis": 56.140052185388924
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "全图姿态固定目标 · 框内 RMS 归一化，步长 1/s · 5, 10, …, 50",
            "en": "Fixed whole-image pose target · Masked RMS normalization, step size 1/s · 5, 10, …, 50",
            "de": "Festes Posenziel für das gesamte Bild · RMS-Normierung innerhalb der Maske, Schrittweite 1/s · 5, 10, …, 50"
          },
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_to_fixed_target_deg": 28.207630315534445,
            "step100_bone_2d_deg": 45.435400578710755,
            "step100_bone_3d_deg": 40.6388020911784,
            "step100_masked_quat_deg": 51.936780597102484,
            "total_guidance_update_rms": 0.5857936652998129,
            "wall_minutes": 4.807727010483333,
            "hybrik_to_fixed_target_deg_without_tennis": 10.05691406543928,
            "step100_bone_2d_deg_without_tennis": 10.055731991926828,
            "step100_bone_3d_deg_without_tennis": 22.262303128368256,
            "step100_masked_quat_deg_without_tennis": 36.09950501713662
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "Z1n_pose_depth_norm",
          "short": "Z1n",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 框内 RMS 归一化，步长 1/s · 5, 10, …, 50",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Masked RMS normalization, step size 1/s · 5, 10, …, 50",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · RMS-Normierung innerhalb der Maske, Schrittweite 1/s · 5, 10, …, 50"
          },
          "source_batch": "depth_readout_20261122_220054_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022958805556415728,
            "hybrik_to_fixed_target_deg": 17.542826438320258,
            "step100_bone_2d_deg": 18.83291684029003,
            "step100_bone_3d_deg": 26.430018134480036,
            "step100_masked_quat_deg": 40.93526301624767,
            "total_guidance_update_rms": 0.5857936646789312,
            "wall_minutes": 5.076879784102817,
            "hybrik_to_fixed_target_deg_without_tennis": 8.535881284386388,
            "step100_bone_2d_deg_without_tennis": 8.706824438335994,
            "step100_bone_3d_deg_without_tennis": 20.214197425238027,
            "step100_masked_quat_deg_without_tennis": 32.64862339098434
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O1_t4a_official",
          "short": "O1",
          "desc": {
            "zh": "全图姿态固定目标 · 每步新建 AdamW，lr 0.02，更新一次 · 0–49",
            "en": "Fixed whole-image pose target · Fresh AdamW each step, one update at lr 0.02 · 0–49",
            "de": "Festes Posenziel für das gesamte Bild · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 0–49"
          },
          "source_batch": "official_rg_20261123_030107_ws2",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.051053321468764595,
            "hybrik_to_fixed_target_deg": 34.77772838061089,
            "step100_bone_2d_deg": 37.42765017350515,
            "step100_bone_3d_deg": 34.39106182094107,
            "step100_masked_quat_deg": 49.32781074791208,
            "total_guidance_update_rms": 0.8515661315371593,
            "wall_minutes": 8.697417881733498,
            "hybrik_to_fixed_target_deg_without_tennis": 28.51441687766792,
            "step100_bone_2d_deg_without_tennis": 28.91410396496455,
            "step100_bone_3d_deg_without_tennis": 29.214541443992783,
            "step100_masked_quat_deg_without_tennis": 43.240944701483485
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O1s_t4a_official_skip5",
          "short": "O1s",
          "desc": {
            "zh": "全图姿态固定目标 · 每步新建 AdamW，lr 0.02，更新一次 · 5–49",
            "en": "Fixed whole-image pose target · Fresh AdamW each step, one update at lr 0.02 · 5–49",
            "de": "Festes Posenziel für das gesamte Bild · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 5–49"
          },
          "source_batch": "official_rg_20261123_030107_ws2",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.05086806660024363,
            "hybrik_to_fixed_target_deg": 35.63391569619929,
            "step100_bone_2d_deg": 35.67002936452627,
            "step100_bone_3d_deg": 34.336592276254876,
            "step100_masked_quat_deg": 46.83292008976414,
            "total_guidance_update_rms": 0.7758641994247834,
            "wall_minutes": 8.39393084742769,
            "hybrik_to_fixed_target_deg_without_tennis": 26.61508087205297,
            "step100_bone_2d_deg_without_tennis": 26.80509010950724,
            "step100_bone_3d_deg_without_tennis": 26.449438831995103,
            "step100_masked_quat_deg_without_tennis": 40.86537003006515
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "O2_z1n_official",
          "short": "O2",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 每步新建 AdamW，lr 0.02，更新一次 · 0–49",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Fresh AdamW each step, one update at lr 0.02 · 0–49",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · Pro Schritt ein neuer AdamW-Optimierer, ein Update mit Lernrate 0,02 · 0–49"
          },
          "source_batch": "official_rg_20261123_030107_ws2",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.029684014646419656,
            "hybrik_to_fixed_target_deg": 20.883622339459645,
            "step100_bone_2d_deg": 22.319664264718693,
            "step100_bone_3d_deg": 22.743956096599543,
            "step100_masked_quat_deg": 36.21301030938016,
            "total_guidance_update_rms": 1.00000236214449,
            "wall_minutes": 9.583556464980454,
            "hybrik_to_fixed_target_deg_without_tennis": 11.162561986212078,
            "step100_bone_2d_deg_without_tennis": 11.674279717107613,
            "step100_bone_3d_deg_without_tennis": 17.775036907555073,
            "step100_masked_quat_deg_without_tennis": 29.54855584974219
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "U1_t4a_recur3",
          "short": "U1",
          "desc": {
            "zh": "全图姿态固定目标 · 框内 RMS 归一化，步长 1/s，自循环 3 次 · 5, 10, …, 50",
            "en": "Fixed whole-image pose target · Masked RMS normalization, step size 1/s, 3 recurrence passes · 5, 10, …, 50",
            "de": "Festes Posenziel für das gesamte Bild · RMS-Normierung innerhalb der Maske, Schrittweite 1/s, 3 Wiederholungen · 5, 10, …, 50"
          },
          "source_batch": "official_rg_20261123_030107_ws2",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.02689887268572695,
            "hybrik_to_fixed_target_deg": 11.698148786533347,
            "step100_bone_2d_deg": 12.854825599326029,
            "step100_bone_3d_deg": 20.88978991943795,
            "step100_masked_quat_deg": 35.1192134567145,
            "total_guidance_update_rms": 1.7573810005560517,
            "wall_minutes": 7.137109422328163,
            "hybrik_to_fixed_target_deg_without_tennis": 8.136251791503438,
            "step100_bone_2d_deg_without_tennis": 8.562205776572227,
            "step100_bone_3d_deg_without_tennis": 17.864950837069475,
            "step100_masked_quat_deg_without_tennis": 33.623327371498334
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        },
        {
          "id": "U2_z1n_recur3",
          "short": "U2",
          "desc": {
            "zh": "固定姿态和逆深度目标，梯度分别归一化 · 框内 RMS 归一化，步长 1/s，自循环 3 次 · 5, 10, …, 50",
            "en": "Fixed pose and inverse-depth targets with separately normalized gradients · Masked RMS normalization, step size 1/s, 3 recurrence passes · 5, 10, …, 50",
            "de": "Feste Posen- und inverse Tiefenziele mit getrennt normierten Gradienten · RMS-Normierung innerhalb der Maske, Schrittweite 1/s, 3 Wiederholungen · 5, 10, …, 50"
          },
          "source_batch": "official_rg_20261123_030107_ws2",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.03677586022182023,
            "hybrik_to_fixed_target_deg": 13.895133543227468,
            "step100_bone_2d_deg": 22.608339380886818,
            "step100_bone_3d_deg": 25.430449138720075,
            "step100_masked_quat_deg": 42.72505507366997,
            "total_guidance_update_rms": 1.7573809884488583,
            "wall_minutes": 7.985443418388928,
            "hybrik_to_fixed_target_deg_without_tennis": 10.476598968199626,
            "step100_bone_2d_deg_without_tennis": 10.77985829114914,
            "step100_bone_3d_deg_without_tennis": 20.31902249534795,
            "step100_masked_quat_deg_without_tennis": 31.57658947763204
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "step100_bone_2d_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_masked_quat_deg": 6,
            "total_guidance_update_rms": 6,
            "wall_minutes": 6,
            "hybrik_to_fixed_target_deg_without_tennis": 4,
            "step100_bone_2d_deg_without_tennis": 4,
            "step100_bone_3d_deg_without_tennis": 4,
            "step100_masked_quat_deg_without_tennis": 4
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。",
          "en": "Mean pixel distance from matched final-image OpenPose joints in the mask to the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。",
          "en": "Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。 去掉网球（430225）。",
          "en": "Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target. Excluding tennis (430225).",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。",
          "en": "Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher.",
          "de": "Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。 去掉网球（430225）。",
          "en": "Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。 去掉网球（430225）。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg_without_tennis": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。 去掉网球（430225）。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher. Excluding tennis (430225).",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer. Ohne Tennis (430225).",
          "digits": 1,
          "better": "lower"
        },
        "total_guidance_update_rms": {
          "zh": "每条轨迹中，各步、各次引导更新的框内 RMS 之和。",
          "en": "Sum of masked update RMS values across steps and passes for each trajectory.",
          "de": "Summe der RMS-Werte der Updates innerhalb der Maske über alle Schritte und Wiederholungen je Trajektorie.",
          "digits": 2,
          "better": "none"
        },
        "wall_minutes": {
          "zh": "每条轨迹的实际运行时间（分钟）。",
          "en": "Elapsed runtime per trajectory in minutes.",
          "de": "Verstrichene Laufzeit je Trajektorie in Minuten.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {},
      "url": "20261123_official_rg_ws2/index.html"
    },
    {
      "id": "20261122_depth_readout_ws1",
      "experiment": "20261122_depth_readout",
      "date": "2026-11-22",
      "status": "final",
      "title": {
        "zh": "ws1 · SDXL 深度 readout",
        "en": "ws1 · SDXL depth readout",
        "de": "ws1 · SDXL-Tiefen-Readout"
      },
      "question": {
        "zh": "从 T4a 出发，加上官方深度头，补出的遮挡肢体能否更接近老师的三维方向，同时保持画面自然？",
        "en": "Can adding the released depth head to T4a bring reconstructed limbs closer to the teacher’s 3D directions while keeping the images natural?",
        "de": "Bringt der veröffentlichte Tiefenkopf die ergänzten Gliedmaßen gegenüber T4a näher an die 3D-Richtungen des Lehrers und bleiben die Bilder dabei natürlich?"
      },
      "conclusion": {
        "zh": "第一轮 Z0、Z1、Z4 的终图几乎完全相同，三组实际上都只受深度头引导，因此这里用 Z0 代表只用深度。 去掉网球后，Z1n 的二维方向误差最低，三维方向误差也接近 Z0，兼顾了两种方向指标。 加上深度引导后，模型容易在框内填入靠近镜头的物体。手臂、鞋和球拍都可能满足深度对形状和距离的约束。",
        "en": "Round 1 produced nearly identical final images for Z0, Z1 and Z4, so Z0 represents the three effectively depth-only groups. Excluding tennis, Z1n has the lowest 2D direction error and stays close to Z0 in 3D, balancing both direction metrics. Depth guidance tends to make the model fill the mask with objects close to the camera. An arm, shoes or a racket can all satisfy its constraints on shape and distance.",
        "de": "In Runde 1 lieferten Z0, Z1 und Z4 nahezu identische Endbilder. Z0 steht daher für die drei Gruppen, in denen praktisch nur die Tiefen-Guidance wirkte. Ohne Tennis erzielt Z1n den geringsten 2D-Richtungsfehler und bleibt in 3D nahe an Z0. Damit verbindet Z1n gute Werte in beiden Richtungsmaßen. Mit Tiefen-Guidance setzt das Modell häufiger Objekte nahe der Kamera in die Maske. Ein Arm, Schuhe oder ein Schläger können die Vorgaben zu Form und Abstand erfüllen."
      },
      "result_dir": "1123/depth_readout_20261122_220054_ws1",
      "batch": "depth_readout_20261122_220054_ws1",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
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
            "zh": "原始 SDXL 补图，复用。",
            "en": "Native SDXL inpainting, reused.",
            "de": "Unverändertes SDXL-Inpainting aus dem früheren Batch."
          },
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_to_fixed_target_deg": 46.979224129501056,
            "openpose_to_fixed_target_deg": 51.051321184510186,
            "step100_masked_quat_deg": 52.40201053038936,
            "step100_bone_3d_deg": 46.36359482646892,
            "step100_bone_2d_deg": 48.77388151486715,
            "pose_drop_pct_median": null,
            "depth_drop_pct_median": null,
            "depth_pose_gradient_cosine": null,
            "depth_alignment_rmse_median": null,
            "wall_minutes": 5.162345408044429
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "openpose_to_fixed_target_deg": 5,
            "step100_masked_quat_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_bone_2d_deg": 6,
            "pose_drop_pct_median": 0,
            "depth_drop_pct_median": 0,
            "depth_pose_gradient_cosine": 0,
            "depth_alignment_rmse_median": 0,
            "wall_minutes": 6
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "全图姿态 Spatial，使用第 0 步准备的固定目标，复用。",
            "en": "Whole-image pose Spatial with a fixed target prepared at step 0, reused.",
            "de": "Pose-Spatial auf dem gesamten Bild mit festem Ziel aus Schritt 0, aus dem früheren Batch."
          },
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_to_fixed_target_deg": 28.207630315534445,
            "openpose_to_fixed_target_deg": 39.537489448343834,
            "step100_masked_quat_deg": 51.936780597102484,
            "step100_bone_3d_deg": 40.6388020911784,
            "step100_bone_2d_deg": 45.435400578710755,
            "pose_drop_pct_median": 0.6765581957266592,
            "depth_drop_pct_median": null,
            "depth_pose_gradient_cosine": null,
            "depth_alignment_rmse_median": null,
            "wall_minutes": 4.807727010483333
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "openpose_to_fixed_target_deg": 5,
            "step100_masked_quat_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_bone_2d_deg": 6,
            "pose_drop_pct_median": 6,
            "depth_drop_pct_median": 0,
            "depth_pose_gradient_cosine": 0,
            "depth_alignment_rmse_median": 0,
            "wall_minutes": 6
          }
        },
        {
          "id": "Z0_depth_only",
          "short": "Z0",
          "desc": {
            "zh": "只用深度项，权重 1，复用第一轮。",
            "en": "Depth only, weight 1, reused from round 1.",
            "de": "Nur der Tiefenterm mit Gewicht 1, übernommen aus Runde 1."
          },
          "source_batch": "depth_readout_20261122_175658_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.01995533833714531,
            "hybrik_to_fixed_target_deg": 24.40989643262199,
            "openpose_to_fixed_target_deg": 24.50253971430918,
            "step100_masked_quat_deg": 38.368027913049524,
            "step100_bone_3d_deg": 28.916108229743866,
            "step100_bone_2d_deg": 32.67474285761515,
            "pose_drop_pct_median": null,
            "depth_drop_pct_median": 18.103381007158124,
            "depth_pose_gradient_cosine": null,
            "depth_alignment_rmse_median": 0.27753698943392585,
            "wall_minutes": 4.947598701333562
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "openpose_to_fixed_target_deg": 6,
            "step100_masked_quat_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_bone_2d_deg": 6,
            "pose_drop_pct_median": 0,
            "depth_drop_pct_median": 6,
            "depth_pose_gradient_cosine": 0,
            "depth_alignment_rmse_median": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "Z1n_pose_depth_norm",
          "short": "Z1n",
          "desc": {
            "zh": "姿态和深度梯度分别归一化，按 1 : 1 合并。",
            "en": "Normalize the pose and depth gradients separately and combine them at 1 : 1.",
            "de": "Pose- und Tiefengradienten getrennt normieren und im Verhältnis 1 : 1 kombinieren."
          },
          "source_batch": "depth_readout_20261122_220054_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.022958805556415728,
            "hybrik_to_fixed_target_deg": 17.542826438320258,
            "openpose_to_fixed_target_deg": 24.935380966590518,
            "step100_masked_quat_deg": 40.93526301624767,
            "step100_bone_3d_deg": 26.430018134480036,
            "step100_bone_2d_deg": 18.83291684029003,
            "pose_drop_pct_median": 0.6316469368240273,
            "depth_drop_pct_median": 12.047630831157896,
            "depth_pose_gradient_cosine": 0.09962520927842661,
            "depth_alignment_rmse_median": 0.27863916762548524,
            "wall_minutes": 5.076879784102817
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "openpose_to_fixed_target_deg": 6,
            "step100_masked_quat_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_bone_2d_deg": 6,
            "pose_drop_pct_median": 6,
            "depth_drop_pct_median": 6,
            "depth_pose_gradient_cosine": 60,
            "depth_alignment_rmse_median": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "Z4n_pose_depth_norm_x4",
          "short": "Z4n",
          "desc": {
            "zh": "姿态和深度梯度分别归一化，按 1 : 4 合并。",
            "en": "Normalize the pose and depth gradients separately and combine them at 1 : 4.",
            "de": "Pose- und Tiefengradienten getrennt normieren und im Verhältnis 1 : 4 kombinieren."
          },
          "source_batch": "depth_readout_20261122_220054_ws1",
          "n": 6,
          "metrics": {
            "final_mask_error_diag": 0.020640608966089328,
            "hybrik_to_fixed_target_deg": 22.485794243265673,
            "openpose_to_fixed_target_deg": 19.480140356882533,
            "step100_masked_quat_deg": 37.81025503092966,
            "step100_bone_3d_deg": 26.719792071370374,
            "step100_bone_2d_deg": 28.802345818529528,
            "pose_drop_pct_median": 0.5406756616282663,
            "depth_drop_pct_median": 15.92788491948827,
            "depth_pose_gradient_cosine": 0.2929615272591757,
            "depth_alignment_rmse_median": 0.27790458619187053,
            "wall_minutes": 4.97770388429425
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "openpose_to_fixed_target_deg": 6,
            "step100_masked_quat_deg": 6,
            "step100_bone_3d_deg": 6,
            "step100_bone_2d_deg": 6,
            "pose_drop_pct_median": 6,
            "depth_drop_pct_median": 6,
            "depth_pose_gradient_cosine": 60,
            "depth_alignment_rmse_median": 6,
            "wall_minutes": 6
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。",
          "en": "Mean pixel distance from matched final-image OpenPose joints in the mask to the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Endbild zum Originalbildskelett innerhalb der Maske, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 读数到固定二维目标的匹配遮挡骨段平均夹角。",
          "en": "Mean 2D angle between matched occluded bones in the step-100 HybrIK readout and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen in der HybrIK-Schätzung bei Schritt 100 und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "openpose_to_fixed_target_deg": {
          "zh": "终图 OpenPose 到固定二维目标的匹配遮挡骨段平均夹角。",
          "en": "Mean 2D angle between matched occluded bones from OpenPose on the final image and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochen aus OpenPose im Endbild und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "step100_masked_quat_deg": {
          "zh": "第 100 步 HybrIK 遮挡关节旋转到固定老师的平均四元数角距。",
          "en": "Mean quaternion angular distance from step-100 HybrIK occluded-joint rotations to the fixed teacher.",
          "de": "Mittlerer Quaternionen-Winkelabstand der verdeckten HybrIK-Gelenkrotationen in Schritt 100 zum festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_3d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段与固定老师的平均三维方向夹角。",
          "en": "Mean 3D direction angle of occluded bones between step-100 HybrIK and the fixed teacher.",
          "de": "Mittlerer 3D-Richtungswinkel verdeckter Knochen zwischen HybrIK in Schritt 100 und dem festen Lehrer.",
          "digits": 1,
          "better": "lower"
        },
        "step100_bone_2d_deg": {
          "zh": "第 100 步 HybrIK 遮挡骨段投影与固定老师投影的平均二维方向夹角。",
          "en": "Mean 2D direction angle between the projected occluded bones in step-100 HybrIK and in the fixed teacher.",
          "de": "Mittlerer 2D-Richtungswinkel zwischen den projizierten verdeckten Knochen der HybrIK-Schätzung in Schritt 100 und des festen Lehrers.",
          "digits": 1,
          "better": "lower"
        },
        "pose_drop_pct_median": {
          "zh": "逐轨迹取每次更新的姿态损失百分比降幅中位数，再对轨迹取均值。",
          "en": "Mean across trajectories of their median per-update percentage drop in pose loss.",
          "de": "Mittel über Trajektorien ihrer medianen prozentualen Abnahme des Posenverlusts je Update.",
          "digits": 1,
          "better": "none"
        },
        "depth_drop_pct_median": {
          "zh": "逐轨迹取每次更新的深度损失百分比降幅中位数，再对轨迹取均值。",
          "en": "Mean across trajectories of their median per-update percentage drop in depth loss.",
          "de": "Mittel über Trajektorien ihrer medianen prozentualen Abnahme des Tiefenverlusts je Update.",
          "digits": 1,
          "better": "none"
        },
        "depth_pose_gradient_cosine": {
          "zh": "在遮挡框内计算两项梯度的余弦，合并组内所有引导步后取中位数。",
          "en": "Median cosine between the two masked gradients, pooled across all guidance updates in the group.",
          "de": "Median des Kosinus zwischen beiden Gradienten innerhalb der Maske über alle Guidance-Updates der Gruppe.",
          "digits": 2,
          "better": "none"
        },
        "depth_alignment_rmse_median": {
          "zh": "逐轨迹取框外身体像素上的深度拟合 RMSE 中位数，再对轨迹取均值。",
          "en": "Mean across trajectories of their median depth-fit RMSE on body pixels outside the mask.",
          "de": "Mittel über Trajektorien ihres medianen RMSE der Tiefenanpassung auf Körperpixeln außerhalb der Maske.",
          "digits": 3,
          "better": "lower"
        },
        "wall_minutes": {
          "zh": "每条轨迹的实际运行时间（分钟）。",
          "en": "Elapsed runtime per trajectory in minutes.",
          "de": "Verstrichene Laufzeit je Trajektorie in Minuten.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {},
      "url": "20261122_depth_readout_ws1/index.html"
    },
    {
      "id": "20261118_t4_teacher_oracle_ws1",
      "experiment": "20261118_t4_teacher_oracle",
      "date": "2026-11-20",
      "status": "final",
      "title": {
        "zh": "ws1 · T4 固定老师目标",
        "en": "ws1 · T4 fixed teacher target",
        "de": "ws1 · T4 mit festem Lehrerziel"
      },
      "question": {
        "zh": "用生成前固定的骨架目标引导补图时，引导时机和损失形式如何影响肢体补全？",
        "en": "How do guidance timing and the loss function affect limb completion with a skeleton target fixed before generation?",
        "de": "Wie beeinflussen Guidance-Zeitplan und Verlustfunktion die Ergänzung von Gliedmaßen mit einem vor der Generierung festgelegten Skelettziel?"
      },
      "conclusion": {
        "zh": "Claude 看图认为 T4a 最干净。遮挡的肢体画出来了，基本没有多余物体。棒球两枚 seed 的手臂都伸出去了，姿态比较自然。 终图误差 final_mask_error_diag（每组 n=6）从 B0 的 0.0431 降至 T4a 的 0.0241，为七组最低。T4b 为 0.0267，T4c 为 0.0259，T1h 为 0.0340，T2h 为 0.0395。T1h_front 的 0.0478 高于 B0。",
        "en": "In Claude’s visual review, T4a produced the cleanest images. It completed the limbs with almost no extra objects. In baseball, the arm extended naturally in both seeds. Final mask error (n=6 per group) fell from 0.0431 for B0 to 0.0241 for T4a, the lowest of the seven groups. T4b scored 0.0267, T4c 0.0259, T1h 0.0340 and T2h 0.0395. T1h_front scored 0.0478, above B0.",
        "de": "Bei Claudes Sichtprüfung lieferte T4a die saubersten Bilder. Die Gliedmaßen wurden ergänzt, und zusätzliche Objekte traten kaum auf. Im Baseballbild war der ausgestreckte Arm bei beiden Seeds recht natürlich. Der Endfehler (n=6 je Gruppe) sank von 0.0431 bei B0 auf 0.0241 bei T4a, den niedrigsten Wert der sieben Gruppen. T4b erreichte 0.0267, T4c 0.0259, T1h 0.0340 und T2h 0.0395. T1h_front lag mit 0.0478 über B0."
      },
      "result_dir": "1120/t4_teacher_oracle_20261119_141448_ws1",
      "batch": "t4_teacher_oracle_20261119_141448_ws1",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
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
            "zh": "原始 SDXL，姿态探测只记录。",
            "en": "Native SDXL with log-only pose probes.",
            "de": "Natives SDXL mit rein protokollierten Posenmessungen."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "metrics": {
            "final_mask_error_diag": 0.04307007797274001,
            "hybrik_to_fixed_target_deg": 36.29177760115411,
            "openpose_to_fixed_target_deg": 37.83564699303688,
            "closer_fraction": null,
            "gap_to_previous_teacher_deg": null,
            "spatial_drop_pct_median": null,
            "direct_drop_pct_median": null,
            "wall_minutes": 5.082797623381248
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "closer_fraction": 0,
            "gap_to_previous_teacher_deg": 0,
            "spatial_drop_pct_median": 0,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "T1h_moving_direct",
          "short": "T1h",
          "desc": {
            "zh": "HybrIK 可见骨架线条上的 Spatial + Direct，每个引导步重算老师。",
            "en": "Spatial on visible HybrIK skeleton lines + Direct with a teacher recomputed at every guidance step.",
            "de": "Spatial auf den sichtbaren HybrIK-Skelettlinien + Direct mit neu berechnetem Lehrer bei jedem Guidance-Schritt."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.03404740396853229,
            "hybrik_to_fixed_target_deg": 25.713565457514555,
            "openpose_to_fixed_target_deg": 24.025649035483987,
            "closer_fraction": 0.09722222222222221,
            "gap_to_previous_teacher_deg": 15.717742247713936,
            "spatial_drop_pct_median": 0.337863025381812,
            "direct_drop_pct_median": 4.692339136399843,
            "wall_minutes": 6.4675025814041645
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "T1h_front",
          "short": "T1h_front",
          "desc": {
            "zh": "同 T1h，引导步前密后疏。",
            "en": "T1h with steps concentrated early.",
            "de": "T1h mit dichterer Guidance zu Beginn."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.04781593269402539,
            "hybrik_to_fixed_target_deg": 31.90560526352905,
            "openpose_to_fixed_target_deg": 38.6952608872363,
            "closer_fraction": 0.13888888888888887,
            "gap_to_previous_teacher_deg": 12.443810297383202,
            "spatial_drop_pct_median": 0.3302162637112437,
            "direct_drop_pct_median": 4.096758419873124,
            "wall_minutes": 6.318981078964589
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "T2h_frozen_direct",
          "short": "T2h",
          "desc": {
            "zh": "同 T1h，第 20 步冻结 Direct 老师。",
            "en": "T1h with the Direct teacher frozen at step 20.",
            "de": "T1h mit bei Schritt 20 eingefrorenem Direct-Lehrer."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.039462302715726365,
            "hybrik_to_fixed_target_deg": 27.069405935094714,
            "openpose_to_fixed_target_deg": 27.68071539874377,
            "closer_fraction": 0.05555555555555555,
            "gap_to_previous_teacher_deg": 10.469433026181326,
            "spatial_drop_pct_median": 0.3379521636885943,
            "direct_drop_pct_median": 13.466412286263807,
            "wall_minutes": 5.982836716379165
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "全图 Spatial，使用第 0 步的固定骨架图，无 Direct。",
            "en": "Full-image Spatial with the fixed skeleton raster from step 0, without Direct.",
            "de": "Spatial über das ganze Bild mit festem Skelett-Raster aus Schritt 0, ohne Direct."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.02411260256984948,
            "hybrik_to_fixed_target_deg": 21.493748578533687,
            "openpose_to_fixed_target_deg": 29.085979826840095,
            "closer_fraction": null,
            "gap_to_previous_teacher_deg": null,
            "spatial_drop_pct_median": 0.6694791603009682,
            "direct_drop_pct_median": null,
            "wall_minutes": 5.002199758252084
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "closer_fraction": 0,
            "gap_to_previous_teacher_deg": 0,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "T4b_fixed_front",
          "short": "T4b",
          "desc": {
            "zh": "同 T4a，引导步前密后疏。",
            "en": "T4a with steps concentrated early.",
            "de": "T4a mit dichterer Guidance zu Beginn."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.02666805912064867,
            "hybrik_to_fixed_target_deg": 16.244502391433628,
            "openpose_to_fixed_target_deg": 20.918188899771998,
            "closer_fraction": null,
            "gap_to_previous_teacher_deg": null,
            "spatial_drop_pct_median": 0.7404722925405268,
            "direct_drop_pct_median": null,
            "wall_minutes": 5.028076139837489
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "closer_fraction": 0,
            "gap_to_previous_teacher_deg": 0,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "T4c_fixed_front_blur",
          "short": "T4c",
          "desc": {
            "zh": "同 T4b，目标和 readout 先高斯模糊（σ≈3 px）再算 MSE。",
            "en": "T4b with Gaussian blur on both the target and the readout (σ≈3 px) before MSE.",
            "de": "T4b mit Gauß-Weichzeichnung von Ziel und Readout (σ≈3 px) vor der MSE-Berechnung."
          },
          "n": 8,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.025862008350605037,
            "hybrik_to_fixed_target_deg": 16.27040377307268,
            "openpose_to_fixed_target_deg": 35.61348020078262,
            "closer_fraction": null,
            "gap_to_previous_teacher_deg": null,
            "spatial_drop_pct_median": 1.389318313098828,
            "direct_drop_pct_median": null,
            "wall_minutes": 5.14108141641669
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "closer_fraction": 0,
            "gap_to_previous_teacher_deg": 0,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "终图 OpenPose 与原图骨架的匹配遮挡关节平均距离，除以图像对角线。",
          "en": "Mean distance between matched occluded joints from final-image OpenPose and the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke zwischen OpenPose im Endbild und dem Originalbildskelett, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 预览在遮挡区与固定目标的二维骨段方向平均夹角。",
          "en": "Mean 2D angle between matched occluded bone directions in the step-100 HybrIK preview and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochenrichtungen in der HybrIK-Vorschau bei Schritt 100 und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "openpose_to_fixed_target_deg": {
          "zh": "第 100 步 OpenPose 读取终图，在遮挡区与固定目标的二维骨段方向平均夹角。",
          "en": "Mean 2D angle between matched occluded bone directions in final-image OpenPose at step 100 and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen zugeordneten verdeckten Knochenrichtungen von OpenPose im Endbild bei Schritt 100 und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "closer_fraction": {
          "zh": "引导步之间，HybrIK 比上次更接近上次老师的比例。",
          "en": "Fraction of successive guidance checkpoints at which HybrIK is closer to the previous teacher than at the previous checkpoint.",
          "de": "Anteil aufeinanderfolgender Guidance-Messpunkte, an denen HybrIK dem vorherigen Lehrer näher ist als am vorherigen Messpunkt.",
          "digits": 3,
          "better": "higher"
        },
        "gap_to_previous_teacher_deg": {
          "zh": "当前 HybrIK 与上个引导步老师的遮挡关节四元数角距。",
          "en": "Quaternion angular distance at occluded joints between current HybrIK and the teacher from the preceding guidance step.",
          "de": "Quaternionen-Winkelabstand an verdeckten Gelenken zwischen aktuellem HybrIK und dem Lehrer des vorigen Guidance-Schritts.",
          "digits": 1,
          "better": "lower"
        },
        "spatial_drop_pct_median": {
          "zh": "各轨迹 Spatial 损失相对降幅的中位数，再按轨迹取均值。",
          "en": "Mean across trajectories of their median relative Spatial loss decrease per update.",
          "de": "Mittelwert über die Trajektorien ihrer medianen relativen Spatial-Verlustabnahme pro Update.",
          "digits": 2,
          "better": "higher"
        },
        "direct_drop_pct_median": {
          "zh": "各轨迹 Direct 姿态先验损失相对降幅的中位数，再按轨迹取均值。",
          "en": "Mean across trajectories of their median relative Direct pose-prior loss decrease per update.",
          "de": "Mittelwert über die Trajektorien ihrer medianen relativen Abnahme des Direct-Pose-Prior-Verlusts pro Update.",
          "digits": 2,
          "better": "higher"
        },
        "wall_minutes": {
          "zh": "每条轨迹的平均墙钟时间（分钟）。",
          "en": "Mean wall-clock time per trajectory in minutes.",
          "de": "Mittlere Laufzeit je Trajektorie in Minuten.",
          "digits": 1,
          "better": "lower"
        }
      },
      "references": {},
      "url": "20261118_t4_teacher_oracle_ws1/index.html"
    },
    {
      "id": "20261119_readout_occluded_ws2",
      "experiment": "20261119_readout_occluded",
      "date": "2026-11-20",
      "status": "final",
      "title": {
        "zh": "ws2 · 只引导遮挡肢体的 Readout Guidance",
        "en": "ws2 · Readout Guidance for occluded limbs",
        "de": "ws2 · Readout Guidance für verdeckte Gliedmaßen"
      },
      "question": {
        "zh": "去掉可见区域的姿态约束后，补图会不会走样？单用 Direct 会不会产生伪影？",
        "en": "Does dropping the visible-pose constraint distort the completion? Does Direct alone produce artifacts?",
        "de": "Verzerrt das Weglassen der Vorgabe für die sichtbare Pose die Ergänzung? Erzeugt Direct allein Artefakte?"
      },
      "conclusion": {
        "zh": "Claude 看图认为 R1 补出的肢体干净。棒球两枚 seed 的手臂都伸了出去，手上拿球或球棒。网球 seed 100 的手很自然。D1 的终图与 B0 几乎一样，单用 Direct 的可见效果很小，未见伪影。R2 偶尔生成额外物体，例如网球 seed 101 的红球。b 版伪影更多，女子网球 seed 100 中，R1b 出现篮球，R2b 出现红球。 终图误差 final_mask_error_diag（每组 n=6）为 B0 0.0431、R1 0.0289、R2 0.0281、D1 0.0491、R1b 0.0284、R2b 0.0223、D1b 0.0459。R2b 数值最低，图中仍出现伪影。该指标只量化关节位置偏差，无法识别额外物体。",
        "en": "In Claude’s visual review, R1 produced clean limb completions. In both baseball seeds, the arm extended and held a ball or a bat. The hand looked natural in tennis at seed 100. D1 looked almost identical to B0, with little visible effect from Direct alone and no observed artifacts. R2 occasionally added an object, such as a red ball in tennis at seed 101. Artifacts were more frequent in the b variants. In women’s tennis at seed 100, R1b added a basketball and R2b a red ball. Final mask error (final_mask_error_diag, n=6 per group) was B0 0.0431, R1 0.0289, R2 0.0281, D1 0.0491, R1b 0.0284, R2b 0.0223, and D1b 0.0459. R2b scored lowest and still showed artifacts. The metric measures joint-position error and cannot detect extra objects.",
        "de": "Bei Claudes Sichtprüfung ergänzte R1 die Gliedmaßen sauber. In beiden Baseball-Seeds war der Arm ausgestreckt und hielt einen Ball oder Schläger. Beim Tennis mit Seed 100 wirkte die Hand natürlich. D1 sah fast wie B0 aus. Direct allein hatte kaum sichtbare Wirkung und zeigte keine Artefakte. R2 erzeugte gelegentlich zusätzliche Objekte, etwa einen roten Ball beim Tennis mit Seed 101. In den b-Varianten traten häufiger Artefakte auf. Beim Damentennis mit Seed 100 erzeugte R1b einen Basketball und R2b einen roten Ball. Der Endfehler final_mask_error_diag (n=6 je Gruppe) betrug 0.0431 für B0, 0.0289 für R1, 0.0281 für R2, 0.0491 für D1, 0.0284 für R1b, 0.0223 für R2b und 0.0459 für D1b. R2b erzielte den kleinsten Wert und zeigte dennoch Artefakte. Die Kennzahl misst Abweichungen der Gelenkpositionen und erfasst keine zusätzlichen Objekte."
      },
      "result_dir": "1120/readout_occluded_20261119_172713_ws2",
      "batch": "readout_occluded_20261119_172713_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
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
            "zh": "原始 SDXL，姿态探测只记录。",
            "en": "Native SDXL with log-only pose probes.",
            "de": "Natives SDXL mit rein protokollierten Posenmessungen."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "metrics": {
            "final_mask_error_diag": 0.04307007797274001,
            "hybrik_to_fixed_target_deg": 36.2917491569818,
            "openpose_to_fixed_target_deg": 37.83562467071671,
            "spatial_drop_pct_median": null,
            "direct_drop_pct_median": null,
            "wall_minutes": 5.082797623381248
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "spatial_drop_pct_median": 0,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "R1_readout_occluded",
          "short": "R1",
          "desc": {
            "zh": "仅遮挡项，input 老师。",
            "en": "Occluded readout only, input teacher.",
            "de": "Nur Readout im verdeckten Bereich, Lehrer aus dem Eingabebild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.02887547173721818,
            "hybrik_to_fixed_target_deg": 20.40161246355349,
            "openpose_to_fixed_target_deg": 46.153570981990086,
            "spatial_drop_pct_median": 3.055880319477633,
            "direct_drop_pct_median": null,
            "wall_minutes": 13.82409937274584
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "R2_readout_occluded_direct",
          "short": "R2",
          "desc": {
            "zh": "遮挡项 + Direct，input 老师。",
            "en": "Occluded readout + Direct, input teacher.",
            "de": "Readout im verdeckten Bereich + Direct, Lehrer aus dem Eingabebild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.02808315063427992,
            "hybrik_to_fixed_target_deg": 16.268411351618294,
            "openpose_to_fixed_target_deg": 21.420719685246553,
            "spatial_drop_pct_median": 3.2081190828623525,
            "direct_drop_pct_median": 18.444686181422263,
            "wall_minutes": 12.831957153997905
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "D1_direct_only",
          "short": "D1",
          "desc": {
            "zh": "仅 Direct，input 老师。",
            "en": "Direct only, input teacher.",
            "de": "Nur Direct, Lehrer aus dem Eingabebild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.049144507979963836,
            "hybrik_to_fixed_target_deg": 28.79790560274383,
            "openpose_to_fixed_target_deg": 36.80800167312575,
            "spatial_drop_pct_median": null,
            "direct_drop_pct_median": 16.55100883567485,
            "wall_minutes": 11.362785463593733
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "spatial_drop_pct_median": 0,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "R1b_b0final",
          "short": "R1b",
          "desc": {
            "zh": "同 R1，换用 b0_final 老师。",
            "en": "R1 with the b0_final teacher.",
            "de": "R1 mit dem Lehrer aus dem B0-Endbild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.028374298096215212,
            "hybrik_to_fixed_target_deg": 39.61365495008103,
            "openpose_to_fixed_target_deg": 47.791380530448016,
            "spatial_drop_pct_median": 3.8960805272294565,
            "direct_drop_pct_median": null,
            "wall_minutes": 10.598718213216694
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "R2b_b0final",
          "short": "R2b",
          "desc": {
            "zh": "同 R2，换用 b0_final 老师。",
            "en": "R2 with the b0_final teacher.",
            "de": "R2 mit dem Lehrer aus dem B0-Endbild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.022281597483351585,
            "hybrik_to_fixed_target_deg": 31.97334837397549,
            "openpose_to_fixed_target_deg": 41.733233121318584,
            "spatial_drop_pct_median": 3.8583941975991407,
            "direct_drop_pct_median": 13.914765496579378,
            "wall_minutes": 12.640823525929159
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "spatial_drop_pct_median": 8,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "D1b_b0final",
          "short": "D1b",
          "desc": {
            "zh": "同 D1，换用 b0_final 老师。",
            "en": "D1 with the b0_final teacher.",
            "de": "D1 mit dem Lehrer aus dem B0-Endbild."
          },
          "n": 8,
          "source_batch": "readout_occluded_20261119_172713_ws2",
          "metrics": {
            "final_mask_error_diag": 0.04594174197847815,
            "hybrik_to_fixed_target_deg": 26.965145696959127,
            "openpose_to_fixed_target_deg": 20.87476873890086,
            "spatial_drop_pct_median": null,
            "direct_drop_pct_median": 16.590441527741728,
            "wall_minutes": 11.514519400560395
          },
          "metric_n": {
            "final_mask_error_diag": 6,
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "spatial_drop_pct_median": 0,
            "direct_drop_pct_median": 8,
            "wall_minutes": 8
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "终图 OpenPose 与原图骨架的匹配遮挡关节平均距离，除以图像对角线。",
          "en": "Mean distance between matched occluded joints from final-image OpenPose and the original-image skeleton, divided by the image diagonal.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke zwischen OpenPose im Endbild und dem Originalbildskelett, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 预览与固定目标的匹配遮挡骨段的二维方向平均夹角。",
          "en": "Mean 2D angle between matched occluded bone directions in the step-100 HybrIK preview and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen den Richtungen zugeordneter verdeckter Knochen in der HybrIK-Vorschau bei Schritt 100 und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "openpose_to_fixed_target_deg": {
          "zh": "终图 OpenPose 与固定目标的匹配遮挡骨段的二维方向平均夹角。",
          "en": "Mean 2D angle between matched occluded bone directions in final-image OpenPose and the fixed target.",
          "de": "Mittlerer 2D-Winkel zwischen den Richtungen zugeordneter verdeckter Knochen in OpenPose im Endbild und im festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "spatial_drop_pct_median": {
          "zh": "各轨迹先取遮挡项 MSE 每步相对降幅的中位数，再按轨迹取均值。",
          "en": "Mean across trajectories of their median relative drop in occluded MSE per update.",
          "de": "Mittelwert über die Trajektorien ihrer medianen relativen MSE-Abnahme pro Update im verdeckten Bereich.",
          "digits": 1,
          "better": "higher"
        },
        "direct_drop_pct_median": {
          "zh": "各轨迹先取 Direct 固定目标跟踪损失每步相对降幅的中位数，再按轨迹取均值。",
          "en": "Mean across trajectories of their median relative drop in the Direct fixed-target tracking loss per update.",
          "de": "Mittelwert über die Trajektorien ihrer medianen relativen Abnahme des Direct-Tracking-Verlusts pro Update.",
          "digits": 1,
          "better": "higher"
        },
        "wall_minutes": {
          "zh": "每条轨迹的平均墙钟时间，单位为分钟。",
          "en": "Mean wall-clock time per trajectory in minutes.",
          "de": "Mittlere Laufzeit je Trajektorie in Minuten.",
          "digits": 1,
          "better": "lower"
        }
      },
      "references": {
        "final_mask_error_diag": {
          "value": 0.02411260256984948,
          "source": {
            "zh": "ws1 T4a（跨机参考）",
            "en": "ws1 T4a (cross-machine reference)",
            "de": "ws1 T4a (Referenz über Workstations hinweg)"
          }
        }
      },
      "url": "20261119_readout_occluded_ws2/index.html"
    },
    {
      "id": "20261120_robust_hybrik_ws1",
      "experiment": "20261120_robust_hybrik",
      "date": "2026-11-20",
      "status": "final",
      "title": {
        "zh": "ws1 · 更稳的 HybrIK 读数",
        "en": "ws1 · Robust HybrIK readouts",
        "de": "ws1 · Robuste HybrIK-Schätzungen"
      },
      "question": {
        "zh": "以 T4a 为对照，改变第 0 步的目标准备、筛选 Direct 读数或逐步重算老师，能让遮挡肢体补得更好吗？",
        "en": "Starting from T4a, can changing step-0 target preparation, screening Direct readouts or recomputing the teacher improve occluded-limb completion?",
        "de": "Lassen sich verdeckte Gliedmaßen gegenüber T4a besser ergänzen, wenn das Ziel in Schritt 0 anders vorbereitet, Direct anhand der Schätzungen gefiltert oder der Lehrer neu berechnet wird?"
      },
      "conclusion": {
        "zh": "三项改动都没有带来明确的整体收益，T4a 的终图误差仍最低。F 组与 T4a 的终图接近。加入 Direct 或每步重算老师后，终图误差都上升，也出现了更多伪影。",
        "en": "None of the three changes yielded a clear overall improvement. T4a still had the lowest final mask error. The F groups produced similar final images. Adding Direct or recomputing the teacher at every guidance step raised final error and introduced more artifacts.",
        "de": "Keine der drei Änderungen brachte eine klare Gesamtverbesserung. T4a hatte weiterhin den niedrigsten Endfehler. Die F-Gruppen lieferten ähnliche Endbilder. Sowohl Direct als auch die Neuberechnung des Lehrers bei jedem Guidance-Schritt erhöhten den Endfehler und führten zu mehr Artefakten."
      },
      "result_dir": "1120/robust_hybrik_20261120_024726_ws1",
      "batch": "robust_hybrik_20261120_024726_ws1",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536"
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
            "zh": "原始 SDXL 补图，复用。",
            "en": "Native SDXL inpainting, reused.",
            "de": "Unverändertes SDXL-Inpainting aus dem früheren Batch."
          },
          "n": 6,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "metrics": {
            "final_mask_error_diag": 0.0545823139066564,
            "hybrik_to_fixed_target_deg": 46.979224129501056,
            "hybrik_consensus_final_to_fixed_target_deg": 49.121360831473204,
            "trusted_fraction": null,
            "direct_skipped_n": null,
            "wall_minutes": 5.162345408044429
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 0,
            "direct_skipped_n": 0,
            "wall_minutes": 6
          }
        },
        {
          "id": "T4a_fixed_every5",
          "short": "T4a",
          "desc": {
            "zh": "全图 Spatial，使用第 0 步由遮挡输入准备的固定目标，复用。",
            "en": "Whole-image Spatial with the fixed step-0 target from the masked input, reused.",
            "de": "Spatial auf dem gesamten Bild mit festem Ziel aus der maskierten Eingabe in Schritt 0, aus dem früheren Batch."
          },
          "n": 6,
          "source_batch": "t4_teacher_oracle_20261119_141448_ws1",
          "metrics": {
            "final_mask_error_diag": 0.026528368831366868,
            "hybrik_to_fixed_target_deg": 28.207630315534445,
            "hybrik_consensus_final_to_fixed_target_deg": 23.579264142427178,
            "trusted_fraction": null,
            "direct_skipped_n": null,
            "wall_minutes": 4.807727010483333
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 0,
            "direct_skipped_n": 0,
            "wall_minutes": 6
          }
        },
        {
          "id": "F3_tta_start",
          "short": "F3",
          "desc": {
            "zh": "选可见关节最接近共识的读数作 NRDF 起点（q24、体形、相机）。可见锚点取该次读数，沿用 T4a 的初始误差加容差。",
            "en": "Start NRDF from the readout closest to the consensus on visible joints (q24, shape and camera). Use its own 2D points as anchors and retain T4a’s initial-error-plus-slack rule.",
            "de": "NRDF startet mit der Schätzung, deren sichtbare Gelenke dem Konsens am nächsten liegen (q24, Körperform und Kamera). Ihre 2D-Punkte dienen als Anker. Die Toleranz folgt T4a und enthält den Anfangsfehler plus Spielraum."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.032124306196582006,
            "hybrik_to_fixed_target_deg": 20.35091883715027,
            "hybrik_consensus_final_to_fixed_target_deg": 17.903428794748162,
            "trusted_fraction": 0.9983333333333334,
            "direct_skipped_n": 0,
            "wall_minutes": 4.436639196572226
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "F4_consensus_anchor",
          "short": "F4",
          "desc": {
            "zh": "保留原单次读数作 NRDF 起点，可见锚点换为共识二维关节，容差固定为 VISIBLE_SLACK_PX。",
            "en": "Keep the original readout as the NRDF start, anchor visible joints to the 2D consensus and fix the tolerance at VISIBLE_SLACK_PX.",
            "de": "NRDF behält die ursprüngliche Schätzung als Startpunkt, nutzt den 2D-Konsens als sichtbare Anker und verwendet die feste Toleranz VISIBLE_SLACK_PX."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.027640411174643116,
            "hybrik_to_fixed_target_deg": 19.544621890103485,
            "hybrik_consensus_final_to_fixed_target_deg": 20.704278474765285,
            "trusted_fraction": 0.9833333333333334,
            "direct_skipped_n": 0,
            "wall_minutes": 4.336055549825001
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "F34_tta_anchor",
          "short": "F34",
          "desc": {
            "zh": "同时使用 F3 的起点和 F4 的锚点与固定容差。",
            "en": "Combine F3’s starting pose with F4’s anchors and fixed tolerance.",
            "de": "Kombiniert den Startpunkt aus F3 mit den Ankern und der festen Toleranz aus F4."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.032027927423911126,
            "hybrik_to_fixed_target_deg": 23.571133630742732,
            "hybrik_consensus_final_to_fixed_target_deg": 19.68308096482245,
            "trusted_fraction": 0.9633333333333334,
            "direct_skipped_n": 0,
            "wall_minutes": 4.328165418305516
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "D0_t4a_direct",
          "short": "D0",
          "desc": {
            "zh": "加 Direct，跟踪 T4a 原固定老师的 qtarget。",
            "en": "Add Direct to track qtarget from T4a’s original fixed teacher.",
            "de": "Ergänzt Direct, das qtarget des ursprünglichen festen T4a-Lehrers verfolgt."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.04871592362225549,
            "hybrik_to_fixed_target_deg": 23.300239375570275,
            "hybrik_consensus_final_to_fixed_target_deg": 22.151923101752402,
            "trusted_fraction": 1,
            "direct_skipped_n": 0,
            "wall_minutes": 5.104943918541661
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "D2_t4a_gated_direct",
          "short": "D2",
          "desc": {
            "zh": "在 D0 上加读数筛选。可见关节相对原单次读数的中位偏差超过 30 px 时跳过当步 Direct，Spatial 照做。",
            "en": "Add screening to D0. Skip Direct for a step when the median visible-joint deviation from the original single readout exceeds 30 px. Spatial still runs.",
            "de": "Ergänzt D0 um einen Filter. Überschreitet die mediane Abweichung der sichtbaren Gelenke von der ursprünglichen Einzelschätzung 30 px, entfällt Direct in diesem Schritt. Spatial läuft weiter."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.05032694291807917,
            "hybrik_to_fixed_target_deg": 29.78327791462065,
            "hybrik_consensus_final_to_fixed_target_deg": 28.608946621599216,
            "trusted_fraction": 1,
            "direct_skipped_n": 0,
            "wall_minutes": 5.106838746022246
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        },
        {
          "id": "H3_t4a_moving_nrdf",
          "short": "H3",
          "desc": {
            "zh": "每个引导步用当前预览的单次 HybrIK 读数重算 NRDF 老师，沿用 T4a 的锚点、容差和骨架拼接规则重画目标。",
            "en": "At each guidance step, run NRDF from one HybrIK readout of the current preview and redraw the target with T4a’s anchor, tolerance and skeleton stitching rules.",
            "de": "Berechnet den NRDF-Lehrer bei jedem Guidance-Schritt aus einer HybrIK-Schätzung der aktuellen Vorschau neu und zeichnet das Ziel nach den Anker-, Toleranz- und Skelettregeln von T4a."
          },
          "n": 6,
          "source_batch": "robust_hybrik_20261120_024726_ws1",
          "metrics": {
            "final_mask_error_diag": 0.049790505306286204,
            "hybrik_to_fixed_target_deg": 38.160345433025064,
            "hybrik_consensus_final_to_fixed_target_deg": 35.89676651376244,
            "trusted_fraction": 1,
            "direct_skipped_n": 0,
            "wall_minutes": 4.330807977380532
          },
          "metric_n": {
            "final_mask_error_diag": 4,
            "hybrik_to_fixed_target_deg": 6,
            "hybrik_consensus_final_to_fixed_target_deg": 6,
            "trusted_fraction": 6,
            "direct_skipped_n": 6,
            "wall_minutes": 6
          }
        }
      ],
      "metric_defs": {
        "final_mask_error_diag": {
          "zh": "框内匹配的终图 OpenPose 关节到原图骨架的平均像素距离，除以图像对角线。",
          "en": "Mean pixel distance from matched final-image OpenPose joints inside the mask to the original-image skeleton, divided by image diagonal.",
          "de": "Mittlerer Pixelabstand zugeordneter OpenPose-Gelenke im Maskenbereich zum Originalbildskelett, geteilt durch die Bilddiagonale.",
          "digits": 4,
          "better": "lower"
        },
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步单次 HybrIK 读数与各组固定参照目标的匹配遮挡骨段平均二维夹角。",
          "en": "Mean 2D angle between matched occluded bones in the single step-100 HybrIK readout and the group’s fixed reference target.",
          "de": "Mittlerer 2D-Winkel zugeordneter verdeckter Knochen zwischen der HybrIK-Einzelschätzung bei Schritt 100 und dem festen Referenzziel der Gruppe.",
          "digits": 1,
          "better": "lower"
        },
        "hybrik_consensus_final_to_fixed_target_deg": {
          "zh": "在终图上用八种变换取共识，再求匹配遮挡骨段到固定参照目标的平均二维夹角。",
          "en": "Mean 2D angle to the fixed reference target on matched occluded bones, using the eight-transform HybrIK consensus on the final image.",
          "de": "Mittlerer 2D-Winkel der zugeordneten verdeckten Knochen zum festen Referenzziel, gemessen am HybrIK-Konsens aus acht Transformationen des Endbildes.",
          "digits": 1,
          "better": "lower"
        },
        "trusted_fraction": {
          "zh": "记录步中相对原单次读数的可见关节中位偏差 ≤ 30 px 的比例。",
          "en": "Fraction of recorded steps with a median visible-joint deviation of at most 30 px from the original single readout.",
          "de": "Anteil der aufgezeichneten Schritte mit einer medianen Abweichung der sichtbaren Gelenke von höchstens 30 px zur ursprünglichen Einzelschätzung.",
          "digits": 3,
          "better": "none"
        },
        "direct_skipped_n": {
          "zh": "每条轨迹因筛选而跳过的 Direct 更新次数，再按组平均。",
          "en": "Mean count per trajectory of Direct updates skipped by screening.",
          "de": "Mittlere Anzahl der durch den Filter übersprungenen Direct-Updates pro Trajektorie.",
          "digits": 0,
          "better": "none"
        },
        "wall_minutes": {
          "zh": "每条轨迹的实际运行时间（分钟）。",
          "en": "Elapsed runtime in minutes per trajectory.",
          "de": "Vergangene Laufzeit pro Trajektorie in Minuten.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {},
      "url": "20261120_robust_hybrik_ws1/index.html"
    },
    {
      "id": "20261119_split_spatial_ws1",
      "experiment": "20261119_split_spatial",
      "date": "2026-11-19",
      "status": "final",
      "title": {
        "zh": "ws1 · 拆分 Spatial 引导",
        "en": "ws1 · Split Spatial guidance",
        "de": "ws1 · Getrennte Spatial-Guidance"
      },
      "question": {
        "zh": "把框外保姿态与框内补肢体分开优化后，能否改善补图姿态？",
        "en": "How does separating visible-pose preservation from occluded-limb completion affect the generated pose?",
        "de": "Wie wirkt sich die getrennte Optimierung von sichtbarer Pose und verdeckter Extremität auf die erzeugte Pose aus?"
      },
      "conclusion": {
        "zh": "两台机器的 V3、V4（均带 Direct）都在遮挡框内生成了明显伪影。seed 100 的棒球（477320，V3）出现带字招牌和手套，网球（430225，V4）右下角多出一个人。ws1 的滑板（450790，seed 100，V3）还出现腿上的碎纹、红杯子和字母。 V1（无 Direct）的主要问题是肢体补全不自然，这几张图没有出现上述额外物体。seed 100 的棒球（477320）手臂拉成水平直线，和目标骨架一样僵硬。滑板（450790）被遮挡的腿基本没画出来，只留下模糊的痕迹。ws2 的女子网球（422536）补出的手臂偏红，补区底色发灰。 按 B0、V1、V3、V4 的顺序，第 100 步 HybrIK 到固定目标的平均夹角为 36.3°、15.2°、34.5°、24.0°，而 final_mask_error_diag 为 0.0431、0.0286、0.0292、0.0243（每组 n=6）。终图误差和到固定目标的角度只衡量关节位置或骨段方向，伪影不会被扣分。V1、V4 的较低数值只说明关节指标较好，整体图像质量仍要看图判断。 一种可能原因是 Spatial 每步沿归一化梯度方向更新，步长固定为 1/步号，与梯度的实际作用无关。多数引导步的可见项损失只下降约 0–0.5%，但框内 latent 仍走满当步的预定步长，可能扰动补图。 另一种可能原因是 Direct 沿 VAE 解码器和 HybrIK 的梯度改图，优先促使 HybrIK 读出目标姿态，生成真实肢体并不在该目标的直接约束里。 正在运行的 readout_occluded 实验将检验这两种推测，R1 只用遮挡 Spatial 项，D1 只用 Direct。",
        "en": "V3 and V4, both using Direct, produced conspicuous artifacts inside the mask on both machines. At seed 100, baseball (477320, V3) shows a sign with lettering and a glove, and tennis (430225, V4) shows an extra person at lower right. On ws1, skateboarding (450790, seed 100, V3) also shows fragmented textures on the leg, a red cup and stray letters. In V1, which uses Spatial alone, the examples show unnatural limb completion and are free of the extra objects described above. At seed 100, the baseball arm (477320) forms a stiff horizontal line that follows the target skeleton, and the occluded leg in skateboarding (450790) is barely rendered and looks blurred. On ws2, the reconstructed arm in women’s tennis (422536) is reddish and the filled background looks gray. In B0, V1, V3 and V4 order, the mean step-100 HybrIK angles to the fixed target were 36.3°, 15.2°, 34.5° and 24.0°, and final_mask_error_diag was 0.0431, 0.0286, 0.0292 and 0.0243 (n=6 per group). The final error and the fixed-target angles measure joint positions or bone directions alone and carry no penalty for artifacts. Lower scores for V1 and V4 indicate closer joint agreement on these measures. Overall image quality still requires visual inspection. One possibility is that Spatial perturbs the inpainting because it follows the normalized gradient direction with an RMS step size fixed at 1/step number, regardless of how much the update helps. The visible loss drops by only about 0–0.5% on most guidance steps, while the masked latent still takes the full scheduled step. A second possibility is that the gradient through the VAE decoder and HybrIK steers Direct toward image changes that make HybrIK report the target pose, even when those changes produce implausible anatomy. The ongoing readout_occluded experiment will test these two hypotheses. R1 uses only the occluded Spatial term and D1 uses only Direct.",
        "de": "V3 und V4 mit Direct erzeugten auf beiden Rechnern deutliche Artefakte im Maskenbereich. Bei Seed 100 erscheinen im Baseballbild (477320, V3) ein beschriftetes Schild und ein Handschuh und im Tennisbild (430225, V4) unten rechts eine zusätzliche Person. Auf ws1 zeigt das Skateboardbild (450790, Seed 100, V3) außerdem bruchstückhafte Texturen am Bein, einen roten Becher und einzelne Buchstaben. Bei V1 mit Spatial allein fällt in diesen Beispielen die unnatürliche Ergänzung der Gliedmaßen auf. Die genannten zusätzlichen Objekte fehlen. Bei Seed 100 folgt der Arm im Baseballbild (477320) dem Zielskelett als starre waagerechte Linie. Das verdeckte Bein im Skateboardbild (450790) ist kaum ausgearbeitet und wirkt verschwommen. Im Damentennisbild (422536) auf ws2 wirkt der ergänzte Arm rötlich und der ergänzte Hintergrund grau. Für B0, V1, V3 und V4 betrugen die mittleren HybrIK-Winkel zum festen Ziel bei Schritt 100 der Reihe nach 36.3°, 15.2°, 34.5° und 24.0°. Die Werte für final_mask_error_diag lagen bei 0.0431, 0.0286, 0.0292 und 0.0243 (n=6 je Gruppe). Endfehler und Zielwinkel erfassen nur Gelenkpositionen oder Knochenrichtungen. Artefakte gehen in diese Werte nicht ein. Die niedrigeren Werte für V1 und V4 zeigen eine bessere Übereinstimmung der Gelenke nach diesen Maßen. Die Beurteilung der gesamten Bildqualität erfordert weiterhin eine Sichtprüfung. Eine mögliche Ursache ist, dass Spatial die Ergänzung stört. Das Update folgt dem RMS-normalisierten Gradienten mit der festen Schrittweite 1/Schrittnummer, unabhängig davon, wie wirksam es ist. Der sichtbare Verlust sinkt bei den meisten Guidance-Schritten nur um etwa 0–0,5 %, während das Latent im Maskenbereich weiterhin um die volle vorgesehene Schrittweite verändert wird. Eine zweite mögliche Ursache ist, dass der Gradient durch den VAE-Decoder und HybrIK bei Direct Bildänderungen begünstigt, durch die HybrIK die Zielpose erkennt. Das kann auch bei unplausibler Anatomie gelingen. Der laufende Versuch readout_occluded prüft beide Hypothesen. R1 verwendet ausschließlich den verdeckten Spatial-Term, D1 ausschließlich Direct."
      },
      "result_dir": "1119/split_spatial_20261119_120137_ws1",
      "batch": "split_spatial_20261119_120137_ws1",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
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
            "zh": "原始 SDXL，姿态探测只记录。",
            "en": "Native SDXL with log-only pose probes.",
            "de": "Natives SDXL mit rein protokollierten Posenmessungen."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "metrics": {
            "hybrik_to_fixed_target_deg": 36.29177760115411,
            "openpose_to_fixed_target_deg": 37.83564699303688,
            "final_mask_error_diag": 0.04307007797274001,
            "closer_fraction": 0.15277777777777776,
            "gap_to_previous_teacher_deg": 13.71491751074791,
            "spatial_visible_drop_pct": null,
            "spatial_hidden_drop_pct": null,
            "wall_minutes": 5.082797623381248
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 0,
            "spatial_hidden_drop_pct": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "V1_split_l1",
          "short": "V1",
          "desc": {
            "zh": "固定目标，Spatial = 可见项 + 1×遮挡项，无 Direct。",
            "en": "Fixed target, Spatial = visible + 1× occluded, without Direct.",
            "de": "Festes Ziel, Spatial = sichtbar + 1× verdeckt, ohne Direct."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_120137_ws1",
          "metrics": {
            "hybrik_to_fixed_target_deg": 15.186384196135078,
            "openpose_to_fixed_target_deg": 23.66398419374926,
            "final_mask_error_diag": 0.028587973602559418,
            "closer_fraction": 0.19444444444444442,
            "gap_to_previous_teacher_deg": 14.991337469882435,
            "spatial_visible_drop_pct": 0.01868983259463372,
            "spatial_hidden_drop_pct": 3.1804369685620593,
            "wall_minutes": 4.202080803681248
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "V3_direct_front_fullvis",
          "short": "V3",
          "desc": {
            "zh": "全框外可见 Spatial + Direct，每个引导步重算老师。",
            "en": "Visible Spatial over the entire area outside the box + Direct with a teacher recomputed at every guidance step.",
            "de": "Sichtbares Spatial im gesamten Bereich außerhalb der Maske + Direct mit jeweils neu berechnetem Lehrer."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_120137_ws1",
          "metrics": {
            "hybrik_to_fixed_target_deg": 34.499219137250876,
            "openpose_to_fixed_target_deg": 24.133709373828054,
            "final_mask_error_diag": 0.029212949931753565,
            "closer_fraction": 0.18055555555555555,
            "gap_to_previous_teacher_deg": 14.687893165482416,
            "spatial_visible_drop_pct": 0.5307550505415911,
            "spatial_hidden_drop_pct": -0.7657595193382272,
            "wall_minutes": 5.308059405660412
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "V4_frozen_direct_fullvis",
          "short": "V4",
          "desc": {
            "zh": "全框外可见 Spatial + Direct，第 20 步冻结老师。",
            "en": "Visible Spatial over the entire area outside the box + Direct with the teacher frozen at step 20.",
            "de": "Sichtbares Spatial im gesamten Bereich außerhalb der Maske + Direct mit bei Schritt 20 eingefrorenem Lehrer."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_120137_ws1",
          "metrics": {
            "hybrik_to_fixed_target_deg": 23.978719743765886,
            "openpose_to_fixed_target_deg": 24.061746710559323,
            "final_mask_error_diag": 0.024342863844739163,
            "closer_fraction": 0.027777777777777776,
            "gap_to_previous_teacher_deg": 13.204865902662277,
            "spatial_visible_drop_pct": 0.5164486293199619,
            "spatial_hidden_drop_pct": -1.408851902680122,
            "wall_minutes": 5.094148238779168
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        }
      ],
      "metric_defs": {
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 二维遮挡骨段方向到固定目标方向的平均夹角（°）。",
          "en": "Mean angle (°) between projected HybrIK occluded bone directions at step 100 and the fixed target.",
          "de": "Mittlerer Winkel (°) zwischen projizierten Richtungen verdeckter HybrIK-Knochen bei Schritt 100 und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "openpose_to_fixed_target_deg": {
          "zh": "最终图的 OpenPose 二维遮挡骨段方向到固定目标方向的平均夹角（°）。",
          "en": "Mean angle (°) between OpenPose occluded bone directions in the final image and the fixed target.",
          "de": "Mittlerer Winkel (°) zwischen verdeckten OpenPose-Knochenrichtungen im Endbild und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "final_mask_error_diag": {
          "zh": "遮挡框内匹配关节的终图 OpenPose 到原图骨架平均距离，除以图像对角线。ann_430225 无原图骨架，每组 n=6。",
          "en": "Mean distance from final-image OpenPose joints matched inside the box to the original-image skeleton, divided by image diagonal. No original skeleton for ann_430225, n=6 per group.",
          "de": "Mittlerer Abstand zugeordneter OpenPose-Gelenke im Endbild innerhalb der Maske zum Originalbildskelett, geteilt durch die Bilddiagonale. Für ann_430225 fehlt das Originalbildskelett, n=6 je Gruppe.",
          "digits": 4,
          "better": "lower"
        },
        "closer_fraction": {
          "zh": "检查点 10、15、…、50 中，当前 HybrIK 比 5 步前的 HybrIK 更接近前一检查点老师姿态的比例，按选中的遮挡关节计算。",
          "en": "At checkpoints 10, 15, …, 50, the fraction where current HybrIK is closer than HybrIK five steps earlier to the previous checkpoint’s teacher, on the selected occluded joints.",
          "de": "Anteil der Prüfpunkte 10, 15, …, 50, an denen die aktuelle HybrIK-Pose dem Lehrer des vorherigen Prüfpunkts näher ist als die HybrIK-Pose fünf Schritte zuvor, für die ausgewählten verdeckten Gelenke.",
          "digits": 3,
          "better": "higher"
        },
        "gap_to_previous_teacher_deg": {
          "zh": "检查点 10、15、…、50 的当前 HybrIK 到 5 步前老师在选中遮挡关节上的平均四元数角距（°）。",
          "en": "Mean quaternion angular distance (°) at checkpoints 10, 15, …, 50 from current HybrIK to the teacher five steps earlier on selected occluded joints.",
          "de": "Mittlerer Quaternionen-Winkelabstand (°) bei den Prüfpunkten 10, 15, …, 50 von der aktuellen HybrIK-Pose zum Lehrer fünf Schritte zuvor an ausgewählten verdeckten Gelenken.",
          "digits": 1,
          "better": "lower"
        },
        "spatial_visible_drop_pct": {
          "zh": "每条轨迹在 10 个引导步的可见项相对降幅中位数（%），再对各轨迹取均值。",
          "en": "Mean of the trajectory-level medians of the relative visible-term drop (%) across 10 guidance steps.",
          "de": "Mittelwert der Trajektorien-Mediane der relativen Abnahme (%) des sichtbaren Terms über zehn Guidance-Schritte.",
          "digits": 1,
          "better": "none"
        },
        "spatial_hidden_drop_pct": {
          "zh": "每条轨迹在 10 个引导步的遮挡项相对降幅中位数（%），再对各轨迹取均值。V3/V4 仅作诊断。",
          "en": "Mean of the trajectory-level medians of the relative occluded-term drop (%) across 10 guidance steps. Diagnostic only in V3/V4.",
          "de": "Mittelwert der Trajektorien-Mediane der relativen Abnahme (%) des verdeckten Terms über zehn Guidance-Schritte. Bei V3/V4 nur zur Diagnose.",
          "digits": 1,
          "better": "none"
        },
        "wall_minutes": {
          "zh": "平均运行分钟数，不含排队。B0 取自旧批次，其余组取自本批次，两批均在 ws1 运行。",
          "en": "Mean elapsed minutes excluding queuing. B0 comes from the earlier batch and the other groups come from this batch. Both batches ran on ws1.",
          "de": "Mittlere Laufzeit in Minuten ohne Warteschlange. B0 stammt aus dem früheren Batch, die übrigen Gruppen aus dem aktuellen Batch. Beide Batches liefen auf ws1.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {
        "closer_fraction": {
          "value": [
            0.06944444444444445,
            0.18055555555555555
          ],
          "source": {
            "zh": "旧方法 T1/T2（ws1_frozen_rerun_20261118_152243）",
            "en": "Historical T1/T2 (ws1_frozen_rerun_20261118_152243)",
            "de": "Frühere T1/T2 (ws1_frozen_rerun_20261118_152243)"
          }
        },
        "gap_to_previous_teacher_deg": {
          "value": [
            9.932616260316639,
            12.405183235804241
          ],
          "source": {
            "zh": "旧方法 T1/T2（ws1_frozen_rerun_20261118_152243）",
            "en": "Historical T1/T2 (ws1_frozen_rerun_20261118_152243)",
            "de": "Frühere T1/T2 (ws1_frozen_rerun_20261118_152243)"
          }
        },
        "final_mask_error_diag": {
          "value": [
            0.029543813260573298,
            0.0301257496949586
          ],
          "source": {
            "zh": "旧方法 T1/T2（ws1_frozen_rerun_20261118_152243）",
            "en": "Historical T1/T2 (ws1_frozen_rerun_20261118_152243)",
            "de": "Frühere T1/T2 (ws1_frozen_rerun_20261118_152243)"
          }
        }
      },
      "url": "20261119_split_spatial_ws1/index.html"
    },
    {
      "id": "20261119_split_spatial_ws2",
      "experiment": "20261119_split_spatial",
      "date": "2026-11-19",
      "status": "final",
      "title": {
        "zh": "ws2 · 拆分 Spatial 引导",
        "en": "ws2 · Split Spatial guidance",
        "de": "ws2 · Getrennte Spatial-Guidance"
      },
      "question": {
        "zh": "把框外保姿态与框内补肢体分开优化后，能否改善补图姿态？",
        "en": "How does separating visible-pose preservation from occluded-limb completion affect the generated pose?",
        "de": "Wie wirkt sich die getrennte Optimierung von sichtbarer Pose und verdeckter Extremität auf die erzeugte Pose aus?"
      },
      "conclusion": {
        "zh": "两台机器的 V3、V4（均带 Direct）都在遮挡框内生成了明显伪影。seed 100 的棒球（477320，V3）出现带字招牌和手套，网球（430225，V4）右下角多出一个人。ws1 的滑板（450790，seed 100，V3）还出现腿上的碎纹、红杯子和字母。 V1（无 Direct）的主要问题是肢体补全不自然，这几张图没有出现上述额外物体。seed 100 的棒球（477320）手臂拉成水平直线，和目标骨架一样僵硬。滑板（450790）被遮挡的腿基本没画出来，只留下模糊的痕迹。ws2 的女子网球（422536）补出的手臂偏红，补区底色发灰。 按 B0、V1、V3、V4 的顺序，第 100 步 HybrIK 到固定目标的平均夹角为 36.3°、15.4°、34.5°、24.0°，而 final_mask_error_diag 为 0.0431、0.0286、0.0307、0.0252（每组 n=6）。终图误差和到固定目标的角度只衡量关节位置或骨段方向，伪影不会被扣分。V1、V4 的较低数值只说明关节指标较好，整体图像质量仍要看图判断。 一种可能原因是 Spatial 每步沿归一化梯度方向更新，步长固定为 1/步号，与梯度的实际作用无关。多数引导步的可见项损失只下降约 0–0.5%，但框内 latent 仍走满当步的预定步长，可能扰动补图。 另一种可能原因是 Direct 沿 VAE 解码器和 HybrIK 的梯度改图，优先促使 HybrIK 读出目标姿态，生成真实肢体并不在该目标的直接约束里。 正在运行的 readout_occluded 实验将检验这两种推测，R1 只用遮挡 Spatial 项，D1 只用 Direct。",
        "en": "V3 and V4, both using Direct, produced conspicuous artifacts inside the mask on both machines. At seed 100, baseball (477320, V3) shows a sign with lettering and a glove, and tennis (430225, V4) shows an extra person at lower right. On ws1, skateboarding (450790, seed 100, V3) also shows fragmented textures on the leg, a red cup and stray letters. In V1, which uses Spatial alone, the examples show unnatural limb completion and are free of the extra objects described above. At seed 100, the baseball arm (477320) forms a stiff horizontal line that follows the target skeleton, and the occluded leg in skateboarding (450790) is barely rendered and looks blurred. On ws2, the reconstructed arm in women’s tennis (422536) is reddish and the filled background looks gray. In B0, V1, V3 and V4 order, the mean step-100 HybrIK angles to the fixed target were 36.3°, 15.4°, 34.5° and 24.0°, and final_mask_error_diag was 0.0431, 0.0286, 0.0307 and 0.0252 (n=6 per group). The final error and the fixed-target angles measure joint positions or bone directions alone and carry no penalty for artifacts. Lower scores for V1 and V4 indicate closer joint agreement on these measures. Overall image quality still requires visual inspection. One possibility is that Spatial perturbs the inpainting because it follows the normalized gradient direction with an RMS step size fixed at 1/step number, regardless of how much the update helps. The visible loss drops by only about 0–0.5% on most guidance steps, while the masked latent still takes the full scheduled step. A second possibility is that the gradient through the VAE decoder and HybrIK steers Direct toward image changes that make HybrIK report the target pose, even when those changes produce implausible anatomy. The ongoing readout_occluded experiment will test these two hypotheses. R1 uses only the occluded Spatial term and D1 uses only Direct.",
        "de": "V3 und V4 mit Direct erzeugten auf beiden Rechnern deutliche Artefakte im Maskenbereich. Bei Seed 100 erscheinen im Baseballbild (477320, V3) ein beschriftetes Schild und ein Handschuh und im Tennisbild (430225, V4) unten rechts eine zusätzliche Person. Auf ws1 zeigt das Skateboardbild (450790, Seed 100, V3) außerdem bruchstückhafte Texturen am Bein, einen roten Becher und einzelne Buchstaben. Bei V1 mit Spatial allein fällt in diesen Beispielen die unnatürliche Ergänzung der Gliedmaßen auf. Die genannten zusätzlichen Objekte fehlen. Bei Seed 100 folgt der Arm im Baseballbild (477320) dem Zielskelett als starre waagerechte Linie. Das verdeckte Bein im Skateboardbild (450790) ist kaum ausgearbeitet und wirkt verschwommen. Im Damentennisbild (422536) auf ws2 wirkt der ergänzte Arm rötlich und der ergänzte Hintergrund grau. Für B0, V1, V3 und V4 betrugen die mittleren HybrIK-Winkel zum festen Ziel bei Schritt 100 der Reihe nach 36.3°, 15.4°, 34.5° und 24.0°. Die Werte für final_mask_error_diag lagen bei 0.0431, 0.0286, 0.0307 und 0.0252 (n=6 je Gruppe). Endfehler und Zielwinkel erfassen nur Gelenkpositionen oder Knochenrichtungen. Artefakte gehen in diese Werte nicht ein. Die niedrigeren Werte für V1 und V4 zeigen eine bessere Übereinstimmung der Gelenke nach diesen Maßen. Die Beurteilung der gesamten Bildqualität erfordert weiterhin eine Sichtprüfung. Eine mögliche Ursache ist, dass Spatial die Ergänzung stört. Das Update folgt dem RMS-normalisierten Gradienten mit der festen Schrittweite 1/Schrittnummer, unabhängig davon, wie wirksam es ist. Der sichtbare Verlust sinkt bei den meisten Guidance-Schritten nur um etwa 0–0,5 %, während das Latent im Maskenbereich weiterhin um die volle vorgesehene Schrittweite verändert wird. Eine zweite mögliche Ursache ist, dass der Gradient durch den VAE-Decoder und HybrIK bei Direct Bildänderungen begünstigt, durch die HybrIK die Zielpose erkennt. Das kann auch bei unplausibler Anatomie gelingen. Der laufende Versuch readout_occluded prüft beide Hypothesen. R1 verwendet ausschließlich den verdeckten Spatial-Term, D1 ausschließlich Direct."
      },
      "result_dir": "1119/split_spatial_20261119_125641_ws2",
      "batch": "split_spatial_20261119_125641_ws2",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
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
            "zh": "原始 SDXL，姿态探测只记录。",
            "en": "Native SDXL with log-only pose probes.",
            "de": "Natives SDXL mit rein protokollierten Posenmessungen."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "metrics": {
            "hybrik_to_fixed_target_deg": 36.2917491569818,
            "openpose_to_fixed_target_deg": 37.83562467071671,
            "final_mask_error_diag": 0.04307007797274001,
            "closer_fraction": 0.15277777777777776,
            "gap_to_previous_teacher_deg": 13.71491751074791,
            "spatial_visible_drop_pct": null,
            "spatial_hidden_drop_pct": null,
            "wall_minutes": 5.082797623381248
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 7,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 0,
            "spatial_hidden_drop_pct": 0,
            "wall_minutes": 8
          }
        },
        {
          "id": "V1_split_l1",
          "short": "V1",
          "desc": {
            "zh": "固定目标，Spatial = 可见项 + 1×遮挡项，无 Direct。",
            "en": "Fixed target, Spatial = visible + 1× occluded, without Direct.",
            "de": "Festes Ziel, Spatial = sichtbar + 1× verdeckt, ohne Direct."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_125641_ws2",
          "metrics": {
            "hybrik_to_fixed_target_deg": 15.3545474600388,
            "openpose_to_fixed_target_deg": 23.659893969384797,
            "final_mask_error_diag": 0.02855321790320924,
            "closer_fraction": 0.19444444444444442,
            "gap_to_previous_teacher_deg": 14.984065767791536,
            "spatial_visible_drop_pct": 0.018800605272862453,
            "spatial_hidden_drop_pct": 3.1800850122212014,
            "wall_minutes": 7.314379469368761
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "V3_direct_front_fullvis",
          "short": "V3",
          "desc": {
            "zh": "全框外可见 Spatial + Direct，每个引导步重算老师。",
            "en": "Visible Spatial over the entire area outside the box + Direct with a teacher recomputed at every guidance step.",
            "de": "Sichtbares Spatial im gesamten Bereich außerhalb der Maske + Direct mit jeweils neu berechnetem Lehrer."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_125641_ws2",
          "metrics": {
            "hybrik_to_fixed_target_deg": 34.5405434809477,
            "openpose_to_fixed_target_deg": 24.346389651680116,
            "final_mask_error_diag": 0.03065268702698036,
            "closer_fraction": 0.2222222222222222,
            "gap_to_previous_teacher_deg": 15.466206047270033,
            "spatial_visible_drop_pct": 0.5193612508823449,
            "spatial_hidden_drop_pct": -0.7520470501403913,
            "wall_minutes": 9.37899220484376
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        },
        {
          "id": "V4_frozen_direct_fullvis",
          "short": "V4",
          "desc": {
            "zh": "全框外可见 Spatial + Direct，第 20 步冻结老师。",
            "en": "Visible Spatial over the entire area outside the box + Direct with the teacher frozen at step 20.",
            "de": "Sichtbares Spatial im gesamten Bereich außerhalb der Maske + Direct mit bei Schritt 20 eingefrorenem Lehrer."
          },
          "n": 8,
          "source_batch": "split_spatial_20261119_125641_ws2",
          "metrics": {
            "hybrik_to_fixed_target_deg": 23.95252971366779,
            "openpose_to_fixed_target_deg": 19.62845529366138,
            "final_mask_error_diag": 0.02516963142058255,
            "closer_fraction": 0.027777777777777776,
            "gap_to_previous_teacher_deg": 13.22703602578905,
            "spatial_visible_drop_pct": 0.5174046440255771,
            "spatial_hidden_drop_pct": -1.497038287667159,
            "wall_minutes": 9.172591237450007
          },
          "metric_n": {
            "hybrik_to_fixed_target_deg": 8,
            "openpose_to_fixed_target_deg": 8,
            "final_mask_error_diag": 6,
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "spatial_visible_drop_pct": 8,
            "spatial_hidden_drop_pct": 8,
            "wall_minutes": 8
          }
        }
      ],
      "metric_defs": {
        "hybrik_to_fixed_target_deg": {
          "zh": "第 100 步 HybrIK 二维遮挡骨段方向到固定目标方向的平均夹角（°）。",
          "en": "Mean angle (°) between projected HybrIK occluded bone directions at step 100 and the fixed target.",
          "de": "Mittlerer Winkel (°) zwischen projizierten Richtungen verdeckter HybrIK-Knochen bei Schritt 100 und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "openpose_to_fixed_target_deg": {
          "zh": "最终图的 OpenPose 二维遮挡骨段方向到固定目标方向的平均夹角（°）。",
          "en": "Mean angle (°) between OpenPose occluded bone directions in the final image and the fixed target.",
          "de": "Mittlerer Winkel (°) zwischen verdeckten OpenPose-Knochenrichtungen im Endbild und dem festen Ziel.",
          "digits": 1,
          "better": "lower"
        },
        "final_mask_error_diag": {
          "zh": "遮挡框内匹配关节的终图 OpenPose 到原图骨架平均距离，除以图像对角线。ann_430225 无原图骨架，每组 n=6。",
          "en": "Mean distance from final-image OpenPose joints matched inside the box to the original-image skeleton, divided by image diagonal. No original skeleton for ann_430225, n=6 per group.",
          "de": "Mittlerer Abstand zugeordneter OpenPose-Gelenke im Endbild innerhalb der Maske zum Originalbildskelett, geteilt durch die Bilddiagonale. Für ann_430225 fehlt das Originalbildskelett, n=6 je Gruppe.",
          "digits": 4,
          "better": "lower"
        },
        "closer_fraction": {
          "zh": "检查点 10、15、…、50 中，当前 HybrIK 比 5 步前的 HybrIK 更接近前一检查点老师姿态的比例，按选中的遮挡关节计算。",
          "en": "At checkpoints 10, 15, …, 50, the fraction where current HybrIK is closer than HybrIK five steps earlier to the previous checkpoint’s teacher, on the selected occluded joints.",
          "de": "Anteil der Prüfpunkte 10, 15, …, 50, an denen die aktuelle HybrIK-Pose dem Lehrer des vorherigen Prüfpunkts näher ist als die HybrIK-Pose fünf Schritte zuvor, für die ausgewählten verdeckten Gelenke.",
          "digits": 3,
          "better": "higher"
        },
        "gap_to_previous_teacher_deg": {
          "zh": "检查点 10、15、…、50 的当前 HybrIK 到 5 步前老师在选中遮挡关节上的平均四元数角距（°）。",
          "en": "Mean quaternion angular distance (°) at checkpoints 10, 15, …, 50 from current HybrIK to the teacher five steps earlier on selected occluded joints.",
          "de": "Mittlerer Quaternionen-Winkelabstand (°) bei den Prüfpunkten 10, 15, …, 50 von der aktuellen HybrIK-Pose zum Lehrer fünf Schritte zuvor an ausgewählten verdeckten Gelenken.",
          "digits": 1,
          "better": "lower"
        },
        "spatial_visible_drop_pct": {
          "zh": "每条轨迹在 10 个引导步的可见项相对降幅中位数（%），再对各轨迹取均值。",
          "en": "Mean of the trajectory-level medians of the relative visible-term drop (%) across 10 guidance steps.",
          "de": "Mittelwert der Trajektorien-Mediane der relativen Abnahme (%) des sichtbaren Terms über zehn Guidance-Schritte.",
          "digits": 1,
          "better": "none"
        },
        "spatial_hidden_drop_pct": {
          "zh": "每条轨迹在 10 个引导步的遮挡项相对降幅中位数（%），再对各轨迹取均值。V3/V4 仅作诊断。",
          "en": "Mean of the trajectory-level medians of the relative occluded-term drop (%) across 10 guidance steps. Diagnostic only in V3/V4.",
          "de": "Mittelwert der Trajektorien-Mediane der relativen Abnahme (%) des verdeckten Terms über zehn Guidance-Schritte. Bei V3/V4 nur zur Diagnose.",
          "digits": 1,
          "better": "none"
        },
        "wall_minutes": {
          "zh": "平均运行分钟数，不含排队。B0 取自旧 ws1 批次，显卡不同，分钟数不可跨机构成对照。",
          "en": "Mean elapsed minutes excluding queuing. B0 comes from the earlier ws1 batch. Different GPUs preclude a cross-machine time comparison.",
          "de": "Mittlere Laufzeit in Minuten ohne Warteschlange. B0 stammt aus dem früheren ws1-Batch. Unterschiedliche GPUs schließen einen Laufzeitvergleich zwischen Rechnern aus.",
          "digits": 1,
          "better": "none"
        }
      },
      "references": {
        "closer_fraction": {
          "value": [
            0.06944444444444445,
            0.18055555555555558
          ],
          "source": {
            "zh": "旧方法 T1/T2（frozen_teacher_20261118_0225）",
            "en": "Historical T1/T2 (frozen_teacher_20261118_0225)",
            "de": "Frühere T1/T2 (frozen_teacher_20261118_0225)"
          }
        },
        "gap_to_previous_teacher_deg": {
          "value": [
            9.937805440690783,
            12.37134372525745
          ],
          "source": {
            "zh": "旧方法 T1/T2（frozen_teacher_20261118_0225）",
            "en": "Historical T1/T2 (frozen_teacher_20261118_0225)",
            "de": "Frühere T1/T2 (frozen_teacher_20261118_0225)"
          }
        },
        "final_mask_error_diag": {
          "value": [
            0.026958681211859098,
            0.030151489333495984
          ],
          "source": {
            "zh": "旧方法 T1/T2（frozen_teacher_20261118_0225）",
            "en": "Historical T1/T2 (frozen_teacher_20261118_0225)",
            "de": "Frühere T1/T2 (frozen_teacher_20261118_0225)"
          }
        }
      },
      "url": "20261119_split_spatial_ws2/index.html"
    },
    {
      "id": "20261118_frozen_teacher",
      "experiment": "20261118_frozen_teacher",
      "date": "2026-11-18",
      "status": "final",
      "title": {
        "zh": "冻结老师：Direct 与二维 Spatial",
        "en": "Frozen teacher: Direct versus 2D Spatial",
        "de": "Eingefrorener Lehrer: Direct und 2D-Spatial"
      },
      "question": {
        "zh": "固定第20步老师后，Direct 或整图 Spatial 能跟上目标吗？",
        "en": "Can Direct or full-image Spatial track a teacher frozen at step 20?",
        "de": "Können Direct oder ganzflächiges Spatial einem bei Schritt 20 eingefrorenen Lehrer folgen?"
      },
      "conclusion": {
        "zh": "B0 / T1 / T2 / T3：第100步冻结角距中位数 26.8 / 23.3 / 17.1 / 24.5°；二维目标角距中位数 46.8 / 59.0 / 69.5 / 16.9°。closer 均值 0.153 / 0.181 / 0.069 / 0.333；finalErr 均值 0.0431 / 0.0302 / 0.0270 / 0.0373（n=6/组）。T2 的三维跟踪最好，T3 的二维方向最接近目标；均未整体追上第20步冻结姿态。",
        "en": "B0 / T1 / T2 / T3: step-100 frozen-distance medians 26.8 / 23.3 / 17.1 / 24.5°; 2D-target medians 46.8 / 59.0 / 69.5 / 16.9°. Mean closer 0.153 / 0.181 / 0.069 / 0.333; mean finalErr 0.0431 / 0.0302 / 0.0270 / 0.0373 (n=6/group). T2 tracks the 3D target best; T3 is closest in 2D direction; neither tracks the frozen step-20 pose overall.",
        "de": "B0 / T1 / T2 / T3: Mediane bei Schritt 100 zum eingefrorenen Lehrer 26.8 / 23.3 / 17.1 / 24.5°; zum 2D-Ziel 46.8 / 59.0 / 69.5 / 16.9°. closer-Mittelwerte 0.153 / 0.181 / 0.069 / 0.333; finalErr-Mittelwerte 0.0431 / 0.0302 / 0.0270 / 0.0373 (n=6/Gruppe). T2 folgt dem 3D-Ziel am besten, T3 der 2D-Richtung; insgesamt wird die eingefrorene Pose aus Schritt 20 nicht erreicht."
      },
      "result_dir": "1118/frozen_teacher_20261118_0225",
      "batch": "frozen_teacher_20261118_0225",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "closer_fraction": {
          "zh": "s=10、15、…、50 的 9 次比较中，当前 HybrIK 比上次 HybrIK 更接近上次老师的比例；仅遮挡肢体旋转关节。",
          "en": "Fraction of 9 comparisons at s=10, 15, …, 50 in which the current HybrIK pose is closer to the previous teacher than the previous HybrIK pose; occluded-limb rotational joints only.",
          "de": "Anteil von 9 Vergleichen bei s=10, 15, …, 50, in denen die aktuelle HybrIK-Pose näher am vorherigen teacher liegt als die vorherige HybrIK-Pose; nur Rotationsgelenke der verdeckten Extremität.",
          "better": "higher",
          "digits": 3
        },
        "final_mask_error_diag": {
          "zh": "最终遮挡区匹配关节到原图 OpenPose 参考的平均距离 / 图像对角线；0.03 即 3%。网球无参考。",
          "en": "Mean distance of matched occluded joints in the final image to the original-image OpenPose reference, divided by image diagonal; 0.03 means 3%. No tennis reference is available.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke im Endbild zur OpenPose-Referenz des Originalbilds, geteilt durch die Bilddiagonale; 0.03 entspricht 3%. Für Tennis fehlt die Referenz.",
          "better": "lower",
          "digits": 4
        },
        "dist_to_frozen_deg_55": {
          "zh": "第55步 HybrIK 到本轨迹第20步冻结 q̄ 的遮挡肢体平均四元数角距（°）；关节集合固定于第20步。",
          "en": "Mean masked-limb quaternion distance (°) from HybrIK at step 55 to this trajectory’s frozen step-20 q̄; joint set fixed at step 20.",
          "de": "Mittlerer Quaternionen-Winkelabstand (°) der verdeckten Extremität von HybrIK bei Schritt 55 zum bei Schritt 20 eingefrorenen q̄ dieser Trajektorie; Gelenkmenge bei Schritt 20 festgelegt.",
          "better": "lower",
          "digits": 1
        },
        "dist_to_frozen_deg_100": {
          "zh": "第100步 HybrIK 到本轨迹第20步冻结 q̄ 的遮挡肢体平均四元数角距（°）；关节集合固定于第20步。",
          "en": "Mean masked-limb quaternion distance (°) from HybrIK at step 100 to this trajectory’s frozen step-20 q̄; joint set fixed at step 20.",
          "de": "Mittlerer Quaternionen-Winkelabstand (°) der verdeckten Extremität von HybrIK bei Schritt 100 zum bei Schritt 20 eingefrorenen q̄ dieser Trajektorie; Gelenkmenge bei Schritt 20 festgelegt.",
          "better": "lower",
          "digits": 1
        },
        "openpose_to_target_deg_100": {
          "zh": "第100步 OpenPose 遮挡骨段方向到本轨迹第20步固定二维目标方向的平均夹角；不是到后续重构目标的角距。",
          "en": "Mean angle of masked OpenPose bone directions at step 100 to this trajectory’s fixed step-20 2D target directions, not to later reconstructed targets.",
          "de": "Mittlerer Richtungswinkel verdeckter OpenPose-Knochen bei Schritt 100 zum festen 2D-Ziel aus Schritt 20 dieser Trajektorie, nicht zu später rekonstruierten Zielen.",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "desc": {
            "zh": "原始 SDXL；不改 latent。",
            "en": "Native SDXL; no latent guidance.",
            "de": "Natives SDXL ohne Latent-Guidance."
          },
          "n": 8,
          "source_batch": "washout_20261117_1558",
          "source_tag": "B0_sdxl_baseline",
          "metrics": {
            "dist_to_frozen_deg_55": 23.795981884002686,
            "dist_to_frozen_deg_100": 27.16970956325531,
            "openpose_to_target_deg_100": 32.673033751405704,
            "closer_fraction": 0.15277777777777776,
            "final_mask_error_diag": 0.04307007797274001
          },
          "metric_n": {
            "dist_to_frozen_deg_55": 8,
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 7,
            "closer_fraction": 8,
            "final_mask_error_diag": 6
          }
        },
        {
          "id": "T1_moving_direct",
          "short": "T1",
          "desc": {
            "zh": "每次重算老师；可见 Spatial + Direct。",
            "en": "Recomputed teacher; visible Spatial + Direct.",
            "de": "Neu berechneter Lehrer; sichtbares Spatial + Direct."
          },
          "n": 8,
          "source_batch": "washout_20261117_1558",
          "source_tag": "W1_direct_every5",
          "metrics": {
            "dist_to_frozen_deg_55": 25.025864005088806,
            "dist_to_frozen_deg_100": 27.158947825431824,
            "openpose_to_target_deg_100": 63.251902225672815,
            "closer_fraction": 0.18055555555555555,
            "final_mask_error_diag": 0.030151489333495984
          },
          "metric_n": {
            "dist_to_frozen_deg_55": 8,
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6
          }
        },
        {
          "id": "T2_frozen_direct",
          "short": "T2",
          "desc": {
            "zh": "第20步冻结老师；可见 Spatial + Direct。",
            "en": "Teacher frozen at step 20; visible Spatial + Direct.",
            "de": "Lehrer ab Schritt 20 eingefroren; sichtbares Spatial + Direct."
          },
          "n": 8,
          "source_batch": "frozen_teacher_20261118_0225",
          "source_tag": "T2_frozen_direct",
          "metrics": {
            "dist_to_frozen_deg_55": 21.675652891397476,
            "dist_to_frozen_deg_100": 22.944372951984406,
            "openpose_to_target_deg_100": 61.54180472251621,
            "closer_fraction": 0.06944444444444445,
            "final_mask_error_diag": 0.026958681211859098
          },
          "metric_n": {
            "dist_to_frozen_deg_55": 8,
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6
          }
        },
        {
          "id": "T3_frozen_openpose_spatial",
          "short": "T3",
          "desc": {
            "zh": "第20步起：OpenPose + 冻结老师转角，整图 Spatial。",
            "en": "From step 20: OpenPose + frozen-teacher turns, full-image Spatial.",
            "de": "Ab Schritt 20: OpenPose + Drehwinkel des eingefrorenen Lehrers, ganzes Bild mit Spatial."
          },
          "n": 8,
          "source_batch": "frozen_teacher_20261118_0225",
          "source_tag": "T3_frozen_openpose_spatial",
          "metrics": {
            "dist_to_frozen_deg_55": 27.15800040960312,
            "dist_to_frozen_deg_100": 25.946889877319336,
            "openpose_to_target_deg_100": 43.64046987360253,
            "closer_fraction": 0.3333333333333333,
            "final_mask_error_diag": 0.03733354336874052
          },
          "metric_n": {
            "dist_to_frozen_deg_55": 8,
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6
          }
        }
      ],
      "url": "20261118_frozen_teacher/index.html"
    },
    {
      "id": "20261118_ws1_frozen_rerun",
      "experiment": "20261118_ws1_frozen_rerun",
      "date": "2026-11-18",
      "status": "final",
      "title": {
        "zh": "ws1 冻结老师重跑：双机对照",
        "en": "Frozen-teacher rerun on ws1: machine comparison",
        "de": "Frozen-Teacher-Wiederholung auf ws1: Rechnervergleich"
      },
      "question": {
        "zh": "四组全部重跑后，冻结老师结果在两台机器上一致吗？",
        "en": "Do frozen-teacher results agree across machines when all four groups are rerun?",
        "de": "Stimmen die Frozen-Teacher-Ergebnisse nach einem neuen Lauf aller vier Gruppen zwischen den Rechnern überein?"
      },
      "conclusion": {
        "zh": "B0 的质量指标在报告精度下两机相同（第100步三维角距 26.8°、二维角距 46.8°、closer 0.153、finalErr 0.0431），耗时单列。 T2 在两机均为三维最好、最终误差最低：三维角距中位数 ws1 / ws2 = 18.0° / 17.1°，finalErr 均值 = 0.0295 / 0.0270（n=6/组）。 T3 的二维角距优于 B0 的 46.8°，但 ws1 为 30.2°、ws2 为 16.9°，跨机器不稳定。 按实验日志的诊断，T3 从第20步才启用整图 Spatial、各引导步重读 OpenPose，老师转角 Δθ 仅约 5°（ws1 中位数 4.8°），每次 Spatial 损失仅下降约 1%，再叠加网球 OpenPose 认错人，导致它未稳定跟上冻结目标。",
        "en": "B0 quality metrics agree at report precision on both machines (step-100 3D distance 26.8°, 2D distance 46.8°, closer 0.153, finalErr 0.0431); runtime is reported separately. T2 has the best 3D result and lowest final error on both machines: ws1 / ws2 3D-distance medians 18.0° / 17.1°, mean finalErr 0.0295 / 0.0270 (n=6/group). T3 improves on B0’s 46.8° 2D distance, but reaches 30.2° on ws1 versus 16.9° on ws2, indicating instability across machines. The experiment log attributes T3’s failure to starting full-image Spatial only at step 20, rereading OpenPose at each guidance step, teacher turns Δθ of only about 5° (ws1 median 4.8°), roughly 1% Spatial-loss reduction per update, and wrong-person OpenPose selection in tennis.",
        "de": "Die B0-Qualitätskennzahlen stimmen auf beiden Rechnern in Berichtsgenauigkeit überein (3D-Abstand bei Schritt 100: 26.8°, 2D: 46.8°, closer: 0.153, finalErr: 0.0431); die Laufzeit steht separat. T2 erzielt auf beiden Rechnern das beste 3D-Ergebnis und den geringsten Endfehler: 3D-Mediane ws1 / ws2 = 18.0° / 17.1°, mittlerer finalErr = 0.0295 / 0.0270 (n=6/Gruppe). T3 verbessert den 2D-Abstand gegenüber B0 mit 46.8°, erreicht auf ws1 aber 30.2° und auf ws2 16.9° und ist damit rechnerübergreifend instabil. Das Versuchsprotokoll führt das Scheitern von T3 auf den Beginn des ganzflächigen Spatial erst bei Schritt 20, erneutes OpenPose bei jedem Guidance-Schritt, Lehrer-Drehwinkel Δθ von nur etwa 5° (ws1-Median 4.8°), etwa 1% Spatial-Verlustsenkung je Update und die falsche Personenzuordnung bei Tennis zurück."
      },
      "result_dir": "1118/ws1_frozen_rerun_20261118_152243",
      "batch": "ws1_frozen_rerun_20261118_152243",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
      ],
      "seeds": [
        100,
        101
      ],
      "metric_defs": {
        "closer_fraction": {
          "zh": "s=10、15、…、50 的 9 次比较中，当前 HybrIK 比上次 HybrIK 更接近上次老师的比例；仅遮挡肢体旋转关节。",
          "en": "Fraction of 9 comparisons at s=10, 15, …, 50 in which the current HybrIK pose is closer to the previous teacher than the previous HybrIK pose; occluded-limb rotational joints only.",
          "de": "Anteil von 9 Vergleichen bei s=10, 15, …, 50, in denen die aktuelle HybrIK-Pose näher am vorherigen teacher liegt als die vorherige HybrIK-Pose; nur Rotationsgelenke der verdeckten Extremität.",
          "better": "higher",
          "digits": 3
        },
        "final_mask_error_diag": {
          "zh": "最终遮挡区匹配关节到原图 OpenPose 参考的平均距离 / 图像对角线；0.03 即 3%。网球无参考。",
          "en": "Mean distance of matched occluded joints in the final image to the original-image OpenPose reference, divided by image diagonal; 0.03 means 3%. No tennis reference is available.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke im Endbild zur OpenPose-Referenz des Originalbilds, geteilt durch die Bilddiagonale; 0.03 entspricht 3%. Für Tennis fehlt die Referenz.",
          "better": "lower",
          "digits": 4
        },
        "dist_to_frozen_deg_100": {
          "zh": "第100步 HybrIK 到本轨迹第20步冻结 q̄ 的遮挡肢体平均四元数角距（°）；关节集合固定于第20步。",
          "en": "Mean masked-limb quaternion distance (°) from HybrIK at step 100 to this trajectory’s frozen step-20 q̄; joint set fixed at step 20.",
          "de": "Mittlerer Quaternionen-Winkelabstand (°) der verdeckten Extremität von HybrIK bei Schritt 100 zum bei Schritt 20 eingefrorenen q̄ dieser Trajektorie; Gelenkmenge bei Schritt 20 festgelegt.",
          "better": "lower",
          "digits": 1
        },
        "wall_minutes": {
          "zh": "每条轨迹的实际运行分钟数，取八条轨迹等权均值；不含排队，不能视为受控硬件测速。",
          "en": "Mean elapsed minutes over eight equally weighted trajectories; excludes queuing and is not a controlled hardware benchmark.",
          "de": "Mittlere Laufzeit in Minuten über acht gleich gewichtete Trajektorien; ohne Wartezeit, kein kontrollierter Hardware-Benchmark.",
          "better": "lower",
          "digits": 1
        },
        "openpose_to_target_deg_100": {
          "zh": "第100步 OpenPose 遮挡骨段方向到本轨迹第20步固定二维目标方向的平均夹角；不是到后续重构目标的角距。",
          "en": "Mean angle of masked OpenPose bone directions at step 100 to this trajectory’s fixed step-20 2D target directions, not to later reconstructed targets.",
          "de": "Mittlerer Richtungswinkel verdeckter OpenPose-Knochen bei Schritt 100 zum festen 2D-Ziel aus Schritt 20 dieser Trajektorie, nicht zu später rekonstruierten Zielen.",
          "better": "lower",
          "digits": 1
        }
      },
      "references": {},
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "desc": {
            "zh": "原始 SDXL；不改 latent。",
            "en": "Native SDXL; no latent guidance.",
            "de": "Natives SDXL ohne Latent-Guidance."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "source_tag": "B0_sdxl_baseline",
          "metrics": {
            "dist_to_frozen_deg_100": 27.171127021312714,
            "openpose_to_target_deg_100": 32.809265952181214,
            "closer_fraction": 0.15277777777777776,
            "final_mask_error_diag": 0.04307007797274001,
            "wall_minutes": 5.082797623381247
          },
          "metric_n": {
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 7,
            "closer_fraction": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "T1_moving_direct",
          "short": "T1",
          "desc": {
            "zh": "每次重算老师；可见 Spatial + Direct。",
            "en": "Recomputed teacher; visible Spatial + Direct.",
            "de": "Neu berechneter Lehrer; sichtbares Spatial + Direct."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "source_tag": "T1_moving_direct",
          "metrics": {
            "dist_to_frozen_deg_100": 26.977488219738007,
            "openpose_to_target_deg_100": 63.49297906324197,
            "closer_fraction": 0.18055555555555555,
            "final_mask_error_diag": 0.0301257496949586,
            "wall_minutes": 6.201669422541697
          },
          "metric_n": {
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "T2_frozen_direct",
          "short": "T2",
          "desc": {
            "zh": "第20步冻结老师；可见 Spatial + Direct。",
            "en": "Teacher frozen at step 20; visible Spatial + Direct.",
            "de": "Lehrer ab Schritt 20 eingefroren; sichtbares Spatial + Direct."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "source_tag": "T2_frozen_direct",
          "metrics": {
            "dist_to_frozen_deg_100": 26.048296689987183,
            "openpose_to_target_deg_100": 53.76878532102529,
            "closer_fraction": 0.06944444444444445,
            "final_mask_error_diag": 0.029543813260573298,
            "wall_minutes": 5.805590969277031
          },
          "metric_n": {
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "T3_frozen_openpose_spatial",
          "short": "T3",
          "desc": {
            "zh": "第20步起：OpenPose + 冻结老师转角，整图 Spatial。",
            "en": "From step 20: OpenPose + frozen-teacher turns, full-image Spatial.",
            "de": "Ab Schritt 20: OpenPose + Drehwinkel des eingefrorenen Lehrers, ganzes Bild mit Spatial."
          },
          "n": 8,
          "source_batch": "ws1_frozen_rerun_20261118_152243",
          "source_tag": "T3_frozen_openpose_spatial",
          "metrics": {
            "dist_to_frozen_deg_100": 25.923952221870422,
            "openpose_to_target_deg_100": 47.42352866937004,
            "closer_fraction": 0.3333333333333333,
            "final_mask_error_diag": 0.03866760808230879,
            "wall_minutes": 5.413876775833341
          },
          "metric_n": {
            "dist_to_frozen_deg_100": 8,
            "openpose_to_target_deg_100": 8,
            "closer_fraction": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        }
      ],
      "comparison": {
        "source_batch": "frozen_teacher_20261118_0225",
        "reused_batch": "washout_20261117_1558",
        "aggregation": "Angles: step-100 medians; other fields: trajectory means.",
        "groups": {
          "B0_sdxl_baseline": {
            "dist_to_frozen_deg_100": {
              "ws1": 26.767252922058105,
              "ws2": 26.767237663269043,
              "n1": 8,
              "n2": 8
            },
            "openpose_to_target_deg_100": {
              "ws1": 46.82018330843844,
              "ws2": 46.8202937555541,
              "n1": 7,
              "n2": 7
            },
            "closer_fraction": {
              "ws1": 0.15277777777777776,
              "ws2": 0.15277777777777776,
              "n1": 8,
              "n2": 8
            },
            "final_mask_error_diag": {
              "ws1": 0.04307007797274001,
              "ws2": 0.04307007797274001,
              "n1": 6,
              "n2": 6
            },
            "wall_minutes": {
              "ws1": 5.082797623381247,
              "ws2": 6.399786102093731,
              "n1": 8,
              "n2": 8
            }
          },
          "T1_moving_direct": {
            "dist_to_frozen_deg_100": {
              "ws1": 21.0239200592041,
              "ws2": 23.326135635375977,
              "n1": 8,
              "n2": 8
            },
            "openpose_to_target_deg_100": {
              "ws1": 58.75092981142413,
              "ws2": 58.95084143377727,
              "n1": 8,
              "n2": 8
            },
            "closer_fraction": {
              "ws1": 0.18055555555555555,
              "ws2": 0.18055555555555555,
              "n1": 8,
              "n2": 8
            },
            "final_mask_error_diag": {
              "ws1": 0.0301257496949586,
              "ws2": 0.030151489333495984,
              "n1": 6,
              "n2": 6
            },
            "wall_minutes": {
              "ws1": 6.201669422541697,
              "ws2": 11.384809235800017,
              "n1": 8,
              "n2": 8
            }
          },
          "T2_frozen_direct": {
            "dist_to_frozen_deg_100": {
              "ws1": 18.022602558135986,
              "ws2": 17.08307933807373,
              "n1": 8,
              "n2": 8
            },
            "openpose_to_target_deg_100": {
              "ws1": 68.13032146539697,
              "ws2": 69.4678170774251,
              "n1": 8,
              "n2": 8
            },
            "closer_fraction": {
              "ws1": 0.06944444444444445,
              "ws2": 0.06944444444444445,
              "n1": 8,
              "n2": 8
            },
            "final_mask_error_diag": {
              "ws1": 0.029543813260573298,
              "ws2": 0.026958681211859098,
              "n1": 6,
              "n2": 6
            },
            "wall_minutes": {
              "ws1": 5.805590969277031,
              "ws2": 8.422198098089545,
              "n1": 8,
              "n2": 8
            }
          },
          "T3_frozen_openpose_spatial": {
            "dist_to_frozen_deg_100": {
              "ws1": 23.331900596618652,
              "ws2": 24.502516746520996,
              "n1": 8,
              "n2": 8
            },
            "openpose_to_target_deg_100": {
              "ws1": 30.18935831519065,
              "ws2": 16.931316530372182,
              "n1": 8,
              "n2": 8
            },
            "closer_fraction": {
              "ws1": 0.3333333333333333,
              "ws2": 0.3333333333333333,
              "n1": 8,
              "n2": 8
            },
            "final_mask_error_diag": {
              "ws1": 0.03866760808230879,
              "ws2": 0.03733354336874052,
              "n1": 6,
              "n2": 6
            },
            "wall_minutes": {
              "ws1": 5.413876775833341,
              "ws2": 7.926406612002089,
              "n1": 8,
              "n2": 8
            }
          }
        }
      },
      "url": "20261118_ws1_frozen_rerun/index.html"
    },
    {
      "id": "20261116_dose_study_final",
      "experiment": "20261116_dose_study",
      "date": "2026-11-17",
      "status": "final",
      "title": {
        "zh": "Direct NRDF 剂量实验 · 最终报告",
        "en": "Direct NRDF dose study · Final report",
        "de": "Direct NRDF: Dosisstudie · Abschlussbericht"
      },
      "question": {
        "zh": "加大 Direct 剂量，姿态是否更接近老师？",
        "en": "Does a higher Direct dose bring poses closer to the teacher?",
        "de": "Führt eine höhere Direct-Dosis zu Posen näher am teacher?"
      },
      "conclusion": {
        "zh": "C1→C2a 的 closer 上升，但 gap 与 finalErr 增大；C2b 的 closer 回落。C3 的 Direct 降幅更大，但 gap 与 finalErr 均高于 C1。C4 没有在三项指标上全面优于 Direct。",
        "en": "C1→C2a raises closer but also gap and finalErr; closer falls in C2b. C3 increases Direct loss reduction, while gap and finalErr exceed C1. C4 does not outperform Direct across all three metrics.",
        "de": "C1→C2a erhöht closer, aber auch gap und finalErr; bei C2b fällt closer. C3 steigert die Direct-Verlustsenkung, während gap und finalErr über C1 liegen. C4 übertrifft Direct nicht in allen drei Kennzahlen."
      },
      "result_dir": "1117/dose_study_20261116_1340_final",
      "batch": "dose_study_20261116_1340",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
      ],
      "seeds": [
        100,
        101
      ],
      "references": {
        "closer_fraction": {
          "value": [
            0.14,
            0.16
          ],
          "source": {
            "zh": "固定骨长批次",
            "en": "fixed bone-length batch",
            "de": "Batch mit festen Knochenlängen"
          }
        },
        "openpose_turn_10_100": {
          "value": 50,
          "source": {
            "zh": "固定骨长批次",
            "en": "fixed bone-length batch",
            "de": "Batch mit festen Knochenlängen"
          }
        }
      },
      "metric_defs": {
        "closer_fraction": {
          "zh": "s=10、15、…、50 的 9 次比较中，当前 HybrIK 比上次 HybrIK 更接近上次老师的比例；仅遮挡肢体旋转关节。",
          "en": "Fraction of 9 comparisons at s=10, 15, …, 50 in which the current HybrIK pose is closer to the previous teacher than the previous HybrIK pose; occluded-limb rotational joints only.",
          "de": "Anteil von 9 Vergleichen bei s=10, 15, …, 50, in denen die aktuelle HybrIK-Pose näher am vorherigen teacher liegt als die vorherige HybrIK-Pose; nur Rotationsgelenke der verdeckten Extremität.",
          "better": "higher",
          "digits": 3
        },
        "gap_to_previous_teacher_deg": {
          "zh": "当前 HybrIK 到上次老师的平均旋转角差（°），使用同样的 9 次比较。",
          "en": "Mean rotational angular distance (°) from the current HybrIK pose to the previous teacher, over the same 9 comparisons.",
          "de": "Mittlerer Rotationswinkelabstand (°) der aktuellen HybrIK-Pose zum vorherigen teacher über dieselben 9 Vergleiche.",
          "better": "lower",
          "digits": 1
        },
        "teacher_correction_deg": {
          "zh": "同一步 HybrIK 到新老师的旋转角差均值；C0/C1/C3 记录 10 步，C2a/C4 46 步，C2b 50 步。",
          "en": "Mean rotational distance from HybrIK to the new teacher at the same step: 10 recorded steps for C0/C1/C3, 46 for C2a/C4, and 50 for C2b.",
          "de": "Mittlerer Rotationsabstand von HybrIK zum neuen teacher im selben Schritt: 10 protokollierte Schritte bei C0/C1/C3, 46 bei C2a/C4 und 50 bei C2b.",
          "better": "none",
          "digits": 1
        },
        "openpose_turn_10_100": {
          "zh": "所选骨段在第 10 与第 100 步的 OpenPose 2D 方向夹角，范围 0–180°；描述后期转动，不等价于准确度。",
          "en": "OpenPose 2D angle between selected bone directions at steps 10 and 100, in [0,180°]. It describes late motion, not accuracy.",
          "de": "OpenPose-2D-Winkel zwischen ausgewählten Knochensegmenten bei Schritt 10 und 100, in [0,180°]. Beschreibt späte Bewegung, nicht Genauigkeit.",
          "better": "none",
          "digits": 1
        },
        "direct_drop_pct_median": {
          "zh": "轨迹内 Direct 更新降幅 100×(1−loss_after/loss_before) 的中位数，再跨轨迹取均值；固定老师的四元数跟踪损失。",
          "en": "Within-trajectory median of 100×(1−loss_after/loss_before) over Direct updates, then averaged across trajectories; quaternion tracking loss against a fixed teacher.",
          "de": "Median von 100×(1−loss_after/loss_before) über Direct-Updates je Trajektorie, anschließend Mittelwert über Trajektorien; Quaternionen-Trackingverlust bei festem teacher.",
          "better": "higher",
          "digits": 1
        },
        "final_mask_error_diag": {
          "zh": "最终遮挡区匹配关节到原图 OpenPose 参考的平均距离 / 图像对角线；0.03 即 3%。网球无参考。",
          "en": "Mean distance of matched occluded joints in the final image to the original-image OpenPose reference, divided by image diagonal; 0.03 means 3%. No tennis reference is available.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke im Endbild zur OpenPose-Referenz des Originalbilds, geteilt durch die Bilddiagonale; 0.03 entspricht 3%. Für Tennis fehlt die Referenz.",
          "better": "lower",
          "digits": 4
        },
        "wall_minutes": {
          "zh": "成功轨迹生成分钟数；不含失败重试、排队和评估。",
          "en": "Generation time in minutes for the successful trajectory; excludes failed retries, queueing and evaluation.",
          "de": "Generierungsdauer der erfolgreichen Trajektorie in Minuten; ohne fehlgeschlagene Wiederholungen, Wartezeit und Bewertung.",
          "better": "lower",
          "digits": 1
        }
      },
      "groups": [
        {
          "id": "C0_visible_spatial",
          "short": "C0",
          "stage": "stage1",
          "desc": {
            "zh": "仅可见 Spatial；老师只记录 · 5, 10, …, 50 · Direct —",
            "en": "Visible Spatial only; teacher logged only · 5, 10, …, 50 · Direct —",
            "de": "Nur sichtbares Spatial; teacher wird nur protokolliert · 5, 10, …, 50 · Direct —"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.08333333333333333,
            "gap_to_previous_teacher_deg": 14.684345987108019,
            "teacher_correction_deg": 7.97169885635376,
            "openpose_turn_10_100": 95.67771841493038,
            "direct_drop_pct_median": null,
            "final_mask_error_diag": 0.029553632198555144,
            "wall_minutes": 4.641677739106429
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 6,
            "direct_drop_pct_median": 0,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C1_direct_every5",
          "short": "C1",
          "stage": "stage1",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 5, 10, …, 50 · Direct 1",
            "en": "Visible Spatial + Direct NRDF · 5, 10, …, 50 · Direct 1",
            "de": "Sichtbares Spatial + Direct NRDF · 5, 10, …, 50 · Direct 1"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.20833333333333334,
            "gap_to_previous_teacher_deg": 12.489732017119724,
            "teacher_correction_deg": 7.814809954166412,
            "openpose_turn_10_100": 88.62452969186322,
            "direct_drop_pct_median": 3.388735290215087,
            "final_mask_error_diag": 0.02845430357770123,
            "wall_minutes": 5.85666245923591
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 5,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C2a_direct_each_5to50",
          "short": "C2a",
          "stage": "stage1",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 5–50 每一步 · Direct 1",
            "en": "Visible Spatial + Direct NRDF · Every step, 5–50 · Direct 1",
            "de": "Sichtbares Spatial + Direct NRDF · Jeder Schritt, 5–50 · Direct 1"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.2638888888888889,
            "gap_to_previous_teacher_deg": 13.234121945169237,
            "teacher_correction_deg": 6.7714660741064865,
            "openpose_turn_10_100": 103.29501073511211,
            "direct_drop_pct_median": 3.0187288085829174,
            "final_mask_error_diag": 0.048552713318523066,
            "wall_minutes": 14.648758143594993
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 6,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C2b_direct_each_1to50",
          "short": "C2b",
          "stage": "stage2",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 1–50 每一步 · Direct 1",
            "en": "Visible Spatial + Direct NRDF · Every step, 1–50 · Direct 1",
            "de": "Sichtbares Spatial + Direct NRDF · Jeder Schritt, 1–50 · Direct 1"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.08333333333333333,
            "gap_to_previous_teacher_deg": 15.833969324827194,
            "teacher_correction_deg": 7.278545716404915,
            "openpose_turn_10_100": 46.84289579497424,
            "direct_drop_pct_median": 3.3314256375595788,
            "final_mask_error_diag": 0.0412164530234457,
            "wall_minutes": 13.771138310315049
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 5,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C3_direct_every5_inner4",
          "short": "C3",
          "stage": "stage2",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 5, 10, …, 50 · Direct 4",
            "en": "Visible Spatial + Direct NRDF · 5, 10, …, 50 · Direct 4",
            "de": "Sichtbares Spatial + Direct NRDF · 5, 10, …, 50 · Direct 4"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.1527777777777778,
            "gap_to_previous_teacher_deg": 12.700636989540524,
            "teacher_correction_deg": 7.67645092010498,
            "openpose_turn_10_100": 93.54011329589441,
            "direct_drop_pct_median": 10.306757096457146,
            "final_mask_error_diag": 0.02977281951341834,
            "wall_minutes": 9.468318069541903
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 5,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C4_nrdf2d_each_5to50",
          "short": "C4",
          "stage": "stage2",
          "desc": {
            "zh": "NRDF 老师投影到 2D，全身 Spatial 跟踪 · 5–50 每一步 · Direct —",
            "en": "NRDF teacher projected to 2D; full-body Spatial tracking · Every step, 5–50 · Direct —",
            "de": "NRDF-teacher nach 2D projiziert; Ganzkörper-Spatial-Tracking · Jeder Schritt, 5–50 · Direct —"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.1388888888888889,
            "gap_to_previous_teacher_deg": 17.38723736339145,
            "teacher_correction_deg": 7.724118178953294,
            "openpose_turn_10_100": 77.00617671165011,
            "direct_drop_pct_median": null,
            "final_mask_error_diag": 0.04000619960545588,
            "wall_minutes": 6.440546454968474
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 5,
            "direct_drop_pct_median": 0,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        }
      ],
      "url": "20261116_dose_study_final/index.html"
    },
    {
      "id": "20261116_dose_study_stage1",
      "experiment": "20261116_dose_study",
      "date": "2026-11-17",
      "status": "partial",
      "title": {
        "zh": "Direct NRDF 剂量实验 · 第一阶段",
        "en": "Direct NRDF dose study · Stage 1",
        "de": "Direct NRDF: Dosisstudie · Phase 1"
      },
      "question": {
        "zh": "加大 Direct 剂量，姿态是否更接近老师？",
        "en": "Does a higher Direct dose bring poses closer to the teacher?",
        "de": "Führt eine höhere Direct-Dosis zu Posen näher am teacher?"
      },
      "conclusion": {
        "zh": "C2a 的 closer 高于 C1，但 gap 未继续下降，最终误差增大；第一阶段无法区分梯度路径与目标限制。",
        "en": "C2a raises closer relative to C1, but gap does not fall further and final error increases. Stage 1 alone cannot distinguish gradient-path from target limitations.",
        "de": "C2a erhöht closer gegenüber C1, doch gap sinkt nicht weiter und der Endfehler steigt. Phase 1 allein trennt Grenzen des Gradientenpfads und des Ziels nicht."
      },
      "result_dir": "1117/dose_study_20261116_1340",
      "batch": "dose_study_20261116_1340",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
      ],
      "seeds": [
        100,
        101
      ],
      "references": {
        "closer_fraction": {
          "value": [
            0.14,
            0.16
          ],
          "source": {
            "zh": "固定骨长批次",
            "en": "fixed bone-length batch",
            "de": "Batch mit festen Knochenlängen"
          }
        },
        "openpose_turn_10_100": {
          "value": 50,
          "source": {
            "zh": "固定骨长批次",
            "en": "fixed bone-length batch",
            "de": "Batch mit festen Knochenlängen"
          }
        }
      },
      "metric_defs": {
        "closer_fraction": {
          "zh": "s=10、15、…、50 的 9 次比较中，当前 HybrIK 比上次 HybrIK 更接近上次老师的比例；仅遮挡肢体旋转关节。",
          "en": "Fraction of 9 comparisons at s=10, 15, …, 50 in which the current HybrIK pose is closer to the previous teacher than the previous HybrIK pose; occluded-limb rotational joints only.",
          "de": "Anteil von 9 Vergleichen bei s=10, 15, …, 50, in denen die aktuelle HybrIK-Pose näher am vorherigen teacher liegt als die vorherige HybrIK-Pose; nur Rotationsgelenke der verdeckten Extremität.",
          "better": "higher",
          "digits": 3
        },
        "gap_to_previous_teacher_deg": {
          "zh": "当前 HybrIK 到上次老师的平均旋转角差（°），使用同样的 9 次比较。",
          "en": "Mean rotational angular distance (°) from the current HybrIK pose to the previous teacher, over the same 9 comparisons.",
          "de": "Mittlerer Rotationswinkelabstand (°) der aktuellen HybrIK-Pose zum vorherigen teacher über dieselben 9 Vergleiche.",
          "better": "lower",
          "digits": 1
        },
        "teacher_correction_deg": {
          "zh": "同一步 HybrIK 到新老师的旋转角差均值；C0/C1 为 10 个记录步，C2a 为 46 个。",
          "en": "Mean rotational distance from HybrIK to the new teacher at the same step: 10 recorded steps for C0/C1 and 46 for C2a.",
          "de": "Mittlerer Rotationsabstand zwischen HybrIK und neuem teacher im selben Schritt: 10 protokollierte Schritte für C0/C1, 46 für C2a.",
          "better": "none",
          "digits": 1
        },
        "openpose_turn_10_100": {
          "zh": "所选骨段在第 10 与第 100 步的 OpenPose 2D 方向夹角，范围 0–180°；描述后期转动，不等价于准确度。",
          "en": "OpenPose 2D angle between selected bone directions at steps 10 and 100, in [0,180°]. It describes late motion, not accuracy.",
          "de": "OpenPose-2D-Winkel zwischen ausgewählten Knochensegmenten bei Schritt 10 und 100, in [0,180°]. Beschreibt späte Bewegung, nicht Genauigkeit.",
          "better": "none",
          "digits": 1
        },
        "direct_drop_pct_median": {
          "zh": "轨迹内 Direct 更新降幅 100×(1−loss_after/loss_before) 的中位数，再跨轨迹取均值；固定老师的四元数跟踪损失。",
          "en": "Within-trajectory median of 100×(1−loss_after/loss_before) over Direct updates, then averaged across trajectories; quaternion tracking loss against a fixed teacher.",
          "de": "Median von 100×(1−loss_after/loss_before) über Direct-Updates je Trajektorie, anschließend Mittelwert über Trajektorien; Quaternionen-Trackingverlust bei festem teacher.",
          "better": "higher",
          "digits": 1
        },
        "final_mask_error_diag": {
          "zh": "最终遮挡区匹配关节到原图 OpenPose 参考的平均距离 / 图像对角线；0.03 即 3%。网球无参考。",
          "en": "Mean distance of matched occluded joints in the final image to the original-image OpenPose reference, divided by image diagonal; 0.03 means 3%. No tennis reference is available.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke im Endbild zur OpenPose-Referenz des Originalbilds, geteilt durch die Bilddiagonale; 0.03 entspricht 3%. Für Tennis fehlt die Referenz.",
          "better": "lower",
          "digits": 4
        },
        "wall_minutes": {
          "zh": "成功轨迹生成分钟数；不含失败重试、排队和评估。",
          "en": "Generation time in minutes for the successful trajectory; excludes failed retries, queueing and evaluation.",
          "de": "Generierungsdauer der erfolgreichen Trajektorie in Minuten; ohne fehlgeschlagene Wiederholungen, Wartezeit und Bewertung.",
          "better": "lower",
          "digits": 1
        }
      },
      "groups": [
        {
          "id": "C0_visible_spatial",
          "short": "C0",
          "desc": {
            "zh": "仅可见 Spatial；老师只记录 · 5, 10, …, 50",
            "en": "Visible Spatial only; teacher logged only · 5, 10, …, 50",
            "de": "Nur sichtbares Spatial; teacher wird nur protokolliert · 5, 10, …, 50"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.08333333333333333,
            "gap_to_previous_teacher_deg": 14.684345987108019,
            "teacher_correction_deg": 7.97169885635376,
            "openpose_turn_10_100": 95.67771841493038,
            "direct_drop_pct_median": null,
            "final_mask_error_diag": 0.029553632198555144,
            "wall_minutes": 4.641677739106429
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 6,
            "direct_drop_pct_median": 0,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C1_direct_every5",
          "short": "C1",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 5, 10, …, 50",
            "en": "Visible Spatial + Direct NRDF · 5, 10, …, 50",
            "de": "Sichtbares Spatial + Direct NRDF · 5, 10, …, 50"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.20833333333333334,
            "gap_to_previous_teacher_deg": 12.489732017119724,
            "teacher_correction_deg": 7.814809954166412,
            "openpose_turn_10_100": 88.62452969186322,
            "direct_drop_pct_median": 3.388735290215087,
            "final_mask_error_diag": 0.02845430357770123,
            "wall_minutes": 5.85666245923591
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 5,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        },
        {
          "id": "C2a_direct_each_5to50",
          "short": "C2a",
          "desc": {
            "zh": "可见 Spatial + Direct NRDF · 5–50 每一步",
            "en": "Visible Spatial + Direct NRDF · Every step, 5–50",
            "de": "Sichtbares Spatial + Direct NRDF · Jeder Schritt, 5–50"
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.2638888888888889,
            "gap_to_previous_teacher_deg": 13.234121945169237,
            "teacher_correction_deg": 6.7714660741064865,
            "openpose_turn_10_100": 103.29501073511211,
            "direct_drop_pct_median": 3.0187288085829174,
            "final_mask_error_diag": 0.048552713318523066,
            "wall_minutes": 14.648758143594993
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "openpose_turn_10_100": 6,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "wall_minutes": 8
          }
        }
      ],
      "url": "20261116_dose_study_stage1/index.html"
    },
    {
      "id": "20261117_washout",
      "experiment": "20261117_washout",
      "date": "2026-11-17",
      "status": "final",
      "title": {
        "zh": "Direct 更新会被洗掉吗？",
        "en": "Does denoising wash out Direct updates?",
        "de": "Wäscht das Entrauschen Direct-Updates aus?"
      },
      "question": {
        "zh": "一次 Direct 推动后 5 步，两条分支离固定老师的距离差还剩多少？",
        "en": "Five steps after a Direct push, how far apart are the branch distances to the fixed teacher?",
        "de": "Wie groß ist fünf Schritte nach einem Direct-Impuls der Unterschied der Zweigabstände zum festen Lehrer?"
      },
      "conclusion": {
        "zh": "B0 / W1 / W3: closer 0.153 / 0.181 / 0.181; gap 13.715 / 12.371 / 12.676°; finalErr 0.0431 / 0.0302 / 0.0291. Δangle₅ (W1 / W3): 0.000° / 0.277°. closer/gap 每组 n=8，finalErr 每组 n=6；洗掉指标为事件中位数，各 n=80。",
        "en": "B0 / W1 / W3: closer 0.153 / 0.181 / 0.181; gap 13.715 / 12.371 / 12.676°; finalErr 0.0431 / 0.0302 / 0.0291. Δangle₅ (W1 / W3): 0.000° / 0.277°. closer/gap n=8 per group, finalErr n=6; washout values are event medians, n=80 each.",
        "de": "B0 / W1 / W3: closer 0.153 / 0.181 / 0.181; gap 13.715 / 12.371 / 12.676°; finalErr 0.0431 / 0.0302 / 0.0291. Δangle₅ (W1 / W3): 0.000° / 0.277°. closer/gap n=8 je Gruppe, finalErr n=6; Washout-Werte sind Ereignismediane, jeweils n=80."
      },
      "result_dir": "1117/washout_20261117_1558",
      "batch": "washout_20261117_1558",
      "images": [
        "ann_430225",
        "ann_477320",
        "ann_422536",
        "ann_450790"
      ],
      "seeds": [
        100,
        101
      ],
      "references": {},
      "metric_defs": {
        "closer_fraction": {
          "zh": "s=10、15、…、50 的 9 次比较中，当前 HybrIK 比上次 HybrIK 更接近上次老师的比例；仅遮挡肢体旋转关节。",
          "en": "Fraction of 9 comparisons at s=10, 15, …, 50 in which the current HybrIK pose is closer to the previous teacher than the previous HybrIK pose; occluded-limb rotational joints only.",
          "de": "Anteil von 9 Vergleichen bei s=10, 15, …, 50, in denen die aktuelle HybrIK-Pose näher am vorherigen teacher liegt als die vorherige HybrIK-Pose; nur Rotationsgelenke der verdeckten Extremität.",
          "better": "higher",
          "digits": 3
        },
        "gap_to_previous_teacher_deg": {
          "zh": "当前 HybrIK 到上次老师的平均旋转角差（°），使用同样的 9 次比较。",
          "en": "Mean rotational angular distance (°) from the current HybrIK pose to the previous teacher, over the same 9 comparisons.",
          "de": "Mittlerer Rotationswinkelabstand (°) der aktuellen HybrIK-Pose zum vorherigen teacher über dieselben 9 Vergleiche.",
          "better": "lower",
          "digits": 3
        },
        "teacher_correction_deg": {
          "zh": "同一步 HybrIK 到新老师的遮挡旋转角距；按第 5、10、…、50 步的 10 次探测求均值。",
          "en": "Same-step masked rotational distance from HybrIK to the new teacher, averaged over 10 probes at steps 5, 10, …, 50.",
          "de": "Maskierter Rotationsabstand von HybrIK zum neuen Lehrer desselben Schritts, gemittelt über 10 Proben bei 5, 10, …, 50.",
          "better": "none",
          "digits": 3
        },
        "direct_drop_pct_median": {
          "zh": "轨迹内 Direct 更新降幅 100×(1−loss_after/loss_before) 的中位数，再跨轨迹取均值；固定老师的四元数跟踪损失。",
          "en": "Within-trajectory median of 100×(1−loss_after/loss_before) over Direct updates, then averaged across trajectories; quaternion tracking loss against a fixed teacher.",
          "de": "Median von 100×(1−loss_after/loss_before) über Direct-Updates je Trajektorie, anschließend Mittelwert über Trajektorien; Quaternionen-Trackingverlust bei festem teacher.",
          "better": "higher",
          "digits": 1
        },
        "final_mask_error_diag": {
          "zh": "最终遮挡区匹配关节到原图 OpenPose 参考的平均距离 / 图像对角线；0.03 即 3%。网球无参考。",
          "en": "Mean distance of matched occluded joints in the final image to the original-image OpenPose reference, divided by image diagonal; 0.03 means 3%. No tennis reference is available.",
          "de": "Mittlerer Abstand zugeordneter verdeckter Gelenke im Endbild zur OpenPose-Referenz des Originalbilds, geteilt durch die Bilddiagonale; 0.03 entspricht 3%. Für Tennis fehlt die Referenz.",
          "better": "lower",
          "digits": 4
        },
        "openpose_turn_10_100": {
          "zh": "所选骨段在第 10 与第 100 步的 OpenPose 2D 方向夹角，范围 0–180°；描述后期转动，不等价于准确度。",
          "en": "OpenPose 2D angle between selected bone directions at steps 10 and 100, in [0,180°]. It describes late motion, not accuracy.",
          "de": "OpenPose-2D-Winkel zwischen ausgewählten Knochensegmenten bei Schritt 10 und 100, in [0,180°]. Beschreibt späte Bewegung, nicht Genauigkeit.",
          "better": "none",
          "digits": 3
        },
        "openpose_turn_30_100": {
          "zh": "第 30 步至第 100 步，指定遮挡肢体 OpenPose 骨段的二维夹角；缺失任一端点则为空。",
          "en": "2D angle between the selected masked OpenPose bone at steps 30 and 100; null if an endpoint is missing.",
          "de": "2D-Winkel des gewählten maskierten OpenPose-Knochens zwischen Schritt 30 und 100; leer bei fehlenden Endpunkten.",
          "better": "none",
          "digits": 3
        },
        "wall_minutes": {
          "zh": "成功轨迹生成分钟数；不含失败重试、排队和评估。",
          "en": "Generation time in minutes for the successful trajectory; excludes failed retries, queueing and evaluation.",
          "de": "Generierungsdauer der erfolgreichen Trajektorie in Minuten; ohne fehlgeschlagene Wiederholungen, Wartezeit und Bewertung.",
          "better": "lower",
          "digits": 1
        },
        "washout_delta_angle_k5_median": {
          "zh": "事件等权的 Δangle₅ 中位数（°）；正值表示引导分支更靠近固定老师。",
          "en": "Event-weighted median Δangle₅ (°); positive means the guided branch is closer to the fixed teacher.",
          "de": "Ereignisgewichteter Median Δangle₅ (°); positiv bedeutet, dass der geführte Zweig dem festen Lehrer näher ist.",
          "better": "none",
          "digits": 3
        }
      },
      "groups": [
        {
          "id": "B0_sdxl_baseline",
          "short": "B0",
          "desc": {
            "zh": "原始 SDXL；无任何引导。C0 是 Spatial-only，二者不同。",
            "en": "Native SDXL; no guidance. C0 is Spatial-only, a different group.",
            "de": "Natives SDXL ohne Guidance. C0 ist eine andere Gruppe mit ausschließlich Spatial."
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.15277777777777776,
            "gap_to_previous_teacher_deg": 13.715340617630215,
            "teacher_correction_deg": 7.784204716980458,
            "direct_drop_pct_median": null,
            "final_mask_error_diag": 0.04307007797274001,
            "openpose_turn_10_100": 67.93256325684949,
            "openpose_turn_30_100": 50.29170030253299,
            "wall_minutes": 6.399786102093731,
            "washout_delta_angle_k5_median": null
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "direct_drop_pct_median": 0,
            "final_mask_error_diag": 6,
            "openpose_turn_10_100": 5,
            "openpose_turn_30_100": 5,
            "wall_minutes": 8,
            "washout_delta_angle_k5_median": 0
          },
          "metric_aggregation": {
            "washout_delta_angle_k5_median": "median over Direct events; other metrics are trajectory means"
          }
        },
        {
          "id": "W1_direct_every5",
          "short": "W1",
          "desc": {
            "zh": "可见 Spatial + Direct ×1；对应剂量 C1。",
            "en": "Visible Spatial + Direct ×1; matches dose C1.",
            "de": "Sichtbares Spatial + Direct ×1; entspricht Dosis C1."
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.18055555555555555,
            "gap_to_previous_teacher_deg": 12.37134372525745,
            "teacher_correction_deg": 7.772654882073402,
            "direct_drop_pct_median": 3.7215470164652897,
            "final_mask_error_diag": 0.030151489333495984,
            "openpose_turn_10_100": 97.67105220881975,
            "openpose_turn_30_100": 73.14806661354822,
            "wall_minutes": 11.384809235800017,
            "washout_delta_angle_k5_median": 0.00014494314732793612
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "openpose_turn_10_100": 6,
            "openpose_turn_30_100": 6,
            "wall_minutes": 8,
            "washout_delta_angle_k5_median": 80
          },
          "metric_aggregation": {
            "washout_delta_angle_k5_median": "median over Direct events; other metrics are trajectory means"
          }
        },
        {
          "id": "W3_direct_every5_inner4",
          "short": "W3",
          "desc": {
            "zh": "可见 Spatial + Direct ×4；对应剂量 C3。",
            "en": "Visible Spatial + Direct ×4; matches dose C3.",
            "de": "Sichtbares Spatial + Direct ×4; entspricht Dosis C3."
          },
          "n": 8,
          "metrics": {
            "closer_fraction": 0.18055555555555558,
            "gap_to_previous_teacher_deg": 12.675890505313873,
            "teacher_correction_deg": 7.6791347652673725,
            "direct_drop_pct_median": 9.81971361598482,
            "final_mask_error_diag": 0.029069756937198276,
            "openpose_turn_10_100": 94.47813826980165,
            "openpose_turn_30_100": 49.22257175246164,
            "wall_minutes": 16.302244099277086,
            "washout_delta_angle_k5_median": 0.27695572911843946
          },
          "metric_n": {
            "closer_fraction": 8,
            "gap_to_previous_teacher_deg": 8,
            "teacher_correction_deg": 8,
            "direct_drop_pct_median": 8,
            "final_mask_error_diag": 6,
            "openpose_turn_10_100": 5,
            "openpose_turn_30_100": 3,
            "wall_minutes": 8,
            "washout_delta_angle_k5_median": 80
          },
          "metric_aggregation": {
            "washout_delta_angle_k5_median": "median over Direct events; other metrics are trajectory means"
          }
        }
      ],
      "url": "20261117_washout/index.html"
    }
  ],
  "legacy": [
    {
      "title": "实验图片",
      "date": "2026-11-04",
      "date_source": "MMDD directory",
      "url": "../1104/strength1_pictures/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "实验图片",
        "en": "Experiment images",
        "de": "Versuchsbilder"
      }
    },
    {
      "title": "Spatial × Direct NRDF · 40–60 逐帧分析",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/direct_decay_study/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "Spatial × Direct NRDF · 40–60 逐帧分析",
        "en": "Spatial × Direct NRDF · Frame analysis, steps 40–60",
        "de": "Spatial × Direct NRDF · Einzelbildanalyse, Schritte 40–60"
      }
    },
    {
      "title": "Direct NRDF · 棒球手 RMS 步长对照",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/direct_nrdf_rms_eta1/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "Direct NRDF · 棒球手 RMS 步长对照",
        "en": "Direct NRDF · RMS step-size comparison for baseball",
        "de": "Direct NRDF · RMS-Schrittweitenvergleich für Baseball"
      }
    },
    {
      "title": "多图 · 双噪声 · 九组方法",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/multi_image_noise_study/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "多图 · 双噪声 · 九组方法",
        "en": "Multiple images · Two noise seeds · Nine methods",
        "de": "Mehrere Bilder · Zwei Rausch-seeds · Neun Verfahren"
      }
    },
    {
      "title": "Spatial · 棒球手遮挡区域与更新次数对照",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/spatial_arm_focus_study/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "Spatial · 棒球手遮挡区域与更新次数对照",
        "en": "Spatial · Occlusion region and update-count comparison for baseball",
        "de": "Spatial · Vergleich von Maskierungsbereich und Updateanzahl für Baseball"
      }
    },
    {
      "title": "Spatial · 从第一步开始的倒数与指数衰减",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/spatial_decay_study/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "Spatial · 从第一步开始的倒数与指数衰减",
        "en": "Spatial · Reciprocal and exponential decay from step 1",
        "de": "Spatial · Reziproker und exponentieller Abfall ab Schritt 1"
      }
    },
    {
      "title": "Spatial · AdamW 与 RMS 步长对照",
      "date": "2026-11-06",
      "date_source": "MMDD directory",
      "url": "../1106/spatial_optimizer_study/web/index.html",
      "languages": [
        "zh"
      ],
      "title_i18n": {
        "zh": "Spatial · AdamW 与 RMS 步长对照",
        "en": "Spatial · AdamW and RMS step-size comparison",
        "de": "Spatial · Vergleich von AdamW- und RMS-Schrittweiten"
      }
    },
    {
      "title": "固定骨长与 Direct NRDF",
      "date": "2026-11-16",
      "date_source": "report-data.js snapshot (directory has no MMdd component)",
      "url": "../Masterarbeit/PoseGuidance/report/index.html",
      "languages": [
        "zh",
        "en",
        "de"
      ],
      "title_i18n": {
        "zh": "固定骨长与 Direct NRDF",
        "en": "Fixed bone lengths and Direct NRDF",
        "de": "Feste Knochenlängen und Direct NRDF"
      }
    }
  ],
  "overview": {
    "id": "overview",
    "kind": "overview",
    "date": "2026-12-07",
    "title": {
      "zh": "PoseGuidance 实验总览",
      "en": "PoseGuidance experiment overview",
      "de": "Überblick über die PoseGuidance Experimente"
    },
    "label": {
      "zh": "整体报告",
      "en": "Project overview",
      "de": "Projektüberblick"
    },
    "question": {
      "zh": "用 SDXL 在遮挡框内补出合理的肢体姿态。生成端只用遮挡输入、模型读数与姿态先验；原图骨架只用于事后评估。",
      "en": "Use SDXL to reconstruct a plausible limb inside a mask. Generation uses the masked input, model estimates and a pose prior. The original-image skeleton is reserved for evaluation.",
      "de": "SDXL soll innerhalb einer Maske eine plausible Gliedmaßenpose ergänzen. Die Generierung nutzt die maskierte Eingabe, Modellschätzungen und einen Pose-Prior. Das Skelett des Originalbilds dient der Auswertung."
    },
    "conclusion": {
      "zh": "目前首选 T4a。它从遮挡输入准备固定姿态目标，样例画面整体最干净。Z1n 在兼顾二维、三维方向的组里最终误差最低（0.0230，n=4），样例中出现了多余球拍。只用深度的 Z0 最终误差更低（0.0200），但二维方向较差。",
      "en": "T4a is the current preference. It prepares a fixed pose target from the masked input and gave the cleanest images overall. Z1n had the lowest final error among the groups that balanced 2D and 3D direction (0.0230, n=4), with extra rackets in the examples. Depth-only Z0 had a lower final error (0.0200) but poorer 2D direction.",
      "de": "T4a ist derzeit die bevorzugte Methode. Sie bereitet ein festes Pose-Ziel aus der maskierten Eingabe vor und lieferte insgesamt die saubersten Bilder. Unter den Gruppen mit ausgewogener 2D- und 3D-Richtung hatte Z1n den geringsten Endfehler (0,0230, n=4). In den Beispielen traten zusätzliche Schläger auf. Z0 mit reiner Tiefenführung hatte einen geringeren Endfehler (0,0200), aber eine schlechtere 2D-Richtung."
    },
    "builder": {
      "path": "overview/builder.html",
      "label": {
        "zh": "拼组合",
        "en": "Build a combination",
        "de": "Module kombinieren"
      }
    },
    "url": "overview/index.html"
  }
};
