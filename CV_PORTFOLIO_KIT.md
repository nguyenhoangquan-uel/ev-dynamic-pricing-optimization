# CV & Portfolio Packaging Kit — Dynamic EV Pricing & Overstay Optimization

Tài liệu này chứa sẵn nội dung chuẩn ATS & chuẩn phỏng vấn để bạn **copy-paste trực tiếp** vào CV (Tiếng Anh / Tiếng Việt), LinkedIn, và dùng để trả lời phỏng vấn vị trí **Data Analyst / Pricing Analyst / Business Intelligence Analyst / Quantitative Analyst**.

---

## 1. CV Project Entry — Bản Tiếng Anh (Chuẩn ATS, Công thức XYZ)

### Option A: Dành cho vị trí **Data Analyst / Business Analyst**
**Dynamic EV Charging Pricing & Overstay Penalty Optimization** | *Python, Econometrics (DiD), SciPy, Matplotlib*  
*[GitHub Repo Link] | Self-Initiated Capstone Analytics Project*
- Audited **259,415** municipal EV charging records (2011–2020) via an automated 9-rule Python ETL pipeline and built a **53-port minute-level occupancy grid**, uncovering an unpriced overstay loophole at Rinconada Library (`0%` penalty billing; `38.1 min` mean idle vs. `15.8 min` at penalized sites) and a `-$3,130/yr` operating deficit.
- Exploited Palo Alto's Aug 2017 tariff launch as a natural experiment using **Two-Way Fixed Effects DiD** (`N = 184,301`), proving overstay fees causally cut idle squatting by **`-24.2 min/session`** (95% bootstrap CI `[-27.4, -20.9]`), and decomposing the impact via **Within-User Fixed Effects** (`9,384` repeat drivers) into **75% squatter exit** vs. **25% behavioral discipline**.
- Formulated a **constrained nonlinear tariff optimizer (SLSQP + Erlang-B congestion recapture)** recommending Time-of-Use pricing (`$0.30/$0.21/kWh`), `$3.75/hr` daytime overstay (15m grace), and `$0/hr` overnight—delivering a **`+$15,855/yr` net surplus turnaround** (`OCR 0.97 → 1.12`) and **`-58.1%` peak idle congestion** with zero hardware CapEx.

### Option B: Dành cho vị trí **Pricing / Revenue / Quantitative Analyst**
**Quasi-Experimental Causal Inference & Nonlinear Tariff Design for Municipal EV Infrastructure** | *Python, Causal Inference, Nonlinear Optimization*
- Reverse-engineered municipal EV telemetry (`259K` sessions) to identify a clean Difference-in-Differences natural experiment separating energy pricing (`$0.23/kWh`) from overstay penalties (`$2.00/hr`, 30m grace), demonstrating that energy pricing alone had zero effect on idle squatting (`+0.0%`).
- Calibrated behavioral idle-decay elasticity (`β = 0.647`) from TWFE DiD and solved a coupled **TOU Demand + Erlang-B Queueing + SLSQP** optimization model across 5 policy benchmarks, uncovering a **Pigouvian Laffer paradox** where overstay-only reform worsens deficits (`-$7.2K/yr`), whereas joint TOU + peak overstay swings P&L to **`+$12.7K/yr`** while cutting peak idle hours by **`58.1%`**.
- Stress-tested optimal policy across 4 robustness checks (`Power-Law decay`, `±50% elasticity`, `20m grace floor`, `+35% wholesale power cost shock`), demonstrating a **`+$17.2K/yr` fiscal buffer** corroborated by Palo Alto's real-world 2023–2026 rate increases.

---

## 2. CV Project Entry — Bản Tiếng Việt (Gọn, Sắc Nét)

**Tối ưu hóa Định giá Động (TOU) & Phí Quá Giờ Hệ thống Trạm Sạc Xe Điện (City of Palo Alto)** | *Python, Kinh tế lượng (DiD), Tối ưu phi tuyến (SciPy)*
- Xây dựng pipeline Python tự động kiểm toán và làm sạch **259,415 phiên sạc** (2011–2020), dựng lưới chiếm chỗ từng phút trên 53 cổng sạc và phát hiện lỗ hổng miễn phí quá giờ tại Thư viện Rinconada (`38.1 phút` chiếm chỗ/phiên, gấp 2.4 lần các trạm khác) cùng khoản lỗ vận hành `-$3,130/năm`.
- Ứng dụng mô hình nhân quả **TWFE Difference-in-Differences** & **User Fixed Effects** (`184,301 phiên`, `9,384` tài xế lặp lại), chứng minh phí quá giờ giảm chiếm chỗ **`-24.2 phút/phiên`** (75% do loại bỏ người đỗ xe cả ngày, 25% do thay đổi hành vi cá nhân), còn riêng phí điện không làm giảm chiếm chỗ.
- Giải bài toán tối ưu phi tuyến có ràng buộc (**SLSQP + hàng đợi Erlang-B**), đề xuất biểu giá TOU (`$0.30/$0.21/kWh`) kết hợp phí quá giờ ban ngày `$3.75/giờ` (ân hạn 15 phút) và miễn phí ban đêm `$0/giờ` — giúp **đảo ngược lỗ thành lãi `+$12,725/năm`** (tăng `+$15,855/năm`, `OCR = 1.12`) và **giảm `58.1%` giờ chiếm chỗ cao điểm** mà không cần đầu tư phần cứng.

---

## 3. LinkedIn Featured Project / Post Ngắn (Để Kéo Recruiter)

> **Can better pricing replace hardware CapEx in public EV charging?** ⚡📊
>
> I audited **259,415 real-world EV charging sessions** from the City of Palo Alto and uncovered a clean natural experiment: in Aug 2017, all 8 sites introduced `$0.23/kWh` energy fees, but 1 site (Rinconada Library) was exempted from the `$2/hr` overstay penalty.
>
> **3 surprising findings from my Python causal inference & optimization pipeline:**
> 1. **Energy pricing alone doesn't stop idle squatting** — Rinconada stayed stuck at `38 min/session` idle while the 7 penalized sites dropped `-24.2 min/session` (TWFE DiD).
> 2. **75% of the drop was "squatter exit"**, not individual habit change (proved via Within-User Fixed Effects across `9,384` repeat drivers).
> 3. **The Pigouvian Laffer Paradox**: Raising overstay fees *alone* cuts penalty revenue in half and *worsens* the city's deficit. Pairing **TOU energy pricing (`$0.30/$0.21/kWh`)** with **peak-only overstay (`$3.75/hr`, `$0` overnight)** swings the network from a `-$3.1K` deficit to a **`+$12.7K/yr` surplus** while freeing **`58.1%`** of peak idle port-hours — with **$0 hardware CapEx**.
>
> Full reproducible Python pipeline & executive report on GitHub: `[Link]`
> `#DataAnalytics #PricingAnalytics #CausalInference #Python #EVCharging #Optimization`

---

## 4. Bộ Câu Hỏi Phỏng Vấn Data Analyst & Cách Trả Lời Ghi Điểm

1. **"Hãy giới thiệu một dự án phân tích dữ liệu mà bạn tâm đắc nhất (60 giây)."**
   > *Trả lời*: "Dự án tôi tâm đắc nhất là tái thiết kế biểu giá sạc xe điện cho Thành phố Palo Alto từ 259,000 dòng telemetry thực tế. Thay vì chỉ vẽ dashboard mô tả, tôi phát hiện một lỗ hổng vận hành ẩn trong dữ liệu — Thư viện Rinconada bị sót không thu phí quá giờ — và biến nó thành nhóm đối chứng cho mô hình nhân quả Difference-in-Differences. Sau khi đo chính xác độ co giãn hành vi (-24.2 phút/phiên), tôi đưa vào mô hình tối ưu phi tuyến để tìm biểu giá TOU + phí quá giờ ban ngày, giúp chuyển từ lỗ -$3.1K thành lãi +$12.7K/năm và giảm 58% tắc nghẽn cao điểm mà không tốn CapEx."

2. **"Tại sao bạn dùng Difference-in-Differences thay vì chỉ so sánh trung bình trước và sau tháng 8/2017?"**
   > *Trả lời*: "Vì ngày 01/08/2017 Palo Alto áp dụng ĐỒNG THỜI hai chính sách (phí điện $0.23/kWh và phí quá giờ $2/giờ), đồng thời còn có yếu tố mùa vụ và tăng trưởng xe EV. Nhờ Rinconada chỉ chịu phí điện mà không chịu phí quá giờ, DiD tách rạch ròi tác động của phí quá giờ ra khỏi phí điện và xu hướng thời gian."

3. **"Kết quả nào khiến bạn bất ngờ nhất khi làm dự án này?"**
   > *Trả lời*: "Có hai bất ngờ lớn: Thứ nhất, khi thêm User Fixed Effects, tác động giảm từ -24.2 phút xuống -6.2 phút — cho thấy 75% hiệu quả của phí quá giờ là cơ chế sàng lọc đẩy người đỗ xe chiếm chỗ cả ngày ra khỏi hệ thống. Thứ hai, tăng phí quá giờ một mình lại làm lỗ nặng hơn (nghịch lý Laffer Pigouvian) do doanh thu phạt giảm mạnh khi người dùng rút dây sớm."

4. **"Làm sao bạn chắc chắn kết quả tối ưu không bị nhạy cảm quá mức với giả định?"**
   > *Trả lời*: "Tôi xây dựng 4 bài stress-test định lượng: đổi dạng hàm suy giảm sang Power-Law (S1), biến thiên độ co giãn cầu ±50% (S2), áp sàn ân hạn 20 phút (S3), và sốc tăng +35% giá điện bán buôn (S4). Kết quả cho thấy phương án đề xuất luôn giữ mức giảm tắc nghẽn 45–60% và tạo vùng đệm tài chính +$17.2K/năm so với hiện trạng."

---

## 5. Hướng Dẫn Đẩy Lên GitHub Sạch Đẹp (3 Lệnh PowerShell)

File `.gitignore` đã được cấu hình sẵn để **tự động loại trừ** file CSV 85MB, file ZIP, video `.mp4`, và thư mục `_archive_old/` — giúp repo GitHub nhẹ (< 3 MB), hiển thị trực tiếp cả 5 biểu đồ đẹp trên trang chủ `README.md`.

Mở PowerShell tại thư mục `ECSM` và chạy:
```powershell
git init
git add .
git commit -m "feat: Dynamic EV charging pricing & overstay optimization (DiD + SLSQP)"
```
Sau đó tạo một repo mới trên GitHub (ví dụ: `ev-dynamic-pricing-optimization`) và chạy:
```powershell
git branch -M main
git remote add origin https://github.com/<USERNAME>/ev-dynamic-pricing-optimization.git
git push -u origin main
```
*(Gợi ý: ghim repo này vào mục **Pinned Repositories** trên GitHub và đính kèm link vào phần Projects trên CV & LinkedIn!)*
