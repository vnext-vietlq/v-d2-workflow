# Báo cáo Code Review — {{Tên feature / thay đổi}}

## 1. Kết luận

**Đánh giá:** `{{Approve | Need Changes | Suggestions | Insufficient Evidence}}`

{{Kết luận ngắn: thay đổi đáp ứng yêu cầu đến đâu, vấn đề chính và điều kiện để có thể chấp nhận.}}

| Mức độ    |   Số finding |
| --------- | -----------: |
| Critical  | {{Số lượng}} |
| Important | {{Số lượng}} |
| Minor     | {{Số lượng}} |

**Cần xử lý trước:** {{ID finding và lý do ưu tiên; hoặc “Không có finding cần sửa”.}}

## 2. Phạm vi và căn cứ review

| Nội dung                     | Chi tiết                                                      |
| ---------------------------- | ------------------------------------------------------------- |
| Yêu cầu / tài liệu đối chiếu | {{Ticket, plan, acceptance criteria hoặc yêu cầu người dùng}} |
| Chế độ review                | {{Working-tree / Staged / Commit / Branch}}                   |
| Revision / snapshot          | {{Commit, base/head hoặc fingerprint của index/worktree}}     |
| Phạm vi thay đổi             | {{Feature, thư mục hoặc danh sách file}}                      |
| Ngữ cảnh đã đọc thêm         | {{Callers, shared code, API contract, tests liên quan}}       |
| Chưa kiểm tra được           | {{Phần thiếu evidence và ảnh hưởng tới kết luận}}             |

### Skill và convention đã áp dụng

| Skill / tài liệu | Áp dụng vào                     | Kết quả đối chiếu                                          |
| ---------------- | ------------------------------- | ---------------------------------------------------------- |
| {{Skill đã đọc}} | {{File/function hoặc behavior}} | {{Phù hợp / Finding F-01 / Chưa đủ bằng chứng, kèm lý do}} |

## 3. Danh sách findings

| ID   | Mức độ                           | Vị trí             | Vấn đề             | Ảnh hưởng                               |
| ---- | -------------------------------- | ------------------ | ------------------ | --------------------------------------- |
| F-01 | {{Critical / Important / Minor}} | {{Link file:line}} | {{Tiêu đề cụ thể}} | {{Hậu quả đối với người dùng/hệ thống}} |

_Nếu không có finding: ghi “Không phát hiện vấn đề trong phạm vi đã kiểm tra”, kèm giới hạn ở mục 2._

### F-01 — {{Tiêu đề mô tả lỗi}}

**Mức độ:** {{Severity}}

**Vị trí:** {{Link file:line, function và diff side nếu cần}}

**Điều kiện xảy ra**

{{Input, trạng thái hoặc chuỗi thao tác cụ thể làm xuất hiện vấn đề.}}

**Behavior mong đợi → thực tế**

- Mong đợi: {{Theo yêu cầu hoặc contract đã xác minh}}.
- Thực tế: {{Behavior suy ra từ luồng code hoặc quan sát khi chạy}}.

**Bằng chứng**

{{Đoạn code liên quan và đường đi qua caller/guard/API. Giải thích vì sao guard hoặc xử lý hiện có không ngăn được lỗi. Phân biệt phân tích tĩnh với lỗi đã tái hiện.}}

**Ảnh hưởng**

{{Màn hình, người dùng, dữ liệu hoặc consumers bị ảnh hưởng; mức độ và phạm vi.}}

**Đề xuất sửa tối thiểu**

{{Thay đổi nhỏ nhất giải quyết nguyên nhân. Nếu chưa đủ căn cứ chọn cách sửa, ghi rõ thông tin cần bổ sung.}}

**Cách xác minh sau sửa**

{{Thao tác/input → kết quả mong đợi. Tham chiếu case T-01 ở mục 5 nếu có.}}

## 4. Ảnh hưởng và tương thích

| Thành phần liên quan     | Thay đổi / rủi ro                             | Căn cứ                     |
| ------------------------ | --------------------------------------------- | -------------------------- |
| Behavior hiện có         | {{Giữ nguyên hoặc thay đổi gì}}               | {{Source/spec/test}}       |
| Shared code và consumers | {{Nơi dùng trực tiếp/gián tiếp bị ảnh hưởng}} | {{Call sites đã kiểm tra}} |
| API / dữ liệu            | {{Contract đã xác minh hoặc điểm chưa rõ}}    | {{Spec/source}}            |
| Compatibility            | {{Case cũ cần bảo toàn}}                      | {{Behavior/test hiện có}}  |

## 5. Kiểm thử và checklist xác minh

### Kiểm tra đã thực hiện

| Kiểm tra / lệnh                | Phạm vi           | Kết quả thực tế                       |
| ------------------------------ | ----------------- | ------------------------------------- |
| {{Lệnh hoặc thao tác đã chạy}} | {{File/behavior}} | {{Pass / Fail / Blocked và evidence}} |

### Cases cần xác minh

| ID   | Finding / yêu cầu | Thao tác / input              | Kết quả mong đợi         | Trạng thái |
| ---- | ----------------- | ----------------------------- | ------------------------ | ---------- |
| T-01 | F-01              | {{Case tái hiện lỗi}}         | {{Behavior đúng}}        | Chưa chạy  |
| T-02 | {{Yêu cầu}}       | {{Case regression liên quan}} | {{Behavior cũ được giữ}} | Chưa chạy  |

_Chỉ ghi Pass khi đã chạy và quan sát kết quả. Code inspection hoặc CI có sẵn được ghi riêng, không thay cho test do reviewer thực hiện._

## 6. Việc cần làm tiếp

- [ ] {{Sửa finding cụ thể, ví dụ F-01}}.
- [ ] {{Bổ sung thông tin còn thiếu để xác minh một kết luận}}.
- [ ] {{Chạy lại case/lệnh cụ thể sau sửa}}.

**Điều kiện review lại:** {{Những thay đổi và bằng chứng cần có để cập nhật verdict.}}
