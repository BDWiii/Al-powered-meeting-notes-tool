import logging
import os
import yaml
from typing import TypedDict, Optional
from pathlib import Path

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


class SummaryState(TypedDict):
    """State for the summary agent."""

    session_history: str
    summary: Optional[str]


def _init_summary_state(session_history: str) -> SummaryState:
    """Initialize the summary state."""
    return {
        "session_history": session_history,
        "summary": None,
    }


def load_prompts():
    """Load prompts from prompts.yaml."""
    prompts_file = Path(__file__).parent / "prompts.yaml"
    with open(prompts_file, "r", encoding="utf-8") as f:
        prompts = yaml.safe_load(f)
    return prompts


class SummaryAgent:
    """Agent for summarizing meeting transcripts using LangGraph."""

    @classmethod
    async def build(cls):
        """Build the summary agent graph."""

        # Load prompts from YAML
        prompts = load_prompts()
        summary_prompt = prompts.get("SUMMARY_PROMPT", "Summarize the meeting.")

        # Initialize LLM from environment variables
        llm = ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=float(os.getenv("OPENAI_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("OPENAI_MAX_TOKENS", "200")),
            api_key=os.getenv("OPENAI_API_KEY"),
        )

        async def summary_node(state: SummaryState):
            """Generate summary from session history."""
            messages = [
                SystemMessage(
                    content=f"{summary_prompt}\n\nHere is the meeting transcript:\n\n{state['session_history']}"
                ),
            ]

            response = await llm.ainvoke(messages)

            logger.info("Generated summary for the session")

            return {"summary": response.content}

        # Build the graph
        graph = StateGraph(SummaryState)
        graph.add_node("summary", summary_node)
        graph.set_entry_point("summary")
        graph.add_edge("summary", END)

        return graph.compile()


class SummaryRunner:
    """Runner for the summary agent."""

    def __init__(self, agent):
        self.agent = agent

    async def run(self, session_history: str) -> dict:
        """Run the summary agent and return results."""
        state = _init_summary_state(session_history)
        response = await self.agent.ainvoke(state)

        # Log and return summary
        summary = response.get("summary", "")
        logger.info("Summary for the session:\n{summary}")

        return {
            "summary": summary,
        }


async def summary_app(session_history: str) -> dict:
    """
    Main entry point for generating summaries from meeting transcripts.

    Args:
        session_history: The transcript/conversation history from the meeting

    Returns:
        dict containing session_id and summary
    """
    agent = await SummaryAgent.build()
    runner = SummaryRunner(agent)

    return await runner.run(session_history)


if __name__ == "__main__":
    import asyncio

    async def main():
        # Example transcript
        session_history = """
        user: Hi everyone, let's start the meeting. We need to discuss the Q4 roadmap.
        user: I think we should prioritize the API improvements.
        user: What's the timeline for that?
        user: We can complete it by end of November if we start next week.
        user: Perfect. Let's make that an action item.
        user: I'll also work on the documentation updates.
        user: Great, thanks everyone!
        """

        result = await summary_app(session_history=session_history)

        print(f"\n{'='*50}")
        print(f"Summary: {result['summary']}")
        print(f"{'='*50}\n")

    asyncio.run(main())
