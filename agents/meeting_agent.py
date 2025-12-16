import logging
import asyncio
import os
import datetime
from pathlib import Path
from typing import Optional

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    WorkerOptions,
    WorkerType,
    WorkerPermissions,
    RoomInputOptions,
    UserInputTranscribedEvent,
    cli,
)

from livekit.plugins import speechmatics, silero, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel
from dotenv import load_dotenv

from agents.summary_agent import summary_app

load_dotenv()

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Create cache directory for transcripts
CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)
TRANSCRIPT_FILE = CACHE_DIR / "live_transcript.txt"


class TranscriptionAgent(Agent):
    """Simple agent for transcribing meetings using DeepGram STT."""

    def __init__(self):
        # No instructions needed - we're just transcribing
        super().__init__(
            instructions="",
        )


def prewarm_fnc(proc: JobProcess):
    """Prewarm VAD for better performance."""
    proc.userdata["vad"] = silero.VAD.load()


async def MeetingSession(ctx: JobContext):
    """Entry point for LiveKit meeting transcription job."""

    await ctx.connect()

    # Clear the transcript file at the start of each session
    TRANSCRIPT_FILE.write_text("")

    logger.info(f"Starting meeting session in room: {ctx.room.name}")

    # Get configuration from environment variables
    session_id = ctx.room.name  # Use room name as session ID

    # Get VAD from prewarm
    vad = ctx.proc.userdata["vad"]

    # Create transcription agent
    agent = TranscriptionAgent()

    # Configure DeepGram STT from environment variables
    # deepgram_model = os.getenv("DEEPGRAM_STT", "nova-2-general")
    # deepgram_sample_rate = int(os.getenv("DEEPGRAM_SAMPLE_RATE", "16000"))

    # Session runner with only STT (DeepGram) - no LLM or TTS
    session_runner = AgentSession(
        stt=speechmatics.STT(
            # model=deepgram_model,
            # sample_rate=deepgram_sample_rate,
            api_key=os.getenv("SPEECHMATICS_API_KEY"),
            enable_diarization=True,
            speaker_active_format="<{speaker_id}>{text}</{speaker_id}>",
        ),
        vad=vad,
        turn_detection=MultilingualModel(),
    )

    # Store full conversation history for summary
    conversation_history = []
    # Track last message per speaker to avoid duplicates
    last_messages = {}

    @session_runner.on("user_input_transcribed")
    def on_user_input_transcribed(event: UserInputTranscribedEvent):
        """Capture ONLY FINAL user speech transcriptions to avoid streaming duplicates."""

        # Only process final transcripts
        if not event.is_final:
            return

        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        speaker_id = event.speaker_id or "Unknown"

        # Remove speaker tags from transcript (they're already duplicated)
        # Input: "<S1>Hello world</S1>" -> Output: "Hello world"
        import re

        clean_transcript = re.sub(r"<[^>]+>", "", event.transcript).strip()

        # Skip if this is the same message we just saw from this speaker
        if (
            speaker_id in last_messages
            and last_messages[speaker_id] == clean_transcript
        ):
            logger.debug(f"Skipping duplicate message from {speaker_id}")
            return

        # Update last message for this speaker
        last_messages[speaker_id] = clean_transcript

        # Write to file for UI to read
        with open(TRANSCRIPT_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {speaker_id}: {clean_transcript}\n")

        # Store in memory for summary
        conversation_history.append(
            {
                "role": speaker_id,
                "content": clean_transcript,
                "timestamp": timestamp,
            }
        )

        logger.info(f"[{speaker_id}] {clean_transcript}")

    async def get_full_transcript():
        """Get full transcript for summary."""
        transcript = "\n".join(
            [
                f"{msg['role']}: {msg['content']}"
                for msg in conversation_history
                if msg["content"]
            ]
        )
        logger.info(f"Session ended. Total messages: {len(conversation_history)}")
        return transcript

    async def generate_summary():
        """Generate summary after session ends and write to file."""

        _transcript = await get_full_transcript()
        transcript = str(_transcript)

        if transcript:
            logger.info("Generating summary from transcript...")
            result = await summary_app(
                session_history=transcript,
            )

            # Write summary to file for UI to read
            summary_file = CACHE_DIR / "summary.txt"
            summary_file.write_text(
                result.get("summary", "No summary generated"), encoding="utf-8"
            )

            logger.info("Summary written to cache/summary.txt")
        else:
            logger.warning("No transcript available for summary")

    # Register callbacks for shutdown
    ctx.add_shutdown_callback(get_full_transcript)
    ctx.add_shutdown_callback(generate_summary)

    # Start session with transcription enabled
    await session_runner.start(
        room=ctx.room,
        agent=agent,
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC()
        ),
    )

    logger.info(f"Transcription session started in room: {ctx.room.name}")


if __name__ == "__main__":

    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=MeetingSession,
            prewarm_fnc=prewarm_fnc,
            worker_type=WorkerType.ROOM,
            ws_url=os.getenv("LIVEKIT_URL", "ws://localhost:7880"),
            api_key=os.getenv("LIVEKIT_API_KEY", "devkey"),
            api_secret=os.getenv("LIVEKIT_API_SECRET", "secret"),
            permissions=WorkerPermissions(can_subscribe=True, can_publish=False),
        )
    )
