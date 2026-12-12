# RouterSense model card

**Task** — Estimate whether a short RSSI interval resembles walking or a quiet environment. One link at a time. The classifier bypasses CSI for this single task. It has no channel reconstruction objective.

## Data and split

The reference weights were trained on measured data from T. M. Fahim, A. U. Zaman, M. A. H. Nayeem and R. H. Bapon, Group B1-06, Department of EEE, BUET, [Privacy-Preserving Human Presence and Motion Detection Using Wi-Fi CSI](https://github.com/Tahmid-Mahmud-Fahim/esp32-based-presence-and-motion-detection-using-wifi-csi), 2026. See the [Phase 2 manifest](https://github.com/Tahmid-Mahmud-Fahim/esp32-based-presence-and-motion-detection-using-wifi-csi/blob/main/phase2/data/manifest.csv). The investigators' project is academic and has no open-source release. Check with the authors before reusing their data for other purposes. The implementation here is independent.

Only device timestamps and RSSI entered the feature pipeline. Session labels define walking as positive and both static and empty as negative. The two physical receivers were processed as separate streams. Both receivers from one session stay in the same split. Inputs contain no CSI fields, participant identifiers, packet rate, session index or absolute signal level. The physical setup used separate transmitter and receiver devices.

| Split | Participant / empty sessions | Sessions | Streams | Raw pairs | Evaluated windows | Correct | Wrong | Unknown |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | S01 / 01, 03, 05, 06, 08 | 13 | 26 | 76,074 | 379 | 375 | 3 | 1 |
| Validation | S02 / 02, 07 | 10 | 20 | 57,998 | 293 | 288 | 3 | 2 |
| Test | S03 / 04, 09 | 10 | 20 | 58,091 | 291 | 280 | 3 | 8 |

The 192,163 raw pairs span 33 sessions. The test participant and test empty sessions were excluded from fitting and validation. For offline evaluation, final fragments under 3.5 seconds were discarded. Windows are non-overlapping. Other invalid windows and indeterminate classifications count against correctness.

## Held-out results

| Actual | Predicted quiet | Predicted movement | Unknown |
| --- | ---: | ---: | ---: |
| Empty | 56 | 0 | 0 |
| Sitting or standing | 111 | 2 | 6 |
| Walking | 1 | 113 | 2 |

- Correct across all windows, counting abstentions against the result, was 280/291 or **96.2%**. Coverage was 283/291 or 97.3%. Balanced accuracy including abstentions was 96.4%.
- A simple comparator fit the log standard deviation threshold on the training split to maximize balanced accuracy. It got 277/291 or 95.2% correct on the test set, and 290/293 on validation compared with the model's 288/293. The small test difference does not establish consistent superiority.
- The test set covers a single held-out walker and ten sessions in the same experimental setup. Windows next to each other and pairs recorded simultaneously are correlated. The walking styles include recordings made in a later collection phase. Differences in equipment settings, session or day may influence these results. No independent-room, H188A, laptop, self-beacon or field-performance estimate follows from this benchmark.

## Algorithm

1. Keep the first packet per 100 ms bin for each four-second window. Reject malformed or nonmonotonic streams, values outside −115 to −5 dBm, windows with fewer than 27 occupied bins, start/end gaps over 500 ms and internal gaps over 500 ms. Round to whole dBm and never fill missing values.
2. Compute six features in fixed order. Apply log(1+x) except to the fifth.
   - Population standard deviation
   - Mean absolute change between consecutive retained readings
   - Mean absolute change at lag five retained readings
   - 90th minus 10th percentile using nearest ranks
   - Fraction of consecutive changes of at least 2 dB
   - Mean of population standard deviations in sliding six-reading windows
3. Fit class-balanced logistic regression for 400 full-batch updates at step size 0.40, with half the total loss weight per class and L2 penalty 0.012/2 times squared slope distance from the prior. The intercept is unpenalized. The reference model uses a zero prior. The room model starts at and is regularized toward the reference slopes. The file format is RS1 followed by intercept and six slopes. Apply a sigmoid to the intercept plus the weighted feature sum.
4. Scores at or below 0.40 indicate quiet, and scores at or above 0.60 indicate motion-like changes. Intermediate scores are unknown. These are engineering thresholds and uncalibrated model scores. Each live fit needs at least eight valid windows per class. Live data more than 8 dB outside the low-to-high range of training window means are rejected. This level check is separate from the six-feature classifier.
5. Test on later local blocks before saving. This short acceptance test screens out many uninformative links. It cannot rule out unrelated causes or verify the presence of a human. A cached signal can still look quiet even if other driver counters change.

## Verification scope

Software tests exercise input handling, mock station statistics, mock self-beacons, link selection, model fitting, rejection of a constant link, held-out gating, recording and inference. They do not require a real radio. Model weights and benchmark results use real RSSI recordings. The report and command-line scorers matched to within 0.000001 across all 963 evaluated windows.

## Technical references

- [Telecom Egypt, Premium Router specifications](https://te.eg/en/w/premium-router) and [Wi-Fi Alliance certificate for a ZXHN H188A variant](https://api.cert.wi-fi.org/api/certificate/download/public?variantId=110955) describe the two bands. A certificate for one variant cannot identify the firmware on an individual unit.
- [NIST-hosted Wi-Fi sensing overview](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=935175) describes monostatic and bistatic architectures.
- [Wang et al., Rethinking RSSI for WiFi sensing](https://www.nature.com/articles/s44459-026-00053-y) studies a **bistatic** framework. Its results do not validate the experimental one-box method here.
- [Linux wireless iw documentation](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html) and [pcap filter syntax](https://man7.org/linux/man-pages/man7/pcap-filter.7.html) describe the Linux interfaces used by the adapters.
