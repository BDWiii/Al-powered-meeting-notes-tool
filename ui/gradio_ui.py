import gradio as gr
import re
from pathlib import Path
from collections import defaultdict

# Paths
CACHE_DIR = Path("cache")
TRANSCRIPT_FILE = CACHE_DIR / "live_transcript.txt"
SUMMARY_FILE = CACHE_DIR / "summary.txt"

# Setup
CACHE_DIR.mkdir(exist_ok=True)
TRANSCRIPT_FILE.write_text("")
SUMMARY_FILE.write_text("")

# Speaker colors for black theme
COLORS = {
    "S1": "#60a5fa",
    "S2": "#f87171",
    "S3": "#34d399",
    "S4": "#fbbf24",
    "S5": "#a78bfa",
    "S6": "#2dd4bf",
    "S7": "#fb923c",
    "S8": "#94a3b8",
    "S9": "#22d3ee",
    "S10": "#ef4444",
    "Unknown": "#9ca3af",
}


def format_speaker(speaker_id):
    """Convert S1 -> Participant 1"""
    match = re.match(r"S(\d+)", speaker_id)
    return f"Participant {match.group(1)}" if match else speaker_id


def parse_transcript():
    """Parse transcript file into messages"""
    if not TRANSCRIPT_FILE.exists() or not TRANSCRIPT_FILE.read_text().strip():
        return []

    messages = []
    for line in TRANSCRIPT_FILE.read_text().strip().split("\n"):
        match = re.match(r"\[([^\]]+)\]\s+([^:]+):\s+(.+)", line)
        if match:
            messages.append(
                {
                    "timestamp": match.group(1),
                    "speaker": match.group(2).strip(),
                    "text": match.group(3).strip(),
                }
            )
    return messages


def format_transcript():
    """Format transcript as HTML"""
    messages = parse_transcript()
    if not messages:
        return '<div style="padding: 60px 30px; text-align: center; color: #6b7280;"><div style="font-size: 64px; margin-bottom: 20px;">🎤</div><div style="font-weight: 600; font-size: 18px; color: #9ca3af;">Waiting for transcription</div></div>'

    html = '<div style="padding: 16px;">'
    for msg in messages:
        speaker = msg["speaker"]
        name = format_speaker(speaker)
        color = COLORS.get(speaker, "#9ca3af")
        r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)

        html += f"""<div style="margin-bottom: 16px; padding: 14px 16px; border-left: 3px solid {color}; background: rgba({r}, {g}, {b}, 0.12); border-radius: 8px;">
            <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                <span style="font-weight: 600; color: {color}; font-size: 15px;">{name}</span>
                <span style="color: #6b7280; font-size: 11px;">{msg["timestamp"]}</span>
            </div>
            <div style="color: #e5e7eb; font-size: 15px; line-height: 1.6;">{msg["text"]}</div>
        </div>"""

    return html + "</div>"


def format_stats():
    """Format speaker statistics"""
    messages = parse_transcript()
    if not messages:
        return '<div style="padding: 12px; color: #6b7280; text-align: center;">No speakers yet</div>'

    counts = defaultdict(int)
    for msg in messages:
        counts[msg["speaker"]] += 1

    html = '<div style="padding: 12px; text-align: center;">'
    for speaker, count in sorted(counts.items()):
        name = format_speaker(speaker)
        color = COLORS.get(speaker, "#9ca3af")
        r, g, b = int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)
        html += f'<span style="display: inline-block; margin: 4px 6px; padding: 6px 12px; background: rgba({r}, {g}, {b}, 0.2); border: 1px solid rgba({r}, {g}, {b}, 0.3); border-radius: 16px; font-size: 13px;"><span style="color: {color}; font-weight: 600;">{name}</span> <span style="color: #9ca3af;">{count}</span></span>'

    return html + "</div>"


def format_summary():
    """Format summary with markdown"""
    content = SUMMARY_FILE.read_text() if SUMMARY_FILE.exists() else ""
    if not content.strip():
        return '<div style="padding: 60px 30px; text-align: center; color: #6b7280;"><div style="font-size: 64px; margin-bottom: 20px;">⏳</div><div style="font-size: 18px; font-weight: 600; color: #9ca3af;">Waiting for session to end</div></div>'

    # Convert markdown
    html = content
    html = re.sub(
        r"^### (.*?)$",
        r'<h3 style="color: #f3f4f6; font-size: 18px; margin: 18px 0 10px 0; font-weight: 600;">\1</h3>',
        html,
        flags=re.MULTILINE,
    )
    html = re.sub(
        r"^## (.*?)$",
        r'<h2 style="color: #f3f4f6; font-size: 20px; margin: 20px 0 12px 0; font-weight: 600;">\1</h2>',
        html,
        flags=re.MULTILINE,
    )
    html = re.sub(
        r"^# (.*?)$",
        r'<h1 style="color: #f9fafb; font-size: 24px; margin: 22px 0 14px 0; font-weight: 700;">\1</h1>',
        html,
        flags=re.MULTILINE,
    )
    html = re.sub(
        r"\*\*(.*?)\*\*",
        r'<strong style="font-weight: 600; color: #f9fafb;">\1</strong>',
        html,
    )
    html = re.sub(r"\*(.*?)\*", r'<em style="color: #d1d5db;">\1</em>', html)
    html = re.sub(
        r"^\- (.*?)$",
        r'<li style="margin: 8px 0; line-height: 1.7; color: #e5e7eb;">\1</li>',
        html,
        flags=re.MULTILINE,
    )
    html = re.sub(
        r"(<li.*?</li>\n?)+",
        r'<ul style="margin: 12px 0; padding-left: 24px;">\g<0></ul>',
        html,
    )
    html = re.sub(
        r"^(?!<[hul])(.*?)$",
        r'<p style="margin: 12px 0; line-height: 1.8; color: #d1d5db;">\1</p>',
        html,
        flags=re.MULTILINE,
    )

    return f'<div style="padding: 20px; font-size: 15px;">{html}</div>'


def clear_session():
    """Clear files"""
    TRANSCRIPT_FILE.write_text("")
    SUMMARY_FILE.write_text("")
    return "✅ Session cleared"


# CSS
CSS = """
.gradio-container { background: #000 !important; }
.contain { max-width: 100% !important; padding: 20px 40px !important; }
#transcript, #summary { height: 600px !important; overflow-y: auto !important; background: rgba(20,20,20,0.8) !important; border: 1px solid rgba(60,60,60,0.5) !important; border-radius: 12px !important; }
#transcript::-webkit-scrollbar, #summary::-webkit-scrollbar { width: 10px; }
#transcript::-webkit-scrollbar-track, #summary::-webkit-scrollbar-track { background: rgba(25,25,25,0.5); border-radius: 10px; }
#transcript::-webkit-scrollbar-thumb, #summary::-webkit-scrollbar-thumb { background: rgba(80,80,80,0.7); border-radius: 10px; }
#transcript::-webkit-scrollbar-thumb:hover, #summary::-webkit-scrollbar-thumb:hover { background: rgba(120,120,120,0.9); }
#stats { background: rgba(25,25,25,0.8) !important; border: 1px solid rgba(60,60,60,0.4) !important; border-radius: 10px !important; margin-bottom: 12px !important; }
.header { text-align: center; color: #fff !important; padding: 20px !important; }
.gr-markdown h3 { color: #fff !important; font-weight: 600 !important; }
.gr-textbox { background: rgba(25,25,25,0.6) !important; border: 1px solid rgba(60,60,60,0.4) !important; color: #e2e8f0 !important; }
"""

# Build UI
with gr.Blocks(css=CSS, title="NaironAI") as demo:
    gr.Markdown(
        "# 🎙️ NaironAI Meeting Transcription\n\nReal-time transcription with speaker diarization",
        elem_classes="header",
    )

    with gr.Row():
        with gr.Column(scale=3):
            gr.Markdown("### 📝 Live Transcript")
            stats = gr.HTML(format_stats(), elem_id="stats")
            transcript = gr.HTML(format_transcript(), elem_id="transcript")

        with gr.Column(scale=2):
            gr.Markdown("### ✨ Meeting Summary")
            summary = gr.HTML(format_summary(), elem_id="summary")

    with gr.Row():
        clear_btn = gr.Button("🗑️ Clear Session", variant="stop", size="sm")
        status = gr.Markdown("**Status:** 🟢 Live")

    # Events
    def update():
        return {
            transcript: format_transcript(),
            stats: format_stats(),
            summary: format_summary(),
        }

    def clear():
        msg = clear_session()
        return {
            status: f"**Status:** {msg}",
            transcript: format_transcript(),
            stats: format_stats(),
            summary: format_summary(),
        }

    clear_btn.click(clear, outputs=[status, transcript, stats, summary])

    timer = gr.Timer(1.0)
    timer.tick(update, outputs=[transcript, stats, summary])

if __name__ == "__main__":
    print("🚀 NaironAI Gradio UI (Black Theme)")
    print(f"📁 Files: {TRANSCRIPT_FILE.absolute()}, {SUMMARY_FILE.absolute()}")
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
