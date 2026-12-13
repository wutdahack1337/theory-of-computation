- Tách code giữa frontend (web app) và backend cho dễ báo cáo vì thầy sẽ hỏi về backend
- Viết frontend và backend đơn giản nhất có thể (về mặt code)
- 7 tabs về máy bán hàng tự động:
1. Giới thiệu ngắn gọn và hướng dẫn sử dụng 
2. UI máy bán hàng có thể tương tác 
3. Cấu hình & quản lý máy 
4. Bảng chuyển trạng thái 
5. Đồ thị trạng thái và nhật ký bước chạy (luôn xuất hiện chung với màn hình 2, 6, 7)
6. Kiểm thử chuỗi đầu vào
7. Chọn kịch bản có sẵn: mua thành công, thiếu tiền, dư tiền, hết hàng,...

- implement từng bước để tao có thể nắm rõ components, flow và cách code
- tên biến, hardcode, docs string là tiếng việt (giữ lại những thuật ngữ chuyên dụng, ví dụ như mealy machine)

- Turn every bug we've ever fixed into a property test
- Find all implicit invariants, formally prove them or find counterexamples