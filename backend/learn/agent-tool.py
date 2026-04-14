import os
from agno.agent import Agent
from agno.models.openai import OpenAIResponses
from agno.tools.duckduckgo import DuckDuckGoTools
from dotenv import load_dotenv

load_dotenv()

agent = Agent(
    model=OpenAIResponses(id=os.getenv("OPEN_AI_MODEL", "gpt-4o-mini")),
    tools=[DuckDuckGoTools()],
    description="You are a news researcher. Search for the latest news on a topic using DuckDuckGo.",
    instructions=[
        "Search for the latest news on the given topic using DuckDuckGo.",
        "Provide a concise summary of the current situation.",
        "Focus on recent developments and credible sources.",
    ],
    markdown=True,
)

agent.print_response("What is happening in Iran right now? Provide a summary of the latest news from DuckDuckGo.", stream=True)