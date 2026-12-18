# `<METHOD> <path>` — <Tên nghiệp vụ>

| Mục | Giá trị |
|---|---|
| operationId | `<operationId>` |
| Tag | <nhóm API> |
| Người tạo | <tác giả> |
| Ngày tạo | <ngày> |
| Người cập nhật | <người sửa> |
| Ngày cập nhật | <ngày> |
| Trạng thái | <đề xuất / đã xác nhận / đã triển khai và căn cứ> |
| Contract máy đọc | <file và operation hoặc tình trạng thiếu> |
| Liên quan | <liên kết yêu cầu, màn hình và section, consumer khác> |

## 1. Mục đích

<Người sử dụng, kết quả nghiệp vụ và giới hạn phạm vi>

## 2. Xác thực và phân quyền

| Điều kiện | Nơi thực thi | Khi từ chối |
|---|---|---|
| <phiên, vai trò, phạm vi tài nguyên> | <nguồn> | <hành vi> |

## 3. Bảng dữ liệu tương tác

| Bảng hoặc dịch vụ | Thao tác | Cột hoặc khóa | Điều kiện và giao dịch |
|---|---|---|---|
| <nguồn> | <đọc, ghi> | <dữ liệu> | <ràng buộc> |

## 4. Dữ liệu nhận vào (request)

| Vị trí | Tên | Kiểu | Bắt buộc | Ràng buộc và mặc định | Ý nghĩa |
|---|---|---|---|---|---|
| <path, query, header, body> | <field> | <kiểu> | <có hoặc không> | <null, giới hạn> | <nghiệp vụ> |

## 5. Dữ liệu trả ra (response thành công)

| HTTP | Điều kiện | Dữ liệu chính và liên kết schema |
|---|---|---|
| <status> | <khi nào> | <kết quả> |

## 6. Logic xử lý

1. <Điều kiện đầu vào, thứ tự kiểm tra và mã lỗi tương ứng ở mục 9>
2. <Thao tác nghiệp vụ, thay đổi dữ liệu và tác động liên quan>
3. <Kết quả và điều kiện hoàn tất>

## 7. Validation

| Tầng | Đối tượng | Quy tắc | Khi vi phạm |
|---|---|---|---|
| <tầng> | <field hoặc trạng thái> | <quy tắc> | <hành vi và mã lỗi ở mục 9 nếu trả lỗi cho client> |

## 8. Xử lý lỗi

| Bước | Nguyên nhân | Khôi phục nội bộ | Dữ liệu đã thay đổi |
|---|---|---|---|
| <bước> | <lỗi> | <rollback, thử lại> | <tác động> |

## 9. Lỗi trả ra cho client

<Cấu trúc lỗi và tên trường thực tế trong response. Phân biệt dữ liệu API trả về với nội dung client tự dịch.>

| HTTP | Mã lỗi | Message key | Message lỗi | Điều kiện | Cách client xử lý và nguồn |
|---|---|---|---|---|---|
| <status> | <errorCode đã xác minh> | <key và nguồn API hoặc i18n> | <nội dung chính xác theo locale, gồm biến thay thế> | <tình huống> | <vị trí hiển thị, fallback và nguồn xác minh> |

## 10. Kiểm chứng

| Tình huống và đầu vào | Mong đợi | Kết quả thực tế và bằng chứng |
|---|---|---|
| <ca kiểm thử> | <phản hồi và tác động> | <đã chạy hoặc chưa chạy> |

## 11. Câu hỏi còn mở

<Điểm chưa xác nhận, ảnh hưởng và nguồn cần đối chiếu>

## 12. Lịch sử thay đổi

| Ngày | Người | Thay đổi |
|---|---|---|
| <ngày> | <người sửa> | <nội dung> |
