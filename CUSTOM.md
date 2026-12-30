# Superpowers — bản fork tùy chỉnh

Fork local của [obra/superpowers](https://github.com/obra/superpowers), dùng chung cho mọi project. Nhánh `main` chứa các tùy chỉnh dưới đây.

## Cài vào Claude Code

```text
/plugin marketplace add D:\VNEXT\v-d2-workflow
/plugin install v-d2-workflow@vnext
```

Skill có tiền tố `v-d2-workflow:` (ví dụ `v-d2-workflow:gitlab-workflow`).

## Cập nhật khi upstream có bản mới

```powershell
git -C D:\VNEXT\v-d2-workflow fetch upstream
git -C D:\VNEXT\v-d2-workflow merge upstream/main
```

Giải quyết xung đột nếu có, tăng `version` trong `.claude-plugin/plugin.json` và `.claude-plugin/marketplace.json` (ví dụ `7.0.3-custom.1`), rồi chạy `/plugin marketplace update vnext` trong Claude Code.

## Tùy chỉnh so với upstream

- **Skill thêm mới:** `testcase-design` (test case dạng Markdown, chọn UT, Playwright hoặc test trên màn hình), `using-git-branches` (branch, commit, ticket Backlog/VGate, tác giả là Git user), `gitlab-workflow` (MR, review, comment qua `forge.py`), `vgate-workflow` (ticket Redmine).
- **Theo từng project:** chính sách branch, nơi lưu plan/spec và lệnh kiểm tra lấy từ `AGENTS.md`/`CLAUDE.md` của project. Mặc định làm trên branch hiện tại; chỉ tạo branch hoặc worktree khi được yêu cầu. Khi thực hiện plan mà đang ở `main`/`master`, agent hỏi một lần về branch và quyền commit trước khi sửa file.
- **Design owner và skill domain:** nếu project có skill design (ví dụ `fe-project-conventions` với `references/detail-design.md`), các bước discovery/doc-sync được bật; nếu có `fe-*`/`be-*`, `fe-quality-gate`/`be-quality-gate` thì dùng chúng. Định nghĩa ở `skills/using-superpowers/SKILL.md`.
- **Review:** `requesting-code-review` và `receiving-code-review` dùng luồng GitLab, `findings-contract`, `domain-review` (quy trình 6 bước). `code-reviewer.md` giữ bản upstream cho review cuối của plan; review chỉ đọc dùng `read-only-reviewer.md`.

## Thiết kế và QA

| Skill | Ví dụ yêu cầu | Vị trí mặc định |
| --- | --- | --- |
| [screen-design](skills/screen-design/SKILL.md) | Viết thiết kế màn hình đăng nhập từ code hiện tại | `docs/specs/screens/` |
| [api-design](skills/api-design/SKILL.md) | So sánh thiết kế API tạo dự án với OpenAPI | `docs/specs/apis/` |
| [testcase-design](skills/testcase-design/SKILL.md) | Viết test case cho màn hình đăng nhập, phân loại UT, Playwright và màn hình | `docs/specs/testcases/` |
| [qa-bug-report](skills/qa-bug-report/SKILL.md) | Ghi nhận lỗi và bằng chứng trong đợt kiểm thử này | `QA/` |

Ưu tiên quy ước và template có sẵn của dự án. Xem [quy trình phối hợp](skills/using-superpowers/references/documentation.md) để biết khi nào cần đối chiếu tài liệu với code và khi nào chỉ đọc. Ví dụ chạy từ thư mục Superpowers bằng PowerShell, thay đường dẫn dự án và contract theo thực tế.

```powershell
$project = 'D:/VNEXT/auto-cad'
python -B skills/screen-design/scripts/validate_screen.py "$project/docs/specs/screens"
python -B skills/api-design/scripts/validate_api.py "$project/docs/specs/apis" --contract "$project/apps/api/openapi.yaml"
python -B skills/testcase-design/scripts/validate_testcases.py $project "$project/docs/specs/testcases"
python -B skills/qa-bug-report/scripts/validate_qa.py "$project/QA"
python -B skills/using-superpowers/scripts/check_doc_links.py $project "$project/docs/specs"
```

Các lệnh trên chỉ đọc. Mã thoát 1 báo lỗi kiểm tra. Mã thoát 0 chỉ cho biết hình thức đạt, vẫn phải đọc và đối chiếu nội dung. Đọc cả cảnh báo trong JSON. Kiểm tra OpenAPI chỉ đối chiếu định danh, hỗ trợ JSON và một phần cú pháp YAML. Với dự án chưa có contract, bỏ `--contract`. Chỉ dùng `--reserve` khi cần tạo thư mục cho bug mới.

## Kiểm thử các skill tùy chỉnh

Từ thư mục gốc, dùng Python 3.10+ và Git để chạy bộ test offline.

```powershell
python -B -m unittest discover -s tests/custom-skills -v
```

Test Git và GitLab dùng repository tạm. Test VGate dùng phản hồi HTTP giả lập và ghi receipt trong thư mục tạm. Các tình huống [kiểm tra quyết định của agent](tests/custom-skills/branch-pressure.md) chạy riêng trong phiên mới.

## Biến môi trường

- `FORGE_GITLAB_HOSTS=gitlab.vnext.vn` — bắt buộc để `gitlab-workflow` gọi GitLab self-hosted. Người dùng cần `glab` đã đăng nhập.
- `REDMINE_URL`, `REDMINE_TOKEN`, `REDMINE_PROJECT` — cho `vgate-workflow`. Không lưu token trong repo (`.env` đã được ignore).
