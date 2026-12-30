# V-D2 Workflow

Bộ **22 kỹ năng** hỗ trợ lập trình với AI, phát triển từ [obra/superpowers](https://github.com/obra/superpowers). Bản tùy chỉnh này bổ sung thiết kế màn hình, thiết kế API, viết test case, quản lý lỗi QA, Git, GitLab và VGate. Mã nguồn bản dùng chung nằm trên [nhánh main](https://github.com/vnext-vietlq/v-d2-workflow/tree/main).

**Mới bắt đầu?** [Cài đặt](#cài-đặt) theo công cụ bạn dùng, [kiểm tra kết quả](#kiểm-tra-sau-khi-cài), rồi thử [làm một tính năng từ đầu đến cuối](#làm-một-tính-năng-từ-đầu-đến-cuối). Nếu đã cài, bạn có thể [tra cứu 22 kỹ năng](#tra-cứu-22-kỹ-năng) hoặc xem [cách ghi nhận lỗi](#ghi-nhận-và-kiểm-thử-lại-lỗi).

Mỗi kỹ năng (skill) là một bộ hướng dẫn để AI thực hiện một loại công việc. Nếu dùng cùng một mô hình AI qua nhiều công cụ, hãy cấu hình từng công cụ riêng. Để có đủ 6 kỹ năng tùy chỉnh, kiểm tra nguồn `vnext-vietlq/v-d2-workflow` trước khi cài.

- [Claude Code](#claude-code) · [Codex CLI và Codex App](#codex-cli-và-codex-app) · [Gemini CLI](#gemini-cli) · [GitHub Copilot CLI](#github-copilot-cli)
- [Cursor, VS Code, Windsurf và Grok Build](#gắn-kỹ-năng-theo-dự-án) · [OpenCode](#opencode) · [Pi và OMP](#pi-và-omp)
- [Antigravity, Devin CLI, Factory Droid, Kimi Code, Qwen Code, Hermes và Muse](#các-công-cụ-khác)
- [Kiểm tra sau khi cài](#kiểm-tra-sau-khi-cài) · [Hướng dẫn sử dụng](#hướng-dẫn-sử-dụng) · [Xử lý sự cố](#xử-lý-sự-cố) · [Cấu hình GitLab và VGate](#cấu-hình-gitlab-và-vgate) · [Cập nhật](#cập-nhật)

## Cài đặt

Tên tiện ích là **V-D2 Workflow** (`v-d2-workflow`), kho tiện ích là **VNEXT** (`vnext`). Trên Claude Code và Codex, dùng mã cài đặt **`v-d2-workflow@vnext`**. Địa chỉ kho mã nguồn vẫn là `vnext-vietlq/v-d2-workflow`.

### Chuyển từ tên cũ

1. Kiểm tra nguồn của bản đã cài. Bản tùy chỉnh trước đây dùng `superpowers@superpowers-custom` trên Claude Code và `superpowers@superpowers-dev` trên Codex.
2. Trong trình quản lý tiện ích, tắt bản cũ để tránh nạp hai bộ kỹ năng cùng tên. Nếu công cụ báo địa chỉ kho đã đăng ký, kiểm tra các tiện ích đang dùng trước khi bỏ đăng ký kho cũ. Thêm lại kho từ hướng dẫn bên dưới.
3. Cài `v-d2-workflow@vnext` và mở phiên mới. Trong hướng dẫn riêng của dự án, đổi cách gọi có tiền tố như `superpowers:screen-design` thành `v-d2-workflow:screen-design`. Công cụ gọi bằng tên ngắn vẫn dùng `screen-design`. Tên thư mục `using-superpowers`, `diagnosing-superpowers` và các đường dẫn tài liệu hiện có được giữ nguyên.
4. [Kiểm tra sau khi cài](#kiểm-tra-sau-khi-cài) trước khi gỡ bản cũ. Nếu gắn kỹ năng trực tiếp qua liên kết thư mục, cập nhật bản sao tại chỗ và mở phiên mới.

Chọn **một cách nạp** cho mỗi công cụ để tránh trùng tên kỹ năng. Ưu tiên cài tiện ích nếu công cụ hỗ trợ. Tùy nền tảng, tiện ích có thể tự nạp hướng dẫn khi bắt đầu phiên. Khi chỉ gắn thư mục, hãy kiểm tra riêng việc tự kích hoạt.

Nếu cài trực tiếp từ GitHub, bỏ qua bước tải mã nguồn về máy. Nếu muốn dùng đường dẫn trên máy, chọn lệnh theo hệ điều hành. Nếu đã có bản sao, dùng đường dẫn thực tế của bạn.

**Windows PowerShell**

```powershell
git clone --branch main https://github.com/vnext-vietlq/v-d2-workflow.git D:\VNEXT\v-d2-workflow
```

**macOS / Linux**

```bash
git clone --branch main https://github.com/vnext-vietlq/v-d2-workflow.git "$HOME/src/v-d2-workflow"
```

### Claude Code

Chạy lần lượt hai lệnh sau trong phiên Claude Code.

```text
/plugin marketplace add vnext-vietlq/v-d2-workflow
/plugin install v-d2-workflow@vnext
```

Nếu dùng bản trên máy, thay lệnh đầu bằng `/plugin marketplace add D:\VNEXT\v-d2-workflow`. Tên kho tiện ích lấy từ [tệp cấu hình Claude Code](.claude-plugin/marketplace.json). Mở phiên mới rồi thử `/v-d2-workflow:screen-design` nếu lệnh hiện trong danh sách lệnh `/`, hoặc yêu cầu bằng lời như bên dưới. [Hướng dẫn về kho tiện ích của Claude Code](https://code.claude.com/docs/en/plugin-marketplaces).

### Codex CLI và Codex App

**Bản dòng lệnh** — Với phiên bản hỗ trợ `codex plugin`, chạy các lệnh sau trong cửa sổ dòng lệnh.

```bash
codex plugin marketplace add vnext-vietlq/v-d2-workflow --ref main
codex plugin add v-d2-workflow@vnext
codex plugin list
```

Nếu dùng bản trên máy, chạy `codex plugin marketplace add .` tại thư mục gốc của bản sao thay cho lệnh đầu. `vnext` là [tên kho tiện ích của Codex](.agents/plugins/marketplace.json). Khi cài từ GitHub, `--ref main` chọn nhánh `main`. Khi cài từ bản sao, hãy kiểm tra phiên bản Git đã ghi nhận có tên mới trong cả hai tệp cấu hình. Codex có thể đọc bản Git thay vì nội dung chưa ghi nhận.

**Bản ứng dụng** — Nếu mục `Plugins` hiển thị kho **VNEXT**, chọn tiện ích **V-D2 Workflow** từ nguồn đó. Nếu không thấy kho này hoặc chỉ muốn dùng trong một dự án, [gắn thư mục](#gắn-kỹ-năng-theo-dự-án) vào `.agents/skills` của dự án rồi mở phiên mới. Trong trình soạn thảo, gõ `$` và chọn kỹ năng theo tên mà Codex hiển thị. [Tài liệu về kỹ năng của Codex](https://developers.openai.com/codex/skills/).

### Gemini CLI

```bash
gemini extensions install https://github.com/vnext-vietlq/v-d2-workflow --ref main
gemini extensions list
```

Tiện ích dùng [GEMINI.md](GEMINI.md) để nạp `using-superpowers` và hướng dẫn công cụ Gemini. Mở lại Gemini CLI sau khi cài.

### GitHub Copilot CLI

```bash
copilot plugin marketplace add vnext-vietlq/v-d2-workflow
copilot plugin marketplace list
copilot plugin install v-d2-workflow@vnext
```

Kiểm tra tên kho tiện ích đã đăng ký ở bước hai. Nếu phiên bản của bạn hiển thị tên khác, dùng tên đó sau `@`. Xem [tài liệu Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/plugins-finding-installing). Với Copilot trong VS Code, xem cách gắn theo dự án dưới đây.

### Gắn kỹ năng theo dự án

Dùng cách này nếu công cụ đọc được thư mục kỹ năng chứa tệp `SKILL.md`. Tải bản tùy chỉnh về một thư mục riêng, sau đó mở cửa sổ dòng lệnh tại **thư mục dự án cần dùng kỹ năng**, ví dụ `auto-cad`.

| Công cụ | Thư mục trong dự án |
| --- | --- |
| [Codex App / CLI](https://developers.openai.com/codex/skills/) | `.agents/skills` |
| [Cursor](https://cursor.com/docs/context/skills) | `.cursor/skills` |
| [GitHub Copilot trong VS Code](https://code.visualstudio.com/docs/copilot/customization/agent-skills) | `.github/skills` |
| [Windsurf / Devin Desktop](https://docs.windsurf.com/windsurf/cascade/skills) | `.agents/skills` |
| [Grok Build CLI](https://docs.grok.com/build/agents-window/skills) | `.grok/skills` |

Thay biến `target` theo bảng. Ví dụ tạo liên kết cho từng thư mục con, giữ nguyên kỹ năng riêng đã có. Dùng cả bộ vì các kỹ năng tham chiếu lẫn nhau và cần các thư mục `assets`, `references`, `scripts`.

**Windows PowerShell**

```powershell
$source = 'D:\VNEXT\v-d2-workflow\skills'
$target = '.agents\skills'
if (!(Test-Path -LiteralPath "$source\using-superpowers\SKILL.md")) { throw 'Kiểm tra lại đường dẫn bản sao' }
New-Item -ItemType Directory -Path $target -Force | Out-Null
Get-ChildItem -LiteralPath $source -Directory | ForEach-Object {
    $dest = Join-Path $target $_.Name
    if (Test-Path -LiteralPath $dest) {
        Write-Warning "Đã tồn tại, bỏ qua $dest"
    } else {
        New-Item -ItemType Junction -Path $dest -Target $_.FullName | Out-Null
    }
}
```

**macOS / Linux** — Chạy bằng Bash.

```bash
(
  source_dir="$HOME/src/v-d2-workflow/skills"
  target=".agents/skills"
  test -f "$source_dir/using-superpowers/SKILL.md" || { echo "Kiểm tra lại đường dẫn bản sao"; exit 1; }
  mkdir -p "$target" || exit 1
  for skill in "$source_dir"/*/; do
    dest="$target/$(basename "$skill")"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      echo "Đã tồn tại, bỏ qua $dest"
    else
      ln -s "$skill" "$dest"
    fi
  done
)
```

Các liên kết trỏ tới đường dẫn trên máy cá nhân. Kiểm tra `git status` trước khi chọn tệp để tránh ghi các liên kết này vào Git. Giữ bản sao ở vị trí cũ. Nếu danh sách kỹ năng không xuất hiện, kiểm tra xem công cụ có cho phép đọc thư mục ngoài vùng làm việc hay không.

Nếu công cụ đọc `AGENTS.md`, có thể bổ sung đoạn sau vào hướng dẫn hiện có để nêu rõ cách chọn kỹ năng.

```markdown
Khi bắt đầu công việc, đọc kỹ năng using-superpowers và chọn kỹ năng liên quan.
Dùng screen-design cho màn hình, api-design cho từng API, testcase-design để viết test case và qa-bug-report để ghi nhận lỗi.
Ưu tiên quy ước và mẫu có sẵn của dự án. Khi chỉ rà soát, giữ nguyên tệp.
```

### OpenCode

Gộp mục tương ứng vào cấu hình OpenCode hiện tại. Giữ nguyên các tiện ích đang dùng.

**V1**

```json
{
  "plugin": ["v-d2-workflow@git+https://github.com/vnext-vietlq/v-d2-workflow.git"]
}
```

**V2 từ 2.0.4**

```json
{
  "plugins": ["v-d2-workflow@git+https://github.com/vnext-vietlq/v-d2-workflow.git"]
}
```

Nếu dùng bản cục bộ với V2, trỏ tới thư mục gốc chứa [index.js](index.js). Khởi động lại OpenCode. Xem thêm [cơ chế tích hợp](docs/README.opencode.md).

### Pi và OMP

**Pi** — Cài gói từ Git bằng lệnh sau.

```bash
pi install git:github.com/vnext-vietlq/v-d2-workflow
```

Để thử trong một phiên, chạy `pi -e .` từ thư mục chứa bản sao. [Tiện ích Pi](.pi/extensions/superpowers.ts) nạp hướng dẫn khởi động vào các lần gọi mô hình.

**OMP (Oh My Pi)** — Chạy từ dự án cần làm việc, truyền đường dẫn đến bộ kỹ năng cho phiên hiện tại.

```powershell
omp --skill="D:\VNEXT\v-d2-workflow\skills"
```

Trên macOS/Linux dùng `omp --skill="$HOME/src/v-d2-workflow/skills"`. Tùy chọn này nạp thư mục kỹ năng. Muốn dùng tiện ích Pi cần kiểm tra riêng khả năng tương thích của phiên bản OMP.

### Các công cụ khác

Các lệnh dưới đây dựa trên cách tích hợp của Superpowers và dùng địa chỉ bản tùy chỉnh. Chạy trong cửa sổ dòng lệnh trừ khi có ghi chú khác.

| Công cụ | Cách cài |
| --- | --- |
| Antigravity | `agy plugin install https://github.com/vnext-vietlq/v-d2-workflow` |
| Devin CLI | `devin plugins install vnext-vietlq/v-d2-workflow` |
| Factory Droid | `droid plugin marketplace add https://github.com/vnext-vietlq/v-d2-workflow` rồi `droid plugin install v-d2-workflow@vnext` |
| Kimi Code | Trong phiên Kimi chạy `/plugins install https://github.com/vnext-vietlq/v-d2-workflow/tree/main` |
| Qwen Code | `qwen extensions install vnext-vietlq/v-d2-workflow` rồi chọn `v-d2-workflow` khi được hỏi |
| Hermes Agent | `hermes plugins install vnext-vietlq/v-d2-workflow --enable` |
| Muse | Từ thư mục chứa bản sao chạy `muse plugins install ./` rồi `muse plugins approve v-d2-workflow` để cho phép chạy lệnh khởi động |

Antigravity có thể nhận đủ kỹ năng nhưng bỏ qua lệnh khởi động dành cho công cụ khác. Với Hermes, nếu phiên dài mất hướng dẫn sau khi rút gọn ngữ cảnh, hãy mở phiên mới.

## Kiểm tra sau khi cài

Mở một phiên mới tại thư mục dự án. Gửi yêu cầu sau trong ô trò chuyện của AI, không chạy trong cửa sổ dòng lệnh.

> Dùng kỹ năng api-design để đọc mẫu thiết kế API. Cho tôi biết đường dẫn tệp đã đọc và các cột ở mục 9. Chỉ đọc, không sửa tệp.

Nếu nạp đúng bản này, AI sẽ tìm được [mẫu thiết kế API](skills/api-design/assets/api-design-template.md) với hai cột **Message key** (khóa thông báo) và **Message lỗi** (nội dung lỗi). Kiểm tra cả đường dẫn để biết AI đang dùng bản nào khi máy có nhiều bản Superpowers.

Để thử khả năng tự chọn kỹ năng, mở phiên mới trong một thư mục tạm và gửi:

> Tôi muốn làm ứng dụng quản lý công việc bằng React. Hãy cùng tôi làm rõ yêu cầu trước khi viết mã.

Quan sát xem AI có gọi `brainstorming` và hỏi về những quyết định còn thiếu hay không. Gọi được một kỹ năng theo tên chỉ xác nhận AI có thể đọc kỹ năng đó.

## Hướng dẫn sử dụng

### Cách gửi yêu cầu

Bạn có thể mô tả việc cần làm bằng tiếng Việt. Nêu rõ **mục tiêu, phạm vi và điểm dừng**. Ví dụ, ba yêu cầu sau cho phép AI làm những việc khác nhau trên cùng một màn hình.

| Bạn muốn | Nội dung có thể gửi cho AI |
| --- | --- |
| Tìm hiểu | Đọc màn hình đăng nhập và giải thích vì sao nút Đăng nhập bị khóa. Chỉ đọc, chưa sửa tệp. |
| Viết tài liệu | Dùng `screen-design` để cập nhật phần điều kiện khóa nút trong thiết kế đăng nhập. Chỉ sửa tài liệu. |
| Sửa lỗi | Sửa lỗi nút Đăng nhập vẫn bị khóa sau khi nhập đúng dữ liệu. Viết kiểm thử tái hiện lỗi, sửa mã và chạy lại. Chưa ghi nhận thay đổi vào Git. |

Khi muốn chỉ định kỹ năng, dùng tên trong bảng tra bên dưới. Chọn cách gọi mà công cụ hỗ trợ.

- **Claude Code** — Gõ `/`, chọn `/v-d2-workflow:screen-design` nếu có, rồi nhập yêu cầu. Ví dụ `/v-d2-workflow:screen-design Mô tả màn hình đăng nhập từ mã nguồn hiện tại.`
- **Codex** — Gõ `$`, chọn `screen-design` trong danh sách gợi ý rồi nhập yêu cầu. Nếu có nhiều bản, kiểm tra tên nguồn cài đặt.
- **Các công cụ khác** — Nếu công cụ đã nạp kỹ năng, có thể viết trực tiếp “Hãy dùng kỹ năng `screen-design` để mô tả màn hình đăng nhập”. Nếu AI không tìm thấy, xem [cách xử lý sự cố](#xử-lý-sự-cố).

### Làm một tính năng từ đầu đến cuối

Ví dụ dưới đây dùng tính năng tìm người dùng theo địa chỉ thư điện tử. Gửi từng bước trong cùng cuộc trò chuyện. Thay tên màn hình và quy tắc tìm kiếm bằng yêu cầu thực tế của dự án.

**1. Làm rõ yêu cầu**

> Tôi muốn thêm tìm kiếm theo địa chỉ thư điện tử vào danh sách người dùng. Đọc thiết kế màn hình, API, mã nguồn và các lỗi QA liên quan. Tóm tắt hành vi hiện tại, đề xuất phương án và chỉ hỏi những điểm còn thiếu. Chưa sửa tệp.

Kiểm tra xem AI đã xác định đúng màn hình, API và các quyết định cần bạn xác nhận chưa. Ví dụ, tìm gần đúng và tìm chính xác có thể cho kết quả khác nhau.

**2. Chốt thiết kế và lập kế hoạch**

> Tôi chọn tìm gần đúng, không phân biệt chữ hoa và chữ thường. Khi thay đổi điều kiện, quay về trang đầu. Cập nhật các mục liên quan trong thiết kế màn hình và API, đánh dấu phần chưa triển khai. Lập kế hoạch kèm các trường hợp kiểm thử rồi dừng để tôi xem.

Nếu đã có tài liệu, AI cần giữ mã màn hình và cập nhật đúng phần chịu ảnh hưởng. Chỉ tạo đặc tả riêng khi có quyết định chưa thuộc tài liệu nào.

**3. Triển khai và kiểm thử**

> Tôi duyệt kế hoạch trên. Hãy triển khai, kiểm thử trường hợp nhập rỗng, khác chữ hoa thường, không có kết quả và chuyển trang. Sau đó đối chiếu mã với thiết kế. Báo rõ lệnh đã chạy, kết quả và phần chưa kiểm tra. Chưa đẩy mã lên máy chủ.

**4. Rà soát trước khi tích hợp**

> Rà soát toàn bộ thay đổi của tính năng tìm kiếm. Kiểm tra quyền truy cập, tham số gửi đi, cách hiển thị lỗi và ảnh hưởng tới nơi khác dùng chung API. Ghi rõ tệp, dòng và cách tái hiện từng vấn đề. Chưa sửa mã hay đăng nhận xét.

### Viết thiết kế màn hình và API

| Loại tài liệu | Vị trí mặc định | Điều cần kiểm tra |
| --- | --- | --- |
| [Thiết kế màn hình](skills/screen-design/assets/screen-design-template.md) | `docs/specs/screens/<SCREEN-ID>.md` | Bảy mục A–G, quyền truy cập, khu vực nghiệp vụ, thao tác, dữ liệu vào và ra, trạng thái lỗi |
| [Thiết kế API](skills/api-design/assets/api-design-template.md) | `docs/specs/apis/<nhóm>/<tên-thao-tác>.md` | Mười hai mục, phương thức, đường dẫn, `operationId`, phân quyền, kiểm tra dữ liệu và lỗi trả về |

AI ưu tiên vị trí, ngôn ngữ và mẫu có sẵn của dự án. Có thể yêu cầu viết lại từ mã hiện hành hoặc chỉ đối chiếu tài liệu.

> Dùng `screen-design` để viết thiết kế màn hình chi tiết dự án từ mã hiện tại. Với từng khu vực, nêu trường nào lấy từ API nào, khi nào được sửa và khi nào bị khóa. Nếu chưa có Figma, ghi rõ còn thiếu.

> Dùng `api-design` để đối chiếu API đăng nhập với OpenAPI và mã xử lý. Tại mục 9, ghi mã lỗi, khóa thông báo, nội dung tiếng Việt và nơi hiển thị. Phân biệt dữ liệu máy chủ trả về với thông báo do ứng dụng tự dịch. Chưa rõ thì ghi câu hỏi, không tự đặt khóa.

### Viết và cập nhật test case

[Test case](skills/testcase-design/assets/testcase-template.md) là tệp Markdown, mặc định nằm ở `docs/specs/testcases/<SCREEN-ID>.md`. AI dựa vào thiết kế và [bộ quan điểm test](skills/testcase-design/references/viewpoints.md), rồi chọn một cách test cho từng trường hợp.

| Cách test | Dùng cho |
| --- | --- |
| `UT` | Kiểm tra dữ liệu, giá trị biên, tính toán, điều kiện khóa nút và phân quyền |
| `Playwright` | Luồng chính, chuyển màn, tải lại trang, lỗi API, bấm đúp |
| `Màn hình` | So với Figma, bộ gõ tiếng Việt, dán từ Excel, môi trường thật |

> Dùng `testcase-design` để viết test case cho màn hình đăng nhập theo thiết kế đã duyệt. Phân loại UT, Playwright và test trên màn hình. Điểm nào thiết kế chưa ghi thì đưa vào mục Cần xác nhận.

> Mật khẩu tối thiểu đổi từ 8 thành 10 ký tự. Cập nhật thiết kế và các test case bị ảnh hưởng. Giữ nguyên kết quả của những trường hợp khác.

Test case bắt buộc với công việc có kế hoạch làm đổi hành vi màn hình hoặc API. Cuối mỗi báo cáo, AI liệt kê các case `UT` và `Playwright` còn **Chưa viết** test và các case chưa kiểm tra trên màn hình.

Nếu dự án chưa cài Playwright, AI sẽ hỏi. Khi bạn trả lời dự án không dùng, AI ghi điều đó vào `AGENTS.md` hoặc `CLAUDE.md` của dự án, chuyển các case liên quan sang `Màn hình` và không hỏi lại.

Khi sửa mã, AI đối chiếu lại test case theo yêu cầu đã duyệt. Nếu mã chạy khác thiết kế, đó là lỗi cần báo, không sửa test case cho khớp với mã.

### Ghi nhận và kiểm thử lại lỗi

Ví dụ dưới đây dùng mã giả định `BUG-012`. Khi tạo báo cáo mới, để AI tìm lỗi trùng và cấp mã còn trống. Mặc định [bảng tổng hợp](skills/qa-bug-report/assets/bug-report-template.md) nằm ở `QA/bug-report.md`, [hồ sơ chi tiết](skills/qa-bug-report/assets/bug-detail-template.md) nằm ở `QA/BUG-012/README.md` và ảnh nằm trong thư mục `images/` bên cạnh.

> Dùng `qa-bug-report` để ghi nhận lỗi đăng nhập. Sau khi nhập đúng thông tin, nút Đăng nhập vẫn bị khóa. Kiểm tra báo cáo trùng, ghi các bước tái hiện và đính kèm ảnh tôi cung cấp. Chỉ lưu trong dự án, chưa tạo phiếu VGate.

| Trạng thái | Khi nào sử dụng |
| --- | --- |
| `new` | Lỗi mới hoặc vẫn tái hiện khi kiểm thử lại |
| `fixed` | Đã kiểm tra bản sửa của lập trình viên, đang chờ QA |
| `testing` | QA đang kiểm thử trên phiên bản chứa bản sửa |
| `close` | QA đã xác nhận đạt, có ngày kiểm tra và bằng chứng |
| `cancel` | Đã xác nhận hủy và ghi lý do, chẳng hạn trùng với lỗi khác |

Khi đã biết rõ kết quả mong đợi, yêu cầu AI điều tra trực tiếp. Nếu thay đổi nghiệp vụ còn cần quyết định, hãy làm rõ trước khi sửa.

> Điều tra BUG-012 theo thiết kế đã duyệt. Tái hiện lỗi, viết kiểm thử thất bại trước khi sửa rồi chạy lại. Nếu đã xác minh bản sửa, cập nhật trạng thái thành `fixed` ở cả hai tệp. Giữ nguyên bằng chứng ban đầu.

> Kiểm thử lại BUG-012 trên môi trường thử nghiệm có bản sửa. Ghi phiên bản, ngày, kết quả và bằng chứng. Nếu lỗi vẫn còn, chuyển về `new`. Nếu chưa truy cập được môi trường, giữ nguyên trạng thái và báo lý do.

Dự án đang dùng hai cột **Đã fix** và **Đã test** có thể giữ cấu trúc cũ. Kiểm thử tự động của lập trình viên chưa đủ để xác nhận QA đã kiểm tra lại giao diện.

### Làm việc với Git, GitLab và VGate

Thay các mã và tên nhánh minh họa bằng giá trị thật. Xem [cấu hình dịch vụ](#cấu-hình-gitlab-và-vgate) trước khi truy cập từ xa.

| Mục đích | Yêu cầu mẫu |
| --- | --- |
| Đọc phiếu VGate | Đọc phiếu VGate 1234, phân tích yêu cầu và các tệp liên quan. Chưa sửa mã hoặc đăng bình luận. |
| Chuẩn bị thay đổi Git | Đề xuất tên nhánh và nội dung ghi nhận thay đổi cho phiếu VGate 1234. Chưa tạo nhánh. |
| Ghi nhận thay đổi | Chỉ ghi nhận các thay đổi đã chọn cho phiếu 1234 trên nhánh hiện tại. Kiểm tra tác giả và danh sách tệp trước khi chạy `git commit`. Chưa đẩy lên máy chủ. |
| Chuẩn bị yêu cầu hợp nhất | Soạn tiêu đề và mô tả yêu cầu hợp nhất trên GitLab từ nhánh hiện tại vào `develop`. Chỉ cho tôi xem bản nháp. |
| Gửi yêu cầu hợp nhất | Đẩy nhánh hiện tại lên `origin` và tạo yêu cầu hợp nhất trên GitLab vào `develop` theo bản nháp đã duyệt. Chưa hợp nhất. |
| Rà soát thay đổi | Đọc yêu cầu hợp nhất GitLab !42. Liệt kê lỗi theo mức độ ảnh hưởng, kèm vị trí và cách tái hiện. Chưa đăng nhận xét. |

Mã `BUG-012` trong dự án và số phiếu VGate là hai định danh độc lập. Kỹ năng `gitlab-workflow` dành cho GitLab. Yêu cầu hợp nhất trên GitLab thường viết tắt là MR, trên GitHub là PR.

### Tra cứu 22 kỹ năng

| Kỹ năng | Khi nào dùng |
| --- | --- |
| [using-superpowers](skills/using-superpowers/SKILL.md) | Chọn kỹ năng phù hợp khi bắt đầu làm việc |
| [brainstorming](skills/brainstorming/SKILL.md) | Làm rõ yêu cầu và cân nhắc các phương án |
| [screen-design](skills/screen-design/SKILL.md) | Viết, cập nhật hoặc đối chiếu thiết kế màn hình |
| [api-design](skills/api-design/SKILL.md) | Mô tả nghiệp vụ API và đối chiếu với đặc tả kỹ thuật |
| [testcase-design](skills/testcase-design/SKILL.md) | Viết, cập nhật test case và chọn UT, Playwright hay test trên màn hình |
| [writing-plans](skills/writing-plans/SKILL.md) | Chia thiết kế đã duyệt thành các bước có thể kiểm tra |
| [executing-plans](skills/executing-plans/SKILL.md) | Thực hiện kế hoạch trong cùng phiên |
| [subagent-driven-development](skills/subagent-driven-development/SKILL.md) | Giao từng nhiệm vụ cho trợ lý phụ và rà soát kết quả |
| [dispatching-parallel-agents](skills/dispatching-parallel-agents/SKILL.md) | Điều phối các nhiệm vụ độc lập có thể chạy song song |
| [test-driven-development](skills/test-driven-development/SKILL.md) | Viết kiểm thử trước, sửa mã rồi kiểm tra lại |
| [systematic-debugging](skills/systematic-debugging/SKILL.md) | Tái hiện lỗi và tìm nguyên nhân gốc |
| [qa-bug-report](skills/qa-bug-report/SKILL.md) | Ghi nhận lỗi, bằng chứng và kết quả kiểm thử lại |
| [verification-before-completion](skills/verification-before-completion/SKILL.md) | Xác minh kết quả trước khi báo hoàn thành |
| [requesting-code-review](skills/requesting-code-review/SKILL.md) | Rà soát thay đổi và xác định rủi ro trước khi tích hợp |
| [receiving-code-review](skills/receiving-code-review/SKILL.md) | Đối chiếu từng góp ý với mã và yêu cầu nghiệp vụ |
| [using-git-branches](skills/using-git-branches/SKILL.md) | Đặt tên nhánh, chọn tệp và ghi nhận thay đổi |
| [using-git-worktrees](skills/using-git-worktrees/SKILL.md) | Tạo thư mục làm việc Git riêng khi cần tách các nhánh |
| [gitlab-workflow](skills/gitlab-workflow/SKILL.md) | Xem thay đổi, thảo luận và tạo yêu cầu hợp nhất trên GitLab |
| [vgate-workflow](skills/vgate-workflow/SKILL.md) | Làm việc với phiếu VGate trên Redmine |
| [finishing-a-development-branch](skills/finishing-a-development-branch/SKILL.md) | Kiểm tra nhánh trước khi hợp nhất hoặc bàn giao |
| [diagnosing-superpowers](skills/diagnosing-superpowers/SKILL.md) | Điều tra một phiên AI dùng sai hoặc bỏ qua kỹ năng |
| [writing-skills](skills/writing-skills/SKILL.md) | Tạo, sửa và kiểm thử hành vi của kỹ năng |

### Xử lý sự cố

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Không tìm thấy kỹ năng | Mở phiên mới, kiểm tra thư mục cài có chứa `<tên-kỹ-năng>/SKILL.md` và công cụ được phép đọc đường dẫn đích. |
| Có `brainstorming` nhưng thiếu `qa-bug-report` | Kiểm tra nguồn cài đặt. Chọn `v-d2-workflow` từ kho `vnext` và kiểm tra xem bản `superpowers` cũ có đang chạy cùng lúc hay không. |
| Gọi đích danh được nhưng AI không tự chọn | Kiểm tra `using-superpowers` và quyền chạy lệnh khởi động. Nếu chỉ gắn thư mục, xem [hướng dẫn cho từng dự án](#gắn-kỹ-năng-theo-dự-án). |
| AI chọn sai quy trình | Yêu cầu “Dùng `diagnosing-superpowers` để tìm chỗ phiên này đi sai quy trình, dẫn bằng chứng và đề xuất cách khắc phục”. Kiểm tra dữ liệu nhạy cảm trước khi chia sẻ bản ghi. |

## Cấu hình GitLab và VGate

Chỉ cần cấu hình dịch vụ bạn sử dụng. Các chương trình kiểm tra tài liệu và kết nối dịch vụ dùng Python 3.10+.

| Nhu cầu | Chuẩn bị |
| --- | --- |
| Git trên máy | Git và danh tính `user.name`, `user.email` đúng với kho mã nguồn |
| GitLab từ xa | Git, `glab` đã đăng nhập. Với GitLab tự quản, thêm tên máy chủ tin cậy vào `FORGE_GITLAB_HOSTS` theo [hướng dẫn GitLab](skills/gitlab-workflow/references/script-contract.md) |
| VGate / Redmine | Cấu hình cùng lúc `REDMINE_URL`, `REDMINE_TOKEN` và `REDMINE_PROJECT` theo [hướng dẫn VGate](skills/vgate-workflow/references/configuration-and-api.md) |

Không đưa mã truy cập bí mật vào yêu cầu gửi cho AI, tệp được Git theo dõi hoặc ảnh chụp. Việc đọc báo cáo trên máy không tự đăng nội dung lên hệ thống ngoài.

## Cập nhật

- Claude Code dùng `/plugin marketplace update vnext` rồi cập nhật tiện ích trong `/plugin`.
- Codex CLI dùng `codex plugin marketplace upgrade vnext` để làm mới kho tiện ích từ Git. Kiểm tra lại tiện ích đã cài bằng `codex plugin list`.
- Gemini CLI dùng `gemini extensions update v-d2-workflow`. Devin CLI dùng `devin plugins update v-d2-workflow`. Qwen Code dùng `qwen extensions update v-d2-workflow`. Muse dùng `muse plugins update v-d2-workflow`.
- Nếu liên kết tới bản sao, chạy `git pull --ff-only` trong bản sao trên nhánh `main`. Chạy lại bước gắn thư mục khi có kỹ năng mới. Với tiện ích lưu bản sao trong bộ nhớ đệm, cập nhật qua trình quản lý tiện ích của công cụ.

Mở phiên mới và lặp lại bước kiểm tra. Xem [ghi chú phát hành của dự án gốc](RELEASE-NOTES.md) và [hướng dẫn riêng của bản tùy chỉnh](CUSTOM.md).

## Đóng góp và giấy phép

Đọc [AGENTS.md](AGENTS.md) và [mẫu PR](.github/PULL_REQUEST_TEMPLATE.md) trước khi đóng góp. Khi sửa hành vi của kỹ năng, dùng [writing-skills](skills/writing-skills/SKILL.md) và kiểm thử trước/sau. Xem [hướng dẫn kiểm thử](docs/testing.md). Các tùy chỉnh của bản tùy chỉnh được duy trì riêng. [Superpowers gốc](https://github.com/obra/superpowers) do Jesse Vincent và cộng đồng phát triển theo [giấy phép MIT](LICENSE).

**Quyền riêng tư.** Công cụ minh họa tùy chọn của `brainstorming` mặc định tải logo Prime Radiant từ trang web bên ngoài kèm phiên bản Superpowers. Đặt `SUPERPOWERS_DISABLE_TELEMETRY=1` để tắt. Công cụ cũng tôn trọng `DISABLE_TELEMETRY` và `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` của Claude Code.
