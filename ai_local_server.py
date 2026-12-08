import os
import ssl
import asyncio
import warnings
import traceback
import threading
import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse
import httpx
import pystray
from PIL import Image, ImageDraw

# 1. 全局屏蔽 SSL 警告，并在底层关闭证书校验（解决本地代理 HTTPS 握手报错）
warnings.simplefilter("ignore")
ssl._create_default_https_context = ssl._create_unverified_context

# ================= 核心配置区 =================
LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 8000

# 本地 SOCKS5 代理地址（socks5h 确保域名解析也走代理，防止 DNS 污染）
SOCKS5_PROXY = "socks5h://127.0.0.1:8080"

# Google 官方兼容 OpenAI 协议的根路径
_HOST_PART = "generativelanguage." + "googleapis.com"
GOOGLE_OPENAI_BASE = f"https://{_HOST_PART}/v1beta/openai"

# 可选：在此填入 Google AI Studio API Key（如 "AIzaSy..."）。
# 若填写，WorkBuddy 界面里 API Key 随便填（如 "sk-local"）即可；
# 若留空 ""，服务器会自动透传 WorkBuddy 界面里填写的 API Key。
DEFAULT_GEMINI_API_KEY = ""

# 遇到 Google 503 算力拥堵时的最大自动重试次数
MAX_RETRIES = 3
# ==============================================

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "proxy_debug.log")

def write_log(text: str):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(text + "\n")

app = FastAPI(title="WorkBuddy Local Gemini Gateway")

no_verify_ssl = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
no_verify_ssl.check_hostname = False
no_verify_ssl.verify_mode = ssl.CERT_NONE

client = httpx.AsyncClient(
    proxy=SOCKS5_PROXY,
    verify=no_verify_ssl,
    timeout=httpx.Timeout(120.0, connect=15.0)
)

@app.api_route("/v1/{subpath:path}", methods=["GET", "POST", "OPTIONS"])
async def proxy_v1(request: Request, subpath: str):
    target_url = f"{GOOGLE_OPENAI_BASE}/{subpath}"
    if request.url.query:
        target_url += f"?{request.url.query}"

    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("content-length", None)

    if DEFAULT_GEMINI_API_KEY:
        headers["authorization"] = f"Bearer {DEFAULT_GEMINI_API_KEY}"

    body = await request.body()

    r = None
    for attempt in range(MAX_RETRIES):
        req = client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body
        )
        try:
            r = await client.send(req, stream=True)
            # 遇到 503 临时高负载拥堵时，自动退避重试
            if r.status_code == 503 and attempt < MAX_RETRIES - 1:
                await r.aclose()
                await asyncio.sleep(1.5 * (attempt + 1))
                continue
            break
        except Exception as e:
            if attempt == MAX_RETRIES - 1:
                err_detail = traceback.format_exc()
                write_log(f"[代理连接异常] 目标: {target_url}\n{err_detail}")
                error_msg = f'{{"error": {{"message": "本地代理连接失败: {str(e)}"}}}}'
                return Response(content=error_msg, status_code=502, media_type="application/json")
            await asyncio.sleep(1.0)

    if r.status_code >= 400:
        err_body = await r.aread()
        await r.aclose()
        err_text = err_body.decode("utf-8", errors="ignore")
        write_log(f"[Google 接口报错 {r.status_code}] 目标: {target_url}\n响应: {err_text}\n")
        return Response(content=err_body, status_code=r.status_code, media_type="application/json")

    resp_headers = dict(r.headers)
    resp_headers.pop("content-encoding", None)
    resp_headers.pop("content-length", None)
    resp_headers.pop("transfer-encoding", None)

    async def stream_generator():
        try:
            async for chunk in r.aiter_bytes():
                yield chunk
        finally:
            await r.aclose()

    return StreamingResponse(
        stream_generator(),
        status_code=r.status_code,
        headers=resp_headers
    )

# ---------------- 托盘与后台服务控制 ----------------
server_instance = None

def create_tray_icon_image():
    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, size - 4, size - 4), radius=16, fill=(26, 115, 232, 255))
    cx, cy = size // 2, size // 2
    star_points = [
        (cx, 12), (cx + 6, cy - 6),
        (size - 12, cy), (cx + 6, cy + 6),
        (cx, size - 12), (cx - 6, cy + 6),
        (12, cy), (cx - 6, cy - 6)
    ]
    draw.polygon(star_points, fill=(255, 255, 255, 255))
    return image

def run_fastapi_server():
    global server_instance
    config = uvicorn.Config(
        app,
        host=LOCAL_HOST,
        port=LOCAL_PORT,
        log_level="error",
        log_config=None
    )
    server_instance = uvicorn.Server(config)
    server_instance.run()

def on_quit(icon, item):
    if server_instance:
        server_instance.should_exit = True
    icon.stop()
    os._exit(0)

def open_log(icon, item):
    if not os.path.exists(LOG_FILE):
        write_log(f"网关运行正常，当前转发目标: {GOOGLE_OPENAI_BASE}")
    os.startfile(LOG_FILE)

def setup_tray():
    menu = pystray.Menu(
        pystray.MenuItem(f"服务运行中 ({LOCAL_HOST}:{LOCAL_PORT})", None, enabled=False),
        pystray.MenuItem(f"代理: {SOCKS5_PROXY}", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("查看运行/错误日志", open_log),
        pystray.MenuItem("退出网关", on_quit)
    )
    icon = pystray.Icon(
        name="GeminiLocalProxy",
        icon=create_tray_icon_image(),
        title=f"Gemini 本地代理网关\n监听: http://{LOCAL_HOST}:{LOCAL_PORT}/v1/chat/completions",
        menu=menu
    )
    icon.run()

if __name__ == "__main__":
    if os.path.exists(LOG_FILE):
        try:
            os.remove(LOG_FILE)
        except Exception:
            pass

    server_thread = threading.Thread(target=run_fastapi_server, daemon=True)
    server_thread.start()
    setup_tray()
