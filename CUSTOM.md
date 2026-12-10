# Superpowers — bản fork tùy chỉnh

Fork local của [obra/superpowers](https://github.com/obra/superpowers), dùng chung cho mọi project. Nhánh `custom` = upstream + các tùy chỉnh dưới đây.

## Cài vào Claude Code

```text
/plugin marketplace add D:\VNEXT\superpowers
/plugin install superpowers@superpowers-custom
```

Skill có tiền tố `superpowers:` (ví dụ `superpowers:gitlab-workflow`).

## Cập nhật khi upstream có bản mới

```powershell
git -C D:\VNEXT\superpowers fetch upstream
git -C D:\VNEXT\superpowers merge upstream/main
```

Giải quyết xung đột nếu có, tăng `version` trong `.claude-plugin/plugin.json` và `.claude-plugin/marketplace.json` (ví dụ `7.0.3-custom.1`), rồi chạy `/plugin marketplace update superpowers-custom` trong Claude Code.

## Tùy chỉnh so với upstream

- **Skill thêm mới:** `using-git-branches` (branch, commit, ticket Backlog/VGate, tác giả là Git user), `gitlab-workflow` (MR, review, comment qua `forge.py`), `vgate-workflow` (ticket Redmine).
- **Theo từng project:** chính sách branch, nơi lưu plan/spec và lệnh kiểm tra lấy từ `AGENTS.md`/`CLAUDE.md` của project. Mặc định làm trên branch hiện tại; chỉ tạo branch hoặc worktree khi được yêu cầu.
- **Design owner và skill domain:** nếu project có skill design (ví dụ `fe-project-conventions` với `references/detail-design.md`), các bước discovery/doc-sync được bật; nếu có `fe-*`/`be-*`, `fe-quality-gate`/`be-quality-gate` thì dùng chúng. Định nghĩa ở `skills/using-superpowers/SKILL.md`.
- **Review:** `requesting-code-review` và `receiving-code-review` dùng luồng GitLab, `findings-contract`, `domain-review` (quy trình 6 bước). `code-reviewer.md` giữ bản upstream cho review cuối của plan; review chỉ đọc dùng `read-only-reviewer.md`.

## Biến môi trường

- `FORGE_GITLAB_HOSTS=gitlab.vnext.vn` — bắt buộc để `gitlab-workflow` gọi GitLab self-hosted. Người dùng cần `glab` đã đăng nhập.
- `REDMINE_URL`, `REDMINE_TOKEN`, `REDMINE_PROJECT` — cho `vgate-workflow`. Không lưu token trong repo (`.env` đã được ignore).
