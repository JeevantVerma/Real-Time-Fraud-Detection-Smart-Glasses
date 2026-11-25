# Voice — own-device (T3), first check, 2026-11-20

12 genuine clips (one speaker, speaking directly to the XIAO ESP32-S3 Sense PDM mic in the glasses; 5 s, 16 kHz), scored offline from `../datasets/T3_voice_esp32_2026-11-20/`. No attack clips yet, so only BPCER (genuine speech rejected) can be measured; EER needs both classes. Each method uses the threshold frozen from its ASVspoof 2019 LA dev scores (`eval/scores/voice/*__asvspoof2019_dev.csv`).

| Method | Genuine clips rejected (BPCER) | Median score | Frozen thr. |
|---|---|---|---|
| Heuristic (deployed) | 12 / 12 (100%) | 0.050 | 0.400 |
| Heuristic, learned weights | 5 / 12 (42%) | 0.262 | 0.121 |
| AASIST-L pretrained | 8 / 12 (67%) | −3.876 | −0.948 |
| AASIST-L fine-tuned (RawBoost+channel) | 12 / 12 (100%) | −1.223 | 0.624 |
| AASIST-L from scratch (RawBoost+channel) | 9 / 12 (75%) | −0.142 | 0.211 |

Caveats: 12 clips from one speaker; a method that accepts everything would score 0% here, so this is half a result. Still to record: genuine speech through a phone speaker (`bonafide_call`) and AI speech through the same speaker (`attack_tts`), so the classes share a channel.
