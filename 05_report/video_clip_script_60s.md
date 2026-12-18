# 60-Second Camera Reflection Script (`clip.mp4`)

## Vietnamese Version (~55 seconds)
> Xin chào cô và các bạn, em là Nguyễn Hoàng Quân, MSSV K234131618. Trong đồ án EMM4010 này, em đóng vai trò Utilities Pricing Analyst cho Thành phố Palo Alto để tái thiết kế biểu giá sạc xe điện công cộng (53 cổng Level 2 tại 8 bãi đỗ xe) mà không cần đầu tư thêm phần cứng.
>
> Từ dữ liệu mở 259.415 phiên sạc, em phát hiện một thí nghiệm tự nhiên rất sạch vào ngày 01/08/2017: cả 8 trạm đều thu phí điện $0.23/kWh, nhưng 7 trạm áp phí quá giờ $2/giờ còn Thư viện Rinconada được miễn. Mô hình TWFE Difference-in-Differences chứng minh phí quá giờ giảm thời gian chiếm chỗ tới 24,2 phút mỗi phiên, trong đó 75% đến từ việc loại bỏ người đỗ xe cả ngày và 25% từ thay đổi hành vi cá nhân — còn phí điện đơn thuần gần như không giảm chiếm chỗ.
>
> Kết hợp độ co giãn nhân quả này vào bài toán tối ưu phi tuyến, biểu giá tối ưu đề xuất là $0.30/kWh giờ cao điểm, $0.21/kWh giờ thấp điểm, phí quá giờ $3.75/giờ sau 15 phút vào ban ngày trên cả 8 trạm, và miễn phí quá giờ $0/giờ ban đêm. Giải pháp này đảo ngược lỗ -$3.130/năm thành lãi +$12.725/năm (OCR = 1,12) đồng thời cắt giảm 58,1% giờ chiếm chỗ cao điểm. Cảm ơn cô đã lắng nghe!

## English Version (~55 seconds)
> Hello, I'm Nguyen Hoang Quan (ID K234131618). As a Utilities Pricing Analyst for the City of Palo Alto, I redesigned the city's public EV charging tariff across 53 Level 2 ports with zero hardware CapEx.
>
> Auditing 259,415 charging sessions uncovered a clean August 1, 2017 natural experiment: all 8 sites introduced $0.23/kWh energy pricing, but only 7 sites added a $2/hr overstay fee while Rinconada Library was exempted. Two-Way Fixed Effects DiD identifies a causal -24.2 min/session drop in idle squatting — 75% from squatter exit and 25% from within-driver discipline — while energy pricing alone did not reduce idling.
>
> Feeding this causal elasticity into a constrained nonlinear optimizer yields an optimal joint tariff: $0.30/kWh peak, $0.21/kWh off-peak, $3.75/hr daytime overstay after 15 minutes across all 8 sites, and $0/hr overnight. It swings Palo Alto from a -$3,130/yr deficit to a +$12,725/yr surplus (OCR 1.12) while cutting peak idle port-hours by 58.1%. Thank you!
