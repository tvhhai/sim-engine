# Demo cũ trên Google Drive cần xoá tay (Drive connector không xoá được)

Nguồn: tìm trên Drive (trang đầu kết quả, chưa phải toàn bộ). Chỉ là **demo / dataset zip** của pipeline cũ (camera rear / top, bát xanh). KHÔNG xoá checkpoint (`outputs/`, `train/`, `pretrained_model`) và notebook.
Tìm nhanh trong Drive: gõ `so101_` hoặc `zp_` hoặc `dg_` hoặc `smol10k`, lọc loại "Lưu trữ (.zip)".

## MyDrive/vla/datasets (thư mục cha 1BR50bl00…)
- so101_ballrec3am_p0 … p5.zip; so101_ballrec3am2_p0 … p5.zip; so101_ballrec3bc_p0 … p5.zip
- so101_ballrecover_v2_p0 … p5.zip
- so101_ball4v2x_reartopwrist_p0 … p9.zip
- so101_bbv2_ball1000_rearwrist.zip (1,2 GB); so101_two_rearwrist.zip

## Thư mục cha 1AJCndLW… (cam_b)
- so101_bbv2_rearwrist.zip (0,9 GB); so101_four_rearwrist.zip (0,9 GB); so101_four_all_rearwrist.zip (0,9 GB)
- so101_rec_box_bc.zip, so101_rec_box_md.zip, so101_rec_ball_bc.zip, so101_rec_ball_md.zip
- smol10k_recovery48.zip (và smol10k_recovery.zip nếu có)

## zone_pilot/datasets (thư mục cha 1rqna-1zE…)
- dg_box_bc.zip, dg_sphere_bc.zip, dg_sphere_md.zip, zp_red_box.zip, zp_red_sphere.zip, zp_smol_v1.zip (nếu còn)

Giữ lại: `colab_7500.zip` (chưa rõ nội dung, kiểm tra trước), mọi notebook `.ipynb`, mọi thư mục `train/`, `eval/`, `report/`.
Sau khi xoá nhớ **Thùng rác → Xoá vĩnh viễn** để lấy lại dung lượng cho train 30k (cần ~30 GB trống).
