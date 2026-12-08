# WorkBuddy Gemini Local Proxy

A lightweight local HTTP-to-SOCKS5 reverse proxy gateway designed specifically to connect **Tencent WorkBuddy** to the **Google Gemini Official API**.

## THIS IS NOT AN INTERNET OR WEB PROXY TOOL
## 这不是一个网络代理工具

Since WorkBuddy's custom model settings only support standard HTTP/HTTPS OpenAI-compatible protocols and cannot directly configure a local SOCKS5 proxy, this project runs a lightweight FastAPI server locally to seamlessly forward requests through your SOCKS5 proxy to Google's official endpoints.

## ✨ Key Features

- **Native SOCKS5 (`socks5h`) Forwarding**: Routes both traffic and DNS resolution through your local SOCKS5 proxy, completely preventing DNS pollution.
- **Silent System Tray Execution**: Built with `.pyw` and `pystray` to run silently in the background without a console window, docking neatly into the Windows system tray with quick access to logs and exit controls.
- **Unbuffered SSE Streaming**: Fully supports real-time typewriter streaming responses and WorkBuddy local Agent tool calling (Function Calling).
- **Smart Fault Tolerance & Auto-Retry**: Includes low-level SSL certificate verification bypass (resolving TLS handshake errors caused by local proxy/packet-capture tools) and automatic exponential backoff retries when encountering Google `503` high-demand spikes.
- **Optional Server-Side Key Hosting**: Supports hardcoding your Google API Key directly in the script so you don't need to expose your real key in the client UI.

## 🏗️ Architecture

```text
WorkBuddy ──(Local HTTP)──▶ ai_local_server.pyw (127.0.0.1:8000) ──(SOCKS5 Proxy 127.0.0.1:8080)──▶ Google Gemini API
```

## 🚀 Quick Start

### 1. Prerequisites
Ensure you have Python 3.9+ installed. Clone the repository and install the required dependencies:

```bash
pip install -r requirements.txt
```

### 2. Configuration
Open `ai_local_server.pyw` and adjust the configuration section at the top according to your setup:

```python
LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 8000

# Update to match your local SOCKS5 proxy port
SOCKS5_PROXY = "socks5h://127.0.0.1:8080"

# Optional: Enter your Google AI Studio API Key (e.g., "AIzaSy...").
# Leave empty "" to pass through the API Key configured in the WorkBuddy UI.
DEFAULT_GEMINI_API_KEY = ""
```

### 3. Launch the Gateway
Double-click `ai_local_server.pyw` to start it silently (no console window will pop up on Windows). A **blue icon with a white star** will appear in your system tray.

> **Tip**: Right-click the tray icon to check the running status, open `proxy_debug.log`, or cleanly shut down the gateway.

## ⚙️ WorkBuddy Configuration Guide

Open the WorkBuddy client, navigate to **Settings > Models > Add Custom Model**, and fill in the fields as follows:

| Field | Value | Notes |
| :--- | :--- | :--- |
| **Provider** | `Custom` | Keep default |
| **Endpoint URL** | `http://127.0.0` | **Must include the full path** |
| **API Key** | Your Google API Key (e.g., `AIzaSy...`) | Enter `sk-local` if `DEFAULT_GEMINI_API_KEY` is set in the script |
| **Model Name** | `gemini-3.5-flash-lite` or `gemini-4-neon` | See recommended models below |
| **Advanced Options** | Check **Tool Calling** and **Image Input** | Highly recommended for local Agent tools and vision support |
| **Other Protocols** | **Uncheck** `Custom Protocol` and `OpenAI Responses API` | Use standard Chat Completions protocol |

### 📋 Recommended Models
- **`gemini-3.5-flash-lite`** *(Recommended Daily Default)*: Ultra-fast responses, generous free-tier quotas, and rarely hits capacity limits (also serves as the official auto-routed backend for `gemini-2.5-flash`).
- **`gemini-4-hydrogen`**: Lightweight, high-speed Gemini 4 model ideal for fast-paced coding tasks.
- **`gemini-4-neon`**: Balanced workhorse in the Gemini 4 family, great for multi-file codebases and complex document analysis.
- **`gemini-4-carbon`**: Flagship reasoning model built for long-horizon tasks and complex software architecture.

## 🛠️ Troubleshooting

1. **Connection Failed / 502 Bad Gateway**:
   - Verify that your local proxy client (e.g., Clash, v2rayN) is running and its SOCKS5 port matches `SOCKS5_PROXY` in the script.
   - Right-click the tray icon and select **View Logs** (`proxy_debug.log`) to inspect the exact traceback.
2. **503 UNAVAILABLE (High Demand)**:
   - Indicates temporary server congestion on Google's side. The gateway automatically retries up to 3 times; if it persists, switch to `gemini-3.5-flash-lite` or try again shortly.
3. **Run on Windows Startup**:
   - Press `Win + R`, type `shell:startup` to open the Windows Startup folder, and place a shortcut to `ai_local_server.pyw` inside.

## 📄 License

[MIT License](LICENSE)
