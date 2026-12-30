# Quan điểm test

Danh sách để không bỏ sót khi viết test case. Chỉ lấy mục áp dụng cho màn hình hoặc API đang xét, rồi bổ sung quy tắc nghiệp vụ riêng. "Đúng spec" nghĩa là lấy giá trị cụ thể từ thiết kế. Thiết kế không ghi thì đưa vào "Cần xác nhận".

Gợi ý cách test là mặc định. Quy tắc quyết định nằm ở [SKILL.md](../SKILL.md#choose-the-test-method).

**Mục lục:** [Dữ liệu biên](#1-dữ-liệu-biên) · [Theo loại item](#2-theo-loại-item) · [Viewpoint chung](#3-viewpoint-chung) · [API](#4-api)

## 1. Dữ liệu biên

- Rỗng / null
- Min-length
- Max-length
- Vượt max-length
- Giá trị 0
- Giá trị âm
- Giá trị max
- Vượt max-value
- Full-width / half-width
- Chữ thường / chữ hoa
- Ký tự tiếng Việt có dấu / tiếng Nhật / emoji nếu hệ thống cho phép
- Ký tự đặc biệt: `' " < > & / \ % _`
- Chuỗi giống SQL: `select`, `drop table`, `' or 1=1 --`
- Chuỗi giống script: `<script>alert(1)</script>`
- Khoảng trắng đầu/cuối
- Chỉ toàn khoảng trắng
- Copy/paste
- Xuống dòng
- URL
- Email
- Số điện thoại

## 2. Theo loại item

### 2.1. Label / Text hiển thị data

**Gợi ý cách test:** Format, null và cắt chuỗi: `UT`. Tràn chữ, tooltip: `Màn hình`. Link: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Hiển thị dữ liệu cơ bản | Data hợp lệ được hiển thị đúng giá trị từ DB/API. |
| 2 | Null/empty | Nếu không có data thì hiển thị rỗng, ẩn item, fallback text hay fallback label đúng theo spec. |
| 3 | Max-length hiển thị | Dữ liệu dài có bị overflow, xuống dòng, cắt `...`, tooltip đúng theo spec không. |
| 4 | Min-length hiển thị | Dữ liệu rất ngắn vẫn canh layout đúng. |
| 5 | Ký tự đặc biệt | `' " < > &` hiển thị đúng, không vỡ HTML/UI. |
| 6 | Chuỗi giống SQL/script | Data chứa SQL/script chỉ hiển thị như text, không bị execute. |
| 7 | Khoảng trắng | Data có space đầu/cuối hoặc nhiều space giữa chuỗi có được trim / giữ nguyên đúng spec không. |
| 8 | Multi-language | Hiển thị đúng với tiếng Việt, tiếng Nhật, tiếng Anh, full-width/half-width nếu hệ thống hỗ trợ. |
| 9 | Format | Ngày, giờ, số, phần trăm, tiền tệ, đơn vị hiển thị đúng format spec. |
| 10 | Dữ liệu nhiều dòng | Nếu dữ liệu có newline thì hiển thị đúng theo spec: giữ line break hay ép về 1 dòng. |
| 11 | Clickable text | Nếu label là link thì click đúng đích, đúng query param, đúng target. |
| 12 | Quyền/điều kiện hiển thị | Label chỉ xuất hiện khi thỏa điều kiện business hoặc quyền. |

### 2.2. Textbox

**Gợi ý cách test:** Quy tắc validation và biên: `UT`. Thời điểm hiện lỗi, lưu và tải lại: `Playwright`. IME: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial state | Giá trị mặc định, placeholder, enable/disable, readonly đúng spec. |
| 2 | Required | Bỏ trống có báo lỗi đúng message và đúng timing không. |
| 3 | Min-length | Nhập ít hơn min-length nếu có rule. |
| 4 | Max-length | Nhập đúng max-length và vượt max-length. |
| 5 | Input type | Chỉ cho nhập đúng loại dữ liệu theo spec: text, number, URL, email, phone... |
| 6 | Max-value / min-value | Với textbox số: test min, max, vượt min/max, số âm, số 0, số thập phân. |
| 7 | Special characters | Nhập ký tự đặc biệt, dấu nháy, slash, backslash, `%`, `_`. |
| 8 | SQL/script string | Nhập chuỗi SQL/script để chắc chắn chỉ bị coi là input text, không gây lỗi bất thường. |
| 9 | Full-width/half-width | Hệ thống có cho phép hoặc convert đúng không. |
| 10 | Leading/trailing spaces | Có trim hay không, validation chạy trước hay sau trim. |
| 11 | All spaces | Chỉ nhập space có được coi là empty không. |
| 12 | Paste | Paste text dài, paste URL, paste text chứa xuống dòng, paste ký tự đặc biệt. |
| 13 | IME/input method | Gõ bằng IME tiếng Nhật/Vietnamese có lỗi composition không. |
| 14 | Copy/cut | Copy/cut/paste không làm hỏng validation hay format. |
| 15 | Error clear | Sau khi sửa đúng dữ liệu thì lỗi có mất đúng cách không. |
| 16 | Save/search interaction | Dữ liệu textbox có được dùng đúng trong save/search/filter không. |

### 2.3. Textarea

**Gợi ý cách test:** Giới hạn và khoảng trắng: `UT`. Lưu rồi hiển thị lại: `Playwright`. Dán từ Word/Excel, cuộn: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Required | Trống có báo lỗi không. |
| 2 | Max-length | Đúng max-length và vượt max-length. |
| 3 | Multi-line | Nhiều dòng, xuống dòng liên tiếp, dòng trống giữa chừng. |
| 4 | Paste long text | Paste đoạn text dài, text từ Word/Excel/web. |
| 5 | Special characters | Ký tự đặc biệt, HTML-like text, SQL-like text. |
| 6 | Spaces | Chỉ nhập khoảng trắng hoặc newline có bị coi là empty không. |
| 7 | Display after save | Sau lưu hiển thị lại đúng line break / đúng format spec. |
| 8 | Scroll/UI | Nội dung dài có scroll đúng, không vỡ layout. |

### 2.4. HTML Editor

**Gợi ý cách test:** Sanitize, độ dài: `UT`. Lưu và hiển thị lại: `Playwright`. Dán từ Word: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Required | Không nhập nội dung thực tế nhưng có HTML rỗng thì có bị coi là empty không. |
| 2 | Max-length | Tính độ dài theo text hay theo HTML source đúng theo spec. |
| 3 | Format text | Bold, italic, list, heading, link, image nếu editor hỗ trợ. |
| 4 | Paste from external | Paste từ Word, web page, plain text. |
| 5 | HTML/script | Script tag, inline event, iframe, object có bị sanitize không. |
| 6 | Save and display | Nội dung save xong hiển thị lại đúng format, không mất style hợp lệ. |
| 7 | Broken HTML | HTML không hoàn chỉnh có bị normalize đúng không. |

### 2.5. Dropdown / Select

**Gợi ý cách test:** Thứ tự, lọc, phụ thuộc: `UT`. Chọn, lưu và tải lại: `Playwright`. Option dài: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial state | Default value, placeholder, trạng thái chọn rỗng đúng spec. |
| 2 | Required | Không chọn có báo lỗi không. |
| 3 | Option source | Danh sách option lấy đúng nguồn dữ liệu và đúng điều kiện quyền. |
| 4 | Option order | Thứ tự option đúng sort spec. |
| 5 | Long text option | Option dài có bị cắt, wrap hay tooltip đúng spec. |
| 6 | Single select | Chọn 1 giá trị, đổi giá trị, clear giá trị. |
| 7 | Multi select | Chọn nhiều giá trị, bỏ chọn, giới hạn số lượng chọn. |
| 8 | Searchable | Tìm được theo keyword, full-width/half-width, parent/child text nếu spec yêu cầu. |
| 9 | No result | Không có option phù hợp thì hiển thị đúng message/trạng thái. |
| 10 | Disabled option | Option không hợp lệ/không có quyền thì không chọn được. |
| 11 | Dependency | Dropdown A thay đổi làm dropdown B / section khác đổi theo đúng spec. |
| 12 | Saved value | Giá trị chọn được lưu và load lại đúng. |

### 2.6. Radio button

**Gợi ý cách test:** Mặc định, bắt buộc, điều kiện ẩn hiện: `UT`. Lưu và tải lại: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial state | Default checked đúng spec. |
| 2 | Required | Nếu bắt buộc chọn thì không chọn có báo lỗi không. |
| 3 | Exclusive selection | Chỉ chọn được 1 option tại 1 thời điểm. |
| 4 | Conditional UI | Đổi radio làm xuất hiện/ẩn field liên quan đúng spec. |
| 5 | Saved value | Lưu và load lại đúng giá trị đã chọn. |

### 2.7. Checkbox

**Gợi ý cách test:** Chọn tất cả, bắt buộc, phụ thuộc: `UT`. Lưu và tải lại: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial state | Checked/unchecked mặc định đúng spec. |
| 2 | Single checkbox | Toggle đúng trạng thái. |
| 3 | Multiple checkbox | Chọn nhiều giá trị, bỏ chọn từng giá trị. |
| 4 | Required group | Nếu bắt buộc chọn ít nhất N item thì validation đúng không. |
| 5 | Check all | Nếu có select all thì hành vi chọn/bỏ chọn đúng phạm vi. |
| 6 | Dependency | Checkbox ảnh hưởng item khác đúng spec. |

### 2.8. Datepicker / Datetime picker

**Gợi ý cách test:** Tính hợp lệ, biên, so sánh hai ngày: `UT`. Chọn trên lịch và lưu: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial state | Giá trị mặc định rỗng/hay preset đúng spec. |
| 2 | Required | Không nhập có báo lỗi không. |
| 3 | Input format | Chỉ chấp nhận format đúng. |
| 4 | Date validity | Ngày không tồn tại, tháng không tồn tại, leap year. |
| 5 | Future/past constraint | Chỉ cho ngày tương lai hoặc quá khứ theo rule. |
| 6 | Boundary time | Test đúng mốc biên như `00:00`, `23:59`, current time. |
| 7 | Cross-field validation | Từ ngày <= đến ngày, start < end, deadline < start, publish < start... |
| 8 | Default time | Không nhập giờ thì gán default time đúng spec. |
| 9 | Display format | Sau lưu / ở màn hình khác hiển thị đúng format và rule ẩn giờ. |
| 10 | Manual input | Nếu cho nhập tay thì nhập sai format / paste date string. |

### 2.9. Number input

**Gợi ý cách test:** Hầu hết: `UT`. Dán vào field: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Required | Trống có lỗi không. |
| 2 | Integer/decimal | Có cho số thập phân hay không. |
| 3 | Min/max value | Test min, max, nhỏ hơn min, lớn hơn max. |
| 4 | Digit length | Giới hạn số chữ số. |
| 5 | Leading zero | `00`, `0001` xử lý ra sao. |
| 6 | Negative/positive | Có cho nhập âm hay không. |
| 7 | Paste non-number | Paste chữ/ký tự đặc biệt vào field số. |

### 2.10. Button

**Gợi ý cách test:** Điều kiện khóa: `UT`. Bấm đúp, loading, kết quả thành công và lỗi: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Hiển thị | Có hiển thị đúng label/text theo spec không. |
| 2 | Enable/disable | Điều kiện active/inactive đúng theo validation, quyền, trạng thái dữ liệu. |
| 3 | Click action | Bấm 1 lần thực hiện đúng action. |
| 4 | Double click | Bấm nhiều lần không gây submit trùng / thao tác trùng. |
| 5 | Loading state | Có loading/disable trong lúc xử lý không. |
| 6 | Success result | Thành công thì toast / chuyển màn / reload đúng spec. |
| 7 | Error result | Thất bại thì hiển thị đúng lỗi, dữ liệu giữ lại đúng cách. |
| 8 | Permission | User không có quyền thì ẩn hay disable đúng spec. |

### 2.11. Link

**Gợi ý cách test:** Tạo URL và điều kiện hiển thị: `UT`. Điều hướng: `Playwright`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Destination | Click mở đúng màn hình/URL. |
| 2 | Query param | Gắn đúng param theo spec. |
| 3 | Conditional display | Chỉ hiển thị khi đúng điều kiện. |
| 4 | Permission | Không có quyền thì ẩn/disable đúng spec. |
| 5 | Open behavior | Mở cùng tab hay tab mới đúng spec. |

### 2.12. Image / Thumbnail

**Gợi ý cách test:** Loại file, dung lượng: `UT`. Tải lên và hiển thị lại: `Playwright`. Crop, méo ảnh: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Valid file type | Chỉ nhận đúng extension cho phép. |
| 2 | File size | Đúng giới hạn dung lượng và vượt giới hạn. |
| 3 | Crop/resize | Crop đúng ratio rule, preview đúng. |
| 4 | Alt text | Lưu và hiển thị alt đúng. |
| 5 | Empty image | Không có ảnh thì fallback đúng spec. |
| 6 | Broken file | Upload file hỏng / rename sai extension. |
| 7 | Display | Ảnh sau lưu hiển thị đúng kích thước, không méo, không vỡ layout. |

### 2.13. Table / List / Grid

**Gợi ý cách test:** Sắp xếp, lọc, đếm: `UT`. Phân trang, chọn dòng: `Playwright`. Cell dài, lệch cột: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Initial load | Tải danh sách ban đầu đúng theo spec. |
| 2 | Empty result | Không có dữ liệu thì hiển thị đúng empty message. |
| 3 | Sort order | Thứ tự hiển thị mặc định đúng spec. |
| 4 | Search/filter | Điều kiện tìm kiếm áp vào dữ liệu đúng. |
| 5 | Pagination | Số lượng mỗi trang, chuyển trang, tổng số item. |
| 6 | Long text cell | Cell dài có wrap/ellipsis/tooltip đúng spec. |
| 7 | Multi-line cell | Các field nhiều dòng hiển thị đủ và không lệch cột. |
| 8 | Count column | Cột đếm tổng hợp tính đúng rule. |
| 9 | Action column | Nút edit/delete/... enable đúng theo từng row và quyền. |
| 10 | Row selection | Checkbox từng dòng, chọn 1 dòng, nhiều dòng, bỏ chọn. |

### 2.14. Modal / Dialog

**Gợi ý cách test:** Mở, đóng, xác nhận, hủy: `Playwright`. Nội dung và bố cục so với thiết kế: `Màn hình`.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Open/close | Mở đúng trigger, đóng đúng bằng icon/x/cancel/outside nếu spec cho phép. |
| 2 | Content | Nội dung text, title, warning hiển thị đúng. |
| 3 | Main action | Bấm confirm thực hiện đúng xử lý. |
| 4 | Cancel action | Bấm cancel không thay đổi dữ liệu. |
| 5 | State persistence | Đóng/mở lại có reset đúng hay giữ state đúng spec. |
| 6 | Permission/business check | Trong lúc confirm có re-check điều kiện trước khi thực hiện hay không. |

## 3. Viewpoint chung

### 3.1. Validation message

- Message đúng nội dung spec.
- Message đúng ngôn ngữ.
- Message hiển thị đúng vị trí.
- Message hiển thị đúng timing: blur / change / submit / save.
- Sửa đúng dữ liệu thì message biến mất đúng cách.

### 3.2. Quyền

- User có quyền đầy đủ.
- User thiếu một phần quyền.
- User hoàn toàn không có quyền.
- Data thuộc phạm vi quyền và ngoài phạm vi quyền.

### 3.3. Tương tác dữ liệu

- Lưu mới.
- Lưu sửa.
- Load lại màn hình.
- Chuyển màn rồi quay lại.
- Dữ liệu hiển thị ở màn khác có đồng bộ không.

### 3.4. UI/UX

- Không vỡ layout khi dữ liệu dài.
- Tab order hợp lý.
- Enter key / ESC key nếu có rule.
- Scroll đúng khu vực.
- Hiển thị đúng ở các độ rộng desktop phổ biến và khi zoom trình duyệt.
- Icon không kèm chữ có tooltip khi hover và khi focus bằng bàn phím.
- Mobile/tablet chỉ khi spec yêu cầu responsive.

### 3.5. Bất thường hệ thống

- API trả lỗi business.
- API timeout / network fail.
- Dữ liệu đã thay đổi ở server trong lúc user thao tác.
- Submit trùng do double click / refresh / back-forward.
- Mở cùng dữ liệu ở 2 tab, sửa ở tab này rồi lưu ở tab kia.
- Mở trực tiếp URL với ID không tồn tại.

### 3.6. Trình duyệt và thao tác

- Back/Forward, F5, mở URL trực tiếp hoặc ở tab mới: dữ liệu nào giữ, dữ liệu nào mất.
- Rời màn hình, tải lại hoặc đóng tab khi chưa lưu. Chỉ mong đợi hộp thoại xác nhận khi thiết kế yêu cầu.
- Trình duyệt trong phạm vi: mặc định Chrome, thêm trình duyệt khác khi thiết kế hoặc người dùng yêu cầu.
- Kéo thả, đổi kích thước và cách thao tác bằng bàn phím nếu thiết kế có.
- Upload bằng nút chọn file và kéo thả: loại file, dung lượng, encoding, file rỗng hoặc hỏng.
- Download: tên file, định dạng, nội dung, tiếng Việt khi mở bằng Excel.
- Mạng chậm, mất mạng, HTTP 4xx/5xx, thử lại. Hết phiên khi màn hình cần đăng nhập.

## 4. API

**Gợi ý cách test:** `UT` cho handler, validation, quyền và mapping lỗi, gồm cả test API không cần trình duyệt của dự án. `Playwright` khi cần thấy ảnh hưởng trên màn hình. `Màn hình` khi phải kiểm tra trên môi trường thật.

| No | Viewpoint | Nội dung cần nghĩ testcase |
| --- | --- | --- |
| 1 | Thành công | Status, các field trả về và dữ liệu được lưu đúng thiết kế. |
| 2 | Tham số | Thiếu, null, sai kiểu, ngoài danh mục, vượt biên. |
| 3 | Xác thực | Không có, sai hoặc hết hạn thông tin đăng nhập. |
| 4 | Phân quyền | Thiếu quyền, dữ liệu của người dùng hoặc tổ chức khác. |
| 5 | Quy tắc nghiệp vụ | Trạng thái không cho phép, trùng dữ liệu, biên nghiệp vụ. |
| 6 | Không tìm thấy | ID không tồn tại hoặc đã bị xóa. |
| 7 | Lỗi trả về | Mã lỗi, khóa thông báo và nội dung hiển thị đúng thiết kế, không lộ thông tin nội bộ. |
| 8 | Danh sách | Phân trang, sắp xếp, lọc, không có kết quả. |
| 9 | Gửi lặp và đồng thời | Gửi hai lần, hai người cùng sửa, dữ liệu không bị trùng hoặc ghi đè sai. |
| 10 | Lỗi giữa chừng | Dịch vụ phụ thuộc lỗi hoặc timeout, dữ liệu được hoàn tác đúng thiết kế. |
| 11 | Nơi sử dụng | Đổi field thì mọi màn hình và client đang dùng vẫn hoạt động. |
