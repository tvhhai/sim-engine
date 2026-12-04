# Giai đoạn làm theo lệnh chữ (hộp + bóng, SmolVLA)

Mục tiêu: robot đổi vật gắp theo câu lệnh ("gắp hộp" / "gắp bóng") trên cùng một cảnh. ACT không đọc lệnh chữ nên giai đoạn này dùng SmolVLA; kết quả ACT giữ trong `bao_cao_ai_2026-12-01.md`, không làm thêm ở đây.

## Công cụ

- `learning/two_objects.py`: cảnh hai vật (hộp + bóng 4 cm, cùng màu đỏ, bát cố định), bố cục cố định A / B (đổi chỗ hộp và bóng) và bố cục theo seed (`layout_for_seed`).
- Bộ chấm theo ID vật: **đạt** khi đúng vật được yêu cầu vào bát; ghi thêm vật tay chọn (gần đầu kẹp nhất lúc khép lần đầu) và vật kia có vào bát không.
- Kiểm cảnh bằng thầy viết tay: `python -m sim_engine.learning.two_objects --teacher` phải ra 4/4 (2 bố cục × 2 lệnh). Test: `sim_engine/tests/test_two_objects.py`.
- Chạy trên Colab: `learning/colab/so101_lenh_colab.ipynb` (chuẩn bị, kiểm thầy, thăm dò SmolVLA, đọc kết quả).

## Kết quả thăm dò (2026-12-04, SmolVLA 30k, L4)

Checkpoint chỉ học hộp (lệnh "red box"), `--n-action-steps 10`. Thầy viết tay: 4/4, chọn đúng vật 4/4.

| Bố cục | Lệnh | Đạt | Tay chọn | Vật kia vào bát |
|---|---|---|---|---|
| A (hộp ở góc 35°) | hộp | không (500 bước) | hộp | không |
| A | bóng | không | hộp | không |
| B (hộp ở góc 5°) | hộp | không (500 bước) | hộp | không |
| B | bóng | không | hộp | không |

- **Tổng: 0/4 đạt, chọn đúng vật 2/4.** Cả hai lệnh bóng đều chọn hộp, ở cả hai bố cục (hộp nằm hai phía khác nhau): robot **không đổi vật theo lệnh**, và không phải do "luôn đi cùng một phía".
- Lệnh hộp chọn đúng vật nhưng vẫn không đưa vào bát được trong 500 bước. Chưa rõ do vật kia làm nhiễu cảnh hay do cùng độ khó như bóng/hộp ở r ≈ 27-30 cm; chưa tách.
- Chỉ 4 lượt, một checkpoint: đủ để quyết định hướng, chưa đủ ước lượng tỉ lệ.

## Bước tiếp theo

1. Thu demo hai vật: 25 bố cục train × 2 lệnh = 50 demo (mỗi bố cục thầy làm một ván gắp hộp, một ván gắp bóng). Seed train tách khỏi seed chấm.
2. Fine-tune SmolVLA trên 50 demo hai vật + hai bộ demo một vật cũ.
3. Chấm 20 lượt: 10 bố cục ngoài tập demo × 2 lệnh; chấm cả checkpoint cũ và mới trên cùng 20 lượt, báo riêng từng lệnh, "chọn đúng vật" và "đưa vào bát".

50 demo là ngân sách khởi đầu, chưa được chứng minh đủ.
