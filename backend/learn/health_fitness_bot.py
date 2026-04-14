import os
import uuid
from dotenv import load_dotenv

from agno.agent import Agent
from agno.team import Team
from agno.db.mongo import MongoDb
from agno.models.openai import OpenAIChat

# Load environment variables
load_dotenv()

# MongoDB setup
db_url = os.getenv("MONGODB_URL", "your-mongodb-url-here")
db = MongoDb(db_url=db_url)

# --- Specialist Agents ---
# NOTE: Kept instructions short and concise to reduce token usage per call.

# 1. Nutrition Agent
nutrition_agent = Agent(
    name="Nutrition Agent",
    role="Suggests meal plans, calorie targets, and dietary advice",
    description="Expert nutritionist providing personalized meal plans and calorie targets.",
    instructions=[
        "Provide calorie targets based on the user's goals.",
        "Suggest specific foods based on preferences or restrictions.",
        "Create balanced, easy-to-follow meal plans.",
    ],
    markdown=True,
)

# 2. Fitness Agent
fitness_agent = Agent(
    name="Fitness Agent",
    role="Recommends workouts based on fitness level and available equipment",
    description="Certified personal trainer designing effective workout routines.",
    instructions=[
        "Recommend specific exercises, sets, reps, and routines.",
        "Provide guidance on form and intensity for safety.",
    ],
    markdown=True,
)

# 3. Sleep & Recovery Agent
sleep_recovery_agent = Agent(
    name="Sleep & Recovery Agent",
    role="Gives tips on sleep hygiene, rest days, and stress management",
    description="Sleep and recovery specialist focusing on holistic wellness.",
    instructions=[
        "Provide actionable tips on improving sleep quality.",
        "Advise on rest days and recovery techniques.",
    ],
    markdown=True,
)

# 4. Reporter Agent
reporter_agent = Agent(
    name="Reporter Agent",
    role="Synthesizes information into a clean, readable daily/weekly plan",
    description="Wellness coordinator who organizes recommendations into a cohesive plan.",
    instructions=[
        "Synthesize specialist inputs into a structured daily or weekly plan.",
        "Ensure all recommendations are consistent and complement each other.",
    ],
    markdown=True,
)

# --- Team Orchestrator ---
# KEY FIXES APPLIED:
#   1. num_history_runs=3     → Only last 3 exchanges sent as history (was unlimited = 128k+ tokens)
#   2. Removed ReasoningTools → Chain-of-Thought on gpt-4o-mini generates massive verbose reasoning logs
#   3. Removed reasoning=True → Same reason as above; not native on gpt-4o-mini, wastes tokens badly
#   4. Removed LearningMachine → Session planning injects extra tokens every turn; not needed here
#   5. show_members_responses=False → Member outputs were being stored AND re-sent in history

health_team = Team(
    name="Health & Fitness Team",
    model=OpenAIChat(id=os.getenv("OPEN_AI_MODEL", "gpt-4o-mini")),
    members=[nutrition_agent, fitness_agent, sleep_recovery_agent, reporter_agent],
    db=db,
    instructions=[
        "You are the Health & Fitness Coordinator.",
        "Analyze the user's request and delegate to the right specialists.",
        "For plans, get input from all relevant specialists first, then have the Reporter Agent synthesize.",
        "Maintain a supportive, professional, and encouraging tone.",
        "Ask politely if you need more information from the user.",
    ],
    stream=True,
    show_members_responses=False,   # FIX 5: Hides member responses from history context
    add_history_to_context=True,
    num_history_runs=3,             # FIX 1: Only last 3 turns sent — prevents token explosion
    markdown=True,
)

# --- Chat Interface with Session Management ---

def start_chat():
    session_id = str(uuid.uuid4())

    print("=" * 60)
    print("      HEALTH & FITNESS MULTI-AGENT CHATBOT")
    print("=" * 60)
    print(f"Session started with ID: {session_id}")
    print("Type 'exit' or 'quit' to end the session.\n")

    while True:
        try:
            user_input = input("You: ")
            if user_input.lower() in ["exit", "quit"]:
                print("\nEnding session. Stay healthy!")
                break

            if not user_input.strip():
                continue

            health_team.print_response(user_input, session_id=session_id)
            print("\n" + "-" * 30 + "\n")

        except KeyboardInterrupt:
            print("\nEnding session. Stay healthy!")
            break
        except Exception as e:
            print(f"\nAn error occurred: {e}")

if __name__ == "__main__":
    start_chat()






# import os
# import uuid
# from typing import List, Optional
# from pydantic import BaseModel
# from dotenv import load_dotenv

# from agno.agent import Agent
# from agno.team import Team
# from agno.db.mongo import MongoDb
# from agno.models.openai import OpenAIChat, OpenAIResponses
# from agno.tools.reasoning import ReasoningTools
# from agno.learn import LearningMachine, SessionContextConfig

# # Load environment variables
# load_dotenv()

# # MongoDB setup - Using the connection string provided by the user
# db_url = os.getenv("MONGODB_URL", "mongodb+srv://tomgeorgethoughtminds_db_user:SjKZuZDPEYpmTkHM@cluster0.tg13fml.mongodb.net/prometheus?appName=Cluster0tomgeorge@DESKTOP-P8T")
# db = MongoDb(db_url=db_url)

# # --- Specialist Agents ---

# # 1. Nutrition Agent
# nutrition_agent = Agent(
#     name="Nutrition Agent",
#     role="Suggests meal plans, calorie targets, and dietary advice",
#     description="I am an expert nutritionist. I provide personalized meal plans and calorie targets.",
#     instructions=[
#         "Provide calorie targets based on the user's goals.",
#         "Suggest specific foods to include or avoid based on preferences or restrictions.",
#         "Create balanced meal plans that are easy to follow.",
#     ],
#     markdown=True,
# )

# # 2. Fitness Agent
# fitness_agent = Agent(
#     name="Fitness Agent",
#     role="Recommends workouts based on fitness level and available equipment",
#     description="I am a certified personal trainer. I design effective workout routines.",
#     instructions=[
#         "Ask about the user's fitness level and available equipment if not known.",
#         "Recommend specific exercises, sets, reps, and routines.",
#         "Provide guidance on form and intensity to ensure safety and effectiveness.",
#     ],
#     markdown=True,
# )

# # 3. Sleep & Recovery Agent
# sleep_recovery_agent = Agent(
#     name="Sleep & Recovery Agent",
#     role="Gives tips on sleep hygiene, rest days, and stress management",
#     description="I am a sleep and recovery specialist focusing on holistic wellness.",
#     instructions=[
#         "Provide actionable tips on improving sleep quality (sleep hygiene).",
#         "Advise on the importance of rest days and recovery techniques like stretching or meditation.",
#         "Suggest stress management strategies to support overall health.",
#     ],
#     markdown=True,
# )

# # 4. Reporter Agent
# reporter_agent = Agent(
#     name="Reporter Agent",
#     role="Synthesizes information into a clean, readable daily/weekly plan",
#     description="I am a wellness coordinator who organizes all recommendations into a cohesive plan.",
#     instructions=[
#         "Take inputs from the Nutrition, Fitness, and Sleep agents.",
#         "Synthesize the information into a structured, easy-to-read daily or weekly plan.",
#         "Ensure the plan is consistent and all recommendations complement each other.",
#     ],
#     markdown=True,
# )

# # --- Team Orchestrator (Coordinator) ---

# health_team = Team(
#     name="Health & Fitness Team",
#     model=OpenAIResponses(id=os.getenv("OPEN_AI_MODEL", "gpt-4o-mini")),
#     members=[nutrition_agent, fitness_agent, sleep_recovery_agent, reporter_agent],
#     db=db,
#     instructions=[
#         "You are the Health & Fitness Coordinator.",
#         "Analyze the user's request and delegate to the right specialists (Nutrition, Fitness, Sleep).",
#         "If the user is asking for a plan, always ensure the specialists provide their input first.",
#         "Once the specialists have provided their input, have the Reporter Agent synthesize it into a final, clean, and readable plan.",
#         "Maintain a supportive, professional, and encouraging tone throughout the interaction.",
#         "If you need more information from the user to provide a better plan, ask them politely.",
#     ],
#     tools=[ReasoningTools(add_instructions=True)],
#     reasoning=True,
#     stream=True,
#     show_members_responses=True,
#     add_history_to_context=True,
#     markdown=True,
#     learning=LearningMachine(
#         session_context=SessionContextConfig(enable_planning=True),
#     ),
# )

# # --- Chat Interface with Session Management ---

# def start_chat():
#     # For a persistent session across runs, you could load an existing session_id.
#     # Here, we generate a new one for a new conversation session.
#     session_id = str(uuid.uuid4())
    
#     print("="*60)
#     print("      HEALTH & FITNESS MULTI-AGENT CHATBOT")
#     print("="*60)
#     print(f"Session started with ID: {session_id}")
#     print("Type 'exit' or 'quit' to end the session.\n")

#     while True:
#         try:
#             user_input = input("You: ")
#             if user_input.lower() in ["exit", "quit"]:
#                 print("\nEnding session. Stay healthy!")
#                 break
            
#             if not user_input.strip():
#                 continue

#             # Run the team with the session_id to enable history/persistence in MongoDB
#             health_team.print_response(user_input, session_id=session_id)
#             print("\n" + "-"*30 + "\n")

#         except KeyboardInterrupt:
#             print("\nEnding session. Stay healthy!")
#             break
#         except Exception as e:
#             print(f"\nAn error occurred: {e}")

# if __name__ == "__main__":
#     start_chat()
