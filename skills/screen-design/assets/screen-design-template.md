# {{SCREEN_ID}} — {{SCREEN_NAME}}

## A. Thông tin màn hình

- SCREEN-ID: {{SCREEN_ID}}
- Tên màn hình: {{SCREEN_NAME}}
- Version: 1.0
- Ngày tạo: {{SCREEN_CREATED}}
- Ngày cập nhật: {{SCREEN_UPDATED}}
- Người tạo: {{SCREEN_AUTHOR}}
- Phạm vi baseline: {{SCREEN_STATUS}}
- Tài liệu liên quan: {{SCREEN_LINKS}}
- Figma: {{SCREEN_FIGMA}}

| Route và alias | Tham số động, ràng buộc | Query, mặc định, reset | Locale và chuyển hướng |
|---|---|---|---|
| {{SCREEN_ROUTE}} | {{SCREEN_PARAMS}} | {{SCREEN_QUERY}} | {{SCREEN_REDIRECT}} |

### Ảnh màn hình từ Figma

{{SCREEN_IMAGE_SOURCE_AND_STATUS}}

## B. Mục đích và quyền truy cập

{{SCREEN_USERS_AND_PURPOSE}}

| Điều kiện vào | Quyền xem và thao tác | Nơi kiểm tra | Thiếu quyền, phiên hoặc dữ liệu |
|---|---|---|---|
| {{SCREEN_PREREQUISITES}} | {{SCREEN_PERMISSIONS}} | {{SCREEN_ENFORCEMENT}} | {{SCREEN_DENIAL}} |

## C. Mô tả chi tiết theo section màn hình

### C.1. {{SCREEN_SECTION_NAME}}

#### Mục đích và điều kiện hiển thị

{{SCREEN_SECTION_VISIBILITY_AND_EVIDENCE}}

#### Trường và nội dung hiển thị

| Nhãn | Loại nội dung | Nguồn | Mặc định | Hiển thị, sửa, khóa |
|---|---|---|---|---|
| {{SCREEN_LABEL}} | {{SCREEN_TYPE}} | {{SCREEN_SOURCE}} | {{SCREEN_DEFAULT}} | {{SCREEN_EDITABILITY}} |

#### API sử dụng tại section

| API | Khi gọi | Điều kiện và thứ tự | Kết quả cập nhật |
|---|---|---|---|
| {{SCREEN_API}} | {{SCREEN_TRIGGER}} | {{SCREEN_ORDER}} | {{SCREEN_RESULT}} |

#### Mapping response API → màn hình

| API và field | Vị trí | Chuyển đổi | Null, thiếu, ngoài danh mục |
|---|---|---|---|
| {{SCREEN_RESPONSE}} | {{SCREEN_TARGET}} | {{SCREEN_FORMAT}} | {{SCREEN_FALLBACK}} |

#### Mapping dữ liệu màn hình → request API

| Thao tác | Nguồn | API và field đích | Chuyển đổi, bỏ qua hoặc gửi null |
|---|---|---|---|
| {{SCREEN_ACTION}} | {{SCREEN_INPUT}} | {{SCREEN_REQUEST}} | {{SCREEN_TRANSFORM}} |

#### Actions

##### {{SCREEN_ACTION}}

{{SCREEN_ACTION_CONDITIONS_CONFIRMATION_EFFECTS_AND_FAILURES}}

#### Validation phía frontend

| Trường | Quy tắc | Thời điểm | Thông báo và vị trí | Chặn thao tác hoặc API |
|---|---|---|---|---|
| {{SCREEN_INPUT}} | {{SCREEN_RULE}} | {{SCREEN_TIMING}} | {{SCREEN_MESSAGE}} | {{SCREEN_BLOCKING}} |

#### Trạng thái và ảnh hưởng giữa các section

{{SCREEN_LOADING_EMPTY_ERROR_RETRY_AND_DEPENDENCIES}}

## D. Luồng xử lý toàn màn hình

{{SCREEN_INITIALIZATION_INTERACTIONS_AND_EXIT}}

## E. Danh mục API và nguồn contract

| Method và endpoint | operationId | Section | Thiết kế API và contract | Trạng thái |
|---|---|---|---|---|
| {{SCREEN_ENDPOINT}} | {{SCREEN_OPERATION}} | {{SCREEN_SECTION_NAME}} | {{SCREEN_CONTRACT}} | {{SCREEN_API_STATUS}} |

## F. Quy tắc nghiệp vụ, ngoại lệ và câu hỏi mở

{{SCREEN_RULES_EXCEPTIONS_AND_OPEN_QUESTIONS}}

## G. Kiểm chứng và tài liệu tham chiếu

| Phạm vi | Yêu cầu và mã nguồn | Kiểm chứng thực tế | Sai lệch hoặc chưa xác minh |
|---|---|---|---|
| {{SCREEN_SCOPE}} | {{SCREEN_REFERENCES}} | {{SCREEN_CHECKS}} | {{SCREEN_GAPS}} |
