# Chuẩn bị train SmolVLA `zp_smol_v1` (ghi chú nghiên cứu + cấu hình chuẩn), 08/12/2026

Notebook: `learning/colab/so101_zone_smolvla_colab.ipynb`. Kế hoạch gốc: [ke_hoach_vung_giua_2026-12-07.md](ke_hoach_vung_giua_2026-12-07.md) mục 5.
Nguồn nghiên cứu: tài liệu LeRobot 0.7.0 (`AGENT_GUIDE.md` mục 6-7, `docs/source/smolvla.mdx`, `hardware_guide.mdx`, `installation.mdx`) và mã `lerobot` 0.7.0 cài ở máy nhà
(`configs/accelerator.py`, `configs/train.py`, `scripts/lerobot_train.py`, `policies/smolvla/configuration_smolvla.py`).

## 1. Cấu hình chuẩn của run

| Mục | Giá trị | Ghi chú / lý do |
|---|---|---|
| Mạng | `lerobot/smolvla_base`, mở khoá cả phần nhìn (`freeze_vision_encoder=false`, `train_expert_only=false`) | AGENT_GUIDE 7.6: mở khoá "thường cải thiện đáng kể" trên tác vụ chuyên biệt, đổi lại tốn VRAM và chậm hơn. Cùng cấu hình lần SmolVLA cũ (73/100) |
| Bước | **30 000** (1 bước = 1 micro-batch) | Cấu hình mặc định và lần train cũ cũng 30k. Chốt với bạn ngày 08/12 (kế hoạch gốc ghi 20k) |
| Batch | 32 (không tích luỹ gradient) | Batch hiệu dụng 32. Tài liệu ví dụ dùng 64 ở 20k bước (~4-5 giờ trên A100) |
| Lượt qua dữ liệu | 30k × 32 / 95 081 khung ≈ **10,1** | AGENT_GUIDE 7.1: thường 5-10 lượt, VLA có nền học sẵn cần ít hơn. 10,1 ở mức trên của khoảng, nên **chấm từ 15k** để xem có cần đủ 30k |
| lr | đỉnh 5e-5, warmup 1000, cosine xuống 2.5e-6 ở bước 30k | Nửa lr mặc định (1e-4) vì train cả VLM. `scheduler_decay_steps = steps` đúng khuyến nghị 7.5 (nếu không, lr không giảm hết) |
| Tối ưu | AdamW β (0.9, 0.95), eps 1e-8, weight_decay 1e-10, cắt gradient ở 10 | Mặc định lerobot 0.7.0, không đổi |
| Chunk | 50 action, `n_action_steps` train 50; **chấm dùng 10** | Chấm với 10 như lần SmolVLA cũ để so được; ghi vào báo cáo |
| Độ chính xác | fp32 (`--accelerator.mixed_precision=no`) | Như các lần cũ. Chỉ chuyển `bf16` khi hết bộ nhớ, và phải ghi vào báo cáo vì khác điều kiện |
| Camera | rear → camera1, wrist → camera2 (`rename_map`), `SIM_REAR_CAM=b` | `smolvla_base` đòi camera1-3; camera3 thiếu thì mạng tự bù ảnh trống |
| Seed | 1000 | Như ACT |
| Lưu | mỗi 5k bước (6 mốc) | ~5 GB mỗi mốc (có optimizer) ≈ 30 GB Drive |
| Theo dõi | trackio cục bộ (`--trackio.enable=true --trackio.project=zone_pilot`), không cần tài khoản | DB SQLite, notebook sao lên Drive mỗi 5 phút |
| Held-out loss | tắt (`EVAL_SPLIT = 0.0`) | Bật bằng `EVAL_SPLIT = 0.03` ở ô 1.3 nếu muốn đo loss trên ván chưa thấy (mất ~20 ván train). Kết luận vẫn dựa vào chấm trong mô phỏng |

## 2. Điều đã tìm ra khi nghiên cứu

1. **Bộ nhớ L4 là rủi ro số một.** Tài liệu LeRobot ước SmolVLA ~10-16 GB ở batch 8 (AdamW cộng 30-100% bộ nhớ), bộ nhớ tăng gần tuyến tính theo batch, và đó là mặc định khoá phần nhìn. Ta mở khoá và dùng batch 32 trên L4 24 GB, nên **có thể hết bộ nhớ**. Config cũ ghi "A100 40 GB; hết bộ nhớ thì 16". Ô 3.1 chạy thử 200 bước để biết trước khi tốn units. Thứ tự xử lý: (a) `bf16`, (b) hỏi trước khi đổi batch.
2. **Thời gian chưa biết.** Tài liệu: 20k bước batch 64 mất ~4-5 giờ trên A100 (khoá phần nhìn). L4 chậm hơn A100 nhiều lần; ước thô của tôi cho 30k bước batch 32 mở khoá trên L4 là 10-17 giờ, **chỉ là phỏng đoán**: lấy số đo ở 3.P. Colab có giới hạn thời lượng phiên và units, nên 4.R (nối tiếp) là bắt buộc phải sẵn sàng.
3. **Đếm bước với tích luỹ gradient:** `step` đếm micro-batch (mã `lerobot_train.py`), nên dùng `ACCUM > 1` làm số lần cập nhật optimizer giảm một nửa so với `--steps`. Vì chưa chắc lịch lr tính theo cập nhật hay theo bước, **không dùng tích luỹ** khi chưa hỏi.
4. **`log_freq` hiển thị tròn:** log in `step:12K` (làm tròn, `format_big_number`), nên ô 4.L tính lại bước từ `epch` (lượt qua dữ liệu) và số khung, làm tròn tới bội của `log_freq`.
5. **Có sẵn trong log mỗi 100 bước:** `loss`, `grdn` (norm gradient), `lr`, `updt_s`, `data_s`, `prep_s`, `step_s`, `smp/s`, `mem_gb`, `epch`. Ô 4.L đưa tất cả ra CSV + PNG + tóm tắt.
6. **Không có đánh giá thành công trong lúc train:** `env_eval_freq` chỉ dùng với env đăng ký của LeRobot, ta dùng môi trường MuJoCo riêng, nên chấm thành công bằng `eval_policy` trên checkpoint (ô 5.1).
7. **Dữ liệu cân bằng:** 164 ván mỗi lệnh (hộp/bóng × đỏ/xanh); khung mỗi lệnh 22 939-24 456. Chưa có ván phục hồi (50 ván kế hoạch), ghi sau checkpoint đầu.

## 3. Hồ sơ run (cho báo cáo), tất cả trong `MyDrive/vla/zone_pilot/report/zp_smolvla_v1/`

| File | Ô tạo | Nội dung |
|---|---|---|
| `manifest_smoke.json`, `manifest_train.json` | 3.1, 4.1 | commit sim_engine, phiên bản lerobot/torch/transformers/accelerate/trackio, GPU, lệnh đầy đủ, siêu tham số, lượt qua dữ liệu dự kiến, thống kê dữ liệu theo từng lệnh, nội dung YAML |
| `config_smoke.yaml`, `config_train.yaml` | 3.1, 4.1 | bản sao `smolvla_rear_unfrozen.yaml` lúc chạy |
| `smoke_log.txt` | 3.1 | log chạy thử (giây/bước, bộ nhớ) |
| `logs/train_<giờ>.log` | 4.1, 4.R | log train đầy đủ, sao mỗi 5 phút (mất Colab vẫn còn); lần nối tiếp ghi file riêng |
| `trackio/` | 4.1, 4.R | cơ sở dữ liệu trackio (`trackio show --project zone_pilot` ở máy có thư viện) |
| `train_config_final.json` | khi train xong | cấu hình lerobot đã chuẩn hoá của checkpoint cuối |
| `train_metrics.csv`, `train_curves.png`, `train_summary.json` | 4.L | đường cong loss/grdn/lr/tốc độ/bộ nhớ, loss trung bình mỗi 5k bước, tổng giờ |
| `../zp_smolvla_v1_results.json` | 5.2 | điểm vật đỏ (vùng giữa so ACT, vùng mở rộng) kèm `settings` (commit, `n_action_steps`, giới hạn bước, số seed) |
| `../zp_smolvla_v1_lang_030000.json` | 5.4 | điểm theo lệnh (xanh, hai vật, bốn vật) kèm `settings` |
| `eval/zsv_*` | 5.1, 5.3 | file chấm từng seed (từng phần và đã gộp) |

## 4. Checklist trước khi bấm 4.1

1. 2.P báo `TONG 656 van 95081 khung`.
2. 3.P có giây/bước, ước giờ chấp nhận được, bộ nhớ đỉnh dưới 24 GB, không có lỗi trackio.
3. Drive còn ≥ 30 GB trống (checkpoint) và vài trăm MB cho hồ sơ.
4. Đã đọc `manifest_smoke.json` (đúng GPU L4, đúng commit, `planned_epochs` 10.1).
5. Máy không tự ngắt: giữ tab Colab mở; nếu bị ngắt, 4.R nối từ mốc 5k mới nhất.

## 5. Dấu hiệu khi đọc đường cong (ô 4.L)

- Loss giảm đều rồi bằng phẳng: hội tụ; train thêm ít có ích. Loss còn dốc ở cuối và dưới 10 lượt: train thêm có ích (AGENT_GUIDE 7.7).
- `grdn` thường xuyên chạm hoặc vượt 10 (ngưỡng cắt) hoặc loss nhảy vọt: bất ổn, báo ngay.
- `mem_gb` sát 24: nguy cơ hết bộ nhớ ở lát sau.
- Loss thấp không đảm bảo thành công trong mô phỏng (bài học ACT: gắp đúng chỗ là điều quyết định); quyết định chọn mốc dựa vào ô 5.1/5.2 (vật đỏ, 194 seed) và 5.3/5.4 (nghe lệnh).

## 6. Việc để sau

- 50 ván phục hồi (ghi sau checkpoint đầu).
- DAgger cho SmolVLA nếu cần (khung `dagger.py` hiện cho ACT; SmolVLA cần chạy trên GPU).
- Chấm 774 seed theo quy ước trước khi chốt số.

## 7. Phương án 8 lượt qua dữ liệu (thay cho 10,1)

Chỉ cần đổi **số bước**: `STEPS = round(8 × 95 081 / 32) ≈ 23 800`, làm tròn **24 000** (≈ 8,08 lượt). Lịch lr tự co theo (`scheduler_decay_steps = steps`), warmup vẫn 1000, batch giữ 32, mọi tham số khác không đổi. Lưu mỗi 4 000 bước (`SAVE_FREQ = 4000`) cho ra 6 mốc đều (4k ... 24k); chấm mốc 12k và 24k (`MOCS = ('012000', '024000')`, `LCK = '024000'`). Thời gian giảm 20% so với 30k. Cách khác cùng 8 lượt: giữ 30k bước nhưng batch ≈ 25 (không nên: lẻ, và đổi bộ nhớ/tốc độ).

## 8. Dọn Drive trước khi train (chưa xoá gì; bạn tự quyết)

Công cụ Drive ở đây không đọc được dung lượng thư mục, nên ô 1.4 của notebook in `df` + `du` theo thư mục. Danh sách để cân nhắc, theo mức "ít cần lại" (xác nhận bằng số đo ở 1.4):

1. `zone_pilot/train/zp_mid_cover100_*` (6 thư mục thử fine-tune/đối chứng ngày 08/12, ACT): nếu đã có kết quả trong báo cáo, chỉ cần giữ thư mục `pretrained_model` của mốc cuối; có thể xoá `training_state` và các mốc trung gian.
2. `zone_pilot/train/zp_act_mid100/checkpoints/`: giữ 030000 (nguồn DAgger), xoá 005000-025000 nếu không còn chấm lại.
3. `vla/cam_b/outputs` và `vla/cam_b/datasets` (chuỗi cũ): nặng nhất khả năng cao; giữ kết quả/báo cáo, bỏ checkpoint và dataset đã có bản gốc ở máy nhà (`D:/vla`).
4. `vla/replays`, `vla/replays_gz`: chỉ xoá nếu bản trên máy nhà còn.
5. `zone_pilot/datasets/*.zip` (dg_*.zip ~120 MB tổng) và `zp_smol_v1.zip` (660 MB): **giữ** (notebook SmolVLA cần `zp_smol_v1.zip`).
Quy tắc: xoá vào thùng rác Drive vẫn tính dung lượng cho tới khi bạn **dọn thùng rác**.
