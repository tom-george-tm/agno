import os
import uuid
import asyncio
from dotenv import load_dotenv

from agno.agent import Agent
from agno.team import Team
from agno.db.mongo import MongoDb
from agno.models.openai import OpenAIResponses
from agno.tools.reasoning import ReasoningTools
from agno.learn import LearningMachine, SessionContextConfig
from agno.run.team import TeamRunEvent
from agno.run.agent import RunEvent

load_dotenv()

db_url = os.getenv(
    "MONGODB_URL",
    "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0"
)
db = MongoDb(db_url=db_url)

# ── Specialist Agents ─────────────────────────────────────────────────────────

nutrition_agent = Agent(
    name="Nutrition Agent",
    role="Suggests meal plans, calorie targets, and dietary advice",
    description="I am an expert nutritionist. I provide personalized meal plans and calorie targets.",
    instructions=[
        "Provide calorie targets based on the user's goals.",
        "Suggest specific foods to include or avoid based on preferences or restrictions.",
        "Create balanced meal plans that are easy to follow.",
    ],
    markdown=True,
)

fitness_agent = Agent(
    name="Fitness Agent",
    role="Recommends workouts based on fitness level and available equipment",
    description="I am a certified personal trainer. I design effective workout routines.",
    instructions=[
        "Ask about the user's fitness level and available equipment if not known.",
        "Recommend specific exercises, sets, reps, and routines.",
        "Provide guidance on form and intensity to ensure safety and effectiveness.",
    ],
    markdown=True,
)

sleep_recovery_agent = Agent(
    name="Sleep & Recovery Agent",
    role="Gives tips on sleep hygiene, rest days, and stress management",
    description="I am a sleep and recovery specialist focusing on holistic wellness.",
    instructions=[
        "Provide actionable tips on improving sleep quality (sleep hygiene).",
        "Advise on the importance of rest days and recovery techniques.",
        "Suggest stress management strategies to support overall health.",
    ],
    markdown=True,
)

reporter_agent = Agent(
    name="Reporter Agent",
    role="Synthesizes information into a clean, readable daily/weekly plan",
    description="I am a wellness coordinator who organizes all recommendations into a cohesive plan.",
    instructions=[
        "Take inputs from the Nutrition, Fitness, and Sleep agents.",
        "Synthesize the information into a structured, easy-to-read daily or weekly plan.",
        "Ensure the plan is consistent and all recommendations complement each other.",
    ],
    markdown=True,
)

# ── Team Orchestrator ─────────────────────────────────────────────────────────

health_team = Team(
    name="Health & Fitness Team",
    model=OpenAIResponses(id=os.getenv("OPEN_AI_MODEL", "gpt-4o-mini")),
    members=[nutrition_agent, fitness_agent, sleep_recovery_agent, reporter_agent],
    db=db,
    instructions=[
        "You are the Health & Fitness Coordinator.",
        "Analyze the user's request and delegate to the right specialists (Nutrition, Fitness, Sleep).",
        "If the user is asking for a plan, always ensure the specialists provide their input first.",
        "Once the specialists have provided their input, have the Reporter Agent synthesize it.",
        "Maintain a supportive, professional, and encouraging tone.",
        "If you need more information from the user, ask them politely.",
    ],
    # tools=[ReasoningTools(add_instructions=True)],
    # reasoning=True,
    show_members_responses=True,
    add_history_to_context=True,
    markdown=True,
    # learning=LearningMachine(
    #     session_context=SessionContextConfig(enable_planning=True),
    # ),
)

# ── Build member_id → agent name map from the team ───────────────────────────
# agno uses agent.agent_id (auto-generated UUID) as the member_id in tool_args

def build_member_map(team: Team) -> dict[str, str]:
    """Returns {agent_id: agent_name} for all team members."""
    mapping = {}
    for member in team.members:
        aid = getattr(member, "agent_id", None) or getattr(member, "id", None)
        name = getattr(member, "name", None) or str(aid)
        if aid:
            mapping[str(aid)] = name
    return mapping

MEMBER_MAP: dict[str, str] = {}   # filled lazily on first run

# ── Pretty print helpers ──────────────────────────────────────────────────────

W = 62   # terminal width

def div(char="─"): print(char * W, flush=True)
def section(title: str, char="═"): 
    print(f"\n{char * W}", flush=True)
    print(f"  {title}", flush=True)
    print(f"{char * W}", flush=True)

# ── Async Streaming ───────────────────────────────────────────────────────────

async def stream_response(user_input: str, session_id: str) -> None:
    global MEMBER_MAP
    if not MEMBER_MAP:
        MEMBER_MAP = build_member_map(health_team)

    # ── Phase 1: collect delegation plan before any response prints ───────────
    # We buffer ALL events first, then replay them in clean order.
    #
    # Flow we want in terminal:
    #   [DELEGATION PLAN]  — which agents + their tasks (before any response)
    #   [AGENT RESPONSES]  — each agent's streamed output, labelled
    #   [FINAL RESPONSE]   — orchestrator's synthesized answer

    delegations: list[dict] = []          # [{agent_name, task, response}]
    current_delegation_idx: int = -1
    final_response_chunks: list[str] = []
    final_response_done = False

    # We need two passes: first pass to know the plan, second to stream.
    # Instead, we print the delegation header the moment each ToolCallStarted
    # fires, and buffer the content in order.

    # Track current active agent for labelling streamed chunks
    active_agent: str | None = None

    print(flush=True)

    async for event in health_team.arun(
        user_input,
        session_id=session_id,
        stream=True,
        stream_events=True,
    ):
        raw = getattr(event, "event", None)
        etype = raw.value if hasattr(raw, "value") else str(raw or "")

        # ── DELEGATION START: orchestrator picks an agent ─────────────────────
        if etype == TeamRunEvent.tool_call_started.value:
            tool = getattr(event, "tool", None)
            if not tool:
                continue
            tool_name = (tool.tool_name or "").lower()
            if "delegate" not in tool_name and "member" not in tool_name:
                continue

            args = tool.tool_args or {}
            member_id = str(args.get("member_id", ""))
            task = args.get("task", "(no task)")

            # Resolve member_id → human-readable name
            agent_name = MEMBER_MAP.get(member_id, member_id or tool_name)

            delegations.append({
                "agent_name": agent_name,
                "task": task,
                "response": "",
            })
            current_delegation_idx = len(delegations) - 1
            active_agent = agent_name

            # Print delegation header immediately
            div()
            print(f"  🔀  AGENT   : {agent_name}", flush=True)
            print(f"  📋  TASK    : {task}", flush=True)
            div()
            print(f"\n  ⚙️  [{agent_name}] responding...\n", flush=True)

        # ── DELEGATION END ────────────────────────────────────────────────────
        elif etype == TeamRunEvent.tool_call_completed.value:
            tool = getattr(event, "tool", None)
            if tool:
                tool_name = (tool.tool_name or "").lower()
                if "delegate" in tool_name or "member" in tool_name:
                    if active_agent:
                        # If nothing was streamed, grab from tool result
                        idx = current_delegation_idx
                        if idx >= 0 and not delegations[idx]["response"] and tool.result:
                            delegations[idx]["response"] = tool.result
                            print(tool.result, flush=True)
                        print(f"\n\n  ✅  [{active_agent}] finished.\n", flush=True)
                        active_agent = None

        # ── MEMBER AGENT streamed chunk ───────────────────────────────────────
        elif etype == RunEvent.run_content.value:
            content = getattr(event, "content", None)
            if isinstance(content, str) and content:
                if current_delegation_idx >= 0:
                    delegations[current_delegation_idx]["response"] += content
                print(content, end="", flush=True)

        # ── MEMBER AGENT run completed (non-streamed fallback) ────────────────
        elif etype == RunEvent.run_completed.value:
            content = getattr(event, "content", None)
            agent_name_evt = getattr(event, "agent_name", "")
            if isinstance(content, str) and content:
                if current_delegation_idx >= 0 and not delegations[current_delegation_idx]["response"]:
                    delegations[current_delegation_idx]["response"] = content
                    print(content, flush=True)

        # ── TEAM ORCHESTRATOR streamed final answer ───────────────────────────
        elif etype == TeamRunEvent.run_content.value:
            content = getattr(event, "content", None)
            if isinstance(content, str) and content:
                if not final_response_done:
                    # Print header once before first chunk
                    if not final_response_chunks:
                        section("🏁  FINAL RESPONSE")
                        print(flush=True)
                    final_response_chunks.append(content)
                    print(content, end="", flush=True)

        # ── TEAM RUN FULLY DONE — print delegation summary ────────────────────
        elif etype == TeamRunEvent.run_completed.value:
            final_response_done = True

            # If final answer wasn't streamed chunk-by-chunk, print it now
            content = getattr(event, "content", None)
            if isinstance(content, str) and content and not final_response_chunks:
                section("🏁  FINAL RESPONSE")
                print(flush=True)
                print(content, flush=True)

            # Print delegation summary
            if delegations:
                section(f"📊  DELEGATION SUMMARY  —  {len(delegations)} agent(s) used")
                for i, d in enumerate(delegations, 1):
                    print(f"\n  {i}.  🤖  {d['agent_name']}", flush=True)
                    print(f"      📋  Task    : {d['task']}", flush=True)
                    preview = d["response"][:150].replace("\n", " ")
                    if preview:
                        ellipsis = "…" if len(d["response"]) > 150 else ""
                        print(f"      💬  Preview : {preview}{ellipsis}", flush=True)
                div("═")

    print(flush=True)


# ── CLI ───────────────────────────────────────────────────────────────────────

async def start_chat() -> None:
    session_id = str(uuid.uuid4())
    print("=" * W)
    print("   HEALTH & FITNESS MULTI-AGENT CHATBOT")
    print("=" * W)
    print(f"  Session : {session_id}")
    print("  Type 'exit' or 'quit' to end.\n")

    loop = asyncio.get_event_loop()

    while True:
        try:
            user_input = await loop.run_in_executor(None, lambda: input("You: "))
            if user_input.strip().lower() in {"exit", "quit"}:
                print("\nStay healthy! 💪")
                break
            if not user_input.strip():
                continue
            await stream_response(user_input, session_id)
            print()

        except KeyboardInterrupt:
            print("\nStay healthy! 💪")
            break
        except Exception as e:
            import traceback
            print(f"\n[Error] {e}")
            traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(start_chat())