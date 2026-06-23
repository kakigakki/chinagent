#!/usr/bin/env bash
#
# 一键启动开发环境：同时跑后端(FastAPI)和前端(Vite)，等两边就绪后自动打开浏览器。
# 用法：  ./dev.sh          （在仓库任意位置都能跑，脚本会自己定位根目录）
# 退出：  Ctrl+C            （会一并关闭后端和前端）
#
# 缺依赖时自动补：后端没建 .venv → 自动建并装 requirements；前端没 node_modules → 自动 npm install。
# 后端默认 http://127.0.0.1:8000 ，前端默认 http://127.0.0.1:5173 。
# 就绪检测用 bash 内置的 /dev/tcp 探测端口，不依赖 curl/nc 等外部命令。

set -euo pipefail

# ── 定位仓库根目录（脚本所在目录），无论从哪里调用都对 ──────────────
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
BACK_HOST="127.0.0.1"; BACK_PORT="8000"
FRONT_HOST="127.0.0.1"; FRONT_PORT="5180"   # 与 frontend/vite.config.ts 的 server.port 保持一致
BACK_URL="http://$BACK_HOST:$BACK_PORT"
FRONT_URL="http://$FRONT_HOST:$FRONT_PORT"
BACK_LOG="$ROOT/.dev-backend.log"
FRONT_LOG="$ROOT/.dev-frontend.log"

# 小工具：带颜色的提示（不支持颜色的终端也能正常显示文字）
bold() { printf '\033[1m%s\033[0m\n' "$1"; }
info() { printf '\033[36m▶ %s\033[0m\n' "$1"; }
warn() { printf '\033[33m⚠ %s\033[0m\n' "$1"; }
err()  { printf '\033[31m✘ %s\033[0m\n' "$1" >&2; }

# 探测某个 TCP 端口是否已能连上（bash 内置 /dev/tcp，无需 curl/nc）。
port_open() { (exec 3<>"/dev/tcp/$1/$2") 2>/dev/null; }

# ── 预检 + 自动补依赖 ─────────────────────────────────────────────
# 后端虚拟环境：用 uv 按 pyproject.toml 同步（首次会建 .venv 并装依赖）。
if [ ! -x "$BACKEND/.venv/bin/uvicorn" ]; then
  if ! command -v uv >/dev/null 2>&1; then
    err "未找到 uv（本项目用它管理依赖）。请先安装：brew install uv  或  https://docs.astral.sh/uv/"
    exit 1
  fi
  warn "后端依赖未就绪，正在 uv sync（首次会慢一点）…"
  ( cd "$BACKEND" && uv sync )
fi

# 后端 .env（不读取内容，只检查是否存在并提醒填 Key）
if [ ! -f "$BACKEND/.env" ]; then
  warn "未发现 backend/.env —— 没有 API Key 时对话会报错。"
  warn "  请先：cd backend && cp .env.example .env，然后填入 OPENAI_API_KEY。"
fi

# 前端依赖
if [ ! -d "$FRONTEND/node_modules" ]; then
  warn "前端依赖未安装，正在 npm install（首次会慢一点）…"
  ( cd "$FRONTEND" && npm install )
fi

# ── 启动两个服务（后台），日志各写一个文件 ────────────────────────
info "启动后端 $BACK_URL"
( cd "$BACKEND" && exec .venv/bin/uvicorn app.main:app --reload --port "$BACK_PORT" ) >"$BACK_LOG" 2>&1 &
BACK_PID=$!

info "启动前端 $FRONT_URL"
( cd "$FRONTEND" && exec npm run dev ) >"$FRONT_LOG" 2>&1 &
FRONT_PID=$!

# ── 退出时清理：关掉两个服务及其子进程（uvicorn --reload / vite 会派生子进程）──
# 同时挂在 INT/TERM/EXIT 上：即便脚本中途因报错(set -e/-u)退出，也不会留下僵尸服务。
cleanup() {
  trap - INT TERM EXIT                 # 先摘掉 trap，避免 cleanup 里再触发自己
  printf '\n'
  info "正在关闭开发服务器…"
  if [ -n "${BACK_PID:-}" ]; then pkill -P "$BACK_PID" 2>/dev/null || true; kill "$BACK_PID" 2>/dev/null || true; fi
  if [ -n "${FRONT_PID:-}" ]; then pkill -P "$FRONT_PID" 2>/dev/null || true; kill "$FRONT_PID" 2>/dev/null || true; fi
  wait 2>/dev/null || true
  exit 0
}
trap cleanup INT TERM EXIT

# 若某个进程意外退出，提示并把它的日志尾部打出来后清理退出
died() {
  err "服务启动失败，最近日志如下："
  echo "──── 后端 ────"; tail -n 20 "$BACK_LOG" 2>/dev/null || true
  echo "──── 前端 ────"; tail -n 20 "$FRONT_LOG" 2>/dev/null || true
  cleanup
}

# 通用等待：每 0.5 秒检查一次「就绪条件」，最多约 60 秒；中途进程挂了就报错退出。
# 用法：wait_ready 名称 pid 条件命令...   —— 条件命令返回 0 即视为就绪。
wait_ready() {
  local name="$1" pid="$2"; shift 2
  printf '\033[36m▶ 等待%s就绪' "$name"
  for _ in $(seq 1 120); do                      # 最多等约 60 秒（首次冷启动 vite 重建依赖会慢）
    kill -0 "$pid" 2>/dev/null || { printf '\033[0m\n'; died; }
    if "$@" >/dev/null 2>&1; then printf '\033[0m\n'; info "${name}就绪 ✓"; return 0; fi
    printf '.'; sleep 0.5
  done
  printf '\033[0m\n'; err "$name 等待超时"; died
}

# 后端：探测端口（uvicorn 固定绑 127.0.0.1，端口检测可靠）。
wait_ready "后端" "$BACK_PID" port_open "$BACK_HOST" "$BACK_PORT"
# 前端：vite 默认绑 'localhost'，在 macOS 上可能只解析到 IPv6(::1)，IPv4 端口探测会漏判；
# 所以改成等它日志里打印出就绪标志，跟 IP 协议族无关，最稳。
wait_ready "前端" "$FRONT_PID" grep -Eq 'ready in|Local:' "$FRONT_LOG"

# 用 vite 实际打印的地址（含它真正用的端口，万一 5173 被占自动 +1 也能跟上）。
FRONT_URL="$(grep -oE 'http://(localhost|127\.0\.0\.1):[0-9]+' "$FRONT_LOG" | head -1)"
FRONT_URL="${FRONT_URL:-http://localhost:5180}"

# ── 打开浏览器 ────────────────────────────────────────────────────
if command -v open >/dev/null 2>&1; then
  open "$FRONT_URL"            # macOS
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$FRONT_URL"        # Linux
else
  warn "没找到打开浏览器的命令，请手动访问：$FRONT_URL"
fi

bold ""
bold "✅ 开发环境已就绪：$FRONT_URL"
bold "   后端 API 文档：$BACK_URL/docs   ·   Ctrl+C 退出并关闭两个服务"
bold ""

# ── 实时跟随两个日志，直到 Ctrl+C ─────────────────────────────────
tail -n 0 -f "$BACK_LOG" "$FRONT_LOG"
