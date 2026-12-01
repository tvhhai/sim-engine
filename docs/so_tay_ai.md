# Sổ tay vận hành: từ policy viết tay tới policy AI

Cập nhật: 2026-12-01 · **Vai trò: cách làm.** Lộ trình, công cụ và lệnh, bản đồ thư mục, luồng dữ liệu, bảng triệu chứng → việc cần làm, từ điển, đọc log train.
Mở file này khi cần biết "làm việc X bằng lệnh nào, ở đâu". Mục 1 và 2 đọc trước, phần còn lại tra khi cần.

Hai tài liệu đi kèm, không lặp nội dung:

- [so_tay_debug_ai.md](so_tay_debug_ai.md): cách nghĩ khi debug, đọc điểm có nhiễu, thiết kế thí nghiệm có đối chứng, nhật ký và kế hoạch đang chạy.
- [bao_cao_ai_2026-12-01.md](bao_cao_ai_2026-12-01.md) và [bao_cao_policy_viet_tay_2026-11-28.md](bao_cao_policy_viet_tay_2026-11-28.md): số liệu và kết luận.

## 1. Đích đến

**Một mạng nơ-ron nhìn ảnh camera + góc khớp, tự quyết định cử động để gắp hộp / bóng 2-4 cm bỏ vào bát, đạt tỉ lệ thành công gần
policy viết tay trên cùng bộ 774 seed.** Sau đó: nhận lệnh bằng chữ ("gắp bóng đỏ") và chạy trên tay SO-101 thật.

Vì sao cần AI khi đã có policy viết tay gắp được 99 %?

- Policy viết tay **gian lận**: nó hỏi thẳng mô phỏng "hộp đang ở toạ độ nào". Tay thật không có thông tin đó, chỉ có camera.
- Mỗi lần thêm vật mới, cỡ mới, cảnh mới lại phải viết thêm luật. Mạng học từ dữ liệu thì chỉ cần thêm dữ liệu.

Vai trò của policy viết tay từ giờ: **thầy giáo**. Nó làm mẫu, mạng học theo.

## 2. Lộ trình

| Chặng | Việc | Xong khi | Thư mục |
|---|---|---|---|
| 0 (xong) | Mô phỏng, policy viết tay, Studio, bộ seed đánh giá | Hộp và bóng 4 cm 774/774 | [bao_cao_policy_viet_tay_2026-11-28.md](bao_cao_policy_viet_tay_2026-11-28.md) |
| 1 (xong) | Ghi dataset từ thầy giáo | Có `datasets/<tên>/`, mở xem được vài ván | `learning/record_dataset.py` |
| 2 (xong) | Train ACT, SmolVLA, Diffusion | Loss giảm đều, có checkpoint | `outputs/train/<lần chạy>/` |
| 3 (xong) | Đánh giá trên s200 và 774 seed | Bảng thành công theo hộp / bóng × gần / xa | `learning/eval_policy.py` |
| 4 (đang làm) | Vòng cải thiện: xem lỗi → thêm dữ liệu → train lại; hiện tập trung bóng và vùng xa | Điểm tăng có đối chứng | `learning/`, [so_tay_debug_ai.md](so_tay_debug_ai.md) |
| 5 | Đa dạng hoá: nhiều cỡ, màu, ánh sáng | Gắp được cỡ chưa từng thấy (vd 3,5 cm) | `learning/configs/` |
| 6 (sau) | RL tinh chỉnh, SmolVLA nhận lệnh chữ, chạy tay thật | | |

`learning/` đã có. Dữ liệu và checkpoint nằm ở ổ D (`D:/vla/datasets`, `D:/vla/outputs`) vì ổ C gần đầy.

### Công cụ và lệnh (máy hiện tại: GTX 1650 4 GB)

| Công cụ | Để làm gì | Ở đâu |
|---|---|---|
| Python 3.12 venv riêng cho AI | Không đụng venv của Studio | `D:/vla/venv-lerobot` |
| PyTorch bản CUDA 12.6 | Chạy mạng trên GPU | trong venv trên |
| LeRobot 0.7 (`lerobot[dataset,training,smolvla,diffusion]`) | Định dạng dataset, train ACT / SmolVLA / Diffusion | trong venv trên |
| `learning/mini_local.ipynb` | Bản Colab thu nhỏ chạy ở nhà (~5 phút): ghi 3 ván, train 300 step, chấm vài seed, tự viết vòng lặp mạng lái | Học cách chạy trước khi đọc code |
| `learning/mini_smolvla.ipynb` | Như trên cho SmolVLA (~5 phút): fine-tune 100 step, chấm 1 seed, xem câu lệnh thành token, hàng đợi 50 action | Trước khi chạy SmolVLA trên Colab |
| `learning/record_dataset.py` | Ghi dataset từ thầy giáo | chặng 1 |
| `learning/configs/*.yaml` + `learning/train.py` | `act_scratch` (ACT từ đầu), `act_finetune` (train tiếp, mỗi vòng DAgger, lr giảm dần), `smolvla_finetune` (SmolVLA từ bản học sẵn), `diffusion_scratch` (Diffusion Policy) | chặng 2 |
| `learning/dagger.py` + `learning/merge_datasets.py` | Một vòng DAgger (AI lái, thầy sửa) và gộp dataset | chặng 2 |
| `learning/push_dataset.py` | Đẩy dataset lên Hugging Face (cả bản con N ván) | chia sẻ |
| `learning/eval_policy.py` | Bài kiểm tra trên bộ seed cố định | chặng 3 |

Cài lại từ đầu (PowerShell / Git Bash):

```bash
uv venv --python 3.12 D:/vla/venv-lerobot
uv pip install --python D:/vla/venv-lerobot/Scripts/python.exe --index-strategy unsafe-best-match \
    --extra-index-url https://download.pytorch.org/whl/cu126 "torch==2.14.1+cu126" "torchvision==0.29.1+cu126" \
    "lerobot[dataset,training,smolvla,diffusion]==0.7.0" -e <đường dẫn tới sim-engine>
```

Chạy (dùng `D:/vla/venv-lerobot/Scripts/python.exe`):

```bash
python -m sim_engine.learning.record_dataset --episodes 200 --cameras top,wrist --root D:/vla/datasets/so101_box4_mj --repo-id local/so101_box4_mj
python -m sim_engine.learning.train learning/configs/act_scratch.yaml --batch_size=8 --num_workers=2
python -m sim_engine.learning.eval_policy --policy D:/vla/outputs/train/act_scratch/checkpoints/last/pretrained_model   # đủ 774 seed
python -m sim_engine.learning.eval_policy --policy <ck A> <ck B> <ck C>        # gộp nhiều checkpoint (trung bình action)
```

Số đo lần đầu: ghi 200 ván mất 21 phút (bỏ 7 ván hỏng), 34 823 khung hình, 182 MB. Train ACT 52 triệu tham số, batch 8:
2,8 bước / giây, GPU dùng 1,3 GB, 20 000 bước khoảng 2 giờ. Trên Windows, `torchcodec` chưa đọc được video nên LeRobot tự dùng `pyav`.

### Dataset trên Hugging Face (private, tài khoản tvhhai)

- [`tvhhai/so101_box4_mj`](https://huggingface.co/datasets/tvhhai/so101_box4_mj): 500 demo thầy min-jerk (93 950 khung, seed 3000-4999).
- [`tvhhai/so101_box4_mj_50`](https://huggingface.co/datasets/tvhhai/so101_box4_mj_50): 50 ván đầu (mốc "50 demo" của kế hoạch 12 tuần).

- [`tvhhai/so101_bbv2_rearwrist`](https://huggingface.co/datasets/tvhhai/so101_bbv2_rearwrist): bộ v2, 1 000 ván (500 hộp + 500 bóng), 142 385 khung, camera rear + cổ tay, thầy `ScriptedPolicyFinal` (2026-11-30, riêng tư).
- [`tvhhai/so101_bbv2_rearwrist_50`](https://huggingface.co/datasets/tvhhai/so101_bbv2_rearwrist_50): bản con 100 ván (50 hộp + 50 bóng), 13 994 khung.

Train thẳng từ Hub: `--dataset.repo_id=tvhhai/so101_box4_mj` (bỏ `--dataset.root`). Đổi sang public ở trang Settings của repo. Đẩy
dataset khác: `learning/push_dataset.py` hoặc notebook Colab mục 9.

### Chạy trên Google Colab

Notebook dựng sẵn: [`learning/colab/so101_act_colab.ipynb`](../learning/colab/so101_act_colab.ipynb). Mở thẳng từ GitHub:
<https://colab.research.google.com/github/tvhhai/sim-engine/blob/my-work/learning/colab/so101_act_colab.ipynb>

Cần chuẩn bị: tài khoản Colab (Pro cho GPU A100 / L4), Google Drive còn ~1 GB trống. Không cần cài gì ở máy nhà.
Ô 1-3 (GPU, Drive, cài đặt + hàm dùng chung) chạy mỗi lần mở; các mục sau chạy **nền**: 4 ghi demo, 5 train ACT từ đầu, 6 một vòng
DAgger, 7 chấm / gộp checkpoint trên 774 seed, 8 SmolVLA, 9 đẩy dataset lên Hugging Face, 10 xem tiến độ. Mọi thứ lưu lên Drive theo
từng phần: Colab ngắt thì chạy lại ô 1-3 và đúng mục đó, phần đã xong được bỏ qua, train chạy tiếp từ checkpoint.

Lưu ý: code Colab lấy từ GitHub, nên sửa code ở máy nhà phải **push** trước rồi chạy lại ô 3 (`git pull`).
Trên Colab không có màn hình, MuJoCo vẽ ảnh bằng `MUJOCO_GL=egl` **và** file khai báo driver EGL của NVIDIA (ô 3 tự tạo). Thiếu
file đó MuJoCo vẽ bằng CPU (`llvmpipe`): 0,85 s mỗi ảnh, ghi một ván mất 150 s thay vì 4,5 s.
Đo được (T4 High-RAM, 2,7 đơn vị / giờ): ghi 200 ván ~15 phút; train batch 32 được 1,7 bước / giây (30 000 bước ~4 giờ 50 phút).
A100 và L4 thường hết máy; T4 dễ có máy nhất.

### Kết quả thí nghiệm

Số liệu và kết luận nằm ở hai báo cáo ghi ở đầu trang, không lặp lại ở đây.

## 3. Thư mục nào làm gì

### Phần đã có

| Thư mục / file | Chức năng | Khi nào mở |
|---|---|---|
| `env.py` | "Thế giới": robot, bàn, vật, bát, vật lý MuJoCo. Mỗi `step(action)` = 1/30 giây | Muốn biết robot "thấy" gì (observation), luật thắng (vật vào bát) |
| `config.py` | Mọi con số dùng chung: vị trí, cỡ, giới hạn, vùng gắp | Muốn đổi một thông số |
| `box_sampling.py` | Seed -> vị trí vật. Cùng seed = cùng ván | Muốn hiểu vì sao seed X nằm ở đó |
| `assets/` | Mô hình 3D của robot và cảnh (MJCF + mesh) | Đổi cảnh, camera, vật |
| `policies/scripted_*.py` | Thầy giáo (policy viết tay) | Thầy làm mẫu sai ở ca nào đó |
| `policies/act_policy.py` ... | Khung bài tập của bản gốc, chưa chạy được. Ta dùng LeRobot thay | Đọc phần mô tả kiến trúc để hiểu ACT |
| `tools/` | Công cụ quan sát: replay, chấm seed, xem từng bước | Mọi lúc cần "nhìn" chuyện gì xảy ra |
| `workflows/` | Ghi / train / đánh giá kiểu bản gốc (HDF5, MLP) | Tham khảo, sẽ thay bằng `learning/` |
| `studio/` + `web/joint-lab/` | Sim Studio: máy chủ Python + giao diện | Xem replay, đặt cảnh trong Lab |
| `results/` | Kết quả quét, danh sách seed theo dõi | Xem seed nào đang được theo dõi |
| `docs/` | Tài liệu (file này nằm ở đây) | Khi bí |

### Phần AI (`learning/`)

| Thư mục / file | Chức năng | Ví von |
|---|---|---|
| `learning/sim_setup.py` | Cầu nối env ↔ LeRobot: camera, khung dữ liệu (`observation.state`, `observation.images.*`, `action`), action 6 ↔ 7 số, bộ 774 seed chấm | Phiên dịch viên |
| `learning/record_dataset.py` | Cho thầy giáo chạy nhiều ván, chỉ giữ ván thành công, ghi thành dataset | Quay video bài giảng |
| `learning/configs/*.yaml` + `train.py` | Công thức một lần train: dataset, mạng, số bước | Công thức nấu ăn |
| `learning/dagger.py`, `merge_datasets.py` | Một vòng DAgger; gộp dataset | Thầy sửa bài, nộp chung |
| `learning/eval_policy.py` | Cho mạng tự chạy trên bộ seed, ra bảng thống kê + replay xem trong Studio | Bài kiểm tra |
| `learning/stats_tools.py` | `swap` / `keep` / `check` thống kê chuẩn hoá giữa các checkpoint | Đồng hồ đo đơn vị |
| `datasets/<tên>/` | Dữ liệu đã ghi (ảnh, góc khớp, action). Không commit | Bộ video bài giảng |
| `outputs/train/<lần chạy>/` | Checkpoint (trọng số mạng đã học) + log loss. Không commit | Bộ não đã học xong |

## 4. Luồng dữ liệu một vòng

```
thầy giáo (policies/scripted_hybrid.py) chạy trong env.py
   │  mỗi bước ghi: ảnh 2 camera + 6 góc khớp  ->  action thầy chọn
   ▼
datasets/hop4_v1/            (record_dataset.py, chỉ ván thành công)
   ▼
lerobot-train + configs/act_hop4.yaml
   ▼
outputs/train/act_hop4_v1/checkpoints/...
   ▼
eval_policy.py: mạng tự chạy 774 seed  ->  bảng thành công + replay
   ▼
xem ván hỏng trong Studio  ->  quyết định thêm dữ liệu gì  ->  quay lại đầu
```

## 5. Gặp chuyện này thì vào đâu

| Triệu chứng | Nguyên nhân hay gặp | Làm gì, ở đâu |
|---|---|---|
| Thầy giáo cũng hỏng ở ca đó | Dữ liệu ca đó không có (chỉ giữ ván thành công) | Sửa policy viết tay (`policies/`) hoặc chấp nhận; đo lại bằng quét 774 seed |
| Mạng hỏng ở **một vùng** (vd vòng ngoài r >= 37 cm) | Ít dữ liệu vùng đó | Ghi thêm ván ở vùng đó (`record_dataset.py`, chọn seed theo vùng) rồi train lại |
| Mạng hỏng ở **cỡ / màu chưa thấy** | Dữ liệu không đủ đa dạng | Thêm cỡ / màu vào lúc ghi (domain randomization), train lại |
| Mạng đi lệch dần rồi không sửa được | Lỗi cộng dồn: dữ liệu toàn ván đẹp, mạng chưa từng thấy cảnh "đang lệch" | DAgger: cho mạng chạy, hỏi thầy giáo cách sửa ở mỗi bước, thêm vào dataset |
| Loss train không giảm | Dữ liệu lỗi (action lệch ảnh), learning rate sai, chuẩn hoá sai | Mở vài ván trong dataset xem ảnh khớp action không; xem log trong `outputs/train/` |
| Loss train giảm nhưng gắp kém | Học thuộc (overfit) hoặc loss thấp không đồng nghĩa gắp được | Luôn đánh giá bằng tỉ lệ thành công; thử checkpoint sớm hơn; thêm dữ liệu |
| Tay rung, giật | Mỗi bước đoán một action rời rạc | ACT đoán cả chuỗi action (chunk); chỉnh độ dài chunk, bật làm mượt |
| Mạng gắp kẹp đúng nhưng nhầm vật | Nhiều vật, chưa có lệnh chữ | Ghi kèm mô tả nhiệm vụ; chặng 6 dùng SmolVLA |

Nguyên tắc: **sửa dữ liệu trước, sửa mạng sau**. Mỗi thay đổi đo bằng quét cả bộ seed, ghi số trước / sau.

## 6. Kiến thức cần, theo thứ tự

Mỗi dòng có từ khoá để tìm thêm (YouTube, blog, tài liệu LeRobot).

| # | Chủ đề | Cần hiểu tới mức | Từ khoá tra cứu |
|---|---|---|---|
| 1 | Python + numpy | Đọc được code trong `env.py`, `tools/` | "numpy array basics" |
| 2 | Robot tay máy | Khớp, góc khớp, đầu tay (end-effector), động học ngược (IK) | "forward inverse kinematics robot arm" |
| 3 | Mô phỏng MuJoCo | Model, data, step, contact | "MuJoCo tutorial python" |
| 4 | Học có giám sát | Mẫu (input -> nhãn), loss, train / validation, overfit | "supervised learning loss overfitting" |
| 5 | Mạng nơ-ron + PyTorch | Lớp, trọng số, gradient, optimizer, GPU | "pytorch 60 minute blitz" |
| 6 | CNN cho ảnh | Mạng đọc ảnh ra vector đặc trưng (ResNet) | "CNN explained", "ResNet18" |
| 7 | Imitation learning | Behavior cloning, lỗi cộng dồn, DAgger | "behavior cloning compounding error", "DAgger" |
| 8 | ACT | Transformer + đoán chuỗi action (action chunking) | "ACT action chunking transformers ALOHA" |
| 9 | LeRobot | Dataset, `lerobot-train`, đánh giá | "LeRobot tutorial", "LeRobotDataset" |
| 10 | Domain randomization | Đa dạng hoá cảnh để mạng tổng quát | "domain randomization sim2real" |
| 11 | RL (sau) | Phần thưởng, thử và sai, PPO / SAC | "reinforcement learning PPO explained" |
| 12 | VLA / SmolVLA (sau) | Mạng nhìn ảnh + đọc lệnh chữ -> action | "vision language action model SmolVLA" |

Mục 1-3 bạn đã chạm nhiều qua phần policy viết tay. Mục 4-9 học trong lúc làm chặng 1-3.

## 7. Từ điển nhanh

| Từ | Nghĩa |
|---|---|
| **policy** | Hàm "nhìn tình hình -> chọn hành động". Policy viết tay = luật do người viết; policy AI = mạng nơ-ron |
| **observation** | Thứ robot nhìn thấy mỗi bước: ảnh camera + góc khớp |
| **action** | Lệnh mỗi bước: góc khớp đích cho 5 khớp + hàm kẹp |
| **episode / ván** | Một lần thử từ đầu tới hết (tối đa 500 bước) |
| **seed** | Số quyết định vị trí vật. Cùng seed = cùng ván, để so sánh công bằng |
| **dataset** | Tập nhiều ván đã ghi để mạng học |
| **train** | Chỉnh trọng số mạng cho action nó đoán gần action thầy giáo |
| **loss** | Độ sai giữa đoán và đáp án. Giảm = đang học |
| **checkpoint** | Ảnh chụp trọng số mạng tại một thời điểm train |
| **epoch / step** | Một lượt đi hết dataset / một lần cập nhật trọng số |
| **overfit** | Học thuộc dữ liệu train, gặp ca mới thì kém |
| **generalization** | Làm tốt cả ca chưa thấy khi train |
| **behavior cloning** | Học bắt chước thầy giáo, kiểu học của ACT |
| **DAgger** | Cho học trò tự chạy, thầy sửa ở từng bước, thêm vào dữ liệu |
| **RL** | Tự thử, có điểm thưởng (vật vào bát) thì làm nhiều hơn |
| **domain randomization** | Đổi ngẫu nhiên cỡ, màu, ánh sáng, camera khi ghi để mạng không học thuộc một cảnh |
| **sim2real** | Mang thứ học trong mô phỏng ra robot thật |
| **ACT** | Mạng đọc ảnh + góc khớp, đoán một chuỗi ~20-100 action tới |
| **VLA** | Vision-Language-Action: mạng nhìn ảnh, đọc lệnh chữ, ra action (vd SmolVLA) |
| **vùng xanh / hỗn hợp / đỏ** | Vùng gắp được / gắp được một phần / không với tới (`config.PICK_GREEN`) |

### Thuật ngữ khi train và chấm

Đọc kèm một dòng log của `lerobot-train`, vd
`step:5K smpl:157K ep:997 epch:0.77 loss:0.136 grdn:8.68 lr:3.0e-05 data_s:0.003 updt_s:0.246 smp/s:128 l1_loss:0.114 kld_loss:0.002`.

| Từ | Nghĩa | Ví dụ ở dự án này |
|---|---|---|
| **khung (frame)** | Một bước của một ván: ảnh 2 camera + 6 góc khớp + 6 số action thầy chọn. Mạng học theo từng khung | Ván ~170 khung; dataset min-jerk ~1300 ván = ~204k khung |
| **batch / `batch_size`** | Số khung lấy ngẫu nhiên cho MỘT lần cập nhật trọng số. Lớn = hướng sửa ổn định hơn, tốn GPU hơn | 8 ở GTX 1650, 32 trên L4 |
| **step (bước train)** | Một lần: lấy 1 batch -> mạng đoán -> tính loss -> sửa trọng số. Khác "bước" của env (1/30 giây) | `steps: 60000` |
| **epoch (`epch`)** | Số lần mạng đã đi hết dataset = step x batch / số khung | 60k x 32 / 204k ~ 9,4 epoch |
| **`smpl`, `ep`** | Tổng số khung / số ván (quy đổi) mạng đã xem tới giờ | `smpl:157K` = 4,9k step x 32 |
| **learning rate (`lr`)** | Mỗi step sửa trọng số mạnh cỡ nào. Lớn: học nhanh nhưng loss nhảy, dễ "quên"; nhỏ: chậm mà chắc. Có thể cố định hoặc giảm dần về cuối | 3e-5 cố định; train tiếp lâu với lr cố định làm điểm tụt (vòng 3 ck 15k: 53 %) |
| **loss** | Sai lệch giữa action mạng đoán và action thầy. Loss train thấp KHÔNG có nghĩa gắp giỏi (xem "vòng kín") | `loss = l1_loss + 10 x kld_loss` |
| **`l1_loss`** | Trung bình trị tuyệt đối sai lệch của 50 action đoán (đã chuẩn hoá) | ~0,11 sau 5k step |
| **`kld_loss`** | Phần phạt của bộ mã hoá biến ẩn (VAE) trong ACT, giữ biến ẩn gọn để lúc chạy mạng không phụ thuộc nó | ~0,002, nhỏ là bình thường |
| **`grdn` (grad norm)** | Độ lớn tổng của hướng sửa ở step đó. Nhảy vọt bất thường = train không ổn định | ~9 |
| **`data_s` / `updt_s` / `smp/s`** | Thời gian chờ đọc dữ liệu / thời gian GPU tính một step / số khung xử lý mỗi giây. `data_s` lớn = nghẽn ở đọc video, tăng `num_workers` | L4: `updt_s` 0,25 s, ~4 step/s |
| **`num_workers`** | Số tiến trình đọc và giải mã video song song cho dataloader | 2 ở nhà, 4 trên Colab |
| **AMP (`use_amp`)** | Tính bằng số 16 bit thay vì 32 bit: nhanh hơn, ít bộ nhớ hơn, gần như không mất độ chính xác | `policy.use_amp: true` |
| **chuẩn hoá (normalization)** | Trước khi vào mạng, mỗi góc khớp / action được trừ trung bình, chia độ lệch chuẩn tính từ dataset; lúc chạy đổi ngược lại. Lưu trong `policy_preprocessor*` / `policy_postprocessor*` | Mỗi dataset có thống kê riêng, nên không trung bình trọng số được giữa hai checkpoint train trên hai dataset |
| **`chunk_size`** | ACT đoán một lần cả chuỗi action tới (action chunking) | 50 action ~ 1,7 s |
| **`n_action_steps`** | Làm bao nhiêu action trong chuỗi rồi mới nhìn ảnh, đoán lại. Các action chờ nằm trong hàng đợi (`_action_queue`) | 20 |
| **temporal ensembling** | Đoán lại MỖI bước, action chạy = trung bình có trọng số các chuỗi đoán chồng lên nhau (bài báo ACT) | Ở đây tệ hơn và chậm: đã bỏ |
| **checkpoint / `last`** | Bản lưu trọng số tại một step (`checkpoints/010000/`). `last` trỏ tới bản mới nhất, không phải bản tốt nhất | Vòng 2: `last` 68 %, ck 10k 85 % (100 seed) |
| **`pretrained_model/`** | Thư mục dùng được của checkpoint: `config.json` + `model.safetensors` + bộ chuẩn hoá. Đưa thẳng cho `eval_policy --policy` | |
| **resume** | Train tiếp từ checkpoint cuối sau khi bị ngắt (giữ cả trạng thái optimizer, step) | `lerobot-train --resume=true` |
| **train từ đầu / fine-tune** | Từ đầu: trọng số ngẫu nhiên (trừ ResNet18 đã học sẵn ImageNet). Fine-tune: bắt đầu từ một checkpoint đã train. Với LeRobot 0.7, `--policy.path` thay thống kê chuẩn hoá bằng của dataset mới (SmolVLA nhạy, ACT ít nhạy) | DAgger: fine-tune; train từ đầu kém hơn |
| **vòng kín (closed loop) / lỗi cộng dồn** | Lúc chấm không có thầy: action của mạng đổi cảnh, cảnh mới vào lại mạng. Lệch nhỏ cộng dồn đưa tay tới cảnh chưa từng thấy | Lý do loss thấp mà vẫn gắp hỏng |
| **DAgger kiểu thầy tiếp quản** | AI lái `t_b` bước (15-250), thầy reset từ tư thế hiện tại và làm nốt; chỉ ghi đoạn thầy làm. `ai_ok`: AI tự xong (bỏ), `teacher_ok`: ghi, `teacher_fail` / `teacher_slow` (> 400 khung): bỏ | `learning/dagger.py` |
| **gộp dataset (merge)** | Nối nhiều dataset LeRobot thành một để train | `learning/merge_datasets.py` |
| **gộp checkpoint (ensemble)** | Chạy nhiều mạng cùng lúc, lấy trung bình action mỗi bước. Khác **trung bình trọng số** (gộp thành một mạng) | 3 mạng: 77,8 -> 84,8 % |
| **dữ liệu đa mốt (multimodal)** | Cùng một cảnh mà dữ liệu có hai cách làm khác nhau; mạng học trung bình hai cách, ra cách thứ ba sai | Hai thầy (gốc + min-jerk); hai mạng gộp lại đôi khi cũng vậy |
| **bộ chấm 774 seed** | Seed 0-199, seed cố định >= 200, 2000-2499; không trùng seed train (3000+) và DAgger (6000+) | `sim_setup.EVAL_SEEDS` |
| **gần / xa** | Vật cách trục khớp 1 dưới / từ 37 cm. Xa thì tay vươn gần hết, kẹp nghiêng nên khó | |
| **kẹp được mà hỏng / chưa kẹp được** | Hai kiểu hỏng: mang, thả kém / tìm, tiếp cận vật kém | `grasped_but_failed` / `never_grasped` |
| **`close_err_mm`** | Lần đầu mạng khép kẹp, đầu kẹp lệch tâm vật bao nhiêu mm (x, y, z) | Xem "kẹp vào không khí" |
| **nhiễu khi chấm** | Tỉ lệ đo trên n seed lệch khoảng ±sqrt(p(1-p)/n). p ~ 0,8: 100 seed ±4 điểm, 774 seed ±1,4 điểm. Cách đọc: [so_tay_debug_ai.md](so_tay_debug_ai.md) mục 3 | 85 % trên 100 seed thành 77,8 % trên 774 |
| **s200** | 200 seed phân tầng (2500–2699), mỗi ô vị trí một seed; dùng chọn checkpoint | `quick(..., limit=200)` trong notebook |
| **cosine schedule** | lr giảm mượt về 0 ở cuối lần train; checkpoint cuối thường tốt nhất | `act_finetune.yaml` |
| **flow matching** | Cách SmolVLA sinh action: bắt đầu từ nhiễu ngẫu nhiên rồi khử nhiễu; nên mỗi lần đoán có nhiễu khác | `eval_policy --noise fixed` |
### Đọc log khi train: khi nào dừng sớm

Một lần train dài 4-6 giờ; phần lớn lỗi lộ ra trong **5-15 phút đầu**. Kỹ sư không chờ hết rồi mới xem: đọc đầu log, theo dõi loss vài
trăm step đầu, chấm nhanh checkpoint đầu tiên, sai thì dừng ngay.

**1. Đầu log (giây đầu tiên): kiểm tra đúng thứ mình định train.**

| Dòng | Xem gì | Ví dụ SmolVLA (Colab mục 8) |
|---|---|---|
| `lerobot-train ...` | Lệnh đầy đủ: đúng config, đúng dataset, đúng checkpoint xuất phát | `--policy.path=lerobot/smolvla_base`, `rename_map` top -> camera1 |
| `dataset.num_episodes / num_frames` | Đúng số ván đã ghi + gộp chưa (gộp thiếu phần nào là thấy ngay) | 2 100 ván, 318 405 khung |
| `num_learnable_params / num_total_params` | Đúng kiến trúc, đúng phần được train | 100M / 450M (phần nhìn bị khoá) |
| `Auto-scaling LR scheduler ...` | Lịch lr thực tế | warmup 666, giảm dần tới step 20 000 |
| `Output dir` | Lưu đúng chỗ (Drive), không ghi đè lần train khác | `MyDrive/vla/outputs/train/smolvla_dagger4_colab` |

**2. Vài trăm step đầu: loss phải giảm rõ.** Mốc tham khảo của chính dự án (đối chiếu đúng loại train):

| Loại | Loss đầu | Sau ~1-5k step | Ghi chú |
|---|---|---|---|
| ACT từ đầu (`act_scratch`) | ~10 (step 50) | ~0,13-0,14 (step 5k) | phần lớn là `kld_loss` lúc đầu |
| ACT train tiếp (`act_finetune`) | ~0,07 | ~0,07 | đã học sẵn nên gần như phẳng là đúng |
| SmolVLA fine-tune | 0,70 (step 100) | 0,36 (200), 0,15 (1,7k) | grad norm 5 -> 1,5 |

**3. Dấu hiệu dừng ngay (không chờ):**

| Thấy gì | Thường là | Làm gì |
|---|---|---|
| `loss: nan` / `inf` | lr quá lớn, dữ liệu lỗi, chia cho 0 khi chuẩn hoá | dừng, giảm lr, kiểm tra thống kê dataset |
| Loss **không giảm** sau ~1 000 step (vẫn ở mức đầu) | sai dữ liệu (camera trống, action toàn 0), sai chuẩn hoá, lr = 0 | dừng, mở dataset xem vài khung (notebook mini ô 1b) |
| Loss giảm rồi **tăng vọt**, `grdn` nhảy gấp 10-100 lần | lr quá lớn | dừng, giảm lr / thêm warmup |
| Loss giảm **quá nhanh về ~0** (vd < 0,01) | rò dữ liệu, học thuộc dataset quá nhỏ | dừng, kiểm tra số ván, seed train trùng seed chấm |
| `data_s` lớn gần bằng `updt_s` | GPU chờ đọc video | không cần dừng: tăng `num_workers` lần sau |
| Lỗi CUDA out of memory | batch quá lớn / chạy chung GPU | giảm `batch_size` |

**4. Loss đẹp chưa đủ: chấm nhanh checkpoint đầu.** Loss chỉ đo "đoán giống thầy trên dữ liệu đã thấy", không đo robot gắp được không
(vòng kín, lỗi cộng dồn). Checkpoint đầu tiên ra là chấm ngay 100 seed (`eval_policy --limit 100`, ~5-10 phút): 0-10 % trong khi lần
trước cùng mốc được 50 % là có vấn đề, dừng sớm đỡ mất mấy giờ. Kết luận cuối cùng vẫn phải chấm đủ 774 seed.

**5. Nên bật / giữ log gì:**
- `log_freq: 100` (mỗi 100 step một dòng: đủ dày để thấy xu hướng, không làm chậm).
- `save_freq`: checkpoint đều đặn để train tiếp được khi Colab ngắt (ACT 5-10k step; SmolVLA 10k vì mỗi checkpoint ~1 GB).
- Chép log lên Drive (notebook làm sẵn: `/content/<tên>.log`); ghi kết quả từng lần vào sổ tay này (mục "Kết quả").
- Muốn xem biểu đồ loss: Weights & Biases (`--wandb.enable=true`, cần tài khoản W&B + `wandb login`), so được nhiều lần train trên một
  trang. Chưa bật vì log chữ + bảng mốc ở trên đã đủ cho vài lần train một ngày.

## 8. Tra cứu thêm

- Bảng kết quả hiện tại và lệnh hay dùng: [`README.md`](../README.md).
- Cách mô phỏng và policy viết tay chạy: [`guide_vi.md`](guide_vi.md).
- Quy ước làm việc cho agent: [`AGENTS.md`](../AGENTS.md).
- [LeRobot](https://github.com/huggingface/lerobot) và tài liệu của nó: định dạng dataset, train, đánh giá.
- [Buttergipfeli/robotics](https://github.com/Buttergipfeli/robotics): ví dụ gọn nhất của đúng lộ trình này (thầy giáo sim -> ACT -> tay thật).
- [Soarm101_Mujoco](https://github.com/asdqwe9501/Soarm101_Mujoco): thầy giáo -> SmolVLA -> RL tinh chỉnh, có công cụ phân tích kẹp hỏng.
